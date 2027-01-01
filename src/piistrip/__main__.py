# Copyright (c) 2026 Capitol Hill Consulting (Proprietary) Limited.
# SPDX-License-Identifier: MIT
"""piistrip on the command line.

    piistrip strip   letter.txt --key key.json > stripped.txt
    piistrip restore answer.txt --key key.json > restored.txt

The text comes from the file, or from standard input when the file is "-" or
left out. `strip` writes the key file; if the key file is already there, the
details in it keep their labels and new ones are added.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__, parse_key, restore_text, strip_text


def _read(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def _write(path: str, text: str) -> None:
    if path == "-":
        sys.stdout.write(text)
    else:
        Path(path).write_text(text, encoding="utf-8")


def _save_key(path: Path, key: dict) -> None:
    """Write the key so only this user can read it: it holds the real details."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(key, handle, ensure_ascii=False, indent=1)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass  # a file system without permissions (Windows): the file is still written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="piistrip", description="Take the personal details out of text, and put them back from a key.")
    parser.add_argument("--version", action="version", version=f"piistrip {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, words in (("strip", "replace the personal details with labels"), ("restore", "turn the labels back into the details")):
        command = commands.add_parser(name, help=words)
        command.add_argument("file", nargs="?", default="-", help='the text file, or "-" for standard input (the default)')
        command.add_argument("--key", required=True, help="the key file: written by strip, read by restore")
        command.add_argument("-o", "--output", default="-", help='where to write the result, or "-" for standard output (the default)')
    args = parser.parse_args(argv)

    key_path = Path(args.key)
    try:
        text = _read(args.file)
        earlier = parse_key(key_path.read_text(encoding="utf-8")) if key_path.exists() else None
    except (OSError, ValueError) as error:
        print(f"piistrip: {error}", file=sys.stderr)
        return 1

    if args.command == "strip":
        done = strip_text(text, earlier)
        _save_key(key_path, done.key)
        _write(args.output, done.text)
        print(f"piistrip: {sum(done.counts.values())} places replaced, {len(done.key['entries'])} details in {key_path}. Read the result before you send it: not every detail is found.", file=sys.stderr)
        return 0

    if earlier is None:
        print(f"piistrip: no key file at {key_path}", file=sys.stderr)
        return 1
    back = restore_text(text, earlier)
    _write(args.output, back.text)
    note = f" Not in this key, left as they are: {', '.join(back.unknown)}." if back.unknown else ""
    print(f"piistrip: {back.restored} labels turned back.{note}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
