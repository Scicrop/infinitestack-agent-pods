#!/usr/bin/env python3
"""Finds typographic characters that must be plain ASCII (POD_CONTRACT.md, section 13).

    python3 scripts/check_ascii.py [path ...]        default: the whole repository

Code, templates, UI text and .md files use plain ASCII in place of these characters. Accented
letters are not on the list. Box-drawing characters (diagrams) are reported too: diagrams use
"-->", "|" and "+". Exit code 1 when anything is found.
"""

import sys
from pathlib import Path

# code point -> what to write instead
FORBIDDEN = {
    0x2014: "comma, parentheses or '-' (em dash)",
    0x2013: "'-' (en dash)",
    0x201C: "'\"' (curly double quote)",
    0x201D: "'\"' (curly double quote)",
    0x2018: "\"'\" (curly single quote)",
    0x2019: "\"'\" (curly single quote)",
    0x2192: "the word 'para' (right arrow)",
    0x2190: "the word 'voltar' (left arrow)",
    0x2022: "'-' (bullet)",
    0x00B7: "'-' (middle dot)",
    0x2248: "the word 'aproximado' (approximately)",
    0x221E: "the word 'infinito' (infinity)",
}
BOX_DRAWING = range(0x2500, 0x2580)
ARROWS_AND_SHAPES = range(0x25A0, 0x2600)
TEXT_SUFFIXES = {".md", ".py", ".js", ".mjs", ".ts", ".html", ".htm", ".css", ".json", ".txt", ".sh",
                 ".java", ".php", ".yml", ".yaml", ".properties", ".toml", ".cfg", ".ini"}
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "out", "__pycache__", "vendor"}


def problems(path):
    found = []
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return found
    for n, line in enumerate(text.splitlines(), 1):
        for ch in line:
            cp = ord(ch)
            if cp in FORBIDDEN:
                found.append((n, cp, FORBIDDEN[cp]))
            elif cp in BOX_DRAWING or cp in ARROWS_AND_SHAPES:
                found.append((n, cp, "ASCII diagram: '-->', '|', '+' (box drawing or shape)"))
    return found


def files(roots):
    for root in roots:
        root = Path(root)
        if root.is_file():
            yield root
            continue
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES \
                    and not SKIP_DIRS.intersection(path.relative_to(root).parts):
                yield path


def main(roots):
    count = 0
    for path in files(roots):
        for n, cp, instead in problems(path):
            print(f"{path}:{n}: U+{cp:04X} -> use {instead}")
            count += 1
    if count:
        print(f"{count} character(s) to replace with plain ASCII")
        return 1
    print("ascii: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or [Path(__file__).resolve().parent.parent]))
