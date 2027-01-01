#!/usr/bin/env python3
# CC0-1.0 dedication: HelixSkills contributors waive all copyright and related rights in these original fixtures, to the extent permitted by law.
"""Generate original PRO-01/02/03 assets, real renders and numeric controls."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import platform
import subprocess
import sys

import numpy as np
import PIL
from PIL import Image, ImageDraw, ImageOps

HERE = Path(__file__).resolve().parent
SKILL = HERE.parents[2]
SCRIPTS = SKILL / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import luma
from flagship import procedural as procedural_module

CREATOR = 'HelixSkills contributors'
SEEDS = {'PRO-01': 801, 'PRO-02': 802, 'PRO-03': 803}
SIZES = {'PRO-01': [256, 256], 'PRO-02': [384, 256], 'PRO-03': [320, 320]}
TITLES = {
    'PRO-01': 'Analytic SDF badge and isocontours',
    'PRO-02': 'Seeded stream-function contour plate',
    'PRO-03': 'Independent fBm and Worley material branches',
}
LIMITATION = (
    'CPU analytic v1 only. The finite crop is not claimed seamless, temporally coherent, '
    'GLSL/WGSL-compatible or connected to a live editor. Current --backend gpu requests '
    'return the real CPU result and record unsupported GPU operation or format; no flagship '
    'shader execution or parity is claimed.'
)


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def operation(name, **parameters):
    return {'op': name, 'version': 1, **parameters}


def recipe(size, layers):
    return {'version': 1, 'size': size, 'layers': layers}


def layer(path, operations=None):
    value = {'type': 'image', 'path': path}
    if operations is not None:
        value['operations'] = operations
    return value


def render(root, recipe_name, output_name, backend='cpu'):
    destination = root / output_name
    if destination.exists():
        destination.unlink()
    # Literal current CLI ordering: recipe, output, --backend mode.
    command = [sys.executable, '-B', str(SCRIPTS / 'luma.py'), 'render',
               str(root / recipe_name), str(destination), '--backend', backend]
    completed = subprocess.run(command, check=True, text=True, capture_output=True)
    if completed.stdout.count('\n') != 1:
        raise AssertionError('render must emit exactly one JSON line')
    result = json.loads(completed.stdout)
    with Image.open(destination) as image:
        if image.size != tuple(result['size']) or image.info.get('icc_profile') != luma.SRGB:
            raise AssertionError('native dimensions or sRGB ICC mismatch')
        image.getbbox()
    return {
        'sequence': 0,
        'recipe': recipe_name,
        'output': output_name,
        'backend_requested': backend,
        'command': command,
        'delivery_dimensions': result['size'],
        'result': result,
        'stdout_newlines': completed.stdout.count('\n'),
        'stderr': completed.stderr,
        'output_sha256': sha256(destination),
    }


def write_render(root, recipe_name, spec, output_name, backend='cpu'):
    save_json(root / recipe_name, spec)
    return render(root, recipe_name, output_name, backend)


def finalize_events(root, events):
    for sequence, event in enumerate(events, 1):
        event['sequence'] = sequence
    save_json(root / 'render-events.json', events)
    return events


def display(path, backing=(25, 31, 35)):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert('RGBA')
    background = Image.new('RGBA', image.size, (*backing, 255))
    return Image.alpha_composite(background, image).convert('RGB')


def backing_images(root, names=('black', 'gray')):
    colors = {'black': (0, 0, 0), 'gray': (154, 160, 165)}
    paths = []
    for name in names:
        path = Path(f'review/backing-{name}.png')
        target = root / path
        target.parent.mkdir(exist_ok=True)
        display(root / 'output.png', colors[name]).save(target)
        paths.append(str(path))
    return paths


def contact_sheet(root, entries):
    tiles = []
    for label, filename in entries:
        image = display(root / filename)
        tile = Image.new('RGB', (image.width + 20, image.height + 48), (12, 18, 22))
        tile.paste(image, (10, 34))
        ImageDraw.Draw(tile).text((9, 10), label, fill=(233, 237, 234))
        tiles.append(tile)
    columns = 2
    width = max(tile.width for tile in tiles)
    height = max(tile.height for tile in tiles)
    sheet = Image.new('RGB', (columns * width, math.ceil(len(tiles) / columns) * height),
                      (12, 18, 22))
    for index, tile in enumerate(tiles):
        sheet.paste(tile, ((index % columns) * width, (index // columns) * height))
    target = root / 'review/contact-sheet.png'
    target.parent.mkdir(exist_ok=True)
    sheet.save(target)


def crop_pair(root, left, right, box, output, scale=3, labels=('previous', 'result')):
    images = [display(root / filename).crop(tuple(box)) for filename in (left, right)]
    images = [image.resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST)
              for image in images]
    result = Image.new('RGB', (sum(image.width for image in images) + 16,
                               max(image.height for image in images) + 48), (12, 18, 22))
    draw = ImageDraw.Draw(result)
    for index, (label, image) in enumerate(zip(labels, images)):
        x = index * (image.width + 16)
        result.paste(image, (x, 34))
        draw.text((x + 5, 10), f'{label} | native crop {box} then {scale}x nearest',
                  fill=(233, 237, 234))
    target = root / output
    target.parent.mkdir(exist_ok=True)
    result.save(target)


def canvas(root):
    width, height = SIZES[root.name]
    # The only authored source is a shape canvas. No source RGB participates in
    # any procedural result; previous is still rendered through the real CLI.
    image = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    image.save(root / 'input.png', icc_profile=luma.SRGB)


def independent_hash(ix, iy, seed):
    """Independent scalar uint32 reference for frozen field controls."""
    mask = 2**32 - 1
    h = (((int(ix) & mask) * 0x1f123bb5) ^ ((int(iy) & mask) * 0x5f356495) ^ seed) & mask
    h ^= h >> 16
    h = h * 0x7feb352d & mask
    h ^= h >> 15
    h = h * 0x846ca68b & mask
    h ^= h >> 16
    return (h >> 8) / 16777216


def independent_value_noise(x, y, seed):
    x0, y0 = math.floor(x), math.floor(y)
    tx, ty = x-x0, y-y0
    tx, ty = tx*tx*(3-2*tx), ty*ty*(3-2*ty)
    values = [independent_hash(x0+dx, y0+dy, seed)
              for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1))]
    top = values[0] + (values[1]-values[0])*tx
    bottom = values[2] + (values[3]-values[2])*tx
    return top + (bottom-top)*ty


def independent_fbm(x, y, seed, octaves=4, lacunarity=2, gain=.5):
    total, weights = 0.0, 0.0
    for index in range(octaves):
        amplitude = gain**index
        total += amplitude * independent_value_noise(
            x*lacunarity**index, y*lacunarity**index,
            (seed + index*0x9e3779b9) & (2**32-1))
        weights += amplitude
    return total / weights


def independent_worley(x, y, seed):
    x0, y0 = math.floor(x), math.floor(y)
    best = float('inf')
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            ix, iy = x0+dx, y0+dy
            jx = independent_hash(ix, iy, seed ^ 0x9e3779b9)
            jy = independent_hash(ix, iy, seed ^ 0x85ebca6b)
            distance = math.hypot(x-(ix+jx), y-(iy+jy))
            if distance < best:
                best = distance
    return min(1, best / math.sqrt(2))


def independent_field_controls():
    width = height = 320
    m = 320
    points = [(x, y) for y in (0, 31, 127, 255, 319) for x in (0, 47, 159, 255, 319)]
    coordinates = [((x+.5)/m*8, (y+.5)/m*8) for x, y in points]
    controls = {'coordinates': {'pixel_xy': points, 'lattice_xy': coordinates}}
    for kind in ('fbm', 'worley'):
        reference = independent_fbm if kind == 'fbm' else independent_worley
        values = [reference(x, y, 803, octaves=6) if kind == 'fbm' else reference(x, y, 803)
                  for x, y in coordinates]
        bins = [0]*10
        for x in range(width):
            for y in range(height):
                u, v = (x+.5)/m*8, (y+.5)/m*8
                value = reference(u, v, 803, octaves=6) if kind == 'fbm' else reference(u, v, 803)
                bins[min(9, int(value*10))] += 1
        controls[kind] = {
            'seed': 803,
            'sample_values': values,
            'histogram_edges': [i/10 for i in range(11)],
            'histogram_counts': bins,
            'reference': 'independent scalar equations in generate.py; vectorized independent test reference recomputes full histograms',
        }
    return controls


def pro01(root):
    canvas(root)
    sdf = operation(
        'flagship.procedural.sdf',
        primitives=[
            {'type': 'circle', 'center': [-.10, -.04], 'radius': .34},
            {'type': 'box', 'center': [.14, .04], 'half_size': [.25, .18], 'angle': 32},
        ],
        combine='smooth_union', smoothness=.12,
        fill_color='#f2c14eff', background_color='#102a3300',
        edge_color='#102a33ff', edge_width=2.25, antialias=1.25,
        band_color='#f7e8b0ff', band_spacing=36, band_width=.6, band_opacity=.28,
    )
    previous_spec = recipe(SIZES['PRO-01'], [layer('input.png')])
    primary_spec = recipe(SIZES['PRO-01'], [layer('input.png', [sdf])])
    events = [
        write_render(root, 'previous-recipe.json', previous_spec, 'previous.png'),
        write_render(root, 'recipe.json', primary_spec, 'output.png'),
    ]
    finalize_events(root, events)
    backings = backing_images(root)
    contact_sheet(root, [
        ('source / transparent 256x256 shape canvas', 'input.png'),
        ('previous / actual no-op source render', 'previous.png'),
        ('result / smooth union + bands + dark outline', 'output.png'),
        ('result / neutral delivery review backing', 'review/backing-gray.png'),
    ])
    crops = {
        'review/critical-union.png': [53, 50, 207, 204],
        'review/critical-antialias.png': [20, 20, 103, 103],
    }
    crop_pair(root, 'previous.png', 'output.png', crops['review/critical-union.png'],
              'review/critical-union.png', 2)
    crop_pair(root, 'output.png', 'review/backing-gray.png', crops['review/critical-antialias.png'],
              'review/critical-antialias.png', 3, labels=('transparent output', 'gray backing'))
    save_json(root / 'analytic-samples.json', {
        'convention': 'p=((x+0.5-W/2)/m,(y+0.5-H/2)/m), top-left and Y down',
        'size': SIZES['PRO-01'], 'seed_recorded_not_consumed': 801,
        'samples': [
            {'pixel_xy': [0, 0], 'area_center': [.5, .5], 'p': [-127.5/256, -127.5/256]},
            {'pixel_xy': [128, 128], 'area_center': [128.5, 128.5], 'p': [.5/256, .5/256]},
            {'pixel_xy': [255, 0], 'area_center': [255.5, .5], 'p': [127.5/256, -127.5/256]},
        ],
        'note': 'Signed primitive distances are independently asserted in tests; these coordinates detect row/column and origin swaps.',
    })
    return {
        'alternatives': [], 'numeric': [
            'independent-circle-box-and-list-order-scalars-2e-6',
            'top-left-area-center-glyph-and-asymmetric-grid',
            'five-antialias-samples-monotonic-and-extreme-alpha-exact',
            'partial-source-alpha-and-band-stage-composition',
            'byte-identical-repeat-and-input-immutability',
        ],
        'visual': [
            'smooth circle/rotated-box union has no unintended cusp',
            'top-left normalized center, even dark outline and subordinate deterministic bands',
            'transparent antialias edge is clean on both black and light-gray backings',
        ],
        'crop_boxes': crops,
        'extra_evidence': {'backings': backings, 'analytic_samples': 'analytic-samples.json'},
    }


def pro02(root):
    canvas(root)
    flow = operation('flagship.procedural.flow', seed=802, waves=5, frequency=4,
                     contours=28, line_width=.07, softness=.50, phase=.60,
                     pixel_samples=4, background_color='#102a33ff', line_color='#f2c14e90')
    canonical = copy.deepcopy(flow)
    del canonical['pixel_samples']
    samples8 = copy.deepcopy(flow)
    samples8['pixel_samples'] = 8
    panel = Image.new('RGBA', (142, 146), (12, 35, 41, 250))
    draw = ImageDraw.Draw(panel)
    draw.rounded_rectangle((0, 0, 141, 145), radius=10, outline=(39, 71, 75, 255), width=2)
    panel.save(root / 'panel.png', icc_profile=luma.SRGB)
    previous_spec = recipe(SIZES['PRO-02'], [layer('input.png')])
    composed = lambda operation_value: recipe(SIZES['PRO-02'], [
        layer('input.png', [operation_value]),
        {'type': 'image', 'path': 'panel.png', 'position': [24, 57]},
    ])
    canonical_spec = composed(canonical)
    pre_spec = recipe(SIZES['PRO-02'], [layer('input.png', [flow])])
    primary_spec = composed(flow)
    samples8_spec = composed(samples8)
    phase = copy.deepcopy(flow)
    phase['phase'] = 0
    phase_spec = composed(phase)
    edited_flow = copy.deepcopy(flow)
    edited_flow.update(pixel_samples=2, phase=.25, mask='edit-mask.png')
    edited_spec = composed(edited_flow)
    mask = np.full((256, 384), 255, dtype=np.uint8)
    mask[218:248, 332:372] = 0  # Complete original RGBA, including hidden RGB, must return.
    mask[24:48, 190:238] = 128  # Premultiplied partial interpolation with the original canvas.
    mask_rgba = np.zeros((256, 384, 4), dtype=np.uint8)
    mask_rgba[..., 0] = mask
    mask_rgba[..., 3] = 255
    Image.fromarray(mask_rgba, 'RGBA').save(root / 'edit-mask.png')
    events = [
        write_render(root, 'previous-recipe.json', previous_spec, 'previous.png'),
        write_render(root, 'canonical-recipe.json', canonical_spec, 'canonical-output.png'),
        write_render(root, 'pre-recipe.json', pre_spec, 'pre.png'),
        write_render(root, 'recipe.json', primary_spec, 'output.png'),
        write_render(root, 'samples-8-recipe.json', samples8_spec, 'samples-8.png'),
        write_render(root, 'phase-zero-recipe.json', phase_spec, 'phase-zero.png'),
        write_render(root, 'edit-recipe.json', edited_spec, 'edited.png'),
    ]
    finalize_events(root, events)
    # The previous delivered canonical composition is the frozen v1 compatibility
    # control, not a regenerated expected value from the new subpixel path.
    canonical_sha = sha256(root / 'canonical-output.png')
    assert canonical_sha == '74f31f27f9c2b9a8884049b5e0d11dfeba117108f7cf04dfebb5c18c8917babb'
    controls = []
    for samples, event_index in ((1, 1), (4, 3), (8, 4)):
        operation_event = events[event_index]['result']['events'][0]
        controls.append({
            'pixel_samples': samples, 'recipe': events[event_index]['recipe'],
            'output': events[event_index]['output'],
            'cpu_ms': operation_event['cpu_ms'],
            'output_sha256': events[event_index]['output_sha256'],
        })
    extreme = operation('flagship.procedural.flow', seed=802, waves=8, frequency=16,
                        contours=128, phase=.60, line_width=.005, softness=.001,
                        background_color='#102a33ff', line_color='#f2c14e90')
    extreme_canvas = np.zeros((32, 32, 4), dtype=np.float32)
    extreme4 = procedural_module.flow(extreme_canvas, {**extreme, 'pixel_samples': 4}, None)
    extreme8 = procedural_module.flow(extreme_canvas, {**extreme, 'pixel_samples': 8}, None)
    extreme_delta = extreme8.astype(np.float64)-extreme4.astype(np.float64)
    save_json(root / 'aa-comparison.json', {
        'algorithm_version': 1,
        'scheme': 'regular N-by-N positions ((x+(i+.5)/N)/W,(y+(j+.5)/N)/H), row-major sample-Y then sample-X',
        'canonical_field_unchanged': True, 'premultiplied_linear_average': True,
        'selected_pixel_samples': 4, 'canonical_compatibility_sha256': canonical_sha,
        'field_evaluation_multipliers': {'1': 1, '2': 4, '4': 16, '8': 64},
        'controls': controls,
        'memory': {
            'max_lattice_points_per_subsample_evaluation': procedural_module.FLOW_AA_MAX_WORK_PIXELS,
            'bytes_per_float64_scalar_buffer': procedural_module.FLOW_AA_MAX_WORK_PIXELS*8,
            'bytes_per_float64_tile_rgba_accumulator': procedural_module.FLOW_AA_MAX_WORK_PIXELS*4*8,
            'full_layer_subsample_grid_allocated': False,
            'note': 'Bounded scalar-field tiles cap temporary work at 65536 points per sub-sample; total arithmetic and repeated evaluations grow as N^2. Full-size input/output and smaller interpreter/PNG allocations are additional.',
        },
        'limits': 'Deterministic filtered point sampling, not an analytic integral or universal alias-free guarantee. Extreme contours/frequency can remain aliased even at N=8.',
        'extreme_measurement': {
            'parameters': {key: value for key, value in extreme.items() if key not in ('op', 'version')},
            'size': [32, 32], 'comparison': 'absolute float32 RGBA difference between N4 and N8',
            'max_abs_difference': float(np.max(np.abs(extreme_delta))),
            'mean_abs_difference': float(np.mean(np.abs(extreme_delta))),
            'pixels_with_difference_above_one_encoded_code': int(np.any(np.abs(extreme_delta) > 1/255, axis=-1).sum()),
            'interpretation': 'Nonzero N4/N8 residuals at the maximum waves/frequency/contours and minimum line width/softness demonstrate that convergence or alias-freeness is not guaranteed.',
        },
    })
    contact_sheet(root, [
        ('previous / actual source stage', 'previous.png'),
        ('pre / actual AA4 flow-only stage', 'pre.png'),
        ('original / canonical pixel_samples default 1', 'canonical-output.png'),
        ('result / regular AA pixel_samples 4', 'output.png'),
        ('control / regular AA pixel_samples 8', 'samples-8.png'),
        ('control / phase 0 with same AA4', 'phase-zero.png'),
    ])
    crops = {
        'review/critical-interference.png': [183, 12, 376, 244],
        'review/critical-panel.png': [13, 48, 177, 221],
        'review/critical-original-aa4.png': [183, 12, 376, 244],
        'review/critical-aa4-aa8.png': [183, 12, 376, 244],
    }
    crop_pair(root, 'pre.png', 'output.png', crops['review/critical-interference.png'],
              'review/critical-interference.png', 2, labels=('AA4 flow-only', 'with separate panel'))
    crop_pair(root, 'pre.png', 'output.png', crops['review/critical-panel.png'],
              'review/critical-panel.png', 2, labels=('AA4 flow-only', 'quiet panel added'))
    crop_pair(root, 'canonical-output.png', 'output.png', crops['review/critical-original-aa4.png'],
              'review/critical-original-aa4.png', 2, labels=('original canonical N1', 'regular AA N4'))
    crop_pair(root, 'output.png', 'samples-8.png', crops['review/critical-aa4-aa8.png'],
              'review/critical-aa4-aa8.png', 2, labels=('selected AA N4', 'control AA N8'))
    crop_pair(root, 'canonical-output.png', 'output.png', [0, 0, 384, 256],
              'review/original-vs-aa4-native.png', 1, labels=('original N1 / native', 'regular AA N4 / native'))
    crops['review/original-vs-aa4-native.png'] = [0, 0, 384, 256]
    return {
        'alternatives': [], 'numeric': [
            'independent-wave-bank-normalized-hash-and-negative-k',
            'velocity-dot-gradient-2e-6', 'integer-UV-period-2e-6',
            'same-seed-phase-exact-and-phase-zero-differs',
            'small-full-field-reference-2e-5', 'opaque-palette-and-panel-dimensions',
            'default-canonical-byte-identity', 'independent-3x3-subpixel-premultiplied-average',
            'typed-EXIF6-flow-pixel-orientation', 'actual-compositor-mask-zero-and-partial',
            'pixel_samples-validation-before-allocation-and-cli-exit-2',
        ],
        'visual': [
            'at native 384x256, AA4 contour spacing is legible without the original dense moire',
            'ordinary separate dark panel preserves a quiet text-safe region',
            'top-left orientation matches authored coordinates; no seamless finite-crop or universal alias-free claim',
        ],
        'crop_boxes': crops,
        'extra_evidence': {'pre_recipe': 'pre-recipe.json', 'pre_output': 'pre.png',
                           'canonical_recipe': 'canonical-recipe.json', 'canonical_output': 'canonical-output.png',
                           'samples_8_recipe': 'samples-8-recipe.json', 'samples_8_output': 'samples-8.png',
                           'aa_comparison': 'aa-comparison.json', 'edited_recipe': 'edit-recipe.json',
                           'edited_output': 'edited.png', 'edit_mask': 'edit-mask.png',
                           'phase_zero_recipe': 'phase-zero-recipe.json',
                           'phase_zero_output': 'phase-zero.png', 'panel_layer': 'panel.png'},
    }


def pro03(root):
    canvas(root)
    fbm = operation('flagship.procedural.noise', kind='fbm', seed=803, octaves=6,
                    stops=[[0, '#1d292cff'], [.28, '#48555aff'],
                           [.55, '#85908aff'], [.78, '#b1b29fff'], [1, '#d5cbb2ff']])
    worley = operation('flagship.procedural.noise', kind='worley', seed=803,
                       stops=[[.25, '#102a33ff'], [.75, '#f2c14eff']],
                       alpha_threshold=.5, alpha_softness=.04)
    previous_spec = recipe(SIZES['PRO-03'], [layer('input.png')])
    primary_spec = recipe(SIZES['PRO-03'], [layer('input.png', [fbm])])
    worley_spec = recipe(SIZES['PRO-03'], [layer('input.png', [worley])])
    events = [
        write_render(root, 'previous-recipe.json', previous_spec, 'previous.png'),
        write_render(root, 'recipe.json', primary_spec, 'output.png'),
        write_render(root, 'worley-recipe.json', worley_spec, 'worley-output.png'),
        # This really invokes the existing exposure-only dispatcher. It is not
        # a shader test: the recorded CPU fallback is the expected current event.
        render(root, 'worley-recipe.json', 'gpu-fallback.png', backend='gpu'),
    ]
    finalize_events(root, events)
    assert events[2]['result']['events'][0]['backend'] == 'cpu'
    fallback = events[3]['result']['events'][0]
    assert fallback['backend'] == 'cpu'
    assert fallback['reason'] == 'unsupported GPU operation or format'
    assert events[3]['output_sha256'] == events[2]['output_sha256']
    contact_sheet(root, [
        ('common previous / same real render for both branches', 'previous.png'),
        ('primary / six-octave stone fBm', 'output.png'),
        ('worley-gated / same previous, soft alpha gate', 'worley-output.png'),
        ('gpu request / actual CPU fallback, byte-identical', 'gpu-fallback.png'),
    ])
    crops = {
        'review/critical-fbm.png': [31, 31, 193, 193],
        'review/critical-worley-gate.png': [127, 62, 289, 225],
    }
    crop_pair(root, 'previous.png', 'output.png', crops['review/critical-fbm.png'],
              'review/critical-fbm.png', 2, labels=('shared previous', 'fBm branch'))
    crop_pair(root, 'previous.png', 'worley-output.png', crops['review/critical-worley-gate.png'],
              'review/critical-worley-gate.png', 2, labels=('same previous', 'independent Worley branch'))
    controls = independent_field_controls()
    save_json(root / 'field-stats.json', controls)
    alternative = {
        'id': 'worley-gated',
        'input': 'input.png', 'input_sha256': sha256(root / 'input.png'),
        'previous': 'previous.png', 'previous_sha256': sha256(root / 'previous.png'),
        'previous_link': {'event_sequence': 1, 'shared_with_primary': True,
                          'same_canvas_render': True, 'consumes_primary_output': False},
        'recipe': 'worley-recipe.json', 'output': 'worley-output.png',
        'expected': {'size': SIZES['PRO-03'], 'sha256': sha256(root / 'worley-output.png'),
                     'field_stats': 'field-stats.json#worley'},
        'runtime': runtime(), 'evidence': {'events': 'render-events.json', 'event_sequence': 3},
        'review': review_placeholder('Independent Worley branch on matching delivery backing.'),
    }
    return {
        'alternatives': [alternative], 'numeric': [
            'independent-four-corner-value-noise-and-nine-neighbor-Worley-2e-6',
            'nonendpoint-stop-clamping-without-extrapolation',
            'gate-values-0.48-0.50-0.52-before-palette-alpha',
            'independent-frozen-fbm-worley-histograms',
            'changed-seed-rejects-all-translation-equivalence',
            'gpu-request-records-actual-cpu-unsupported-operation-fallback',
        ],
        'visual': [
            'six-octave fBm has no obvious square-cell blocks or disconnected broad bands',
            'Worley cellular boundaries and explicit soft alpha gate remain clean at delivery size',
            'both branches review from the identical previous.png on matching backings',
        ],
        'crop_boxes': crops,
        'extra_evidence': {'field_stats': 'field-stats.json',
                           'alternative_previous': 'previous.png',
                           'gpu_fallback_output': 'gpu-fallback.png',
                           'gpu_backend_status': fallback,
                           'gpu_shader_execution': False, 'gpu_parity_claim': False},
    }


def runtime():
    return {'python': platform.python_version(), 'pillow': PIL.__version__,
            'numpy': np.__version__, 'platform': platform.platform()}


def review_placeholder(note):
    return {'status': 'unreviewed', 'reviewer': None, 'date': None, 'notes': note}


def manifest(root, details, events):
    fixture = root.name
    title = TITLES[fixture]
    evidence = {
        'contact_sheet': 'review/contact-sheet.png',
        'native_crops': list(details['crop_boxes']),
        'crop_boxes_native': details['crop_boxes'],
        'delivery_dimensions': SIZES[fixture], 'mask_overlay': None,
        'previous_recipe': 'previous-recipe.json', 'events': 'render-events.json',
        'render_command': f'python -B luma.py render {fixture}/recipe.json {fixture}/output.png --backend cpu',
        'limitations': LIMITATION, **details['extra_evidence'],
    }
    value = {
        'schema_version': 1, 'id': fixture, 'family': 'procedural', 'title': title,
        'origin': {
            'kind': 'original-procedural', 'creator': CREATOR,
            'description': f'{title}; all canvas, geometry, palette and panel content authored locally by generate.py with no borrowed asset, network or model',
            'source_url': None,
        },
        'license_permission': {'spdx': 'CC0-1.0', 'permission': 'Dedicated by the generator author header',
                               'evidence': '../generate.py license header'},
        'attribution': f'{CREATOR} — {title} (CC0-1.0)',
        'generator': {
            'entry': '../generate.py', 'variant': fixture,
            'command': f'python -B ../generate.py --fixture {fixture} --seed {SEEDS[fixture]} --out .',
            'dependencies': ['Pillow>=10.1', 'numpy>=1.24'], 'algorithm_version': 1,
            'sha256': sha256(HERE / 'generate.py'),
        },
        'seed': SEEDS[fixture], 'input': 'input.png', 'input_sha256': sha256(root / 'input.png'),
        'source_sha256': {name: sha256(root / name) for name in ('input.png', 'panel.png', 'edit-mask.png') if (root / name).exists()},
        'previous': 'previous.png', 'previous_sha256': sha256(root / 'previous.png'),
        'previous_link': {'event_sequence': 1, 'actual_cli_render': True,
                          'changed_by_procedural_output': False},
        'recipe': 'recipe.json', 'output': 'output.png', 'alternatives': details['alternatives'],
        'runtime': runtime(),
        'expected': {
            'size': SIZES[fixture], 'sha256': sha256(root / 'output.png'),
            'numeric': details['numeric'], 'visual_evidence': details['visual'],
        },
        'evidence': evidence,
        'review': review_placeholder('Original, actual previous, result, alternative controls and native crops await direct inspection.'),
    }
    if fixture == 'PRO-03':
        value['previous_link'].update({'shared_with_alternative': True, 'event_sequence': 1})
        value['expected']['field_stats'] = 'field-stats.json#fbm'
    save_json(root / 'manifest.json', value)


def generate(fixture, out):
    if fixture not in SEEDS:
        raise ValueError('fixture must be PRO-01, PRO-02 or PRO-03')
    root = Path(out).resolve()
    if root.name != fixture:
        root = root / fixture
    root.mkdir(parents=True, exist_ok=True)
    (root / 'review').mkdir(exist_ok=True)
    generator = {'PRO-01': pro01, 'PRO-02': pro02, 'PRO-03': pro03}[fixture]
    details = generator(root)
    events = json.loads((root / 'render-events.json').read_text())
    manifest(root, details, events)
    print(json.dumps({'fixture': fixture, 'root': str(root),
                      'output_sha256': sha256(root / 'output.png'),
                      'alternatives': [item['id'] for item in details['alternatives']]}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture', required=True, choices=tuple(SEEDS))
    parser.add_argument('--seed', required=True, type=int)
    parser.add_argument('--out', default='.')
    args = parser.parse_args()
    if args.seed != SEEDS[args.fixture]:
        parser.error(f'{args.fixture} requires normative seed {SEEDS[args.fixture]}')
    generate(args.fixture, args.out)


if __name__ == '__main__':
    main()
