"""Repository writing rules: no em or en dash anywhere, and Markdown list items end without a full stop."""

from __future__ import annotations

import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKIP_DIRS = {
    ".git",
    ".venv",
    "node_modules",
    "dist",
    "data",
    "__pycache__",
    ".ruff_cache",
    ".mypy_cache",
    ".pytest_cache",
    "test-results",
    "playwright-report",
}
TEXT_SUFFIXES = {
    ".py",
    ".md",
    ".ts",
    ".tsx",
    ".css",
    ".json",
    ".toml",
    ".yml",
    ".yaml",
    ".html",
    ".txt",
    ".example",
    ".svg",
    ".cfg",
    "",
}
SKIP_FILES = {"uv.lock", "package-lock.json"}
FORBIDDEN = (chr(0x2014), chr(0x2013))
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+\S")


def text_files() -> list[Path]:
    found = []
    for folder, directories, files in os.walk(ROOT):
        directories[:] = [name for name in directories if name not in SKIP_DIRS]
        for name in files:
            path = Path(folder) / name
            if path.suffix in TEXT_SUFFIXES and name not in SKIP_FILES:
                found.append(path)
    return found


def test_no_em_or_en_dash_anywhere():
    offenders = [
        str(path.relative_to(ROOT))
        for path in text_files()
        if any(mark in path.read_text(encoding="utf-8", errors="ignore") for mark in FORBIDDEN)
    ]
    assert offenders == []


def test_markdown_list_items_have_no_closing_full_stop():
    offenders = []
    for path in text_files():
        if path.suffix != ".md":
            continue
        in_code = False
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if line.strip().startswith("```"):
                in_code = not in_code
            stripped = line.rstrip()
            if not in_code and LIST_ITEM.match(line) and stripped.endswith(".") and not stripped.endswith("..."):
                offenders.append(f"{path.relative_to(ROOT)}:{number}")
    assert offenders == []
