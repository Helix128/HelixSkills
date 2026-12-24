import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageCms

SCRIPT = Path(__file__).resolve().parents[1] / 'skills/helix-luma/scripts/luma.py'
spec = importlib.util.spec_from_file_location('luma', SCRIPT)
luma = importlib.util.module_from_spec(spec)
spec.loader.exec_module(luma)


class RecipeTest(unittest.TestCase):
    def test_protected_hidden_color_and_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            Image.new('RGBA', (2, 1), (123, 45, 67, 0)).save(root / 'source.png')
            mask = Image.new('L', (2, 1)); mask.putdata([0, 255]); mask.save(root / 'mask.png')
            recipe = {'version': 1, 'size': [2, 1], 'layers': [{'type': 'image', 'path': 'source.png', 'operations': [{'op': 'exposure', 'ev': 1, 'mask': 'mask.png'}]}]}
            (root / 'recipe.json').write_text(json.dumps(recipe))
            cmd = [sys.executable, '-B', str(SCRIPT), 'render', str(root / 'recipe.json'), str(root / 'out.png')]
            subprocess.run(cmd, check=True, capture_output=True)
            with Image.open(root / 'out.png') as output:
                self.assertEqual(output.getpixel((0, 0)), (123, 45, 67, 0))
                self.assertTrue(output.info.get('icc_profile'))
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            with Image.open(root / 'source.png') as source:
                self.assertEqual(source.getpixel((0, 0)), (123, 45, 67, 0))

    def test_orientation_before_crop_and_preview(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = Image.new('RGB', (2, 3), 'red')
            exif = image.getexif(); exif[274] = 6
            image.save(root / 'source.jpg', exif=exif)
            recipe = {'version': 1, 'size': [3, 2], 'layers': [{'type': 'image', 'path': 'source.jpg', 'crop': [0, 0, 3, 2]}]}
            (root / 'recipe.json').write_text(json.dumps(recipe))
            subprocess.run([sys.executable, '-B', str(SCRIPT), 'render', str(root / 'recipe.json'), str(root / 'preview.png'), '--preview', '2'], check=True, capture_output=True)
            with Image.open(root / 'preview.png') as preview:
                self.assertEqual(preview.size, (2, 1))

    def test_resampling_avoids_transparent_color_fringe(self):
        image = np.array([[[1, 0, 0, 0], [0, 0, 1, 1]]], dtype=np.float32)
        result = luma.resize(image, [8, 1])
        self.assertTrue(np.all(result[..., 0] == 0))
        self.assertTrue(np.all(result[result[..., 3] > 0, 2] > .99))

    def test_geometric_layer_and_adjustment_masks(self):
        mask = {'shape':'rectangle', 'bounds':[0,0,1,2], 'feather': 1, 'invert': True}
        coverage = luma.coverage(mask, Path('.'), [4, 2])
        self.assertEqual(coverage.shape, (2, 4))
        self.assertGreater(coverage[0, 3], coverage[0, 0])
        recipe = {'version':1, 'size':[4,2], 'layers':[{'type':'shape', 'size':[4,2], 'color':'white', 'mask': {'shape':'rectangle','bounds':[0,0,1,2]}}]}
        result, _ = luma.render(recipe, Path('.'))
        self.assertGreater(result[0,0,3], result[0,3,3])

    def test_embedded_grayscale_profile_preserves_alpha(self):
        profile = Path('/usr/share/ghostscript/iccprofiles/default_gray.icc')
        if not profile.exists():
            self.skipTest('Ghostscript grayscale profile unavailable')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for mode, pixel in [('L', 128), ('LA', (128, 73))]:
                path = root / f'{mode}.png'
                Image.new(mode, (1, 1), pixel).save(path, icc_profile=profile.read_bytes())
                with Image.open(path) as image:
                    expected = ImageCms.profileToProfile(image.convert('L'), ImageCms.ImageCmsProfile(str(profile)), ImageCms.createProfile('sRGB'), outputMode='RGB').getpixel((0, 0))
                actual = luma.png_image(luma.load(path)).getpixel((0, 0))
                self.assertEqual(actual, (*expected, 73 if mode == 'LA' else 255))

    def test_profiled_palette_transparency_and_unprofiled_cmyk(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            palette = Image.new('P', (1, 1), 0)
            palette.putpalette([32, 128, 240] + [0, 0, 0] * 255)
            palette.save(root / 'palette.png', transparency=0, icc_profile=luma.SRGB)
            self.assertEqual(luma.png_image(luma.load(root / 'palette.png')).getpixel((0,0)), (32,128,240,0))
            Image.new('CMYK', (1, 1), (0, 255, 255, 0)).save(root / 'cmyk.tif')
            self.assertEqual(luma.png_image(luma.load(root / 'cmyk.tif')).getpixel((0,0)), (255,0,0,255))

    def test_tagged_image_and_default_text(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            Image.new('RGB', (2, 2), (32, 128, 240)).save(root / 'profile.png', icc_profile=luma.SRGB)
            result = luma.load(root / 'profile.png')
            self.assertEqual(luma.png_image(result).getpixel((0,0)), (32,128,240,255))
            recipe = {'version':1, 'size':[30,30], 'layers':[{'type':'text','size':[30,30],'text':'Hi','font_size':12}]}
            image, _ = luma.render(recipe, root)
            self.assertTrue(np.any(image[...,3] > 0))

    def test_shadow_extends_beyond_layer_and_obeys_opacity(self):
        layer = {'type':'shape', 'size':[2,2], 'color':'white', 'position':[3,3], 'styles':[{'type':'shadow', 'blur':1, 'color':'#000000ff'}]}
        recipe = {'version':1, 'size':[8,8], 'layers':[layer]}
        image, _ = luma.render(recipe, Path('.'))
        self.assertGreater(image[3,2,3], 0)
        layer['opacity'] = 0
        image, _ = luma.render(recipe, Path('.'))
        self.assertFalse(np.any(image[...,3]))

    def test_layers_and_validation(self):
        recipe = {'version': 1, 'size': [2, 2], 'layers': [{'type':'shape', 'shape':'rectangle', 'size':[2,2], 'color':'red'}, {'type':'shape', 'shape':'rectangle', 'size':[1,1], 'color':'blue', 'position':[1,1]}]}
        result, _ = luma.render(recipe, Path('.'), 'cpu')
        self.assertEqual(tuple(luma.png_image(result).getpixel((1,1))), (0,0,255,255))
        with self.assertRaises(ValueError):
            luma.render({'version':1, 'size':[0,1], 'layers':[]}, Path('.'))

if __name__ == '__main__':
    unittest.main()
