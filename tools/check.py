"""Run every project check: `uv run tools/check.py`.

--static runs only the checks that don't need the Garmin SDK.
"""

import argparse
import os
import platform
import re
import subprocess
import sys
import time
import unittest
import xml.etree.ElementTree as ET
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from check_courses import check_courses
from lint import lint

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "bin" / "check"
WINDOWS = platform.system() == "Windows"
# One touch AMOLED watch and the smallest button-only MIP watch.
TEST_DEVICES = ("fr265", "fr255s")
KNOWN_BUG = "knownBug"
# A fresh GitHub machine can take over 20 seconds to start the simulator.
SIMULATOR_START_SECONDS = 120
TIMED_OUT = 124


def run(*command: str | Path, timeout: int = 120) -> tuple[int, str]:
    try:
        done = subprocess.run(
            [str(part) for part in command],
            cwd=ROOT, text=True, timeout=timeout,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired as error:
        partial = error.stdout or ""  # Bytes on Mac and Linux, text on Windows.
        if isinstance(partial, bytes):
            partial = partial.decode(errors="replace")
        return TIMED_OUT, f"timed out after {timeout}s\n{partial}"
    return done.returncode, done.stdout


def sdk_bin() -> Path:
    if configured := os.getenv("CIQ_SDK"):
        return Path(configured) / "bin"
    home = {
        "Darwin": Path.home() / "Library/Application Support/Garmin/ConnectIQ",
        "Windows": Path(os.getenv("APPDATA", "")) / "Garmin/ConnectIQ",
    }.get(platform.system(), Path.home() / ".Garmin/ConnectIQ")
    config = home / "current-sdk.cfg"
    if not config.exists():
        raise SystemExit("Garmin SDK not found. Install it with the SDK Manager or set CIQ_SDK to its folder.")
    return Path(config.read_text().strip()) / "bin"


def sdk_tool(name: str) -> Path:
    return sdk_bin() / (f"{name}.bat" if WINDOWS else name)


def signing_key() -> Path:
    """A throwaway key, so checks never need your developer_key."""
    key = BUILD / "check_key.der"
    if not key.exists():
        pem = BUILD / "check_key.pem"
        for command in (
            ("openssl", "genrsa", "-out", pem, "4096"),
            ("openssl", "pkcs8", "-topk8", "-inform", "PEM", "-outform", "DER", "-in", pem, "-out", key, "-nocrypt"),
        ):
            code, output = run(*command)
            if code:
                raise SystemExit(f"Could not create a signing key:\n{output}")
    return key


def compile_app(device: str, key: Path, tests: bool = False) -> tuple[Path, list[str]]:
    # The compiler writes intermediates beside its output, so each build gets a folder.
    folder = BUILD / (f"{device}-tests" if tests else device)
    folder.mkdir(parents=True, exist_ok=True)
    program = folder / "app.prg"
    program.unlink(missing_ok=True)
    jungles = "monkey.jungle;tests.jungle" if tests else "monkey.jungle"
    code, output = run(
        sdk_tool("monkeyc"), "-f", jungles, "-d", device, "-o", program, "-y", key, *(["-t"] if tests else [])
    )
    if code == 0 and program.exists():
        return program, []
    errors = [line for line in output.splitlines() if "ERROR" in line]
    return program, errors or [f"{device}: build failed\n{output}"]


def check_the_checks() -> list[str]:
    log = BUILD / "test_checks.log"
    with log.open("w") as stream:
        suite = unittest.defaultTestLoader.discover(str(ROOT / "tools"), pattern="test_*.py")
        passed = unittest.TextTestRunner(stream=stream).run(suite).wasSuccessful()
    return [] if passed and suite.countTestCases() else [log.read_text()]


def check_types() -> list[str]:
    manifest = ET.parse(ROOT / "manifest.xml")
    devices = [node.attrib["id"] for node in manifest.iter() if node.tag.endswith("}product")]
    key = signing_key()
    with ThreadPoolExecutor(3) as pool:
        results = pool.map(lambda device: compile_app(device, key)[1], devices)
    return [error for errors in results for error in errors]


def test_problems(device: str, output: str, expected: int) -> list[str]:
    results = re.findall(r"^(\w+)\s+(PASS|FAIL|ERROR)\s*$", output, flags=re.M)
    if len(results) != expected:
        return [f"{device}: expected {expected} test results, got {len(results)}\n{output}"]
    problems = []
    for name, status in results:
        detail = output.split(f"Executing test {name}...", 1)[-1].split("-----", 1)[0]
        if name.startswith(KNOWN_BUG):
            if status == "PASS":
                problems.append(f"{device}: {name} passes now. Drop the {KNOWN_BUG} prefix so it stays fixed.")
            elif status == "ERROR":
                problems.append(f"{device}: {name} crashed instead of failing{detail}")
        elif status != "PASS":
            problems.append(f"{device}: {name} {status}{detail}")
    return problems


def simulator_running() -> bool:
    if WINDOWS:
        return "simulator.exe" in run("tasklist")[1].lower()
    return run("pgrep", "-f", "ConnectIQ.app|connectiq.*simulator")[0] == 0


def start_simulator() -> subprocess.Popen:
    """Start the program itself: the SDK's launch script blocks on Linux and hides the process elsewhere."""
    program = {
        "Darwin": "ConnectIQ.app/Contents/MacOS/simulator",
        "Windows": "simulator.exe",
    }.get(platform.system(), "simulator")
    return subprocess.Popen(
        [str(sdk_bin() / program)],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def stop(process: subprocess.Popen) -> None:
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def run_tests(device: str, program: Path) -> tuple[int, str]:
    give_up = time.monotonic() + SIMULATOR_START_SECONDS
    while True:
        code, output = run(sdk_tool("monkeydo"), program, device, "-t", timeout=60)
        if "Unable to connect" not in output or time.monotonic() > give_up:
            return code, output
        time.sleep(2)


def check_tests() -> list[str]:
    expected = sum(file.read_text().count("(:test)") for file in (ROOT / "tests").glob("*.mc"))
    key = signing_key()
    with ThreadPoolExecutor(2) as pool:
        builds = list(pool.map(lambda device: compile_app(device, key, tests=True), TEST_DEVICES))
    if errors := [error for _, build_errors in builds for error in build_errors]:
        return errors

    simulator = None if simulator_running() else start_simulator()
    problems = []
    try:
        for device, (program, _) in zip(TEST_DEVICES, builds):
            code, output = run_tests(device, program)
            # On Linux the simulator sometimes hangs when it switches watches: 3 of 36 runs on GitHub.
            if code == TIMED_OUT and simulator:
                print(f"      {device}: the simulator hung. Restarting it and trying once more.", flush=True)
                stop(simulator)
                simulator = start_simulator()
                _, output = run_tests(device, program)
            problems += test_problems(device, output, expected)
    finally:
        if simulator:
            stop(simulator)
    return problems


CHECKS: list[tuple[str, Callable[[], list[str]], bool]] = [
    ("Checks catch past mistakes", check_the_checks, False),
    ("Lint", lambda: lint(ROOT), False),
    ("Course data", lambda: check_courses(ROOT), False),
    ("Strict types, every watch", check_types, True),
    ("Tests in the simulator", check_tests, True),
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--static", action="store_true", help="skip checks that need the Garmin SDK")
    static_only = parser.parse_args().static
    BUILD.mkdir(parents=True, exist_ok=True)

    failed = False
    for name, check, needs_sdk in CHECKS:
        if needs_sdk and static_only:
            print(f"SKIP  {name}")
            continue
        start = time.monotonic()
        problems = check()
        failed |= bool(problems)
        print(f"{'FAIL' if problems else 'PASS'}  {name} ({time.monotonic() - start:.0f}s)", flush=True)
        for problem in problems:
            print(f"      {problem}")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
