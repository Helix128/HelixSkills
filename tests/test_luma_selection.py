"""Checks for reproducible selections and their mask composition."""
from importlib.util import find_spec
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / 'skills' / 'helix-luma' / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import luma
import selection


class SelectionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='luma-selection-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        # The two dark blocks have the same color but are separated by light pixels.
        self.image = np.full((5, 7, 4), (220, 220, 220, 255), dtype=np.uint8)
        self.image[1:4, 0:2, :3] = (40, 50, 60)
        self.image[1:4, 4:6, :3] = (40, 50, 60)
        self.image[1, 1, :3] = (46, 50, 60)
        self.image[3, 1, 3] = 0
        Image.fromarray(self.image).save(self.root / 'source.png')

    def test_connected_color_tolerance_seeds_and_alpha(self):
        spec = {'select': 'wand', 'source': 'source.png', 'seeds': [[0, 1]], 'tolerance': 5}
        mask = luma.coverage(spec, self.root, [7, 5])
        self.assertEqual(mask[1, 0], 1)
        self.assertEqual(mask[1, 1], 0)
        self.assertEqual(mask[2, 1], 1)
        self.assertEqual(mask[3, 1], 0)
        self.assertEqual(mask[2, 4], 0)
        spec['seeds'].append([4, 2])
        spec['tolerance'] = 6
        mask = luma.coverage(spec, self.root, [7, 5])
        self.assertEqual(mask[1, 1], 1)
        self.assertEqual(mask[2, 4], 1)

    def test_vector_composition(self):
        selected = {'select': 'wand', 'source': 'source.png', 'seeds': [[0, 1]], 'tolerance': 10}
        block = {'shape': 'rectangle', 'bounds': [0, 0, 4, 3]}
        first = luma.coverage(selected, self.root, [7, 5])
        second = luma.coverage(block, self.root, [7, 5])
        for mode, expected in (
            ('union', np.maximum(first, second)),
            ('intersect', np.minimum(first, second)),
            ('subtract', np.clip(first - second, 0, 1)),
        ):
            actual = luma.coverage({'combine': mode, 'masks': [selected, block]}, self.root, [7, 5])
            np.testing.assert_array_equal(actual, expected)
        self.assertEqual(luma.coverage({'combine': 'union', 'masks': [selected, block], 'invert': True}, self.root, [7, 5])[2, 0], 0)

    def test_subtract_uses_union_of_soft_masks(self):
        Image.new('L', (7, 5), 255).save(self.root / 'full.png')
        Image.new('L', (7, 5), 128).save(self.root / 'half.png')
        result = luma.coverage({'combine': 'subtract', 'masks': ['full.png', 'half.png', 'half.png']}, self.root, [7, 5])
        self.assertAlmostEqual(float(result[2, 2]), 127 / 255, places=5)

    def test_invalid_wand_and_composition(self):
        for seeds, tolerance in (([], 10), ([[7, 2]], 10), ([[1, 3]], 10), ([[True, 1]], 10), ([[0, 1]], 256)):
            with self.subTest(seeds=seeds, tolerance=tolerance), self.assertRaises(ValueError):
                selection.wand(self.image, seeds, tolerance)
        for spec in ({'combine': 'xor', 'masks': [{}, {}]}, {'combine': 'union', 'masks': [{}]}):
            with self.assertRaises(ValueError):
                luma.coverage(spec, self.root, [7, 5])
        with self.assertRaisesRegex(ValueError, 'dimensions'):
            luma.coverage({'select': 'wand', 'source': 'source.png', 'seeds': [[0, 1]], 'tolerance': 2}, self.root, [8, 5])

    def test_mask_cli_does_not_overwrite(self):
        spec = {'size': [7, 5], 'mask': {'select': 'wand', 'source': 'source.png', 'seeds': [[0, 1]], 'tolerance': 10}}
        path = self.root / 'select.json'
        path.write_text(json.dumps(spec))
        output = self.root / 'mask.png'
        cmd = [sys.executable, '-B', str(SCRIPTS / 'luma.py'), 'mask', str(path), str(output)]
        subprocess.run(cmd, check=True, capture_output=True)
        with Image.open(output) as image:
            self.assertEqual(image.mode, 'L')
            self.assertEqual(image.getpixel((0, 1)), 255)
            self.assertEqual(image.getpixel((4, 1)), 0)
        reloaded = luma.coverage('mask.png', self.root, [7, 5])
        self.assertAlmostEqual(float(reloaded[1, 0]), 1, places=6)
        self.assertEqual(reloaded[1, 4], 0)
        original = output.read_bytes()
        self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
        self.assertEqual(output.read_bytes(), original)

    @unittest.skipIf(find_spec('cv2') is not None, 'OpenCV is installed')
    def test_grabcut_reports_missing_backend(self):
        with self.assertRaisesRegex(ValueError, 'optional opencv-python-headless'):
            selection.grabcut(self.image, [1, 1, 6, 4])

    @unittest.skipIf(find_spec('cv2') is None, 'optional OpenCV unavailable')
    def test_grabcut_segments_with_vector_cues(self):
        pixels = np.full((60, 80, 4), (230, 230, 230, 255), dtype=np.uint8)
        pixels[15:45, 25:55, :3] = (30, 40, 50)
        foreground = np.zeros((60, 80), dtype=np.float32)
        foreground[25:35, 35:45] = 1
        background = np.zeros((60, 80), dtype=np.float32)
        background[10:14, 20:60] = 1
        result = selection.grabcut(pixels, [15, 8, 65, 52], foreground, background)
        self.assertTrue(np.all(result[25:35, 35:45] == 1))
        self.assertTrue(np.all(result[:5] == 0))
        with self.assertRaisesRegex(ValueError, 'overlap'):
            selection.grabcut(pixels, [15, 8, 65, 52], foreground, foreground)


if __name__ == '__main__':
    unittest.main()
