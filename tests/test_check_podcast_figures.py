"""scripts/check_podcast_figures.py against EPUBs built by this repo's converter.

Needs the podcast package, so the normal `.venv` suite skips it. Run with:
    uv run --project ~/code/personal_podcast_education python -m unittest discover -s tests -p test_check_podcast_figures.py -v
"""
import importlib.util
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV_PYTHON = ROOT / ".venv" / "bin" / "python3"
HAVE_PODCAST = importlib.util.find_spec("podcast") is not None



def png(width: int = 40, height: int = 30) -> bytes:
    """A plain grey PNG made with the standard library (no fixture file needed)."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = b"".join(b"\x00" + b"\x80" * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


if HAVE_PODCAST:
    sys.path.insert(0, str(ROOT / "scripts"))
    from check_podcast_figures import check


@unittest.skipUnless(HAVE_PODCAST and VENV_PYTHON.exists(),
                     "needs the podcast package and this repo's .venv")
class CheckPodcastFiguresTest(unittest.TestCase):
    def build(self, markdown: str) -> tuple[str, bytes]:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            for n in range(1, 8):
                (tmp / f"{n}.png").write_bytes(png())
            (tmp / "doc.md").write_text(markdown, encoding="utf-8")
            subprocess.run([str(VENV_PYTHON), "md_to_kindle.py", str(tmp / "doc.md"), str(tmp / "doc.epub"),
                            "--no-send-to-kindle"], cwd=ROOT, check=True, capture_output=True)
            return markdown, (tmp / "doc.epub").read_bytes()

    def test_two_plain_alts_pair(self):
        ok, text = check(*self.build("# Doc\n\nIntro.\n\n![First chart](1.png)\n\nMore.\n\n![Second chart](2.png)\n"))
        self.assertTrue(ok, text)
        self.assertIn("ok: 2 figure(s) paired", text)

    def test_seven_images_pair(self):  # a 7th image used to switch every explanation off
        body = "".join(f"Step {n}.\n\n![Chart {n}]({n}.png)\n\n" for n in range(1, 8))
        ok, text = check(*self.build("# Doc\n\n" + body))
        self.assertTrue(ok, text)
        self.assertIn("ok: 7 figure(s) paired", text)

    def test_markdown_in_alt_is_refused(self):
        ok, text = check(*self.build("# Doc\n\nIntro.\n\n![The **bold** chart](1.png)\n"))
        self.assertFalse(ok)
        self.assertIn("alt text differs", text)


if __name__ == "__main__":
    unittest.main()
