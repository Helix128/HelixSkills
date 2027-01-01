#!/usr/bin/env python3
# CC0-1.0 dedication: HelixSkills contributors waive all copyright and related rights in these original fixtures, to the extent permitted by law.
"""Generate the original GRA-01/02/03 sources, recipes and local evidence."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys

import numpy as np
import PIL
from PIL import Image, ImageDraw, ImageOps, features

HERE = Path(__file__).resolve().parent
SKILL = HERE.parents[2]
SCRIPTS = SKILL / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import luma

CREATOR = 'HelixSkills contributors'
SEEDS = {'GRA-01': 401, 'GRA-02': 402, 'GRA-03': 403}
SIZES = {'GRA-01': [256, 256], 'GRA-02': [320, 240], 'GRA-03': [180, 120]}
TITLES = {
    'GRA-01': 'Neutral grain statistics',
    'GRA-02': 'Chromatic grain over authored paper fibers',
    'GRA-03': 'Oriented alpha and ICC material label',
}
VISUAL = {
    'GRA-01': [
        'monochrome grain has no rainbow speckle, block repeat or dark border frame',
        'ten-step ramp and highlight gradient retain their shapes while highlights are quieter',
        'grain is visible at delivery size without overpowering the neutral field',
    ],
    'GRA-02': [
        'fine red, green and blue line pairs retain their colors and edges',
        'sky has no obvious banding or noise blotches and relief is not gross embossing',
        'directional fibers suit the authored height field and the badge has no texture spill',
    ],
    'GRA-03': [
        'EXIF-oriented label, lines and protection mask align at native size',
        'transparent edges have no dark or chroma fringe and alpha does not look eroded',
        'low relief and fine chroma grain show no visible lattice repeat',
    ],
}
NUMERIC = {
    'GRA-01': [
        'independent-three-draw-extended-reference', 'midgray-mean-and-analytic-standard-deviation',
        'changed-seed-at-least-95-percent', 'alpha-hidden-rgb-and-amount-zero-exact',
        'same-runtime-array-and-png-byte-repeat',
    ],
    'GRA-02': [
        'grain-output-is-paper-previous-stage', 'badge-exact-at-both-masked-stages',
        'black-multiply-exact-and-flat-multiplier-mean-within-0.02',
        'independent-authored-height-field-and-anisotropic-autocorrelation',
        'same-runtime-png-byte-repeat-and-cpu-fallback-event',
    ],
    'GRA-03': [
        'exif6-oriented-180x120-and-srgb-icc-exact', 'source-alpha-and-hidden-magenta-exact',
        'inverted-mask-zero-rgba-exact', 'outer-16-band-variance-at-least-92-percent',
        'invalid-parameters-exit-2-without-output', 'source-sha-no-overwrite',
    ],
}


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_rgba(path, pixels):
    Image.fromarray(np.asarray(pixels, dtype=np.uint8), 'RGBA').save(path)


def linear_rgba(rgb, alpha=1):
    rgb = np.clip(np.asarray(rgb, dtype=np.float64), 0, 1)
    encoded = luma.encoded(rgb)
    alpha_array = np.broadcast_to(np.asarray(alpha, dtype=np.float64), rgb.shape[:-1])
    return np.rint(np.concatenate((encoded, alpha_array[..., None]), axis=-1) * 255).astype(np.uint8)


def operation(name, **parameters):
    return {'op': name, 'version': 1, **parameters}


def grain(seed, **parameters):
    return operation('flagship.texture.grain', seed=seed, **parameters)


def paper(seed, **parameters):
    return operation('flagship.texture.paper', seed=seed, **parameters)


def recipe(size, path, operations=None):
    layer = {'type': 'image', 'path': path}
    if operations is not None:
        layer['operations'] = operations
    return {'version': 1, 'size': size, 'layers': [layer]}


def render(root, recipe_name, spec, output_name, backend='cpu'):
    save_json(root / recipe_name, spec)
    destination = root / output_name
    if destination.exists():
        destination.unlink()
    command = [sys.executable, '-B', str(SCRIPTS / 'luma.py'), 'render',
               str(root / recipe_name), str(destination), '--backend', backend]
    completed = subprocess.run(command, check=True, text=True, capture_output=True)
    result = json.loads(completed.stdout)
    # Preserve actual backend state without machine-specific paths or timing.
    result['output'] = output_name
    for event in result.get('events', []):
        for key in ('cpu_ms', 'total_ms', 'gpu_ms', 'validation_ms'):
            event.pop(key, None)
    return {
        'command': f'python -B scripts/luma.py render {recipe_name} {output_name} --backend {backend}',
        'backend_requested': backend,
        'result': result,
        'stderr': completed.stderr,
    }


def display(path, backing=(25, 29, 35)):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert('RGBA')
    background = Image.new('RGBA', image.size, (*backing, 255))
    draw = ImageDraw.Draw(background)
    step = max(4, min(image.size) // 12)
    for y in range(0, image.height, step):
        for x in range(0, image.width, step):
            if (x // step + y // step) % 2:
                draw.rectangle((x, y, min(image.width - 1, x + step - 1),
                                min(image.height - 1, y + step - 1)), fill=(51, 57, 65, 255))
    return Image.alpha_composite(background, image).convert('RGB')


def contact_sheet(root, entries):
    tiles = []
    for label, filename in entries:
        image = display(root / filename)
        scale = min(3, max(1, 640 // image.width))
        image = image.resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST)
        tile = Image.new('RGB', (660, image.height + 38), (13, 17, 23))
        tile.paste(image, ((660 - image.width) // 2, 28))
        ImageDraw.Draw(tile).text((9, 8), label, fill=(235, 239, 244))
        tiles.append(tile)
    row_height = max(tile.height for tile in tiles)
    rows = (len(tiles) + 1) // 2
    sheet = Image.new('RGB', (1320, rows * row_height), (13, 17, 23))
    for index, tile in enumerate(tiles):
        sheet.paste(tile, ((index % 2) * 660, (index // 2) * row_height))
    sheet.save(root / 'review/contact-sheet.png')


def crop_pair(root, left, right, box, output, scale=5, labels=('previous', 'result')):
    images = [display(root / filename).crop(box) for filename in (left, right)]
    images = [image.resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST)
              for image in images]
    pair = Image.new('RGB', (sum(image.width for image in images) + 16,
                             max(image.height for image in images) + 28), (13, 17, 23))
    draw = ImageDraw.Draw(pair)
    x = 0
    for label, image in zip(labels, images):
        draw.text((x + 6, 7), label, fill=(235, 239, 244))
        pair.paste(image, (x, 28))
        x += image.width + 16
    pair.save(root / output)


def delivery_pair(root, previous='previous.png', output='output.png'):
    images = [display(root / previous), display(root / output)]
    sheet = Image.new('RGB', (sum(image.width for image in images) + 16,
                              max(image.height for image in images) + 28), (13, 17, 23))
    draw = ImageDraw.Draw(sheet)
    x = 0
    for label, image in zip(('immediate previous / delivery size', 'result / delivery size'), images):
        draw.text((x + 5, 7), label, fill=(235, 239, 244))
        sheet.paste(image, (x, 28))
        x += image.width + 16
    sheet.save(root / 'review/delivery-size.png')


def mask_overlay(root, source, mask, size):
    base = display(root / source).convert('RGBA')
    coverage = luma.coverage(mask, root, size)
    red = np.zeros((*coverage.shape, 4), dtype=np.uint8)
    red[..., 0] = 255
    red[..., 3] = np.rint((1 - coverage) * 100).astype(np.uint8)
    Image.alpha_composite(base, Image.fromarray(red, 'RGBA')).convert('RGB').save(
        root / 'review/mask-overlay.png')


# Independent authored field used as frozen evidence for GRA-02. It deliberately
# does not call flagship.texture or common.value_noise/fbm.
def authored_hash(ix, iy, seed):
    mask = np.uint32(0xffffffff)
    x = (ix.astype(np.uint64) & np.uint64(0xffffffff)).astype(np.uint32)
    y = (iy.astype(np.uint64) & np.uint64(0xffffffff)).astype(np.uint32)
    with np.errstate(over='ignore'):
        h = (x * np.uint32(0x1f123bb5)) ^ (y * np.uint32(0x5f356495)) ^ np.uint32(seed)
        h ^= h >> np.uint32(16)
        h *= np.uint32(0x7feb352d)
        h ^= h >> np.uint32(15)
        h *= np.uint32(0x846ca68b)
        h ^= h >> np.uint32(16)
    return (h >> np.uint32(8)).astype(np.float64) / 16777216.0


def authored_value(x, y, seed):
    x0, y0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    tx, ty = x - x0, y - y0
    tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    a = authored_hash(x0, y0, seed)
    b = authored_hash(x0 + 1, y0, seed)
    c = authored_hash(x0, y0 + 1, seed)
    d = authored_hash(x0 + 1, y0 + 1, seed)
    return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty


def authored_height(shape, seed=402, octaves=4, lacunarity=2, gain=.5,
                    scale=18, fiber=.65, fiber_length=48, fiber_width=1.5):
    h, w = shape
    y, x = np.mgrid[:h, :w].astype(np.float64)
    x, y = x + .5, y + .5
    base = np.zeros((h, w), dtype=np.float64)
    amplitude_sum = 0.0
    for octave in range(octaves):
        amplitude = gain ** octave
        frequency = lacunarity ** octave
        octave_seed = (seed + octave * 0x9e3779b9) & 0xffffffff
        base += authored_value(x * frequency / scale, y * frequency / scale, octave_seed) * amplitude
        amplitude_sum += amplitude
    base = 2 * base / amplitude_sum - 1
    fibers = 2 * authored_value(x / fiber_length, y / fiber_width, seed ^ 0xa53a9e71) - 1
    return ((1 - fiber) * base + fiber * fibers).astype(np.float32)


def make_gra01(root):
    yy, xx = np.mgrid[:256, :256]
    rgb = np.full((256, 256, 3), .18, dtype=np.float64)
    for index in range(10):
        level = .05 + index * .1
        rgb[4:14, 4 + index * 16:4 + (index + 1) * 16] = level
    t = np.clip((xx[20:34, 4:164] - 4) / 159, 0, 1)
    t = t * t * (3 - 2 * t)
    rgb[20:34, 4:164] = (.5 + .5 * t)[..., None]
    pixels = linear_rgba(rgb)
    pixels[4:20, 176:192] = [123, 45, 67, 0]
    save_rgba(root / 'input.png', pixels)
    primary = grain(401, amount=.08, sigma=.8, chroma=0, highlight_protection=.65)
    previous_spec = recipe(SIZES['GRA-01'], 'input.png', [])
    primary_spec = recipe(SIZES['GRA-01'], 'input.png', [primary])
    mask = np.full((256, 256), 255, dtype=np.uint8)
    mask[64:128, 32:96] = 0
    mask[60:64, 32:96] = 128
    save_rgba(root / 'mask.png', np.dstack((mask, mask, mask, np.full_like(mask, 255))))
    edited = copy.deepcopy(primary_spec)
    edited['layers'][0]['operations'][0].update(amount=.11, mask='mask.png')
    events = [
        render(root, 'previous-recipe.json', previous_spec, 'previous.png'),
        render(root, 'recipe.json', primary_spec, 'output.png'),
        render(root, 'edit-recipe.json', edited, 'edited.png'),
    ]
    save_json(root / 'render-events.json', events)
    mask_overlay(root, 'output.png', 'mask.png', SIZES['GRA-01'])
    contact_sheet(root, [
        ('original / 18% linear field, ramp, highlights', 'input.png'),
        ('result / monochrome grain; hidden RGB control', 'output.png'),
        ('edited / amount .11 plus exact-zero rectangle', 'edited.png'),
        ('edit mask overlay / red denotes protected coverage', 'review/mask-overlay.png'),
    ])
    crop_pair(root, 'previous.png', 'output.png', (0, 0, 202, 48), 'review/critical-ramp-highlights.png', 3)
    crop_pair(root, 'previous.png', 'output.png', (192, 48, 256, 112), 'review/critical-native-grain.png', 6)
    delivery_pair(root)
    return {'sources': ['input.png', 'mask.png'], 'crops': [
        'review/critical-ramp-highlights.png', 'review/critical-native-grain.png'],
            'calibration': {'linear_gray': .18, 'bounds_xyxy': [0, 48, 256, 256],
                            'sample_count': 256 * 208,
                            'mean': 'actual output delta including legitimate signed-noise clipping',
                            'standard_deviation': 'unclipped output subset with at least 50000 samples'}}


def make_gra02(root):
    h, w = 240, 320
    yy, xx = np.mgrid[:h, :w]
    v = yy.astype(np.float64) / (h - 1)
    sky = np.empty((h, w, 3), dtype=np.float64)
    sky[..., 0] = .10 + .34 * v
    sky[..., 1] = .28 + .20 * v
    sky[..., 2] = .48 + .13 * v
    pixels = linear_rgba(sky)
    # A constant warm matte receiver, plus exact-black multiply controls.
    pixels[126:228, 132:308, :3] = [190, 145, 100]
    pixels[134:142, 140:156, :3] = 0
    pixels[211:219, 284:300, :3] = 0
    # Fine native-resolution R/G/B line pairs cross sky and matte receiver.
    for index, color in enumerate(([238, 48, 45], [45, 220, 85], [55, 105, 240])):
        x = 80 + index * 22
        pixels[18:122, x:x + 2, :3] = color
        pixels[18:122, x + 4:x + 6, :3] = color
        y = 150 + index * 18
        pixels[y:y + 2, 160:270, :3] = color
        pixels[y + 4:y + 6, 160:270, :3] = color
    # Protected badge is painted last so its source is known exactly.
    pixels[16:62, 16:62, :3] = [30, 44, 58]
    pixels[22:56, 22:56, :3] = [224, 196, 92]
    pixels[28:50, 28:50, :3] = [38, 62, 76]
    save_rgba(root / 'input.png', pixels)
    mask = np.full((h, w), 255, dtype=np.uint8)
    mask[16:62, 16:62] = 0
    mask[62:66, 20:58] = 128
    grain_mask = mask.copy()
    # Keep two authored black controls out of the additive grain stage only.
    # Paper still processes them, proving that its multiplier cannot lift black.
    grain_mask[134:142, 140:156] = 0
    grain_mask[211:219, 284:300] = 0
    edit_mask = mask.copy()
    edit_mask[12:66, 12:66] = 0
    for name, values in (('mask.png', mask), ('grain-mask.png', grain_mask), ('edit-mask.png', edit_mask)):
        save_rgba(root / name, np.dstack((values, values, values, np.full_like(values, 255))))
    g = grain(402, amount=.035, sigma=.65, chroma=.35,
              highlight_protection=.5, mask='grain-mask.png')
    p = paper(402, scale=18, octaves=4, lacunarity=2, gain=.5, fiber=.65,
              fiber_length=48, fiber_width=1.5, strength=.10, relief=.20, mask='mask.png')
    previous_spec = recipe(SIZES['GRA-02'], 'input.png', [g])
    primary_spec = recipe(SIZES['GRA-02'], 'input.png', [g, p])
    edited = copy.deepcopy(primary_spec)
    edited_p = copy.deepcopy(p)
    edited_p.update(strength=.18, mask='edit-mask.png')
    edited['layers'][0]['operations'][1] = edited_p
    events = [
        render(root, 'previous-recipe.json', previous_spec, 'previous.png'),
        render(root, 'recipe.json', primary_spec, 'output.png'),
        render(root, 'edit-recipe.json', edited, 'edited.png'),
    ]
    save_json(root / 'render-events.json', events)
    height = authored_height((h, w))
    np.save(root / 'height.npy', height, allow_pickle=False)
    Image.fromarray(np.rint(np.clip(.5 + .5 * height, 0, 1) * 255).astype(np.uint8), 'L').save(
        root / 'height.png')
    mask_overlay(root, 'previous.png', 'edit-mask.png', SIZES['GRA-02'])
    contact_sheet(root, [
        ('original / sky, RGB line pairs, matte panel, badge', 'input.png'),
        ('previous / chroma .35 grain only', 'previous.png'),
        ('result / actual previous plus fiber .65 paper', 'output.png'),
        ('independent authored zero-centered height', 'height.png'),
        ('edited / strength .18 and expanded protected badge', 'edited.png'),
        ('expanded edit-mask overlay', 'review/mask-overlay.png'),
    ])
    crop_pair(root, 'previous.png', 'output.png', (70, 12, 142, 126), 'review/critical-lines.png', 5)
    crop_pair(root, 'previous.png', 'output.png', (8, 8, 74, 74), 'review/critical-badge.png', 7)
    crop_pair(root, 'previous.png', 'output.png', (146, 144, 278, 220), 'review/critical-fibers.png', 4)
    delivery_pair(root)
    return {'sources': ['input.png', 'mask.png', 'grain-mask.png', 'edit-mask.png', 'height.npy', 'height.png'],
            'crops': ['review/critical-lines.png', 'review/critical-badge.png',
                      'review/critical-fibers.png']}


def make_gra03(root):
    w, h, scale = 180, 120, 4
    primary_bounds = [18, 14, 162, 106]
    edit_bounds = [20, 16, 160, 104]
    # A transparent procedural backing receives the antialiased label before
    # EXIF storage. No opaque canvas is invented behind the transparent exterior.
    color = Image.new('RGB', (w * scale, h * scale), (221, 211, 183))
    draw = ImageDraw.Draw(color)
    for index in range(13):
        y = (26 + index * 5) * scale
        draw.line((30 * scale, y, 150 * scale, y + (index % 3 - 1) * scale),
                  fill=(178 + index % 4 * 5, 164 + index % 3 * 6, 137), width=max(1, scale // 2))
    draw.rounded_rectangle((34 * scale, 32 * scale, 84 * scale, 88 * scale),
                           radius=5 * scale, fill=(28, 33, 35))
    draw.rectangle((42 * scale, 42 * scale, 76 * scale, 47 * scale), fill=(0, 0, 0))
    draw.rectangle((42 * scale, 55 * scale, 70 * scale, 58 * scale), fill=(0, 0, 0))
    for x in (104, 112, 120):
        draw.line((x * scale, 38 * scale, (x + 12) * scale, 80 * scale),
                  fill=(99, 69, 47), width=scale)
    primary_coverage = luma.coverage(
        {'shape': 'ellipse', 'bounds': primary_bounds}, root, [w, h])
    edit_coverage = luma.coverage(
        {'shape': 'ellipse', 'bounds': edit_bounds}, root, [w, h])
    alpha = np.rint(primary_coverage * 255).astype(np.uint8)
    color = color.resize((w, h), Image.Resampling.LANCZOS)
    label = np.dstack((np.asarray(color), alpha))
    label[label[..., 3] == 0, :3] = [255, 0, 255]
    save_rgba(root / 'label.png', label)
    oriented = Image.fromarray(label, 'RGBA')
    stored = oriented.transpose(Image.Transpose.ROTATE_90)
    exif = Image.Exif()
    exif[274] = 6
    stored.save(root / 'backing.png', exif=exif, icc_profile=luma.SRGB)
    protection = 255 - label[..., 3]
    save_rgba(root / 'protection.png', np.dstack((protection, protection, protection,
                                                  np.full_like(protection, 255))))
    # Each compositor mask subtracts an explicitly inverted exterior from a
    # full white geometric field. This retains exact zero coverage outside;
    # a raster-white + invert path would round to 1-6e-8 in the current API.
    def masked_label(bounds):
        return {'combine': 'subtract', 'masks': [
            {'shape': 'rectangle', 'bounds': [0, 0, w, h]},
            {'shape': 'ellipse', 'bounds': bounds, 'invert': True},
        ]}
    inverted = masked_label(primary_bounds)
    edit_inverted = masked_label(edit_bounds)
    edit_protection = np.rint((1 - edit_coverage) * 255).astype(np.uint8)
    save_rgba(root / 'edit-protection.png', np.dstack((edit_protection, edit_protection,
                                                       edit_protection, np.full_like(edit_protection, 255))))
    g = grain(403, amount=.010, sigma=.55, chroma=.45,
              highlight_protection=.35, mask=inverted)
    p = paper(403, scale=14, octaves=4, lacunarity=2, gain=.5, fiber=.7,
              fiber_length=42, fiber_width=1.2, strength=.07, relief=.08, mask=inverted)
    previous_spec = recipe(SIZES['GRA-03'], 'backing.png', [g])
    primary_spec = recipe(SIZES['GRA-03'], 'backing.png', [g, p])
    original_spec = recipe(SIZES['GRA-03'], 'backing.png', [])
    edited = copy.deepcopy(primary_spec)
    edited_p = copy.deepcopy(p)
    edited_p.update(relief=.12, mask=edit_inverted)
    edited['layers'][0]['operations'][1] = edited_p
    control_pixels = linear_rgba(np.full((h, w, 3), .3, dtype=np.float64))
    save_rgba(root / 'opaque-control.png', control_pixels)
    control_spec = recipe(SIZES['GRA-03'], 'opaque-control.png', [
        grain(403, amount=.010, sigma=.55, chroma=.45, highlight_protection=.35)])
    events = [
        render(root, 'original-recipe.json', original_spec, 'original.png'),
        render(root, 'previous-recipe.json', previous_spec, 'previous.png'),
        render(root, 'recipe.json', primary_spec, 'output.png'),
        render(root, 'edit-recipe.json', edited, 'edited.png'),
        render(root, 'control-recipe.json', control_spec, 'control-output.png'),
    ]
    save_json(root / 'render-events.json', events)
    mask_overlay(root, 'previous.png', edit_inverted, SIZES['GRA-03'])
    contact_sheet(root, [
        ('oriented label source / EXIF stored separately in backing', 'label.png'),
        ('original / oriented backing, no texture', 'original.png'),
        ('previous / fine chromatic grain', 'previous.png'),
        ('result / low-relief paper over actual previous', 'output.png'),
        ('edited / relief .12 and expanded exterior protection', 'edited.png'),
        ('inverted edit-mask overlay', 'review/mask-overlay.png'),
    ])
    crop_pair(root, 'previous.png', 'output.png', (10, 6, 100, 114), 'review/critical-alpha-label.png', 5)
    crop_pair(root, 'previous.png', 'output.png', (94, 26, 162, 94), 'review/critical-printed-lines.png', 5)
    delivery_pair(root)
    return {'sources': ['backing.png', 'label.png', 'protection.png', 'edit-protection.png',
                        'opaque-control.png'],
            'crops': ['review/critical-alpha-label.png', 'review/critical-printed-lines.png'],
            'capabilities': {'littlecms': bool(features.check('littlecms2')),
                             'littlecms_version': features.version('littlecms2'),
                             'source_profile': 'normalized in-memory luma.SRGB; no external profile file'}}


def manifest(root, fixture_id, details):
    sources = {name: sha256(root / name) for name in details['sources']}
    value = {
        'schema_version': 1,
        'id': fixture_id,
        'family': 'texture',
        'title': TITLES[fixture_id],
        'origin': {
            'kind': 'original-procedural', 'creator': CREATOR,
            'description': TITLES[fixture_id] + '; original geometry, controls and masks generated locally by generate.py',
            'source_url': None,
        },
        'license_permission': {
            'spdx': 'CC0-1.0', 'permission': 'Dedicated by the generator author header',
            'evidence': 'generate.py license header',
        },
        'attribution': f'{CREATOR} — {TITLES[fixture_id]} (CC0-1.0)',
        'generator': {
            'entry': '../generate.py', 'variant': fixture_id,
            'command': f'python -B generate.py --fixture {fixture_id} --seed {SEEDS[fixture_id]} --out .',
            'dependencies': ['Pillow>=10.1', 'numpy>=1.24'], 'algorithm_version': 1,
            'sha256': sha256(HERE / 'generate.py'),
        },
        'seed': SEEDS[fixture_id],
        'input': 'backing.png' if fixture_id == 'GRA-03' else 'input.png',
        'input_sha256': sources['backing.png' if fixture_id == 'GRA-03' else 'input.png'],
        'source_sha256': sources,
        'previous': 'previous.png', 'previous_sha256': sha256(root / 'previous.png'),
        'recipe': 'recipe.json', 'output': 'output.png', 'alternatives': [],
        'runtime': {'python': platform.python_version(), 'pillow': PIL.__version__,
                    'numpy': np.__version__, 'platform': platform.platform()},
        'expected': {'size': SIZES[fixture_id], 'sha256': sha256(root / 'output.png'),
                     'numeric': NUMERIC[fixture_id], 'visual_evidence': VISUAL[fixture_id]},
        'evidence': {
            'contact_sheet': 'review/contact-sheet.png', 'native_crops': details['crops'],
            'delivery_size': 'review/delivery-size.png', 'mask_overlay': 'review/mask-overlay.png',
            'previous_recipe': 'previous-recipe.json', 'edited_recipe': 'edit-recipe.json',
            'edited_output': 'edited.png', 'events': 'render-events.json',
        },
        'protection': {
            name: {'sha256': sources[name], 'provenance': 'authored in generate.py; no third-party pixels'}
            for name in sources if 'mask' in name or 'protection' in name
        },
        'calibration': details.get('calibration'),
        'capabilities': details.get('capabilities', {
            'littlecms': bool(features.check('littlecms2')),
            'littlecms_version': features.version('littlecms2'),
        }),
        'review': {
            'status': 'unreviewed', 'reviewer': None, 'date': None,
            'notes': 'Awaiting independent visual QA; implementation self-inspection is not independent QA.',
        },
    }
    if fixture_id == 'GRA-02':
        value['authored_height'] = {
            'array': 'height.npy', 'preview': 'height.png', 'sha256': sources['height.npy'],
            'definition': 'independent hash2/value-noise/fBm implementation in generate.py; no empirical normalization or natural-paper reference',
        }
    if fixture_id == 'GRA-03':
        value['evidence'].update({'original': 'original.png', 'original_recipe': 'original-recipe.json',
                                  'opaque_control_recipe': 'control-recipe.json',
                                  'opaque_control_output': 'control-output.png'})
        g = json.loads((root / 'recipe.json').read_text())['layers'][0]['operations'][0]
        edited_p = json.loads((root / 'edit-recipe.json').read_text())['layers'][0]['operations'][1]
        value['mask_provenance'] = {
            'primary': {'spec': g['mask'], 'source': 'authored geometric primary_bounds in generate.py',
                        'preview': 'protection.png'},
            'edited': {'spec': edited_p['mask'], 'source': 'authored geometric edit_bounds in generate.py',
                       'preview': 'edit-protection.png'},
            'raster_note': 'Preview PNGs are provenance/review evidence, not recipe masks; geometric subtraction preserves exact zero coverage and hidden RGB.',
        }
    save_json(root / 'manifest.json', value)


def generate(fixture_id, out):
    root = out if out.name == fixture_id else out / fixture_id
    root.mkdir(parents=True, exist_ok=True)
    (root / 'review').mkdir(exist_ok=True)
    maker = {'GRA-01': make_gra01, 'GRA-02': make_gra02, 'GRA-03': make_gra03}[fixture_id]
    details = maker(root)
    manifest(root, fixture_id, details)
    print(json.dumps({'fixture': fixture_id, 'output': str(root / 'output.png'),
                      'sha256': sha256(root / 'output.png'), 'review': 'unreviewed'}))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture', choices=tuple(TITLES))
    parser.add_argument('--seed', type=int)
    parser.add_argument('--out', type=Path, default=HERE)
    args = parser.parse_args(argv)
    fixtures = [args.fixture] if args.fixture else list(TITLES)
    for fixture_id in fixtures:
        if args.seed is not None and args.seed != SEEDS[fixture_id]:
            parser.error(f'{fixture_id} requires normative seed {SEEDS[fixture_id]}')
        generate(fixture_id, args.out.resolve())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
