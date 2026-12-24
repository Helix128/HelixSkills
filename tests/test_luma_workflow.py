from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image


REPO = Path(__file__).resolve().parents[1]


def pixels(path):
    with Image.open(path) as image:
        return np.asarray(image.convert('RGBA'))


class InstalledWorkflowTest(unittest.TestCase):
    def test_installed_marea_previews_exports_and_edits(self):
        with tempfile.TemporaryDirectory(prefix='luma workflow ') as scratch:
            root = Path(scratch)
            home = root / 'install'
            subprocess.run(['sh', str(REPO / 'install.sh'), '--all'], check=True, capture_output=True,
                           env=dict(os.environ, HELIX_INSTALL_HOME=str(home)))
            package = home / '.agents' / 'skills' / 'helix-luma'
            claude_copy = home / '.claude' / 'skills' / 'helix-luma'
            cli = [sys.executable, '-B', str(package / 'scripts' / 'luma.py')]
            self.assertEqual((package / 'scripts' / 'catalog.json').read_bytes(),
                             (claude_copy / 'scripts' / 'catalog.json').read_bytes())
            demo = root / 'Marea print'
            subprocess.run([sys.executable, '-B', str(package / 'examples' / 'local' / 'run_marea.py'),
                            str(demo)], cwd=root, check=True, capture_output=True)
            source = demo / 'marea-source.png'
            original_bytes = sha256(source.read_bytes()).digest()
            edited = demo / 'marea-edited.png'
            unmasked = ((pixels(demo / 'marea-water-mask.png')[..., 0] == 0) &
                        (pixels(demo / 'marea-sky-mask.png')[..., 0] == 0))
            self.assertGreater(unmasked.sum(), 10_000)
            np.testing.assert_array_equal(pixels(source)[unmasked], pixels(edited)[unmasked])
            self.assertGreater(np.count_nonzero(pixels(source) != pixels(edited)), 1_000_000)

            inspected = subprocess.check_output([*cli, 'inspect', str(source)], cwd=root, text=True)
            self.assertEqual(json.loads(inspected)['size'], [1200, 800])

            def render(recipe, output, *extra):
                subprocess.run([*cli, 'render', str(demo / recipe), str(demo / output),
                                '--backend', 'cpu', *extra], cwd=root, check=True, capture_output=True)

            render('marea-edit.json', 'same.png', '--preview', '1200')
            self.assertEqual((demo / 'same.png').read_bytes(), edited.read_bytes())
            preview = pixels(demo / 'marea-preview.png').astype(np.int16)
            self.assertEqual(preview.shape, (400, 600, 4))
            (demo / 'proxy.json').write_text(json.dumps({
                'version': 1, 'size': [1200, 800],
                'layers': [{'type': 'image', 'path': edited.name}],
            }))
            render('proxy.json', 'proxy.png', '--preview', '600')
            preview_delta = np.abs(preview - pixels(demo / 'proxy.png'))
            self.assertLessEqual(preview_delta[..., :3].max(), 4)
            self.assertFalse(preview_delta[..., 3].any())

            recipe = json.loads((demo / 'marea-poster.json').read_text())
            layers = recipe['layers']
            next(layer for layer in layers if layer.get('text') == 'MAREA')['text'] = 'BAJAR'
            changed = demo / 'changed.json'
            changed.write_text(json.dumps(recipe))
            render('changed.json', 'changed.png')
            changed_pixels = pixels(demo / 'changed.png')
            self.assertGreater(np.count_nonzero(pixels(demo / 'marea-poster.png') != changed_pixels), 30_000)
            layers.insert(5, layers.pop(1))
            (demo / 'reordered.json').write_text(json.dumps(recipe))
            render('reordered.json', 'reordered.png')
            self.assertGreater(np.count_nonzero(changed_pixels != pixels(demo / 'reordered.png')), 10_000)
            self.assertEqual(sha256(source.read_bytes()).digest(), original_bytes)

            cpu = pixels(demo / 'marea-gain-cpu.png')
            gpu_or_fallback = subprocess.check_output(
                [*cli, 'render', str(demo / 'marea-gain.json'), str(demo / 'gain-checked.png'),
                 '--backend', 'gpu'], cwd=root, text=True
            )
            event = json.loads(gpu_or_fallback)['events'][0]
            self.assertIn(event['backend'], {'gpu', 'cpu'})
            self.assertTrue(event['reason'])
            delta = np.abs(pixels(demo / 'gain-checked.png').astype(np.int16) - cpu)
            self.assertLessEqual(delta.max(), 1)
            self.assertFalse(delta[..., 3].any())

    def test_16_bit_gray_import_maps_range_and_transparent_key(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            source = root / 'gray.png'
            Image.fromarray(np.array([[0, 32768, 65535]], dtype=np.uint16)).save(source, transparency=32768)
            recipe = {'version': 1, 'size': [3, 1], 'layers': [{'type': 'image', 'path': source.name}]}
            manifest = root / 'gray.json'
            manifest.write_text(json.dumps(recipe))
            output = root / 'gray-output.png'
            subprocess.run([sys.executable, '-B', str(REPO / 'skills/helix-luma/scripts/luma.py'),
                            'render', str(manifest), str(output), '--backend', 'cpu'],
                           check=True, capture_output=True)
            np.testing.assert_array_equal(
                pixels(output),
                [[[0, 0, 0, 255], [128, 128, 128, 0], [255, 255, 255, 255]]],
            )
