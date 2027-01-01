"""Checks on the embedded course data."""

import contextlib
import io
import json
import re
import tempfile
from pathlib import Path

from course_data import generate_monkey_c

STATES = {"MA", "Massachusetts"}


def data_problems(courses: dict) -> list[str]:
    problems = []
    for name, entry in courses.items():
        course = entry["course"]
        state = course.get("location", {}).get("state")
        if state not in STATES:
            problems.append(f"{name}: located in {state}, expected Massachusetts. The API matched the wrong course.")
        tees = course.get("tees", {}).get("male") or [{}]
        pars = [hole.get("par") for hole in tees[0].get("holes", [])]
        if len(pars) != 18 or not all(par in (3, 4, 5, 6) for par in pars):
            problems.append(f"{name}: expected 18 holes of par 3 to 6, found {pars}.")
    return problems


def generated_file_problems(root: Path, committed: str) -> list[str]:
    with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
        fresh = Path(folder) / "courseData.mc"
        generate_monkey_c(root / "tools/data/courses.json", fresh)
        expected = fresh.read_text()

    problems = []
    if committed != expected:
        problems.append(
            "source/data/courseData.mc doesn't match tools/data/courses.json. "
            "Don't edit it by hand. Run `uv run tools/course_data.py`."
        )
    names = re.findall(r'name\.equals\("([^"]+)"\)', expected)
    for name in sorted({n for n in names if names.count(n) > 1}):
        problems.append(f'Two courses shorten to "{name}", so the second one\'s pars can\'t be reached.')
    return problems


def check_courses(root: Path) -> list[str]:
    courses = json.loads((root / "tools/data/courses.json").read_text())
    committed = (root / "source/data/courseData.mc").read_text()
    return data_problems(courses) + generated_file_problems(root, committed)
