"""Checks that the docs only point to files that exist."""

import re
from pathlib import Path

DOCS = (
    "README.md", "AGENTS.md", "CLAUDE.md", ".github/copilot-instructions.md",
    "tools/templates/courseData.mc.j2",
)
URL = re.compile(r"https?://\S+")
# `source/<Name>View.mc` is a pattern, not a file, so skip names that follow ">".
FILE = re.compile(r"(?<![\w>./-])[\w./-]+\.(?:mc|py|json|jungle|xml|j2|toml|yml|md)\b")
SKIPPED_FOLDERS = {"bin", "node_modules"}


def file_names(folder: Path) -> set[str]:
    names = set()
    for path in folder.iterdir():
        if path.is_file():
            names.add(path.name)
        elif not path.name.startswith(".") and path.name not in SKIPPED_FOLDERS:
            names |= file_names(path)
    return names


def missing_files(root: Path, doc: Path, text: str) -> list[str]:
    names = file_names(root)
    problems = []
    for number, line in enumerate(text.splitlines(), 1):
        for name in FILE.findall(URL.sub("", line)):
            exists = (root / name).exists() or (root / doc.parent / name).exists()
            if not exists and ("/" in name or name not in names):
                problems.append(f"{doc}:{number}: {name} doesn't exist. Point to the current file or remove this.")
    return problems


def check_docs(root: Path) -> list[str]:
    return [
        problem
        for doc in DOCS
        for problem in missing_files(root, Path(doc), (root / doc).read_text(encoding="utf-8"))
    ]
