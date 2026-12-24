import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path


EXAMPLES = Path(__file__).resolve().parents[1] / "skills/helix-luma/examples"
MAGICK = shutil.which("magick") or shutil.which("convert")


class LumaExamplesTest(unittest.TestCase):
    def test_cpu_renderer_exports_repeatable_png_and_phase_changes_pixels(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            command = [sys.executable, EXAMPLES / "interference.py", "--width", "96", "--height", "64"]
            for name, phase in (("first", "0.6"), ("repeat", "0.6"), ("flat", "0")):
                subprocess.run([*command, "--phase", phase, root / f"{name}.png"], check=True)
            image = (root / "first.png").read_bytes()
            self.assertEqual(image, (root / "repeat.png").read_bytes())
            self.assertNotEqual(image, (root / "flat.png").read_bytes())
            self.assertEqual(image[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack_from(">II", image, 16), (96, 64))
            idat = image.index(b"IDAT")
            size = struct.unpack_from(">I", image, idat - 4)[0]
            self.assertEqual(len(zlib.decompress(image[idat + 4:idat + 4 + size])), 64 * (96 * 3 + 1))
            retry = subprocess.run([*command, root / "first.png"], capture_output=True)
            self.assertNotEqual(retry.returncode, 0)
            self.assertEqual(image, (root / "first.png").read_bytes())

    @unittest.skipUnless(MAGICK, "ImageMagick not installed")
    def test_mask_preserves_badge_and_desaturates_background(self):
        with tempfile.TemporaryDirectory() as scratch:
            target = Path(scratch) / "masked preview"
            command = ["sh", EXAMPLES / "masked-edit.sh", target]
            subprocess.run(command, check=True)

            def pixels(filename):
                values = subprocess.check_output(
                    [MAGICK, "-limit", "thread", "1", target / filename, "-format",
                     "%w %h|%[pixel:p{36,40}]|%[pixel:p{140,40}]", "info:"], text=True
                )
                return values.split("|")

            dimensions, badge, background = pixels("source.png")
            edited_dimensions, edited_badge, edited_background = pixels("edited.png")
            self.assertEqual(dimensions, "160 80")
            self.assertEqual(dimensions, edited_dimensions)
            self.assertEqual(badge, edited_badge)
            self.assertNotEqual(background, edited_background)
            mask_test = subprocess.check_output(
                [MAGICK, target / "edited.png", "-crop", "1x1+140+40", "+repage",
                 "-depth", "8", "rgb:-"]
            )
            self.assertEqual(len(mask_test), 3)
            self.assertEqual(len(set(mask_test)), 1)
            retry = subprocess.run(command, capture_output=True)
            self.assertNotEqual(retry.returncode, 0)
            self.assertEqual(pixels("source.png"), [dimensions, badge, background])
