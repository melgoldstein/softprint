"""The command line: softprint demo, softprint draw."""
from __future__ import annotations

import argparse
import re
import sys
import webbrowser
from pathlib import Path

from . import __version__
from .letters import Cut, SoftFace
from .page import pages


def draw(args) -> int:
    try:
        raw = sys.stdin.buffer.read() if args.file == "-" else Path(args.file).read_bytes()
        text = raw.decode("utf-8-sig")
    except (OSError, UnicodeDecodeError) as problem:
        return complain(f"cannot read {args.file} as UTF-8 text: {problem}")
    if not text.strip():
        return complain("there is no text to draw")
    cut = Cut()
    face = SoftFace(cut.scaled(cut.width * (args.area / (cut.width * cut.height)) ** 0.5))
    folder = Path(args.out)
    folder.mkdir(parents=True, exist_ok=True)
    name = "stdin" if args.file == "-" else Path(args.file).name  # a.md and a.txt stay apart
    written, letters, tokens = set(), 0, 0
    for number, page in enumerate(pages(text, face, join=not args.lines), 1):
        path = page.save(folder / f"{name}-{number:02d}.png")
        written.add(path.name)
        wide, high = page.size
        print(f"{path}  {wide} x {high} pixels, {page.letters:,} letters, {page.tokens:,} tokens")
        letters, tokens = letters + page.letters, tokens + page.tokens
    print(f"together {letters:,} letters for {tokens:,} image tokens: {letters / tokens:.1f} letters per token")
    old = sorted(p.name for p in folder.iterdir()
                 if re.fullmatch(re.escape(name) + r"-\d\d+\.png", p.name) and p.name not in written)
    if old:
        print(f"softprint: pages of an earlier, longer text are still in {folder}: {', '.join(old)}", file=sys.stderr)
    return 0


def demo(args) -> int:
    from .demo import build
    path = build(args.out).resolve()
    print(f"The demo is one file: {path}")
    if not args.no_open:
        webbrowser.open(path.as_uri())
    return 0


def complain(problem) -> int:
    print(f"softprint: {problem}", file=sys.stderr)
    return 2


def main(words: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # a file name may hold letters that the window cannot show
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(prog="softprint", description=__import__("softprint").__doc__)
    parser.add_argument("--version", action="version", version=f"softprint {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("demo", help="open a page that shows what Claude misread, crisp against soft")
    one.add_argument("-o", "--out", default="out/softprint-demo.html", help="where to write the page")
    one.add_argument("--no-open", action="store_true", help="write the page, do not open the browser")
    one.set_defaults(run=demo)
    one = commands.add_parser("draw", help="turn a text file into pictures for a vision model")
    one.add_argument("file", help="a UTF-8 text file, or - for standard input")
    one.add_argument("-o", "--out", default="out", help="folder for the pictures; pictures with the same name are replaced")
    one.add_argument("--area", type=float, default=40, metavar="PIXELS",
                     help="pixels for one letter. More pixels cost more and are read better (default 40)")
    one.add_argument("--lines", action="store_true", help="start every line on a new row")
    one.set_defaults(run=draw)
    args = parser.parse_args(words)
    if not 12 <= getattr(args, "area", 40) <= 2000:
        parser.error("--area must be between 12 and 2000")
    try:
        return args.run(args)
    except OSError as problem:
        return complain(f"cannot write to {args.out}: {problem}")


if __name__ == "__main__":
    sys.exit(main())
