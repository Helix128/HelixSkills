"""Independent analytic and current-CLI coverage for T407 procedural v1."""
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
import PIL
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / 'skills/helix-luma'
SCRIPTS = SKILL / 'scripts'
sys.path.insert(0, str(SCRIPTS))
FIXTURES = SKILL / 'examples/flagship/procedural'
import effects
import luma
from flagship import common, procedural, registry

OPERATION_IDS = (procedural.SDF, procedural.FLOW, procedural.NOISE)
UINT32_MASK = 2**32 - 1
CANONICAL_PRO02_SHA256 = '74f31f27f9c2b9a8884049b5e0d11dfeba117108f7cf04dfebb5c18c8917babb'


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def reference_hash(ix, iy, seed):
    """Scalar integer reference, deliberately independent of flagship code."""
    h = (((int(ix) & UINT32_MASK) * 0x1f123bb5) ^
         ((int(iy) & UINT32_MASK) * 0x5f356495) ^ seed) & UINT32_MASK
    h ^= h >> 16
    h = h * 0x7feb352d & UINT32_MASK
    h ^= h >> 15
    h = h * 0x846ca68b & UINT32_MASK
    h ^= h >> 16
    return (h >> 8) / 16777216


def reference_hash_array(ix, iy, seed):
    """Array form of the same independent integer equation for field statistics."""
    with np.errstate(over='ignore'):
        x = (np.asarray(ix, dtype=np.int64).astype(np.uint64) & np.uint64(UINT32_MASK)).astype(np.uint32)
        y = (np.asarray(iy, dtype=np.int64).astype(np.uint64) & np.uint64(UINT32_MASK)).astype(np.uint32)
        h = np.bitwise_xor(np.bitwise_xor(
            (x.astype(np.uint64) * 0x1f123bb5).astype(np.uint32),
            (y.astype(np.uint64) * 0x5f356495).astype(np.uint32)), np.uint32(seed))
        h ^= h >> np.uint32(16)
        h = (h.astype(np.uint64) * 0x7feb352d).astype(np.uint32)
        h ^= h >> np.uint32(15)
        h = (h.astype(np.uint64) * 0x846ca68b).astype(np.uint32)
        h ^= h >> np.uint32(16)
    return (h >> np.uint32(8)).astype(np.float64) / 16777216


def reference_value(x, y, seed):
    x0, y0 = math.floor(x), math.floor(y)
    tx, ty = x-x0, y-y0
    tx, ty = tx*tx*(3-2*tx), ty*ty*(3-2*ty)
    a, b, c, d = (reference_hash(x0+dx, y0+dy, seed)
                  for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)))
    return (a+(b-a)*tx)*(1-ty) + (c+(d-c)*tx)*ty


def reference_value_array(x, y, seed):
    x0, y0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    tx, ty = x-x0, y-y0
    tx, ty = tx*tx*(3-2*tx), ty*ty*(3-2*ty)
    a = reference_hash_array(x0, y0, seed)
    b = reference_hash_array(x0+1, y0, seed)
    c = reference_hash_array(x0, y0+1, seed)
    d = reference_hash_array(x0+1, y0+1, seed)
    return (a+(b-a)*tx)*(1-ty) + (c+(d-c)*tx)*ty


def reference_fbm(x, y, seed, octaves=4, lacunarity=2, gain=.5, array=False):
    function = reference_value_array if array else reference_value
    result = 0.0 if array else 0.0
    total = 0.0
    for index in range(octaves):
        amplitude = gain**index
        result = result + amplitude * function(
            x*lacunarity**index, y*lacunarity**index,
            (seed + index*0x9e3779b9) & UINT32_MASK)
        total += amplitude
    return result / total


def reference_worley(x, y, seed):
    x0, y0 = math.floor(x), math.floor(y)
    nearest = float('inf')
    first = None
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            ix, iy = x0+dx, y0+dy
            point = (ix + reference_hash(ix, iy, seed ^ 0x9e3779b9),
                     iy + reference_hash(ix, iy, seed ^ 0x85ebca6b))
            distance = math.hypot(x-point[0], y-point[1])
            if distance < nearest:
                nearest, first = distance, (dx, dy)
    return min(1, nearest/math.sqrt(2)), first


def reference_worley_array(x, y, seed):
    x0, y0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    nearest = np.full(x.shape, np.inf)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            ix, iy = x0+dx, y0+dy
            point_x = ix + reference_hash_array(ix, iy, seed ^ 0x9e3779b9)
            point_y = iy + reference_hash_array(ix, iy, seed ^ 0x85ebca6b)
            distance = np.hypot(x-point_x, y-point_y)
            nearest = np.where(distance < nearest, distance, nearest)
    return np.clip(nearest/math.sqrt(2), 0, 1)


def reference_box(px, py, center, half_size, angle):
    dx, dy = px-center[0], py-center[1]
    theta = math.radians(angle)
    local_x = math.cos(theta)*dx + math.sin(theta)*dy
    local_y = -math.sin(theta)*dx + math.cos(theta)*dy
    qx, qy = abs(local_x)-half_size[0], abs(local_y)-half_size[1]
    return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0)


def reference_sdf_pixel(x, y, width, height, op):
    m = min(width, height)
    px, py = (x+.5-width/2)/m, (y+.5-height/2)/m
    distances = []
    for primitive in op['primitives']:
        dx, dy = px-primitive['center'][0], py-primitive['center'][1]
        if primitive['type'] == 'circle':
            distances.append(math.hypot(dx, dy)-primitive['radius'])
        else:
            distances.append(reference_box(px, py, primitive['center'], primitive['half_size'],
                                           primitive.get('angle', 0)))
    result = distances[0]
    combine = op.get('combine', 'union')
    for distance in distances[1:]:
        if combine == 'union':
            result = min(result, distance)
        elif combine == 'intersection':
            result = max(result, distance)
        else:
            k = op.get('smoothness', .08)
            h = min(1, max(0, .5+.5*(distance-result)/k))
            result = distance*(1-h)+result*h-k*h*(1-h)
    return result*m


def reference_over(destination, source, coverage):
    destination, source = np.asarray(destination, dtype=np.float64), np.asarray(source, dtype=np.float64)
    source_alpha = coverage*source[3]
    alpha = source_alpha+(1-source_alpha)*destination[3]
    premultiplied = coverage*source[:3]*source[3]+(1-source_alpha)*destination[:3]*destination[3]
    rgb = premultiplied/alpha if alpha > 0 else np.zeros(3)
    return np.concatenate((rgb, [alpha]))


def reference_sdf_rgba(width, height, op):
    colors = {name: common.parse_color(op.get(name, default), alpha=True).astype(np.float64)
              for name, default in (('background_color', '#102a3300'), ('fill_color', '#f2c14eff'),
                                    ('band_color', '#f7e8b0ff'), ('edge_color', '#102a33ff'))}
    aa = op.get('antialias', 1)
    edge_width = op.get('edge_width', 1.5)
    spacing = op.get('band_spacing', 0)
    band_width = op.get('band_width', .6)
    output = np.zeros((height, width, 4), dtype=np.float64)
    for y in range(height):
        for x in range(width):
            distance = reference_sdf_pixel(x, y, width, height, op)
            shape = min(1, max(0, .5-distance/aa))
            outline = 0 if edge_width == 0 else min(1, max(0, .5-(abs(distance)-edge_width/2)/aa))
            if spacing == 0:
                band = 0
            else:
                iso = abs(math.sin(math.pi*distance/spacing))*spacing/math.pi
                t = min(1, max(0, (iso-band_width)/aa))
                band = 1-t*t*(3-2*t)
            dst = colors['background_color']
            dst = reference_over(dst, colors['fill_color'], shape)
            dst = reference_over(dst, colors['band_color'], band*shape*op.get('band_opacity', .35))
            output[y, x] = reference_over(dst, colors['edge_color'], outline)
    return output


def reference_bank(op):
    seed = op.get('seed', 0)
    frequency = op.get('frequency', 4)
    result = []
    for index in range(op.get('waves', 5)):
        theta = 2*math.pi*float(np.float32(reference_hash(index, 0, seed)))
        cosine, sine = math.cos(theta), math.sin(theta)
        kx = max(1, round(frequency*abs(cosine))) * (1 if cosine >= 0 else -1)
        ky = max(1, round(frequency*abs(sine))) * (1 if sine >= 0 else -1)
        if (kx, ky) == (0, 0):
            kx, ky = 1, 0
        phase = 2*math.pi*(float(np.float32(reference_hash(index, 1, seed))) + op.get('phase', 0))
        result.append((kx, ky, 1/(index+1), phase))
    return result


def reference_flow(u, v, op, derivatives=False):
    psi = np.zeros(np.broadcast_shapes(np.shape(u), np.shape(v)), dtype=np.float64)
    gu, gv = np.zeros_like(psi), np.zeros_like(psi)
    total = 0.0
    for kx, ky, amplitude, phase in reference_bank(op):
        argument = 2*math.pi*(kx*u+ky*v)+phase
        psi += amplitude*np.sin(argument)
        if derivatives:
            gu += amplitude*np.cos(argument)*2*math.pi*kx
            gv += amplitude*np.cos(argument)*2*math.pi*ky
        total += amplitude
    if derivatives:
        return psi/total, (gv/total, -gu/total), (gu/total, gv/total)
    return psi/total


def reference_flow_rgba(width, height, op):
    background = common.parse_color(op.get('background_color', '#102a33ff'), alpha=True)
    line_color = common.parse_color(op.get('line_color', '#f2c14eff'), alpha=True)
    output = np.zeros((height, width, 4), dtype=np.float64)
    width_line, softness = op.get('line_width', .08), op.get('softness', .04)
    contours = op.get('contours', 24)
    for y in range(height):
        for x in range(width):
            psi = float(reference_flow((x+.5)/width, (y+.5)/height, op))
            value = abs(math.sin(math.pi*contours*psi))
            t = min(1, max(0, (value-width_line)/softness))
            coverage = 1-t*t*(3-2*t)
            output[y, x] = reference_over(background, line_color, coverage)
    return output


def reference_flow_aa_rgba(width, height, op):
    """Independent regular subpixel integration in premultiplied linear RGBA."""
    samples = op['pixel_samples']
    background = common.parse_color(op.get('background_color', '#102a33ff'), alpha=True)
    line_color = common.parse_color(op.get('line_color', '#f2c14eff'), alpha=True)
    width_line, softness = op.get('line_width', .08), op.get('softness', .04)
    contours = op.get('contours', 24)
    output = np.zeros((height, width, 4), dtype=np.float64)
    for y in range(height):
        for x in range(width):
            premultiplied = np.zeros(4, dtype=np.float64)
            for sample_y in range(samples):
                for sample_x in range(samples):
                    u = (x+(sample_x+.5)/samples)/width
                    v = (y+(sample_y+.5)/samples)/height
                    psi = float(reference_flow(u, v, op))
                    value = abs(math.sin(math.pi*contours*psi))
                    t = min(1, max(0, (value-width_line)/softness))
                    coverage = 1-t*t*(3-2*t)
                    rgba = reference_over(background, line_color, coverage)
                    premultiplied[:3] += rgba[:3]*rgba[3]
                    premultiplied[3] += rgba[3]
            premultiplied /= samples*samples
            alpha = premultiplied[3]
            if alpha > 0:
                output[y, x, :3] = premultiplied[:3]/alpha
            output[y, x, 3] = alpha
    return output


def reference_palette(value, positions, colors):
    colors = np.asarray(colors, dtype=np.float64)
    premultiplied = np.concatenate((colors[:, :3]*colors[:, 3:4], colors[:, 3:4]), axis=1)
    if value <= positions[0]:
        rgba = premultiplied[0].copy()
    elif value >= positions[-1]:
        rgba = premultiplied[-1].copy()
    else:
        index = next(i for i in range(1, len(positions)) if positions[i] >= value)
        t = (value-positions[index-1])/(positions[index]-positions[index-1])
        rgba = premultiplied[index-1]*(1-t)+premultiplied[index]*t
    if rgba[3] == 0:
        return np.zeros(4)
    return np.concatenate((rgba[:3]/rgba[3], [rgba[3]]))


def direct_noise_rgba(width, height, op):
    stops = op.get('stops', [[0, '#102a33ff'], [1, '#f2c14eff']])
    positions = [stop[0] for stop in stops]
    colors = np.array([common.parse_color(stop[1], alpha=True) for stop in stops])
    scale, contrast = op.get('scale', 8), op.get('contrast', 1)
    short_edge = min(width, height)
    threshold, softness = op.get('alpha_threshold'), op.get('alpha_softness', .02)
    field = np.zeros((height, width), dtype=np.float64)
    output = np.zeros((height, width, 4), dtype=np.float64)
    for y in range(height):
        for x in range(width):
            xx, yy = (x+.5)/short_edge*scale, (y+.5)/short_edge*scale
            if op.get('kind', 'fbm') == 'worley':
                value = reference_worley(xx, yy, op.get('seed', 0))[0]
            else:
                value = reference_fbm(xx, yy, op.get('seed', 0), op.get('octaves', 4),
                                     op.get('lacunarity', 2), op.get('gain', .5))
            field[y, x] = value
            value = min(1, max(0, .5+contrast*(value-.5)))
            rgba = reference_palette(value, positions, colors)
            if threshold is None:
                gate = 1
            else:
                t = min(1, max(0, (value-(threshold-softness/2))/softness))
                gate = t*t*(3-2*t)
            rgba[3] *= gate
            if rgba[3] == 0:
                rgba[:3] = 0
            output[y, x] = rgba
    return field, output


def fixture_operation(fixture, recipe='recipe.json'):
    payload = json.loads((FIXTURES/fixture/recipe).read_text())
    return next(op for layer in payload['layers'] for op in layer.get('operations', [])
                if op['op'] in OPERATION_IDS)


def run_cli(scripts, recipe, output, backend='cpu'):
    command = [sys.executable, '-B', str(scripts/'luma.py'), 'render',
               str(recipe), str(output), '--backend', backend]
    environment = os.environ.copy()
    with tempfile.TemporaryDirectory(prefix='luma-home-') as home:
        environment['HOME'] = home
        return subprocess.run(command, text=True, capture_output=True, env=environment)


class AnalyticTest(unittest.TestCase):
    def test_circle_box_scalars_list_order_and_area_centers(self):
        points = np.array([[-.75, -.5], [0, 0], [.33, -.21], [.84, .42], [-.04, .63]])
        circle = {'primitives': [{'type': 'circle', 'center': [.1, -.2], 'radius': .43}]}
        actual = procedural._sdf_distance(points[:, 0], points[:, 1], procedural._validate_sdf(circle))
        expected = np.array([math.hypot(x-.1, y+.2)-.43 for x, y in points])
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
        box = {'primitives': [{'type': 'box', 'center': [-.13, .17],
                              'half_size': [.36, .22], 'angle': 37}]}
        actual = procedural._sdf_distance(points[:, 0], points[:, 1], procedural._validate_sdf(box))
        expected = np.array([reference_box(x, y, [-.13, .17], [.36, .22], 37) for x, y in points])
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
        combined = copy.deepcopy(fixture_operation('PRO-01'))
        actual = procedural._sdf_distance(points[:, 0], points[:, 1], procedural._validate_sdf(combined))
        expected = []
        for x, y in points:
            a = math.hypot(x+.10, y+.04)-.34
            b = reference_box(x, y, [.14, .04], [.25, .18], 32)
            h = min(1, max(0, .5+.5*(b-a)/.12))
            expected.append(b*(1-h)+a*h-.12*h*(1-h))
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
        # Opposite list order is intentionally useful but follows the same frozen formula.
        reversed_op = copy.deepcopy(combined)
        reversed_op['primitives'].reverse()
        reversed_actual = procedural._sdf_distance(points[:, 0], points[:, 1],
                                                   procedural._validate_sdf(reversed_op))
        reversed_expected = []
        for x, y in points:
            a = reference_box(x, y, [.14, .04], [.25, .18], 32)
            b = math.hypot(x+.10, y+.04)-.34
            h = min(1, max(0, .5+.5*(b-a)/.12))
            reversed_expected.append(b*(1-h)+a*h-.12*h*(1-h))
        np.testing.assert_allclose(reversed_actual, reversed_expected, rtol=0, atol=2e-6)

        # Independent full small render catches Y flips, half-pixel loss and X/Y swaps.
        data = np.zeros((3, 5, 4), dtype=np.float32)
        data[..., 3] = .3
        data[..., 0] = .8
        before = data.copy()
        actual = procedural.sdf(data, combined, None)
        expected = reference_sdf_rgba(5, 3, combined)
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-5)
        np.testing.assert_array_equal(data, before)
        self.assertEqual(actual.shape, data.shape)
        self.assertEqual(actual.dtype, np.float32)
        samples = json.loads((FIXTURES/'PRO-01/analytic-samples.json').read_text())
        top_left = samples['samples'][0]
        self.assertEqual(top_left['p'], [-127.5/256, -127.5/256])
        bottom_right_sign = samples['samples'][2]['p']
        self.assertGreater(bottom_right_sign[0], 0)
        self.assertLess(bottom_right_sign[1], 0)

    def test_antialias_monotonic_outline_bands_and_disabled_filters(self):
        op = {'primitives': [{'type': 'circle', 'center': [0, 0], 'radius': 8/21}],
              'fill_color': '#f2c14eff', 'background_color': '#102a3300',
              'edge_width': 0, 'band_spacing': 0, 'antialias': 1.5}
        data = np.zeros((21, 21, 4), dtype=np.float32)
        actual = procedural.sdf(data, op, None)
        distances = np.array([abs(x-10)-8 for x in range(10, 21)], dtype=np.float64)
        expected = np.clip(.5-distances/1.5, 0, 1)
        np.testing.assert_allclose(actual[10, 10:, 3], expected, rtol=0, atol=2e-6)
        self.assertGreaterEqual(len(distances), 5)
        self.assertTrue(np.all(np.diff(actual[10, 10:, 3]) <= 2e-6))
        self.assertEqual(float(actual[10, 10, 3]), 1)
        self.assertEqual(float(actual[10, 20, 3]), 0)
        # Bands use the exact isocontour approximation and are gated only once by shape.
        band_op = {'primitives': [{'type': 'circle', 'center': [.06, -.08], 'radius': .62}],
                   'combine': 'union', 'fill_color': '#b86a4180',
                   'background_color': '#2e667580', 'edge_color': '#102a33a0',
                   'band_color': '#e2d19399', 'band_spacing': 3.75,
                   'band_width': .6, 'band_opacity': .42, 'edge_width': 1.2,
                   'antialias': .8}
        data = np.zeros((7, 9, 4), dtype=np.float32)
        actual = procedural.sdf(data, band_op, None)
        expected = reference_sdf_rgba(9, 7, band_op)
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-5)
        no_band = copy.deepcopy(band_op)
        no_band['band_spacing'] = 0
        zero_opacity = copy.deepcopy(band_op)
        zero_opacity['band_opacity'] = 0
        np.testing.assert_array_equal(procedural.sdf(data, no_band, None),
                                      procedural.sdf(data, zero_opacity, None))
        # edge_width=0 must really disable the outline, not leave an AA-width hairline.
        no_edge = copy.deepcopy(band_op)
        no_edge['edge_width'] = 0
        no_edge['band_spacing'] = 0
        no_edge['fill_color'] = '#00000000'
        no_edge['background_color'] = '#00000000'
        transparent = procedural.sdf(data, no_edge, None)
        np.testing.assert_array_equal(transparent, np.zeros_like(transparent))

    def test_source_over_partial_alpha_and_band_visibility(self):
        colors = [common.parse_color(value, alpha=True).astype(np.float64)
                  for value in ('#20406040', '#c0802040', '#f0d0a080', '#102030c0')]
        destination = colors[0]
        # Explicit nonzero stages; expected formulas never call production _over.
        for source, coverage in zip(colors[1:], (.36, .57*.82*.43, .27)):
            expected = reference_over(destination, source, coverage)
            actual = procedural._over(destination, source, coverage)
            np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
            destination = expected
        zero = procedural._over(colors[0], colors[1], 0)
        np.testing.assert_allclose(zero, colors[0], rtol=0, atol=2e-6)
        transparent = procedural._over(np.zeros(4), np.array([.8, .4, .2, 0.]), .8)
        np.testing.assert_array_equal(transparent, np.zeros(4))
        safe = procedural._over(np.zeros((2, 3, 4)), np.array([1., .5, .25, 0.]),
                                np.ones((2, 3)))
        self.assertEqual(safe.shape, (2, 3, 4))
        np.testing.assert_array_equal(safe, np.zeros((2, 3, 4)))

    def test_flow_bank_derivative_periodicity_and_full_small_array(self):
        op = fixture_operation('PRO-02')
        expected_bank = reference_bank(op)
        actual_bank = procedural._wave_bank(procedural._validate_flow(op))
        self.assertEqual(actual_bank, expected_bank)
        self.assertTrue(any(kx < 0 or ky < 0 for kx, ky, _, _ in actual_bank))
        for kx, ky, _, _ in actual_bank:
            self.assertNotEqual((kx, ky), (0, 0))
        parameters = procedural._validate_flow(op)
        u = np.array([.031, .22, .49, .71, .94])
        v = np.array([.81, .14, .62, .33, .05])
        psi, velocity, gradient = procedural._flow_field(u, v, parameters, derivatives=True)
        expected_psi, expected_velocity, expected_gradient = reference_flow(u, v, op, True)
        np.testing.assert_allclose(psi, expected_psi, rtol=0, atol=2e-6)
        np.testing.assert_allclose(np.asarray(velocity), np.asarray(expected_velocity), rtol=0, atol=2e-6)
        np.testing.assert_allclose(np.asarray(gradient), np.asarray(expected_gradient), rtol=0, atol=2e-6)
        dot = velocity[0]*gradient[0] + velocity[1]*gradient[1]
        np.testing.assert_allclose(dot, np.zeros_like(dot), rtol=0, atol=2e-6)
        shifted = procedural._flow_field(u+3, v-2, parameters)
        np.testing.assert_allclose(psi, shifted, rtol=0, atol=2e-6)
        phase_zero = copy.deepcopy(op)
        phase_zero['phase'] = 0
        self.assertGreater(float(np.max(np.abs(psi-procedural._flow_field(
            u, v, procedural._validate_flow(phase_zero))))), .01)
        canonical = copy.deepcopy(op)
        canonical['pixel_samples'] = 1
        phase_zero['pixel_samples'] = 1
        data = np.zeros((5, 7, 4), dtype=np.float32)
        actual = procedural.flow(data, canonical, None)
        expected = reference_flow_rgba(7, 5, canonical)
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-5)
        self.assertTrue(np.all(actual[..., 3] == 1))
        second = procedural.flow(data, canonical, None)
        np.testing.assert_array_equal(actual, second)
        changed = procedural.flow(data, phase_zero, None)
        self.assertFalse(np.array_equal(actual, changed))

    def test_subpixel_aa_typed_3x3_default_identity_and_tiling(self):
        op = {'seed': 802, 'waves': 2, 'frequency': 2, 'contours': 4,
              'phase': .37, 'line_width': .07, 'softness': .12,
              'background_color': '#12345600', 'line_color': '#f080c060'}
        data = np.zeros((3, 3, 4), dtype=np.float32)
        canonical = procedural.flow(data, op, None)
        np.testing.assert_array_equal(canonical, procedural.flow(data, {**op, 'pixel_samples': 1}, None))
        np.testing.assert_allclose(canonical, reference_flow_rgba(3, 3, op), rtol=0, atol=2e-5)
        aa_op = {**op, 'pixel_samples': 2}
        expected = reference_flow_aa_rgba(3, 3, aa_op)
        actual = procedural.flow(data, aa_op, None)
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-5)
        self.assertEqual(actual.shape, (3, 3, 4))
        self.assertEqual(actual.dtype, np.float32)
        self.assertFalse(np.array_equal(canonical, actual))
        # The first two typed samples in pixel [0,0] are Y=.25/3, X=.25/3
        # and X=.75/3; they are not the pixel center or neighboring canvas pixels.
        first_u = (0+(0+.5)/2)/3
        second_u = (0+(1+.5)/2)/3
        first_v = (0+(0+.5)/2)/3
        self.assertEqual((first_u, second_u, first_v), (1/12, 1/4, 1/12))
        self.assertNotEqual((first_u, first_v), (.5/3, .5/3))
        with mock.patch.object(procedural, 'FLOW_AA_MAX_WORK_PIXELS', 2):
            tiled = procedural.flow(data, aa_op, None)
        np.testing.assert_array_equal(tiled, actual)
        np.testing.assert_array_equal(tiled, procedural.flow(data, aa_op, None))
        np.testing.assert_array_equal(actual[actual[..., 3] == 0, :3],
                                    np.zeros_like(actual[actual[..., 3] == 0, :3]))
        for samples in (2, 4, 8):
            self.assertEqual(procedural._validate_flow({'pixel_samples': samples})['pixel_samples'], samples)
        input_before = data.copy()
        procedural.flow(data, aa_op, None)
        np.testing.assert_array_equal(data, input_before)

    def test_value_noise_worley_nonuniform_grid_and_ties(self):
        points = [(-1.25, -.75), (0., 0.), (.25, .5), (1.75, 2.125), (7.8, -3.2)]
        for x, y in points:
            with self.subTest(x=x, y=y):
                self.assertAlmostEqual(float(common.value_noise(x, y, 803)),
                                       reference_value(x, y, 803), delta=2e-6)
                actual = float(procedural._worley(np.asarray(x), np.asarray(y), 803))
                expected, first = reference_worley(x, y, 803)
                self.assertAlmostEqual(actual, expected, delta=2e-6)
                self.assertIsNotNone(first)
        # Non-square raster uses absolute area centers, never transposed tiny-cell corners.
        height, width, scale = 5, 9, 3.75
        yy, xx = np.mgrid[:height, :width].astype(np.float64)
        lattice_x = (xx+.5)/min(width, height)*scale
        lattice_y = (yy+.5)/min(width, height)*scale
        actual = procedural._worley(lattice_x, lattice_y, 803)
        expected = np.array([[reference_worley(float(lattice_x[y, x]), float(lattice_y[y, x]), 803)[0]
                              for x in range(width)] for y in range(height)])
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-6)
        field, rendered = direct_noise_rgba(9, 5, {
            'kind': 'worley', 'scale': scale, 'seed': 803,
            'stops': [[.25, '#102a33ff'], [.75, '#f2c14eff']],
            'alpha_threshold': .5, 'alpha_softness': .04,
        })
        np.testing.assert_allclose(field, expected, rtol=0, atol=2e-6)
        np.testing.assert_allclose(rendered, procedural.noise(
            np.zeros((height, width, 4), dtype=np.float32),
            {'kind': 'worley', 'scale': scale, 'seed': 803,
             'stops': [[.25, '#102a33ff'], [.75, '#f2c14eff']],
             'alpha_threshold': .5, 'alpha_softness': .04}, None), rtol=0, atol=2e-5)

    def test_fbm_palette_gate_and_source_discard(self):
        op = {'kind': 'fbm', 'seed': 803, 'octaves': 6, 'scale': 4.25,
              'stops': [[.1, '#102a3380'], [.45, '#8f725cc0'], [1, '#f2c14eff']],
              'alpha_threshold': .4, 'alpha_softness': .1}
        width, height = 7, 5
        expected_field, expected = direct_noise_rgba(width, height, op)
        data = np.zeros((height, width, 4), dtype=np.float32)
        data[..., :3] = [.91, .12, .07]
        data[..., 3] = .19
        before = data.copy()
        actual = procedural.noise(data, op, None)
        np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-5)
        np.testing.assert_array_equal(data, before)
        for x, y in ((0, 0), (width-1, 0), (0, height-1), (width-1, height-1)):
            xx, yy = (x+.5)/min(width, height)*op['scale'], (y+.5)/min(width, height)*op['scale']
            self.assertAlmostEqual(float(expected_field[y, x]),
                                   reference_fbm(xx, yy, 803, 6), delta=2e-6)
        # Contrast zero means palette(.5), never identity with the original source.
        flat_op = {'contrast': 0, 'stops': [[0, '#000000ff'], [1, '#ffffffff']]}
        flat = procedural.noise(data, flat_op, None)
        flat_colors = np.array([common.parse_color('#000000ff', alpha=True),
                                common.parse_color('#ffffffff', alpha=True)])
        expected_flat = reference_palette(.5, [0, 1], flat_colors)
        np.testing.assert_allclose(flat, np.broadcast_to(expected_flat, flat.shape), rtol=0, atol=2e-6)
        self.assertFalse(np.any(np.all(flat == data, axis=-1)))

        positions = [.25, .75]
        colors = np.array([common.parse_color('#102a33ff', alpha=True),
                           common.parse_color('#f2c14eff', alpha=True)])
        controls = procedural._palette(np.array([0., .25, .75, 1.]), positions, colors)
        np.testing.assert_array_equal(controls[0], colors[0])
        np.testing.assert_array_equal(controls[1], colors[0])
        np.testing.assert_array_equal(controls[2], colors[1])
        np.testing.assert_array_equal(controls[3], colors[1])
        transparent_colors = np.array([[1., .1, .1, 0.], [.1, .2, 1., 1.]])
        middle = procedural._palette(np.array(.5), [0, 1], transparent_colors)
        np.testing.assert_allclose(middle, [.1, .2, 1., .5], rtol=0, atol=2e-6)
        endpoint = procedural._palette(np.array(0.), [0, 1], transparent_colors)
        np.testing.assert_array_equal(endpoint, np.zeros(4))

        # Inject three independent field controls: alpha_gate precedes palette alpha,
        # while RGB stays the straight palette color wherever alpha is nonzero.
        injected = np.array([[.48, .50, .52]], dtype=np.float32)
        gate_op = {'kind': 'fbm', 'stops': [[0, '#80808080'], [1, '#80808080']],
                   'alpha_threshold': .5, 'alpha_softness': .04}
        with mock.patch.object(procedural.common, 'fbm', return_value=injected):
            gated = procedural.noise(np.zeros((1, 3, 4), dtype=np.float32), gate_op, None)
        np.testing.assert_allclose(gated[0, :, 3], [0, .5*128/255, 128/255], rtol=0, atol=2e-6)
        self.assertTrue(np.array_equal(gated[0, 0], np.zeros(4)))
        np.testing.assert_allclose(gated[0, 1:, :3],
                                   np.broadcast_to(gated[0, 2, :3], (2, 3)), rtol=0, atol=2e-6)

        # All three fields intentionally ignore original RGB/alpha and SDF consumes no seed.
        source_a = np.zeros((4, 6, 4), dtype=np.float32)
        source_b = source_a.copy()
        source_b[..., :3] = [.78, .11, .43]
        source_b[..., 3] = .27
        cases = [
            ({'primitives': [{'type': 'circle', 'center': [0, 0], 'radius': .4}], 'seed': 7}, procedural.sdf),
            ({'seed': 802, 'phase': .6}, procedural.flow),
            ({'kind': 'worley', 'seed': 803}, procedural.noise),
        ]
        for operation, function in cases:
            with self.subTest(operation=function.__name__):
                np.testing.assert_array_equal(function(source_a, operation, None),
                                              function(source_b, operation, None))
        sdf_a = procedural.sdf(source_a, cases[0][0], None)
        sdf_b = procedural.sdf(source_a, {**cases[0][0], 'seed': UINT32_MASK}, None)
        np.testing.assert_array_equal(sdf_a, sdf_b)


class FieldStatisticsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.controls = json.loads((FIXTURES/'PRO-03/field-stats.json').read_text())
        height = width = 320
        yy, xx = np.mgrid[:height, :width].astype(np.float64)
        cls.x = (xx+.5)/320*8
        cls.y = (yy+.5)/320*8
        cls.fields = {
            'fbm': reference_fbm(cls.x, cls.y, 803, octaves=6, array=True),
            'worley': reference_worley_array(cls.x, cls.y, 803),
        }
        cls.histograms = {}
        for kind, field in cls.fields.items():
            cls.histograms[kind] = np.histogram(field, bins=np.linspace(0, 1, 11))[0]

    def test_independent_corners_full_fields_and_frozen_histograms(self):
        manifest = json.loads((FIXTURES/'PRO-03/manifest.json').read_text())
        self.assertEqual(manifest['expected']['field_stats'], 'field-stats.json#fbm')
        corner_xy = [self.controls['coordinates']['lattice_xy'][index]
                     for index in (0, 4, 20, 24)]
        self.assertEqual(self.controls['coordinates']['pixel_xy'][0], [0, 0])
        self.assertEqual(self.controls['coordinates']['pixel_xy'][4], [319, 0])
        self.assertEqual(self.controls['coordinates']['pixel_xy'][20], [0, 319])
        self.assertEqual(self.controls['coordinates']['pixel_xy'][24], [319, 319])
        for x, y in corner_xy:
            with self.subTest(kind='four-corner-value-fbm', lattice_xy=[x, y]):
                actual = common.value_noise(np.asarray(x), np.asarray(y), seed=803)
                self.assertAlmostEqual(float(actual), reference_value(x, y, 803), delta=2e-6)
                actual = common.fbm(np.asarray(x), np.asarray(y), seed=803, octaves=6)
                self.assertAlmostEqual(float(actual), reference_fbm(x, y, 803, octaves=6), delta=2e-6)
        for kind, field in self.fields.items():
            samples = self.controls['coordinates']['lattice_xy']
            expected = np.array(self.controls[kind]['sample_values'])
            calculated = np.array([reference_fbm(x, y, 803, octaves=6) if kind == 'fbm'
                                   else reference_worley(x, y, 803)[0] for x, y in samples])
            np.testing.assert_allclose(calculated, expected, rtol=0, atol=2e-6)
            self.assertEqual(self.controls[kind]['histogram_counts'], self.histograms[kind].tolist())
            self.assertEqual(sum(self.histograms[kind]), 320*320)
            if kind == 'worley':
                actual = procedural._worley(self.x, self.y, 803)
            else:
                actual = common.fbm(self.x, self.y, 803, octaves=6)
            np.testing.assert_allclose(actual, field, rtol=0, atol=2e-5)
            actual_histogram = np.histogram(actual, bins=np.linspace(0, 1, 11))[0]
            # Recorded bins are independently frozen; float32 runtime values may only
            # move samples lying on a bin edge, so assert direct field tolerance first.
            self.assertLessEqual(int(np.max(np.abs(actual_histogram-self.histograms[kind]))), 4)

    def test_changed_seed_is_not_translation_and_fixture_branches_are_independent(self):
        changed = reference_fbm(self.x, self.y, 804, octaves=6, array=True)
        original = self.fields['fbm']
        a, b = original-original.mean(), changed-changed.mean()
        correlation = np.fft.ifft2(np.fft.fft2(a)*np.conj(np.fft.fft2(b))).real
        correlation /= math.sqrt(float(np.sum(a*a)*np.sum(b*b)))
        # Exact translation equivalence would give a unit-magnitude correlation
        # peak. Use the independent FFT test for that mathematical property, not
        # an arbitrary similarity/beauty cutoff.
        self.assertLess(float(np.max(np.abs(correlation))), 1-1e-9)
        self.assertGreater(float(np.mean((original-changed)**2)), .005)
        manifest = json.loads((FIXTURES/'PRO-03/manifest.json').read_text())
        alternative = manifest['alternatives'][0]
        self.assertEqual(alternative['id'], 'worley-gated')
        self.assertEqual(manifest['previous'], alternative['previous'])
        self.assertEqual(manifest['previous_sha256'], alternative['previous_sha256'])
        self.assertTrue(alternative['previous_link']['shared_with_primary'])
        self.assertFalse(alternative['previous_link']['consumes_primary_output'])
        primary = json.loads((FIXTURES/'PRO-03/recipe.json').read_text())
        branch = json.loads((FIXTURES/'PRO-03/worley-recipe.json').read_text())
        self.assertEqual(primary['layers'][0]['path'], branch['layers'][0]['path'])
        self.assertNotEqual(primary, branch)


class CompositorContractTest(unittest.TestCase):
    def test_typed_3x3_actual_compositor_zero_and_partial_masks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pixels = np.array([
                [[221, 33, 44, 0], [30, 120, 200, 91], [15, 19, 24, 255]],
                [[10, 200, 40, 173], [190, 80, 20, 0], [90, 30, 170, 67]],
                [[25, 40, 50, 255], [210, 100, 80, 33], [70, 20, 140, 128]],
            ], dtype=np.uint8)
            Image.fromarray(pixels, 'RGBA').save(root/'source.png')
            mask = np.zeros((3, 3, 4), dtype=np.uint8)
            mask[..., 0] = 255
            mask[..., 3] = 255
            mask[0, 0, 0] = 0
            mask[0, 1, 0] = 128
            np.testing.assert_array_equal(mask[..., 1:3], np.full((3, 3, 2), 0, dtype=np.uint8))
            Image.fromarray(mask, 'RGBA').save(root/'mask.png')
            original = luma.load(root/'source.png')
            with Image.open(root/'mask.png') as mask_image:
                mask_codes = np.asarray(mask_image, dtype=np.uint8)
            coverage = (mask_codes[..., 0].astype(np.float64)/255) * (mask_codes[..., 3].astype(np.float64)/255)
            self.assertEqual(coverage[0, 0], 0)
            partial = 128/255
            self.assertAlmostEqual(float(coverage[0, 1]), partial, delta=1e-7)
            self.assertEqual(float(coverage[0, 2]), 1)
            source_sha = file_sha(root/'source.png')
            operations = [
                (procedural.sdf, procedural.SDF, {'primitives': [{'type': 'circle', 'center': [0, 0], 'radius': .6}],
                                      'fill_color': '#f2c14e80', 'background_color': '#00000000'}),
                (procedural.flow, procedural.FLOW, {'seed': 802, 'waves': 2, 'contours': 4,
                                        'pixel_samples': 2, 'background_color': '#12345680'}),
                (procedural.noise, procedural.NOISE, {'kind': 'worley', 'seed': 803,
                                          'stops': [[0, '#102a3300'], [1, '#f2c14e80']]}),
            ]
            for function, name, parameters in operations:
                with self.subTest(operation=name):
                    operation = {'op': name, 'version': 1, **parameters, 'mask': 'mask.png'}
                    recipe = {'version': 1, 'size': [3, 3], 'layers': [
                        {'type': 'image', 'path': 'source.png', 'operations': [operation]}]}
                    actual, events = luma.render(recipe, root, 'cpu')
                    changed = function(original, parameters, root)
                    result = np.zeros(original.shape, dtype=np.float64)
                    result[..., 3] = changed[..., 3]*coverage + original[..., 3]*(1-coverage)
                    premultiplied = (changed[..., :3]*changed[..., 3:4]*coverage[..., None] +
                                     original[..., :3]*original[..., 3:4]*(1-coverage[..., None]))
                    np.divide(premultiplied, result[..., 3:4], out=result[..., :3],
                              where=result[..., 3:4] > 0)
                    result[0, 0] = original[0, 0]
                    np.testing.assert_allclose(actual, result, rtol=0, atol=2e-5)
                    np.testing.assert_array_equal(actual[0, 0], original[0, 0])
                    expected_alpha = float(changed[0, 1, 3]*partial + original[0, 1, 3]*(1-partial))
                    self.assertAlmostEqual(float(actual[0, 1, 3]), expected_alpha, delta=2e-5)
                    self.assertEqual(events[0]['algorithm_version'], 1)
            self.assertEqual(file_sha(root/'source.png'), source_sha)

    def test_actual_exif6_flow_aa_pixel_orientation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pixels = np.array([[[210, 10, 30, 15], [10, 190, 20, 230]],
                               [[20, 30, 210, 97], [160, 40, 10, 0]],
                               [[11, 88, 130, 51], [240, 120, 30, 180]]], dtype=np.uint8)
            source = Image.fromarray(pixels, 'RGBA')
            exif = Image.Exif(); exif[274] = 6
            source.save(root/'oriented.png', exif=exif, icc_profile=luma.SRGB)
            source_sha = file_sha(root/'oriented.png')
            operation = {'op': procedural.FLOW, 'version': 1, 'seed': 802,
                         'waves': 2, 'frequency': 2, 'contours': 4, 'phase': .37,
                         'line_width': .07, 'softness': .12, 'pixel_samples': 2,
                         'background_color': '#12345600', 'line_color': '#f080c060'}
            recipe = {'version': 1, 'size': [3, 2], 'layers': [{
                'type': 'image', 'path': 'oriented.png', 'operations': [operation]}]}
            (root/'recipe.json').write_text(json.dumps(recipe))
            actual, events = luma.render(recipe, root, 'cpu')
            self.assertEqual(actual.shape, (2, 3, 4))
            expected = reference_flow_aa_rgba(3, 2, operation)
            np.testing.assert_allclose(actual, expected, rtol=0, atol=2e-5)
            # Selected independently calculated pixels pin orientation beyond a size check.
            np.testing.assert_allclose(actual[0, 0], expected[0, 0], rtol=0, atol=2e-6)
            np.testing.assert_allclose(actual[-1, -1], expected[-1, -1], rtol=0, atol=2e-6)
            result = run_cli(SCRIPTS, root/'recipe.json', root/'output.png')
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            self.assertEqual(json.loads(result.stdout)['size'], [3, 2])
            with Image.open(root/'output.png') as delivered:
                self.assertEqual(delivered.size, (3, 2))
            self.assertEqual(file_sha(root/'oriented.png'), source_sha)

    def test_pro02_parameter_and_actual_mask_edit(self):
        root = FIXTURES/'PRO-02'
        primary = json.loads((root/'recipe.json').read_text())
        edited = json.loads((root/'edit-recipe.json').read_text())
        self.assertEqual(primary['layers'][0]['operations'][0]['pixel_samples'], 4)
        operation = edited['layers'][0]['operations'][0]
        self.assertEqual(operation['pixel_samples'], 2)
        self.assertEqual(operation['phase'], .25)
        self.assertEqual(operation['mask'], 'edit-mask.png')
        self.assertEqual(edited['layers'][1]['path'], 'panel.png')
        actual, _ = luma.render(edited, root, 'cpu')
        unmasked = copy.deepcopy(edited)
        del unmasked['layers'][0]['operations'][0]['mask']
        changed, _ = luma.render(unmasked, root, 'cpu')
        original = luma.load(root/'input.png')
        coverage = luma.coverage('edit-mask.png', root, [384, 256]).astype(np.float64)
        # These authored regions are outside the separate panel, so the exact
        # premultiplied operation-mask formula is directly observable.
        zero_box = (slice(218, 248), slice(332, 372))
        partial_box = (slice(24, 48), slice(190, 238))
        np.testing.assert_array_equal(coverage[zero_box], np.zeros((30, 40)))
        partial = 128/255
        np.testing.assert_allclose(coverage[partial_box], np.full((24, 48), partial), rtol=0, atol=2e-6)
        np.testing.assert_array_equal(actual[zero_box], original[zero_box])
        m = partial
        changed_partial = changed[partial_box]
        original_partial = original[partial_box]
        expected_alpha = changed_partial[..., 3]*m + original_partial[..., 3]*(1-m)
        expected_premultiplied = (changed_partial[..., :3]*changed_partial[..., 3:4]*m +
                                  original_partial[..., :3]*original_partial[..., 3:4]*(1-m))
        expected_rgb = np.zeros_like(expected_premultiplied)
        np.divide(expected_premultiplied, expected_alpha[..., None], out=expected_rgb,
                  where=expected_alpha[..., None] > 0)
        np.testing.assert_allclose(actual[partial_box][..., :3], expected_rgb, rtol=0, atol=2e-5)
        np.testing.assert_allclose(actual[partial_box][..., 3], expected_alpha, rtol=0, atol=2e-5)


class ValidationTest(unittest.TestCase):
    def setUp(self):
        self.data = np.zeros((3, 5, 4), dtype=np.float32)

    def invalid_cases(self):
        primitive = {'type': 'circle', 'center': [0, 0], 'radius': .5}
        sdf_cases = []
        def sdf(label, **changes):
            operation = {'primitives': [copy.deepcopy(primitive)], **changes}
            sdf_cases.append((label, operation))
        for value in (None, [], {}, [primitive]*17, [None]):
            sdf('primitives', primitives=value)
        for value in (0, -1, 4.01, True, float('nan'), float('inf'), '0.5', None):
            bad = copy.deepcopy(primitive); bad['radius'] = value
            sdf('radius', primitives=[bad])
        for value in (None, [0], [0, 0, 0], [True, 0], [float('nan'), 0], [float('inf'), 0], '0,0'):
            bad = copy.deepcopy(primitive); bad['center'] = value
            sdf('center', primitives=[bad])
        for value in ([0, 1], [-1, 1], [1, 4.1], [True, 1], [1, float('nan')], None):
            bad = {'type': 'box', 'center': [0, 0], 'half_size': value}
            sdf('half-size', primitives=[bad])
        for value in (-361, 361, True, float('nan'), float('inf'), '30'):
            bad = {'type': 'box', 'center': [0, 0], 'half_size': [1, 1], 'angle': value}
            sdf('angle', primitives=[bad])
        sdf('primitive-type', primitives=[{'type': 'triangle', 'center': [0, 0]}])
        sdf('missing-type', primitives=[{'center': [0, 0]}])
        for value in ('union ', 'smoothUnion', True, None, 1): sdf('combine', combine=value)
        for value in (0, -.1, .00001, .5001, True, float('nan'), float('inf'), '.1'):
            sdf('smoothness', combine='smooth_union', smoothness=value)
        for value in (.2, 4.1, True, float('nan'), float('inf')): sdf('aa', antialias=value)
        for value in (-1, 64.1, True, float('nan'), float('inf')): sdf('edge', edge_width=value)
        for value in (-1, .1, 256.1, True, float('nan'), float('inf')): sdf('spacing', band_spacing=value)
        for value in (0, .049, 16.1, True, float('nan'), float('inf')): sdf('band-width', band_width=value)
        for value in (-1, 1.1, True, float('nan'), float('inf')): sdf('band-opacity', band_opacity=value)
        for value in ('', '#12345', None, 3, [], True): sdf('color', fill_color=value)

        flow_cases = []
        for key, values in (
            ('waves', (0, 9, 1.0, True, float('nan'), float('inf'), '5')),
            ('frequency', (0, 17, 1.0, True, float('nan'), float('inf'))),
            ('contours', (0, 129, 1.0, True, float('nan'), float('inf'))),
            ('phase', (-.1, 1.1, True, float('nan'), float('inf'), '.6')),
            ('line_width', (0, .0049, .501, True, float('nan'), float('inf'))),
            ('softness', (0, .0009, .501, True, float('nan'), float('inf'))),
            ('pixel_samples', (0, -1, 3, 16, 1.0, True, False, float('nan'), float('inf'), '4', None)),
            ('seed', (-1, 2**32, 1.0, True, float('nan'), float('inf'), '3')),
        ):
            for value in values: flow_cases.append((key, {key: value}))
        for value in ('', '#12345', None, 3, [], True): flow_cases.append(('color', {'line_color': value}))

        noise_cases = []
        for key, values in (
            ('kind', ('FBM', 'simplex', True, None, 1)),
            ('scale', (0, .24, 128.1, True, float('nan'), float('inf'), '8')),
            ('octaves', (0, 7, 1.0, True, float('nan'), float('inf'))),
            ('lacunarity', (1.49, 3.01, True, float('nan'), float('inf'))),
            ('gain', (.099, .901, True, float('nan'), float('inf'))),
            ('contrast', (-.1, 4.1, True, float('nan'), float('inf'))),
            ('alpha_threshold', (-.1, 1.1, True, float('nan'), float('inf'), '.5')),
            ('alpha_softness', (0, .00009, 1.01, True, float('nan'), float('inf'))),
            ('seed', (-1, 2**32, 1.0, True, float('nan'), float('inf'))),
        ):
            for value in values: noise_cases.append((key, {key: value}))
        stop = [0, '#000000ff']
        for stops in (None, [], [stop], [stop]*9,
                      [[0, '#000000ff'], [0, '#ffffffff']],
                      [[.8, '#000000ff'], [.2, '#ffffffff']],
                      [[-.1, '#000000ff'], [1, '#ffffffff']],
                      [[0, '#000000ff'], [1.1, '#ffffffff']],
                      [[0, '#000000ff'], [True, '#ffffffff']],
                      [[0, '#000000ff'], [float('nan'), '#ffffffff']],
                      [[0, '#12345'], [1, '#ffffffff']],
                      [[0], [1, '#ffffffff']], [[0, '#000000ff'], None],
                      {'0': '#000000ff', '1': '#ffffffff'}):
            noise_cases.append(('stops', {'stops': stops}))
        return sdf_cases, flow_cases, noise_cases

    def test_every_invalid_parameter_rejected_before_field_allocation(self):
        sdf_cases, flow_cases, noise_cases = self.invalid_cases()
        for cases, function in ((sdf_cases, procedural.sdf), (flow_cases, procedural.flow),
                                (noise_cases, procedural.noise)):
            for label, operation in cases:
                with self.subTest(function=function.__name__, label=label, operation=operation):
                    with self.assertRaises(ValueError):
                        function(self.data, operation, None)
        # Explicit allocation guard for the major bounded-iteration validators.
        for function, operation in (
            (procedural.sdf, sdf_cases[4][1]),
            (procedural.flow, {'waves': 9}),
            (procedural.noise, {'stops': [[0, '#000000ff'], [0, '#ffffffff']]}),
            (procedural.noise, {'kind': 'worley', 'alpha_softness': 0}),
        ):
            with mock.patch.object(procedural.common, 'pixel_area_centers',
                                   side_effect=AssertionError('field allocated before validation')):
                with self.assertRaises(ValueError):
                    function(self.data, operation, None)
        # Subpixel allocation cannot begin until the bounded integer enum passes.
        for value in (0, 3, 16, True, 1.0, float('nan'), float('inf')):
            with self.subTest(pixel_samples_allocation=value):
                with mock.patch.object(procedural.np, 'arange',
                                       side_effect=AssertionError('subpixel grid allocated before validation')):
                    with self.assertRaises(ValueError):
                        procedural.flow(self.data, {'pixel_samples': value}, None)
        # Null threshold disables only the gate, not alpha_softness validation.
        with self.assertRaises(ValueError):
            procedural.noise(self.data, {'alpha_threshold': None, 'alpha_softness': 0}, None)
        # Valid non-endpoint stops and retained/validated Worley octave domains work.
        valid = procedural.noise(self.data, {'kind': 'worley', 'octaves': 6,
            'stops': [[.25, '#102a33ff'], [.75, '#f2c14eff']]}, None)
        self.assertEqual(valid.shape, self.data.shape)
        for name in OPERATION_IDS:
            for version in (0, 2, True, 1.0, None):
                with self.assertRaises(ValueError):
                    registry.validate({'op': name, 'version': version})

    def test_image_validation_and_registry_metadata(self):
        bad = [np.zeros((0, 3, 4), np.float32), np.zeros((3, 0, 4), np.float32),
               np.zeros((3, 5, 4), np.float64), np.zeros((3, 5, 3), np.float32)]
        nonfinite = self.data.copy(); nonfinite[0, 0, 0] = np.nan
        bad.append(nonfinite)
        for image in bad:
            for function, operation in ((procedural.sdf, {'primitives': [{'type': 'circle', 'center': [0, 0], 'radius': .5}]}),
                                        (procedural.flow, {}), (procedural.noise, {})):
                with self.assertRaises(ValueError): function(image, operation, None)
        records = registry.records()
        self.assertLessEqual(set(OPERATION_IDS), set(records))
        for name in OPERATION_IDS:
            record = records[name]
            self.assertEqual(record['algorithm_version'], 1)
            self.assertEqual(record['family'], 'procedural')
            self.assertEqual(record['module'], 'procedural.py')
            self.assertEqual(record['alpha_behavior'], 'synthesize')
            self.assertEqual(record['dependencies'], ['Pillow>=10.1', 'numpy>=1.24'])
            self.assertEqual(record['cpu_tolerance'], {'rtol': 0, 'atol': .00002, 'png_code_max': 1})
            self.assertIn('no flagship WGSL path', record['backend_status'])
        self.assertEqual(records[procedural.SDF]['determinism'], 'none')
        self.assertEqual(records[procedural.FLOW]['determinism'], 'hash2')
        self.assertEqual(records[procedural.NOISE]['determinism'], 'hash2')
        self.assertEqual(records[procedural.FLOW]['parameters']['pixel_samples'],
                         {'type': 'integer', 'default': 1, 'enum': [1, 2, 4, 8],
                          'units': 'regular subpixel samples per pixel axis; 1 preserves canonical area-center rendering'})

    def test_cli_invalid_exit_two_no_output_and_source_unchanged(self):
        valid = json.loads((FIXTURES/'PRO-01/recipe.json').read_text())
        cases = [
            ('nan-radius', {'radius': float('nan')}),
            ('infinite-radius', {'radius': float('inf')}),
            ('zero-radius', {'radius': 0}),
            ('bool-radius', {'radius': True}),
            ('negative-radius', {'radius': -.5}),
            ('unknown-primitive', {'type': 'triangle', 'center': [0, 0], 'radius': .5}),
            ('bad-center', {'type': 'circle', 'center': [float('inf'), 0], 'radius': .5}),
        ]
        source_sha = file_sha(FIXTURES/'PRO-01/input.png')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for label, replacement in cases:
                with self.subTest(label=label):
                    recipe = copy.deepcopy(valid)
                    for layer in recipe['layers']:
                        layer['path'] = str(FIXTURES/'PRO-01'/layer['path'])
                    primitive = copy.deepcopy(recipe['layers'][0]['operations'][0]['primitives'][0])
                    primitive.update(replacement)
                    recipe['layers'][0]['operations'][0]['primitives'] = [primitive]
                    path = root/f'{label}.json'
                    path.write_text(json.dumps(recipe))
                    output = root/f'{label}.png'
                    result = run_cli(SCRIPTS, path, output)
                    self.assertEqual(result.returncode, 2, result.stdout+result.stderr)
                    self.assertFalse(output.exists())
                    self.assertIn('luma:', result.stderr)
            self.assertEqual(file_sha(FIXTURES/'PRO-01/input.png'), source_sha)

    def test_pixel_samples_cli_validation_no_output_or_stdout(self):
        valid = json.loads((FIXTURES/'PRO-02/recipe.json').read_text())
        source_paths = [FIXTURES/'PRO-02/input.png', FIXTURES/'PRO-02/panel.png']
        source_hashes = [file_sha(path) for path in source_paths]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for index, value in enumerate((0, 3, 16, 1.0, True, float('nan'), float('inf'), '4', None)):
                with self.subTest(pixel_samples_cli=value):
                    recipe = copy.deepcopy(valid)
                    recipe['layers'][0]['path'] = str(source_paths[0])
                    recipe['layers'][1]['path'] = str(source_paths[1])
                    recipe['layers'][0]['operations'][0]['pixel_samples'] = value
                    path = root/f'invalid-{index}.json'
                    path.write_text(json.dumps(recipe))
                    output = root/f'invalid-{index}.png'
                    result = run_cli(SCRIPTS, path, output)
                    self.assertEqual(result.returncode, 2, result.stdout+result.stderr)
                    self.assertEqual(result.stdout, '')
                    self.assertIn('invalid pixel_samples', result.stderr)
                    self.assertFalse(output.exists())
            self.assertEqual([file_sha(path) for path in source_paths], source_hashes)


class RenderIntegrationTest(unittest.TestCase):
    def assert_png(self, path, size, sha=None):
        with Image.open(path) as image:
            self.assertEqual(image.size, tuple(size))
            self.assertEqual(image.format, 'PNG')
            self.assertEqual(image.info.get('icc_profile'), luma.SRGB)
        if sha is not None:
            self.assertEqual(file_sha(path), sha)

    def test_all_primary_manifests_real_outputs_stages_and_sequential_events(self):
        self.assertEqual(sorted(path.name for path in FIXTURES.iterdir() if path.is_dir()),
                         ['PRO-01', 'PRO-02', 'PRO-03'])
        for fixture in sorted(path for path in FIXTURES.iterdir() if path.is_dir()):
            with self.subTest(fixture=fixture.name):
                manifest = json.loads((fixture/'manifest.json').read_text())
                self.assertEqual(manifest['family'], 'procedural')
                self.assertEqual(manifest['origin']['kind'], 'original-procedural')
                self.assertEqual(manifest['origin']['source_url'], None)
                self.assertEqual(manifest['license_permission']['spdx'], 'CC0-1.0')
                self.assertEqual(manifest['seed'], {'PRO-01': 801, 'PRO-02': 802, 'PRO-03': 803}[fixture.name])
                self.assertEqual(manifest['generator']['sha256'], file_sha(FIXTURES/'generate.py'))
                self.assertEqual(manifest['runtime']['python'], platform.python_version())
                self.assertEqual(manifest['runtime']['pillow'], PIL.__version__)
                self.assertEqual(manifest['runtime']['numpy'], np.__version__)
                for name, expected in manifest['source_sha256'].items():
                    self.assertEqual(file_sha(fixture/name), expected)
                self.assertEqual(file_sha(fixture/'previous.png'), manifest['previous_sha256'])
                self.assert_png(fixture/'output.png', manifest['expected']['size'], manifest['expected']['sha256'])
                self.assert_png(fixture/'previous.png', manifest['expected']['size'])
                self.assertTrue((fixture/manifest['evidence']['contact_sheet']).is_file())
                for crop in manifest['evidence']['native_crops']:
                    self.assertTrue((fixture/crop).is_file())
                events = json.loads((fixture/'render-events.json').read_text())
                self.assertEqual([event['sequence'] for event in events], list(range(1, len(events)+1)))
                self.assertEqual(events[0]['output'], 'previous.png')
                self.assertEqual(events[0]['result']['events'], [])
                for event in events:
                    self.assertEqual(event['stdout_newlines'], 1)
                    self.assertEqual(event['result']['size'], event['delivery_dimensions'])
                    self.assertTrue((fixture/event['recipe']).is_file())
                    self.assert_png(fixture/event['output'], event['delivery_dimensions'], event['output_sha256'])
                    for operation_event in event['result']['events']:
                        self.assertEqual(operation_event['backend'], 'cpu')
                        self.assertNotIn('gpu_ms', operation_event)
                        self.assertNotIn('adapter', operation_event)
                if fixture.name == 'PRO-01':
                    repeat = fixture/'review/repeat-output.png'
                    # Repeated byte identity is tested below without polluting delivery files.
                    self.assertFalse(repeat.exists())
                if fixture.name == 'PRO-02':
                    self.assert_png(fixture/'pre.png', [384, 256])
                    self.assert_png(fixture/'phase-zero.png', [384, 256])
                    self.assertNotEqual(file_sha(fixture/'phase-zero.png'), file_sha(fixture/'output.png'))
                    recipe = json.loads((fixture/'recipe.json').read_text())
                    self.assertEqual(len(recipe['layers']), 2)
                    self.assertEqual(recipe['layers'][0]['operations'][0]['pixel_samples'], 4)
                    self.assertEqual(recipe['layers'][0]['operations'][0]['seed'], 802)
                    self.assertEqual(recipe['layers'][0]['operations'][0]['contours'], 28)
                    self.assertEqual(recipe['layers'][1]['path'], 'panel.png')
                    self.assertNotIn('operations', recipe['layers'][1])
                    canonical = json.loads((fixture/'canonical-recipe.json').read_text())
                    self.assertNotIn('pixel_samples', canonical['layers'][0]['operations'][0])
                    self.assertEqual(file_sha(fixture/'canonical-output.png'), CANONICAL_PRO02_SHA256)
                    self.assert_png(fixture/'canonical-output.png', [384, 256], CANONICAL_PRO02_SHA256)
                    samples8 = json.loads((fixture/'samples-8-recipe.json').read_text())
                    self.assertEqual(samples8['layers'][0]['operations'][0]['pixel_samples'], 8)
                    self.assert_png(fixture/'samples-8.png', [384, 256])
                    pre = json.loads((fixture/'pre-recipe.json').read_text())
                    self.assertEqual(pre['layers'][0]['operations'][0]['pixel_samples'], 4)
                    comparison = json.loads((fixture/'aa-comparison.json').read_text())
                    self.assertEqual(comparison['algorithm_version'], 1)
                    self.assertEqual(comparison['selected_pixel_samples'], 4)
                    self.assertEqual(comparison['canonical_compatibility_sha256'], CANONICAL_PRO02_SHA256)
                    self.assertEqual(comparison['field_evaluation_multipliers'], {'1': 1, '2': 4, '4': 16, '8': 64})
                    self.assertTrue(comparison['canonical_field_unchanged'])
                    self.assertTrue(comparison['premultiplied_linear_average'])
                    self.assertEqual([control['pixel_samples'] for control in comparison['controls']], [1, 4, 8])
                    for control in comparison['controls']:
                        self.assertGreater(control['cpu_ms'], 0)
                        self.assertEqual(file_sha(fixture/control['output']), control['output_sha256'])
                    memory = comparison['memory']
                    self.assertEqual(memory['max_lattice_points_per_subsample_evaluation'],
                                     procedural.FLOW_AA_MAX_WORK_PIXELS)
                    self.assertEqual(memory['bytes_per_float64_scalar_buffer'],
                                     procedural.FLOW_AA_MAX_WORK_PIXELS*8)
                    self.assertEqual(memory['bytes_per_float64_tile_rgba_accumulator'],
                                     procedural.FLOW_AA_MAX_WORK_PIXELS*4*8)
                    self.assertFalse(memory['full_layer_subsample_grid_allocated'])
                    extreme = comparison['extreme_measurement']
                    self.assertEqual(extreme['size'], [32, 32])
                    self.assertEqual(extreme['parameters']['waves'], 8)
                    self.assertEqual(extreme['parameters']['frequency'], 16)
                    self.assertEqual(extreme['parameters']['contours'], 128)
                    self.assertGreater(extreme['max_abs_difference'], .001)
                    self.assertGreater(extreme['pixels_with_difference_above_one_encoded_code'], 0)
                    self.assertIn('not guaranteed', extreme['interpretation'])
                if fixture.name == 'PRO-03':
                    alternative = manifest['alternatives'][0]
                    self.assert_png(fixture/alternative['output'], alternative['expected']['size'],
                                    alternative['expected']['sha256'])
                    self.assertEqual(events[-1]['backend_requested'], 'gpu')
                    fallback = events[-1]['result']['events'][0]
                    self.assertEqual(fallback['backend'], 'cpu')
                    self.assertEqual(fallback['reason'], 'unsupported GPU operation or format')
                    self.assertEqual(events[-1]['output_sha256'], alternative['expected']['sha256'])
                    self.assertFalse(manifest['evidence']['gpu_shader_execution'])
                    self.assertFalse(manifest['evidence']['gpu_parity_claim'])

    def test_repeat_cpu_byte_identity_source_and_installed_both_branches(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            installed_scripts = root/'installed/scripts'
            shutil.copytree(SCRIPTS, installed_scripts)
            # Repeat PRO-01 twice through the source CLI at native dimensions.
            pro01_outputs = []
            for index in range(2):
                output = root/f'pro01-repeat-{index}.png'
                result = run_cli(SCRIPTS, FIXTURES/'PRO-01/recipe.json', output)
                self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
                self.assertEqual(result.stdout.count('\n'), 1)
                result_json = json.loads(result.stdout)
                self.assertEqual(result_json['size'], [256, 256])
                self.assertEqual(result_json['events'][0]['reason'], 'CPU requested')
                self.assert_png(output, [256, 256])
                pro01_outputs.append(output.read_bytes())
            self.assertEqual(pro01_outputs[0], pro01_outputs[1])
            self.assertEqual(pro01_outputs[0], (FIXTURES/'PRO-01/output.png').read_bytes())

            # Repeat the opt-in AA4 compound recipe twice on source and once on
            # an installed copy, then prove existing outputs are never replaced.
            flow_paths = [FIXTURES/'PRO-02/input.png', FIXTURES/'PRO-02/panel.png']
            flow_hashes = [file_sha(path) for path in flow_paths]
            flow_outputs = []
            for index in range(2):
                output = root/f'flow-aa4-{index}.png'
                result = run_cli(SCRIPTS, FIXTURES/'PRO-02/recipe.json', output)
                self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
                self.assertEqual(result.stdout.count('\n'), 1)
                self.assert_png(output, [384, 256])
                flow_outputs.append(output)
            self.assertEqual(flow_outputs[0].read_bytes(), flow_outputs[1].read_bytes())
            self.assertEqual(flow_outputs[0].read_bytes(), (FIXTURES/'PRO-02/output.png').read_bytes())
            flow_fixture = root/'installed-flow-fixture'
            shutil.copytree(FIXTURES/'PRO-02', flow_fixture)
            installed_flow = root/'installed-flow.png'
            result = run_cli(installed_scripts, flow_fixture/'recipe.json', installed_flow)
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            self.assertEqual(installed_flow.read_bytes(), flow_outputs[0].read_bytes())
            before_no_overwrite = flow_outputs[0].read_bytes()
            result = run_cli(installed_scripts, flow_fixture/'recipe.json', flow_outputs[0])
            self.assertEqual(result.returncode, 2, result.stdout+result.stderr)
            self.assertEqual(result.stdout, '')
            self.assertEqual(flow_outputs[0].read_bytes(), before_no_overwrite)
            self.assertEqual([file_sha(path) for path in flow_paths], flow_hashes)

            # Render each independent PRO-03 branch once through source and once
            # through an actual copied installation; no output feeds the other.
            for recipe_name, output_name in (('recipe.json', 'output.png'),
                                             ('worley-recipe.json', 'worley-output.png')):
                branch_bytes = []
                for scripts in (SCRIPTS, installed_scripts):
                    fixture_copy = root/('source-fixture' if scripts == SCRIPTS else 'installed-fixture')
                    if not fixture_copy.exists():
                        shutil.copytree(FIXTURES/'PRO-03', fixture_copy)
                    output = root/f'{fixture_copy.name}-{output_name}'
                    result = run_cli(scripts, fixture_copy/recipe_name, output)
                    self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
                    self.assertEqual(result.stdout.count('\n'), 1)
                    event = json.loads(result.stdout)['events'][0]
                    self.assertEqual(event['backend'], 'cpu')
                    self.assertEqual(event['reason'], 'CPU requested')
                    self.assertEqual(event['algorithm_version'], 1)
                    self.assert_png(output, [320, 320])
                    branch_bytes.append(output.read_bytes())
                self.assertEqual(branch_bytes[0], branch_bytes[1])
                self.assertEqual(branch_bytes[0], (FIXTURES/'PRO-03'/output_name).read_bytes())

    def test_backend_gpu_fallback_and_exif_oriented_dimensions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root/'fallback.png'
            result = run_cli(SCRIPTS, FIXTURES/'PRO-03/worley-recipe.json', output, 'gpu')
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            payload = json.loads(result.stdout)
            event = payload['events'][0]
            self.assertEqual(event['backend'], 'cpu')
            self.assertEqual(event['reason'], 'unsupported GPU operation or format')
            self.assertNotIn('gpu_ms', event)
            self.assertNotIn('adapter', event)
            self.assertTrue(output.read_bytes() == (FIXTURES/'PRO-03/worley-output.png').read_bytes())

            # A 2x3 EXIF-rotated source establishes a real 3x2 oriented canvas.
            source = Image.new('RGBA', (2, 3), (181, 33, 91, 73))
            exif = Image.Exif(); exif[274] = 6
            source.save(root/'oriented.png', exif=exif, icc_profile=luma.SRGB)
            source_sha = file_sha(root/'oriented.png')
            recipe = {'version': 1, 'size': [3, 2], 'layers': [{
                'type': 'image', 'path': 'oriented.png',
                'operations': [{'op': procedural.FLOW, 'seed': 802, 'phase': .6}],
            }]}
            (root/'oriented-recipe.json').write_text(json.dumps(recipe))
            result = run_cli(SCRIPTS, root/'oriented-recipe.json', root/'oriented-output.png')
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            self.assertEqual(json.loads(result.stdout)['size'], [3, 2])
            self.assert_png(root/'oriented-output.png', [3, 2])
            loaded, events = luma.render(recipe, root, 'cpu')
            self.assertEqual(loaded.shape, (2, 3, 4))
            self.assertEqual(file_sha(root/'oriented.png'), source_sha)


if __name__ == '__main__':
    unittest.main()
