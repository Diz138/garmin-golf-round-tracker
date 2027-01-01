"""Project lint rules for Monkey C and layout XML.

Every rule exists because the mistake happened here. Add one by writing a
function that yields (line number, message) and listing it in RULES, then add
the past mistake to tools/test_checks.py. Messages must say what to do instead.

To allow one line, put this on it or on the line above, with a real reason:
    lint-ignore <rule> until YYYY-MM-DD: <reason>
"""

import ast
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
LAYOUT_PIXELS = re.compile(r"""\b(x|y|width|height)\s*=\s*["'](\d+)(?:px)?["']""")
IGNORE = re.compile(r"lint-ignore ([\w-]+) until (\d{4}-\d{2}-\d{2}): *(\w.*)")


def blank_comments_and_strings(code: str) -> str:
    """Blank comments and the text inside quotes, keeping every offset."""

    def blank(match: re.Match) -> str:
        if match[0][0] == '"':
            return '"' + " " * (len(match[0]) - 2) + '"'
        return re.sub(r"[^\n]", " ", match[0])

    return re.sub(r'"(?:\\.|[^"\\\n])*"|//[^\n]*|/\*.*?\*/', blank, code, flags=re.S)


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


def parse_expression(code: str, line: int) -> ast.expr:
    """Parse Monkey C arithmetic with Python's parser. It starts on the given line.

    `a ? b : c` becomes the tuple `a, b, c`, whose parts are checked one by one.
    """
    code = re.sub(r"\bas\s+[\w.]+\??|\bnew\b", " ", code)
    code = re.sub(r"(?<![\w.])(\d+(?:\.\d+)?)[fdlFDL]\b", r"\1", code)
    code = re.sub(r"!(?!=)", "~", code.replace("&&", " or ").replace("||", " or "))
    tree = ast.parse(f"({code.replace('?', ',').replace(':', ',')})", mode="eval")
    return ast.increment_lineno(tree, line - 1).body


class Variables(ast.NodeTransformer):
    """Replace each variable with a list of the values assigned to it.

    Looks in the function around the call, then at the fields of the class.
    """

    def __init__(self, code: str, position: int) -> None:
        self.code = code
        starts = [match.start() for match in re.finditer(r"\bfunction\b", code)]
        self.start = max((start for start in starts if start <= position), default=0)
        self.end = min((start for start in starts if start > position), default=len(code))
        self.resolving: list[str] = []

    def assigned(self, name: str) -> list[ast.expr]:
        pattern = rf"(?<![\w.]){re.escape(name)}(?:\s+as\s+[\w.]+\??)?\s*[+-]?=(?!=)([^;]+);"
        found = list(re.finditer(pattern, self.code))
        local = [match for match in found if self.start <= match.start() < self.end]
        fields = [match for match in found if self.depth(match.start()) <= 1]
        values = []
        for match in local or fields:
            try:
                values.append(parse_expression(match[1], self.code.count("\n", 0, match.start(1)) + 1))
            except SyntaxError:
                pass  # Not arithmetic, such as a dictionary.
        return values

    def depth(self, position: int) -> int:
        return self.code.count("{", 0, position) - self.code.count("}", 0, position)

    def visit_Name(self, node: ast.Name) -> ast.expr:
        if node.id in self.resolving:
            return node
        self.resolving.append(node.id)
        values = [self.visit(value) for value in self.assigned(node.id)]
        self.resolving.pop()
        return ast.List(values, ast.Load()) if values else node


def constant(node: ast.expr) -> float | None:
    """The value of arithmetic made only of numbers, or None."""
    match node:
        case ast.Constant(value=int() | float() as value):
            return value
        case ast.UnaryOp(op=ast.USub(), operand=operand):
            value = constant(operand)
            return None if value is None else -value
        case ast.List(elts=[_, *_] as values):
            numbers = [constant(value) for value in values]
            return None if None in numbers else max(numbers, key=abs)
        case ast.BinOp(left=left, op=op, right=right):
            a, b = constant(left), constant(right)
            if a is None or b is None:
                return None
            match op:
                case ast.Add():
                    return a + b
                case ast.Sub():
                    return a - b
                case ast.Mult():
                    return a * b
                case ast.Div() if b:
                    return a / b
    return None


def fixed_pixels(node: ast.expr) -> Iterator[ast.expr]:
    """Yield each part that adds a fixed number of pixels, whatever the screen size."""
    if isinstance(node, ast.List):
        for value in node.elts:
            yield from fixed_pixels(value)
        return
    value = constant(node)
    if value is not None:
        if abs(value) > 1:
            yield node
        return
    match node:
        case ast.BinOp(left=left, op=ast.Mult() | ast.Div(), right=right):
            # A number that multiplies or divides a size scales with it.
            parts = [part for part in (left, right) if constant(part) is None]
        case ast.Compare() | ast.BoolOp():
            parts = []
        case _:
            parts = [part for part in ast.iter_child_nodes(node) if isinstance(part, ast.expr)]
    for part in parts:
        yield from fixed_pixels(part)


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
    seen = set()
    for call in DRAW_CALL.finditer(code):
        variables = Variables(code, call.start())
        for offset, arg in split_args(code, call.end())[: PIXEL_ARGS[call[1]]]:
            line = code.count("\n", 0, offset) + 1
            try:
                expression = parse_expression(arg, line)
            except SyntaxError:
                yield line, f"Can't read `{arg.strip()}` in dc.{call[1]}(). Rewrite it as plain arithmetic."
                continue
            for part in fixed_pixels(variables.visit(expression)):
                place = (part.lineno, part.col_offset, ast.unparse(part))
                if place not in seen:
                    seen.add(place)
                    yield (
                        part.lineno,
                        f"{place[2]} is a fixed pixel value in dc.{call[1]}(). "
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
