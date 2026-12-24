import sys
import unittest
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/helix-luma/scripts'))
import effects
import luma


class EffectsTest(unittest.TestCase):
    def setUp(self):
        self.image = np.ones((5, 5, 4), dtype=np.float32)
        self.image[..., :3] = .25

    def effect(self, name, **kwargs):
        return effects.apply(self.image, {'op': name, **kwargs}, Path('.'))

    def test_gradient_multiple_stops_and_clamp(self):
        self.image[0, :, :3] = np.array([0, .25, .5, .75, 1])[:, None]
        out = self.effect('gradient_map', stops=[[.25, '#000000'], [.5, '#ff0000'], [.75, '#ffffff']])
        np.testing.assert_allclose(out[0, :, :3], [[0,0,0],[0,0,0],[1,0,0],[1,1,1],[1,1,1]], atol=1e-6)
        self.assertTrue(np.all(out[..., 3] == 1))

    def test_blur_ignores_hidden_color_and_has_transparent_boundary(self):
        self.image[:] = [1, 0, 0, 0]
        self.image[2, 2] = [0, 0, 1, 1]
        for name in ('gaussian_blur', 'box_blur', 'motion_blur'):
            out = self.effect(name, radius=1)
            self.assertTrue(np.all(out[..., 0] == 0))
            self.assertTrue(np.allclose(out[..., 2][out[..., 3] > 0], 1))
        self.image[:] = 1
        self.assertLess(self.effect('box_blur', radius=1)[0, 0, 3], 1)

    def test_identity_and_seed(self):
        np.testing.assert_allclose(self.effect('curves'), self.image)
        np.testing.assert_allclose(self.effect('levels'), self.image)
        np.testing.assert_allclose(self.effect('saturation'), self.image)
        np.testing.assert_allclose(self.effect('wave', amplitude=0), self.image)
        np.testing.assert_allclose(self.effect('twirl', angle=0), self.image)
        np.testing.assert_allclose(self.effect('perspective', corners=[[0,0],[4,0],[4,4],[0,4]]), self.image)
        np.testing.assert_array_equal(self.effect('noise', seed=3), self.effect('noise', seed=3))
        self.assertFalse(np.array_equal(self.effect('noise', seed=3), self.effect('noise', seed=4)))

    def test_clone_heal_and_source_unchanged(self):
        self.image[1, 1] = [1,0,0,1]
        before = self.image.copy()
        clone = self.effect('clone', source=[1,1], target=[3,3], radius=.1)
        np.testing.assert_array_equal(clone[3,3], self.image[1,1])
        heal = self.effect('heal', source=[1,1], target=[3,3], radius=.1)
        np.testing.assert_allclose(heal[3,3], self.image[3,3])
        np.testing.assert_array_equal(self.image, before)

    def test_styles_and_operations(self):
        for name in ('invert', 'gray', 'threshold', 'brightness_contrast', 'sharpen', 'denoise', 'posterize', 'pixelate', 'edge', 'pattern', 'stylize'):
            self.assertEqual(self.effect(name).shape, self.image.shape)
        for name in ('stroke', 'glow', 'overlay', 'bevel'):
            out, offset, placement = effects.layer_style(self.image, {'type': name}, Path('.'))
            self.assertEqual(out.shape[2], 4)
            self.assertEqual(len(offset), 2)
            self.assertIn(placement, ('above', 'below'))
        recipe = {'version': 1, 'size': [5,5], 'layers': [{'type':'rectangle', 'size':[5,5], 'color':'#ff0000', 'operations':[{'op':'gaussian_blur','radius':1}], 'styles':[{'type':'stroke','radius':1}]}]}
        # Exercise the public compositor hook using a supported layer type.
        recipe['layers'][0] = {'type':'shape', 'shape':'rectangle', 'size':[5,5], 'color':'#ff0000', 'operations':[{'op':'gaussian_blur','radius':1}], 'styles':[{'type':'stroke','radius':1}]}
        rendered, _ = luma.render(recipe, Path('.'), mode='cpu')
        self.assertEqual(rendered.shape, (5,5,4))

    def test_offset_median_and_style_edges(self):
        self.image[:] = 0
        self.image[2, 2] = [0, 0, 1, 1]
        shifted = self.effect('offset', x=1, y=-1)
        np.testing.assert_array_equal(shifted[1, 3], [0, 0, 1, 1])
        self.assertEqual(shifted[2, 2, 3], 0)
        self.assertEqual(self.effect('median', radius=1)[2, 2, 3], 0)
        stroke, offset, placement = effects.layer_style(self.image, {'type':'stroke', 'radius':1, 'color':'#ff0000'}, Path('.'))
        self.assertEqual(offset, (-1,-1))
        self.assertEqual(placement, 'below')
        self.assertEqual(stroke[3, 2, 3], 1)
        self.assertEqual(stroke[2, 2, 3], 0)
        np.testing.assert_array_equal(stroke[3, 2, :3], [1,0,0])

    def test_median_tiles_match_reference_and_identity_preserves_hidden_color(self):
        rng = np.random.default_rng(4)
        data = rng.random((70, 71, 4), dtype=np.float32)
        data[0, 0] = [1, .5, .25, 0]
        radius = 5
        padded = np.pad(luma.premultiply(data), ((radius, radius), (radius, radius), (0, 0)))
        samples = [padded[y:y+70, x:x+71] for y in range(11) for x in range(11)]
        expected = luma.straight(np.median(np.stack(samples), axis=0))
        actual = effects.apply(data, {'op': 'median', 'radius': radius}, Path('.'))
        np.testing.assert_array_equal(actual, expected)
        for op in ({'op': 'median', 'radius': 0}, {'op': 'offset', 'x': 0, 'y': 0}):
            np.testing.assert_array_equal(effects.apply(data, op, Path('.')), data)

    def test_invalid_parameters(self):
        for name, kw in [('gradient_map', {'stops':[[.5,'red'],[.5,'blue']]}), ('levels', {'black':1}), ('noise', {'seed':-1}), ('pixelate', {'size':0}), ('perspective', {'corners':[[0,0]]*4}), ('clone', {'source':[9,9], 'target':[0,0]})]:
            with self.subTest(name=name), self.assertRaises(ValueError): self.effect(name, **kw)

if __name__ == '__main__': unittest.main()
