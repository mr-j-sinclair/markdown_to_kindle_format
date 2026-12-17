"""Check that the podcast can pair every image in a delivered reading with its EPUB image.

Runs the podcast's own pairing logic (personal_podcast_education: speech.parse,
figures.epub_images, figures.pair) on the Markdown and the EPUB built from it.
No Claude call is made. Run from this repo's root:

    uv run --project ~/code/personal_podcast_education \
        python scripts/check_podcast_figures.py <reading.md> <delivered.epub>

Exit 0: every image pairs (or there are none). Exit 1: the podcast will explain no figures.
"""
import argparse
import sys
from pathlib import Path

from podcast import figures, speech


def check(markdown: str, epub: bytes) -> tuple[bool, str]:
    try:
        alts = speech.parse(markdown).figure_alts
        paired = figures.pair(alts, figures.epub_images(epub))
    except figures.FigureError as exc:
        return False, f"podcast will explain no figures: {exc}"
    if not paired:
        return True, "ok: no images; nothing for the podcast to explain"
    return True, f"ok: {len(paired)} figure(s) paired (Claude still decides which are graphs worth explaining)"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("markdown", type=Path, help="the reading's Markdown source")
    parser.add_argument("epub", type=Path, help="the EPUB built from it")
    args = parser.parse_args(argv)
    ok, text = check(args.markdown.read_text(encoding="utf-8"), args.epub.read_bytes())
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
