"""Numerical contract tests for the standalone smooth aperture helper."""
import math
from pathlib import Path
import sys
import unittest
import warnings

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'skills/helix-luma/scripts'))
from flagship import aperture, common


def midpoint_kernel_reference(radius, subdivisions=192):
    """Independent direct midpoint integration of the documented density."""
    extent = math.ceil(radius)
    offsets = (np.arange(subdivisions, dtype=np.float64) + .5) / subdivisions - .5
    result = np.zeros((2 * extent + 1, 2 * extent + 1), dtype=np.float64)
    for row, dy in enumerate(range(-extent, extent + 1)):
        y2 = ((dy + offsets) / radius) ** 2
        for column, dx in enumerate(range(-extent, extent + 1)):
            x2 = ((dx + offsets) / radius) ** 2
            density = np.maximum(1 - x2[:, None] - y2[None, :], 0)
            result[row, column] = density.mean()
    return result / result.sum()


def continuous_radial_moment_reference(radius, subdivisions=4096):
    """Independent polar midpoint integration of Z and E[r^2]."""
    step = radius / subdivisions
    radii = (np.arange(subdivisions, dtype=np.float64) + .5) * step
    density = 1 - (radii / radius) ** 2
    normalizer = 2 * math.pi * float(np.sum(density * radii) * step)
    second_moment = 2 * math.pi * float(np.sum(density * radii ** 3) * step)
    return normalizer, second_moment / normalizer


def rgba_reference(data, kernel):
    """Independent scalar-loop, fixed-denominator premultiplied convolution."""
    height, width = data.shape[:2]
    ry, rx = kernel.shape[0] // 2, kernel.shape[1] // 2
    result = np.zeros_like(data, dtype=np.float64)
    for y in range(height):
        for x in range(width):
            premultiplied = np.zeros(4, dtype=np.float64)
            for row, dy in enumerate(range(-ry, ry + 1)):
                for column, dx in enumerate(range(-rx, rx + 1)):
                    sy, sx = y - dy, x - dx
                    if 0 <= sy < height and 0 <= sx < width:
                        rgba = data[sy, sx].astype(np.float64)
                        rgba[:3] *= rgba[3]
                        premultiplied += kernel[row, column] * rgba
            alpha = premultiplied[3]
            result[y, x, 3] = alpha
            if alpha > 0:
                result[y, x, :3] = premultiplied[:3] / alpha
    return np.clip(result, 0, 1)


class ApertureKernelTest(unittest.TestCase):
    def test_zero_identity_and_normalized_bounded_support(self):
        np.testing.assert_array_equal(aperture.aperture_kernel(0), [[1.0]])
        for radius in (0.001, 0.1, 0.5, 1, 2, 7.25, 32):
            with self.subTest(radius=radius):
                kernel = aperture.aperture_kernel(radius)
                extent = 0 if radius < 0.009 else math.ceil(radius)
                self.assertEqual(aperture._QUADRATURE_ORDER, 48)
                self.assertEqual(kernel.shape, (2 * extent + 1, 2 * extent + 1))
                self.assertEqual(kernel.dtype, np.float64)
                self.assertTrue(np.isfinite(kernel).all())
                self.assertTrue((kernel >= 0).all())
                self.assertAlmostEqual(math.fsum(kernel.ravel()), 1.0, places=14)
                np.testing.assert_allclose(kernel, kernel[::-1, :], rtol=0, atol=1e-15)
                np.testing.assert_allclose(kernel, kernel[:, ::-1], rtol=0, atol=1e-15)
                np.testing.assert_array_equal(kernel, aperture.aperture_kernel(radius))

    def test_area_integrated_reference_and_analytic_center_cell(self):
        radius = 2.0
        actual = aperture.aperture_kernel(radius)
        raw = midpoint_kernel_reference(radius)
        np.testing.assert_allclose(actual, raw, rtol=0, atol=3e-6)

        # The center cell is wholly inside R=2. Direct integration gives
        # integral(1-(x^2+y^2)/4) over [-.5,.5]^2 = 1 - 1/24 = 23/24.
        # The (dx=1, dy=0) cell is also wholly inside and has mass 17/24.
        # This ratio is independent of the subsequently normalized total.
        self.assertAlmostEqual(actual[2, 2] / actual[2, 3], 23 / 17, places=12)

    def test_continuous_profile_has_no_sparse_pinholes_or_rosettes(self):
        kernel = aperture.aperture_kernel(8)
        inside = np.fromfunction(lambda y, x: (y - 8) ** 2 + (x - 8) ** 2 <= 6 ** 2,
                                 kernel.shape)
        self.assertTrue(np.all(kernel[inside] > 0))
        self.assertGreaterEqual(kernel[8, 8], kernel[8, 7])
        self.assertGreaterEqual(kernel[8, 7], kernel[8, 6])
        self.assertEqual(kernel[0, 0], 0)

    def test_radial_and_per_axis_moments_include_pixel_cell_variance(self):
        # Independently integrate q=(1-r^2/R^2) in polar coordinates. For the
        # continuous density E[r^2]=R^2/3 and each axis has half that moment.
        # Averaging over centered unit pixel cells adds 1/12 variance per axis.
        for radius, axis_tolerance in ((2, .005), (10, .001)):
            with self.subTest(radius=radius):
                normalizer, continuous_radial = continuous_radial_moment_reference(radius)
                self.assertAlmostEqual(normalizer, math.pi * radius ** 2 / 2,
                                       delta=1e-6 * radius ** 2)
                self.assertAlmostEqual(continuous_radial, radius ** 2 / 3,
                                       delta=1e-6 * radius ** 2)

                kernel = aperture.aperture_kernel(radius)
                extent = kernel.shape[0] // 2
                yy, xx = np.mgrid[-extent:extent + 1, -extent:extent + 1]
                axis_target = continuous_radial / 2 + 1 / 12
                radial_target = continuous_radial + 1 / 6
                x_moment = float(np.sum(kernel * xx ** 2))
                y_moment = float(np.sum(kernel * yy ** 2))
                radial_moment = float(np.sum(kernel * (xx ** 2 + yy ** 2)))
                self.assertAlmostEqual(x_moment, axis_target, delta=axis_tolerance)
                self.assertAlmostEqual(y_moment, axis_target, delta=axis_tolerance)
                self.assertAlmostEqual(radial_moment, radial_target,
                                       delta=2 * axis_tolerance)

    def test_subnormal_positive_radius_falls_back_without_warning(self):
        radius = np.nextafter(np.float64(0), np.float64(1))
        with warnings.catch_warnings():
            warnings.simplefilter('error')
            kernel = aperture.aperture_kernel(radius)
        np.testing.assert_array_equal(kernel, [[1.0]])

    def test_strict_radius_domain_and_extreme_numbers(self):
        invalid = (-1, -0.0j, 32.000000001, float('nan'), float('inf'),
                   float('-inf'), True, False, None, '2', [2], 10 ** 1000)
        for radius in invalid:
            for function in (aperture.aperture_kernel,
                             lambda value: aperture.filter_aperture(
                                 np.zeros((1, 1, 4), dtype=np.float32), value)):
                with self.subTest(radius=radius, function=function):
                    with self.assertRaises(ValueError):
                        function(radius)


class ApertureFilterTest(unittest.TestCase):
    def test_independent_tiny_rgba_reference_and_source_immutability(self):
        data = np.zeros((3, 4, 4), dtype=np.float32)
        data[0, 0] = [1, 0, 1, 0]  # Hidden magenta must never contribute.
        data[0, 3] = [.1, .4, .9, 1]
        data[1, 1] = [.8, .2, .1, .5]
        data[1, 3] = [0, 0, 0, .75]
        data[2, 0] = [.3, .8, .2, .25]
        data[2, 2] = [0, 0, 0, 0]
        original = data.copy()
        kernel = aperture.aperture_kernel(1.5)
        expected = rgba_reference(data, kernel)
        actual = aperture.filter_aperture(data, 1.5)
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
        np.testing.assert_array_equal(data, original)
        self.assertEqual(actual.shape, data.shape)
        self.assertEqual(actual.dtype, np.float32)
        self.assertTrue(np.all(actual[..., :3][actual[..., 3] == 0] == 0))

    def test_opaque_impulse_shape_energy_and_coordinate_orientation(self):
        data = np.zeros((17, 23, 4), dtype=np.float32)
        data[8, 11] = [.2, .4, .6, 1]
        original = data.copy()
        actual = aperture.filter_aperture(data, 3)
        kernel = aperture.aperture_kernel(3)
        expected_alpha = np.zeros((17, 23), dtype=np.float64)
        expected_alpha[5:12, 8:15] = kernel
        np.testing.assert_allclose(actual[..., 3], expected_alpha, rtol=0, atol=2e-7)
        self.assertAlmostEqual(float(actual[..., 3].sum(dtype=np.float64)), 1.0, places=6)
        visible = actual[..., 3] > 0
        np.testing.assert_allclose(actual[..., :3][visible],
                                   np.broadcast_to([.2, .4, .6], (visible.sum(), 3)),
                                   rtol=0, atol=2e-6)
        self.assertTrue(np.all(actual[..., :3][~visible] == 0))
        self.assertEqual(np.unravel_index(np.argmax(actual[..., 3]), (17, 23)), (8, 11))
        np.testing.assert_array_equal(data, original)

    def test_semitransparent_impulse_preserves_energy_without_fringe(self):
        data = np.zeros((11, 13, 4), dtype=np.float32)
        data[5, 6] = [.1, .7, .4, .25]
        actual = aperture.filter_aperture(data, 2)
        kernel = aperture.aperture_kernel(2)
        np.testing.assert_allclose(actual[3:8, 4:9, 3], .25 * kernel,
                                   rtol=0, atol=2e-7)
        self.assertAlmostEqual(float(actual[..., 3].sum(dtype=np.float64)), .25, places=6)
        visible = actual[..., 3] > 0
        np.testing.assert_allclose(actual[..., :3][visible],
                                   np.broadcast_to([.1, .7, .4], (visible.sum(), 3)),
                                   rtol=0, atol=2e-6)

    def test_transparent_hidden_rgb_and_zero_rgb_are_safe(self):
        data = np.zeros((7, 9, 4), dtype=np.float32)
        data[3, 4] = [1, 0, 1, 0]
        data[2, 4] = [0, 0, 0, .5]
        actual = aperture.filter_aperture(data, 4)
        self.assertTrue(np.isfinite(actual).all())
        self.assertTrue(np.all(actual[..., :3] == 0))
        self.assertGreater(actual[3, 4, 3], 0)
        self.assertTrue(np.all(actual[..., 3] >= 0))

    def test_fixed_global_normalization_keeps_transparent_edge_loss(self):
        data = np.zeros((9, 11, 4), dtype=np.float32)
        data[:] = [.2, .3, .4, 1]
        actual = aperture.filter_aperture(data, 2)
        np.testing.assert_allclose(actual[4, 5], [.2, .3, .4, 1], rtol=0, atol=2e-6)
        kernel = aperture.aperture_kernel(2)
        expected_corner_alpha = kernel[:3, :3].sum()
        self.assertAlmostEqual(float(actual[0, 0, 3]), float(expected_corner_alpha), places=6)
        self.assertLess(actual[0, 0, 3], 1)
        np.testing.assert_allclose(actual[0, 0, :3], [.2, .3, .4], rtol=0, atol=2e-6)

    def test_radius_zero_exact_copy_and_repeat_read_only_input(self):
        data = np.arange(5 * 8 * 4, dtype=np.float32).reshape(5, 8, 4) / 159
        data[0, 0] = [1, 0, 1, 0]
        data.setflags(write=False)
        identity = aperture.filter_aperture(data, 0)
        self.assertIsNot(identity, data)
        np.testing.assert_array_equal(identity, data)
        first = aperture.filter_aperture(data, 1.75)
        second = aperture.filter_aperture(data, 1.75)
        np.testing.assert_array_equal(first, second)
        self.assertEqual(first.shape, (5, 8, 4))
        self.assertEqual(first.dtype, np.float32)
        self.assertFalse(first.flags.writeable is False)  # A fresh output array.

    def test_rectangular_support_and_tiny_radius_fallback(self):
        data = np.zeros((5, 9, 4), dtype=np.float32)
        data[2, 5] = [1, .5, .25, 1]
        actual = aperture.filter_aperture(data, 1)
        nonzero = np.argwhere(actual[..., 3] > 0)
        self.assertTrue(np.all(nonzero[:, 0] >= 1))
        self.assertTrue(np.all(nonzero[:, 0] <= 3))
        self.assertTrue(np.all(nonzero[:, 1] >= 4))
        self.assertTrue(np.all(nonzero[:, 1] <= 6))
        self.assertEqual(np.unravel_index(np.argmax(actual[..., 3]), (5, 9)), (2, 5))
        np.testing.assert_allclose(aperture.filter_aperture(data, .001), data,
                                   rtol=0, atol=2e-6)

    def test_row_tile_boundary_and_kernel_larger_than_image(self):
        data = np.zeros((130, 9, 4), dtype=np.float32)
        data[64, 4] = [.4, .2, .8, 1]
        actual = aperture.filter_aperture(data, 2)
        kernel = aperture.aperture_kernel(2)
        np.testing.assert_allclose(actual[62:67, 2:7, 3], kernel, rtol=0, atol=2e-7)
        self.assertAlmostEqual(float(actual[..., 3].sum(dtype=np.float64)), 1.0, places=6)

        impulse = np.zeros((1, 2, 4), dtype=np.float32)
        impulse[0, 0] = [1, 1, 1, 1]
        wide = aperture.filter_aperture(impulse, 32)
        maximum_kernel = aperture.aperture_kernel(32)
        np.testing.assert_allclose(wide[..., 3], maximum_kernel[32:33, 32:34],
                                   rtol=0, atol=2e-7)
        self.assertTrue(np.isfinite(wide).all())

    def test_image_validation_rejects_bad_dtype_shape_and_nonfinite(self):
        valid = np.zeros((2, 3, 4), dtype=np.float32)
        bad = valid.copy()
        bad[0, 0, 0] = np.nan
        infinite = valid.copy()
        infinite[0, 0, 0] = np.inf
        invalid = ([], valid.astype(np.float64), valid.astype(bool),
                   np.zeros((2, 3), dtype=np.float32),
                   np.zeros((0, 3, 4), dtype=np.float32),
                   np.zeros((2, 0, 4), dtype=np.float32), bad, infinite)
        for data in invalid:
            with self.subTest(data=type(data)):
                with self.assertRaises(ValueError):
                    aperture.filter_aperture(data, 2)
        self.assertIs(common.validate_rgba(valid), valid)


if __name__ == '__main__':
    unittest.main()
