"""Project lint rules for Monkey C and layout XML.

Every rule exists because the mistake happened here. Add one by writing a
function that yields (line number, message) and listing it in RULES, then add
the past mistake to tools/test_checks.py. Messages must say what to do instead.

To allow one line, put this on it or on the line above, with a real reason:
    lint-ignore <rule> until YYYY-MM-DD: <reason>
"""

import re
from collections.abc import Iterator
from datetime import date
from pathlib import Path

Finding = tuple[int, str]

# How many leading arguments of each Dc method are pixel positions or sizes.
PIXEL_ARGS = {
    "drawText": 2, "drawBitmap": 2, "drawBitmap2": 2, "drawPoint": 2,
    "drawLine": 4, "drawRectangle": 4, "fillRectangle": 4, "setClip": 4,
    "drawRoundedRectangle": 5, "fillRoundedRectangle": 5,
    "drawCircle": 3, "fillCircle": 3, "drawArc": 3,
    "drawEllipse": 4, "fillEllipse": 4,
}
DRAW_CALL = re.compile(r"\bdc\s*\.\s*(" + "|".join(PIXEL_ARGS) + r")\s*\(")
NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")
LAYOUT_PIXELS = re.compile(r"""\b(x|y|width|height)\s*=\s*["'](\d+)(?:px)?["']""")
IGNORE = re.compile(r"lint-ignore ([\w-]+) until (\d{4}-\d{2}-\d{2}): *(\w.*)")


def blank_comments_and_strings(code: str) -> str:
    """Replace comments and strings with spaces, keeping every offset."""
    pattern = r'"(?:\\.|[^"\\\n])*"|//[^\n]*|/\*.*?\*/'
    return re.sub(pattern, lambda m: re.sub(r"[^\n]", " ", m[0]), code, flags=re.S)


def split_args(code: str, start: int) -> list[tuple[int, str]]:
    """Return (offset, text) for each argument of the call opened before start."""
    args, depth, begin = [], 0, start
    for i in range(start, len(code)):
        if code[i] in "([{":
            depth += 1
        elif code[i] in ")]}":
            if depth == 0:
                return args + [(begin, code[begin:i])]
            depth -= 1
        elif code[i] == "," and depth == 0:
            args.append((begin, code[begin:i]))
            begin = i + 1
    return args


def no_fixed_pixels(path: Path, text: str) -> Iterator[Finding]:
    if path.suffix == ".xml":
        if "layouts" in path.parts:
            for match in LAYOUT_PIXELS.finditer(text):
                if int(match[2]) > 1:
                    yield (
                        text.count("\n", 0, match.start()) + 1,
                        f'{match[1]}="{match[2]}" is a fixed pixel value. Use a percentage or "center".',
                    )
        return

    code = blank_comments_and_strings(text)
    for call in DRAW_CALL.finditer(code):
        for offset, arg in split_args(code, call.end())[: PIXEL_ARGS[call[1]]]:
            for number in NUMBER.finditer(arg):
                scales = arg[: number.start()].rstrip()[-1:] in ("*", "/")
                scales = scales or arg[number.end() :].lstrip()[:1] in ("*", "/")
                if float(number[0]) > 1 and not scales:
                    yield (
                        code.count("\n", 0, offset + number.start()) + 1,
                        f"{number[0]} is a fixed pixel value in dc.{call[1]}(). "
                        "Use a fraction of dc.getWidth()/getHeight(), or dc.getFontHeight().",
                    )


def no_networking(path: Path, text: str) -> Iterator[Finding]:
    if path.suffix == ".mc":
        for match in re.finditer(r"\bCommunications\b", blank_comments_and_strings(text)):
            yield (
                text.count("\n", 0, match.start()) + 1,
                "The watch app must work offline. Fetch data in tools/ and embed it at build time.",
            )


RULES = {"no-fixed-pixels": no_fixed_pixels, "no-networking": no_networking}


def lint_text(path: Path, text: str, today: date) -> list[str]:
    lines = text.splitlines()
    problems = []
    for rule, check in RULES.items():
        for line, message in check(path, text):
            nearby = [IGNORE.search(lines[n]) for n in (line - 1, line - 2) if n >= 0]
            ignore = next((m for m in nearby if m and m[1] == rule), None)
            if ignore and date.fromisoformat(ignore[2]) >= today:
                continue
            if ignore:
                message += f" (its lint-ignore expired on {ignore[2]})"
            problems.append(f"{path}:{line}: {rule}: {message}")
    return problems


def lint(root: Path) -> list[str]:
    files = sorted([*root.glob("source/**/*.mc"), *root.glob("resources/**/*.xml")])
    return [
        problem
        for file in files
        for problem in lint_text(file.relative_to(root), file.read_text(), date.today())
    ]
