"""Proves each check catches the mistake it was written for."""

import unittest
from datetime import date
from pathlib import Path

from check import test_problems as simulator_problems
from check_courses import data_problems, generated_file_problems
from check_docs import missing_files
from lint import lint_text

ROOT = Path(__file__).resolve().parent.parent
TODAY = date(2027, 1, 1)
VIEW = Path("source/View.mc")
LAYOUT = Path("resources/layouts/layout.xml")
BALL = '<bitmap id="ball" x="100" y="center" />'


class LintTest(unittest.TestCase):
    def rules(self, path: Path, text: str) -> list[str]:
        return [problem.split(": ")[1] for problem in lint_text(path, text, TODAY)]

    def test_fixed_layout_position(self):
        self.assertEqual(self.rules(LAYOUT, BALL), ["no-fixed-pixels"])

    def test_fixed_highlight_bar(self):
        found = self.rules(VIEW, "dc.fillRectangle(0, selectedY - 20, width, 40);")
        self.assertEqual(found, ["no-fixed-pixels"] * 2)

    def test_scaled_positions_are_allowed(self):
        code = 'dc.drawText(dc.getWidth() / 2.5, height * 3 / 10, FONT, "at 40, 50", 5); // 99'
        self.assertEqual(self.rules(VIEW, code), [])
        self.assertEqual(self.rules(LAYOUT, '<bitmap x="center" y="40%" />'), [])

    def test_arithmetic_on_fixed_numbers_is_fixed(self):
        for height in ("40 / 2", "(40) / 2", "y - 40 / 2", "(y + 20) / 2", "selected ? 20 : 0", "-20", "20.0f", "(40 / 2).toNumber()"):
            with self.subTest(height):
                self.assertEqual(self.rules(VIEW, f"dc.fillRectangle(0, 0, width, {height});"), ["no-fixed-pixels"])

    def test_any_scaling_by_a_size_is_allowed(self):
        for height in (
            "width / (2)", "(2) * rowHeight", "height * (3 / 10.0)", "40 / 100.0 * height", "-height / 3",
            "(height * 0.4f).toNumber()", "index == 2 ? height / 4 : 0", "(height / 3) as Number",
            'dc.getTextWidthInPixels("18", FONT) / 2',
        ):
            with self.subTest(height):
                self.assertEqual(self.rules(VIEW, f"dc.fillRectangle(0, 0, width, {height});"), [])

    def test_fixed_numbers_in_variables(self):
        draw = "dc.fillRectangle(0, 0, width, size);"
        for body in (
            f"var size = 40; {draw}",
            f"var size = height / 4; size += 40; {draw}",
            f"var base = 40; var size = base / 2; {draw}",
            f"var size = 0; if (big) {{ size = 40; }} {draw} {draw}",
        ):
            with self.subTest(body):
                self.assertEqual(self.rules(VIEW, f"class V {{ function f() {{ {body} }} }}"), ["no-fixed-pixels"])
        self.assertEqual(
            self.rules(VIEW, f"class V {{ const size = 40; function f() {{ {draw} }} }}"), ["no-fixed-pixels"]
        )
        found = lint_text(VIEW, f"function f() {{\n  var size =\n    40;\n  {draw}\n}}", TODAY)
        self.assertIn("View.mc:3:", found[0])

    def test_scaled_variables_are_allowed(self):
        draw = "dc.fillRectangle(0, 0, width, size);"
        for body in (
            f"var size = dc.getHeight() / 4; {draw}",
            f"var rows = 3; var size = height / rows; {draw}",
            f"var size = 0; for (var i = 0; i < 9; i++) {{ size = i * rowHeight; {draw} }}",
            f"var size = height; size = size - rowHeight; {draw}",
            f"{draw} }} function g() {{ var size = 40;",
        ):
            with self.subTest(body):
                self.assertEqual(self.rules(VIEW, f"class V {{ function f() {{ {body} }} }}"), [])

    def test_reports_the_line(self):
        found = lint_text(VIEW, "\n/* two\nlines */\ndc.drawText(\n  x,\n  50,\n  FONT);", TODAY)
        self.assertIn("View.mc:6:", found[0])

    def test_networking(self):
        self.assertEqual(self.rules(VIEW, "import Toybox.Communications;"), ["no-networking"])

    def test_ignore_needs_the_right_rule_a_reason_and_a_live_date(self):
        def ignored(comment: str) -> bool:
            return not self.rules(LAYOUT, f"<!-- {comment} -->\n{BALL}")

        self.assertTrue(ignored("lint-ignore no-fixed-pixels until 2027-01-01: moving in phase 1"))
        self.assertFalse(ignored("lint-ignore no-fixed-pixels until 2026-12-31: moving in phase 1"))
        self.assertFalse(ignored("lint-ignore no-networking until 2027-01-01: moving in phase 1"))
        self.assertFalse(ignored("lint-ignore no-fixed-pixels until 2027-01-01:"))


class CourseDataTest(unittest.TestCase):
    def course(self, state: str, holes: int = 18) -> dict:
        tee = {"holes": [{"par": 4}] * holes}
        return {"Pine Meadows": {"course": {"location": {"state": state}, "tees": {"male": [tee]}}}}

    def test_wrong_state(self):
        self.assertEqual(data_problems(self.course("MA")), [])
        self.assertIn("located in MT", data_problems(self.course("MT"))[0])

    def test_missing_holes(self):
        self.assertIn("expected 18 holes", data_problems(self.course("MA", holes=9))[0])

    def test_hand_edited_generated_file(self):
        committed = (ROOT / "source/data/courseData.mc").read_text()
        self.assertIn("Don't edit it by hand", generated_file_problems(ROOT, committed + "\n")[0])


class DocsTest(unittest.TestCase):
    def test_files_that_do_not_exist(self):
        text = "Edit `source/golf-round-endView.mc`.\nRun `uv run source/courses.py`, then open `golf-round-startView.mc`."
        self.assertEqual(
            missing_files(ROOT, Path("README.md"), text),
            [
                "README.md:1: source/golf-round-endView.mc doesn't exist. Point to the current file or remove this.",
                "README.md:2: source/courses.py doesn't exist. Point to the current file or remove this.",
                "README.md:2: golf-round-startView.mc doesn't exist. Point to the current file or remove this.",
            ],
        )

    def test_files_that_exist(self):
        text = "`tools/courses.py` `RoundModel.mc` `source/<Name>View.mc` https://example.com/a/b.md [x](../AGENTS.md)"
        self.assertEqual(missing_files(ROOT, Path(".github/copilot-instructions.md"), text), [])


class SimulatorResultTest(unittest.TestCase):
    def test_statuses(self):
        self.assertEqual(simulator_problems("fr265", "scores    PASS\nknownBugLap    FAIL\n", 2), [])
        self.assertIn("scores FAIL", simulator_problems("fr265", "scores    FAIL\n", 1)[0])

    def test_fixed_known_bug_must_be_promoted(self):
        self.assertIn("passes now", simulator_problems("fr265", "knownBugLap    PASS\n", 1)[0])

    def test_missing_results_fail(self):
        self.assertIn("got 0", simulator_problems("fr265", "Unable to connect to simulator.", 1)[0])


if __name__ == "__main__":
    unittest.main()
