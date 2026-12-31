#!/usr/bin/env python3
# CC0-1.0 dedication: HelixSkills contributors waive all copyright and related rights in these original fixtures, to the extent permitted by law.
"""Generate original COL-01/02/03 sources, versioned recipes and rendered evidence."""
from __future__ import annotations

import argparse
import colorsys
import copy
import hashlib
import json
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

CREATOR = 'HelixSkills contributors'
SEEDS = {'COL-01': 201, 'COL-02': 202, 'COL-03': 203}
SIZES = {'COL-01': [192, 96], 'COL-02': [256, 128], 'COL-03': [144, 96]}
TITLES = {
    'COL-01': 'Neutral/material wedge and cinematic split tone',
    'COL-02': 'Wrapped hue, skin-like volume and protected blue',
    'COL-03': 'Profiled oriented product with transparent cutout',
}
VISUAL = {
    'COL-01': [
        'cool shadows and warm highlights separate while neutral ramp order remains readable',
        'saturated material patches retain identifiable boundaries without obvious contour clipping',
        'protected checker detail and both semi-transparent gray patches remain inspectable',
    ],
    'COL-02': [
        'red wrap remains continuous in the feathered primary, without a 0/360 seam',
        'warm skin-like ellipses retain volume and do not become gray',
        'blue badge is protected and neighboring hard-saturated chips show no contour artifacts',
        'independent hard-boundary alternative makes the deliberate seam and gamut limit inspectable',
    ],
    'COL-03': [
        'EXIF-oriented product, mask and neutral set geometry align',
        'green selection changes inside the feathered spatial mask without a hard product-boundary spill',
        'transparent antialiased edges remain clean and neutral label materials stay neutral',
    ],
}
NUMERIC = {
    'COL-01': ['default-grade-bit-exact', 'neutral-contrast-monotonic', 'independent-grade-formula-2e-6',
               'alpha-hidden-rgb-exact', 'mask-zero-checker-exact', 'source-sha-no-overwrite'],
    'COL-02': ['wrapped-selector-analytic-weights', 'outside-support-2e-6', 'alpha-and-blue-mask-exact',
               'sequential-selector-reference', 'ten-step-gamut-in-range', 'source-sha-no-overwrite'],
    'COL-03': ['exif-size-144x96-and-srgb-icc', 'littlecms-import-reference', 'alpha-hidden-mask-previous-exact',
               'repeat-byte-exact', 'invalid-inputs-exit-2-no-output', 'source-sha-no-overwrite'],
}


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def operation(name, **parameters):
    return {'op': name, 'version': 1, **parameters}


def recipe(size, layers):
    return {'version': 1, 'size': size, 'layers': layers}


def image_layer(path, operations=None):
    layer = {'type': 'image', 'path': path}
    if operations is not None:
        layer['operations'] = operations
    return layer


def save_rgba(path, pixels):
    Image.fromarray(np.asarray(pixels, dtype=np.uint8), 'RGBA').save(path)


def render(root, recipe_name, output_name):
    destination = root / output_name
    if destination.exists():
        destination.unlink()
    command = [sys.executable, '-B', str(SCRIPTS / 'luma.py'), 'render',
               str(root / recipe_name), str(destination), '--backend', 'cpu']
    completed = subprocess.run(command, check=True, text=True, capture_output=True)
    return {'recipe': recipe_name, 'output': output_name, 'backend_requested': 'cpu',
            'result': json.loads(completed.stdout), 'stderr': completed.stderr}


def write_render(root, recipe_name, spec, output_name):
    save_json(root / recipe_name, spec)
    return render(root, recipe_name, output_name)


def display(path, backing=(27, 31, 38)):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert('RGBA')
    background = Image.new('RGBA', image.size, (*backing, 255))
    draw = ImageDraw.Draw(background)
    step = max(4, min(image.size) // 12)
    for y in range(0, image.height, step):
        for x in range(0, image.width, step):
            if (x // step + y // step) % 2:
                draw.rectangle((x, y, min(image.width - 1, x + step - 1),
                                min(image.height - 1, y + step - 1)), fill=(53, 58, 66, 255))
    return Image.alpha_composite(background, image).convert('RGB')


def contact_sheet(root, entries):
    tiles = []
    for label, filename in entries:
        image = display(root / filename)
        scale = min(3, max(1, 420 // image.width))
        image = image.resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST)
        tile = Image.new('RGB', (440, image.height + 38), (13, 17, 23))
        tile.paste(image, ((440 - image.width) // 2, 28))
        ImageDraw.Draw(tile).text((9, 8), label, fill=(235, 239, 244))
        tiles.append(tile)
    columns = 2
    row_height = max(tile.height for tile in tiles)
    rows = (len(tiles) + 1) // 2
    sheet = Image.new('RGB', (columns * 440, rows * row_height), (13, 17, 23))
    for index, tile in enumerate(tiles):
        sheet.paste(tile, ((index % 2) * 440, (index // 2) * row_height))
    target = root / 'review/contact-sheet.png'
    target.parent.mkdir(exist_ok=True)
    sheet.save(target)


def crop_pair(root, left, right, box, output, scale=5, labels=('previous', 'result')):
    pair = [display(root / filename).crop(box) for filename in (left, right)]
    pair = [image.resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST)
            for image in pair]
    result = Image.new('RGB', (sum(image.width for image in pair) + 16,
                               max(image.height for image in pair) + 28), (13, 17, 23))
    draw = ImageDraw.Draw(result)
    x = 0
    for label, image in zip(labels, pair):
        draw.text((x + 6, 7), label, fill=(235, 239, 244))
        result.paste(image, (x, 28))
        x += image.width + 16
    target = root / output
    target.parent.mkdir(exist_ok=True)
    result.save(target)


def mask_overlay(root, source, mask):
    base = display(root / source).convert('RGBA')
    with Image.open(root / mask) as image:
        coverage = np.asarray(image.convert('L'), dtype=np.uint8)
    red = np.zeros((*coverage.shape, 4), dtype=np.uint8)
    red[..., 0] = 255
    red[..., 3] = (255 - coverage) // 3
    Image.alpha_composite(base, Image.fromarray(red, 'RGBA')).convert('RGB').save(root / 'review/mask-overlay.png')


def col01(root):
    rng = np.random.Generator(np.random.PCG64(SEEDS['COL-01']))
    pixels = np.empty((96, 192, 4), dtype=np.uint8)
    pixels[..., :3] = [28, 32, 38]
    pixels[..., 3] = 255
    for index in range(16):
        code = round(index * 255 / 15)
        pixels[4:24, index * 12:(index + 1) * 12, :3] = code
    colors = [(238, 35, 42), (35, 225, 65), (35, 70, 240),
              (25, 220, 225), (230, 45, 220), (245, 205, 35)]
    for index, color in enumerate(colors):
        patch = np.clip(np.array(color)[None, None, :] + rng.integers(-1, 2, (26, 32, 3)), 0, 255)
        pixels[28:54, index * 32:(index + 1) * 32, :3] = patch.astype(np.uint8)
    for y in range(62, 94, 8):
        for x in range(8, 56, 8):
            pixels[y:y + 8, x:x + 8, :3] = 238 if (x // 8 + y // 8) % 2 else 12
    pixels[64:92, 66:96, :3] = 128
    pixels[64:92, 66:96, 3] = 128
    pixels[64:92, 102:132, :3] = 128
    pixels[64:92, 102:132, 3] = 192
    pixels[64:92, 158:184, :3] = [255, 0, 255]
    pixels[64:92, 158:184, 3] = 0
    save_rgba(root / 'input.png', pixels)
    mask = np.full((96, 192), 255, dtype=np.uint8)
    mask[60:94, 6:58] = 0
    mask[64:92, 158:184] = 0
    Image.fromarray(mask, 'L').save(root / 'mask.png')
    mask_spec = 'mask.png'
    preparation = operation('flagship.color.grade', ev=.06, contrast=1.01, mask=mask_spec)
    cinematic = operation('flagship.color.grade', lift=[.008, .006, .012], gamma=[1, 1, 1],
                          gain=[1, 1, 1], contrast=1.15, saturation=1.05,
                          shadow_color='#30405f', highlight_color='#f2d2a0',
                          split_amount=.35, split_balance=.05, mask=mask_spec)
    previous_spec = recipe(SIZES['COL-01'], [image_layer('input.png', [preparation])])
    primary_spec = recipe(SIZES['COL-01'], [image_layer('input.png', [preparation, cinematic])])
    edited_spec = copy.deepcopy(primary_spec)
    edited_spec['layers'][0]['operations'][1].update(split_amount=.52, split_balance=-.06, saturation=1.12)
    events = [write_render(root, 'previous-recipe.json', previous_spec, 'previous.png'),
              write_render(root, 'recipe.json', primary_spec, 'output.png'),
              write_render(root, 'edit-recipe.json', edited_spec, 'edited.png')]
    save_json(root / 'render-events.json', events)
    contact_sheet(root, [('original / ramp, materials, alpha, checker', 'input.png'),
                         ('previous / material preparation', 'previous.png'),
                         ('result / cinematic split tone', 'output.png'),
                         ('edited / stronger split and saturation', 'edited.png')])
    crop_pair(root, 'previous.png', 'output.png', (0, 0, 192, 56), 'review/critical-ramp-materials.png', 3)
    crop_pair(root, 'previous.png', 'output.png', (4, 58, 134, 96), 'review/critical-checker-alpha.png', 4)
    mask_overlay(root, 'input.png', 'mask.png')
    return {'input': 'input.png', 'sources': ['input.png', 'mask.png'], 'alternatives': [],
            'crop_boxes': {'review/critical-ramp-materials.png': [0, 0, 192, 56],
                           'review/critical-checker-alpha.png': [4, 58, 134, 96]}}


def col02(root):
    rng = np.random.Generator(np.random.PCG64(SEEDS['COL-02']))
    pixels = np.empty((128, 256, 4), dtype=np.uint8)
    pixels[..., :3] = [24, 27, 34]
    pixels[..., 3] = 255
    for y in range(48):
        value = .62 + .38 * y / 47
        for x in range(256):
            rgb = colorsys.hsv_to_rgb(x / 256, .82, value)
            pixels[y, x, :3] = [round(channel * 255) for channel in rgb]
    hues = [359, 0, 1, 15, 35, 65, 120, 180, 195, 220, 275, 330]
    chip_w = 20
    for index, hue in enumerate(hues):
        rgb = colorsys.hsv_to_rgb(hue / 360, .9, .95)
        x0 = 8 + index * chip_w
        pixels[52:72, x0:x0 + 18, :3] = [round(channel * 255) for channel in rgb]
    scale = 4
    ellipses = [((18, 78, 78, 122), (213, 135, 101)),
                ((80, 76, 148, 124), (236, 170, 129)),
                ((148, 82, 190, 120), (184, 111, 82))]
    skin = Image.new('RGBA', (256 * scale, 128 * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(skin)
    for box, color in ellipses:
        draw.ellipse(tuple(value * scale for value in box), fill=(*color, 255))
    skin = skin.resize((256, 128), Image.Resampling.LANCZOS)
    skin_pixels = np.asarray(skin).copy()
    yy, xx = np.mgrid[:128, :256]
    # Authored soft volumetric light, kept in the source rather than baked into
    # the selective operation. The broad top-left highlight survives hue edits.
    for (x0, y0, x1, y1), color in ellipses:
        u = (xx - (x0 + x1 - 1) / 2) / ((x1 - x0) / 2)
        v = (yy - (y0 + y1 - 1) / 2) / ((y1 - y0) / 2)
        radius2 = u * u + v * v
        highlight = np.exp(-(((u + .3) / .55) ** 2 + ((v + .42) / .42) ** 2))
        shade = .70 + .10 * (1 - v) + .15 * np.sqrt(np.clip(1 - radius2, 0, 1)) + .11 * highlight
        region = (radius2 <= 1.08) & (skin_pixels[..., 3] > 0)
        shaded = np.clip(np.asarray(color)[None, None, :] * shade[..., None], 0, 255)
        skin_pixels[..., :3][region] = shaded[region].astype(np.uint8)
    base = Image.fromarray(pixels, 'RGBA')
    base.alpha_composite(Image.fromarray(skin_pixels, 'RGBA'))
    pixels = np.asarray(base).copy()
    for x0, x1 in ((24, 68), (94, 136), (158, 181)):
        noise = rng.integers(-1, 2, (18, x1 - x0, 1))
        region = pixels[92:110, x0:x1, :3].astype(np.int16)
        pixels[92:110, x0:x1, :3] = np.clip(region + noise, 0, 255).astype(np.uint8)
    # Repaint after the seeded material noise, then add the exact protected badge.
    base = Image.fromarray(pixels, 'RGBA')
    draw = ImageDraw.Draw(base)
    draw.rounded_rectangle((202, 82, 247, 121), radius=5, fill=(31, 86, 211, 255))
    draw.rectangle((208, 89, 241, 114), outline=(198, 221, 255, 255), width=2)
    draw.text((220, 94), 'B', fill=(255, 255, 255, 255))
    base.save(root / 'input.png')
    mask = np.full((128, 256), 255, dtype=np.uint8)
    mask[80:124, 200:250] = 0
    Image.fromarray(mask, 'L').save(root / 'mask.png')
    red = operation('flagship.color.selective', selectors=[{
        'center': 5, 'width': 35, 'feather': 20, 'hue_shift': 24,
        'saturation': 1.12, 'lightness': .015}], mask='mask.png')
    cyan = operation('flagship.color.selective', selectors=[{
        'center': 190, 'width': 40, 'feather': 20, 'hue_shift': 0,
        'saturation': .45, 'lightness': 0}], mask='mask.png')
    # A single ordered operation is also exercised: its two selectors are
    # recomputed sequentially, while the two-stage recipe exposes the previous stage.
    combined = operation('flagship.color.selective', selectors=[
        {'center': 5, 'width': 35, 'feather': 20, 'hue_shift': 24, 'saturation': 1.12, 'lightness': .015},
        {'center': 190, 'width': 40, 'feather': 20, 'hue_shift': 0, 'saturation': .45, 'lightness': 0},
    ], mask='mask.png')
    del red, cyan
    previous_spec = recipe(SIZES['COL-02'], [image_layer('input.png')])
    primary_spec = recipe(SIZES['COL-02'], [image_layer('input.png', [combined])])
    edited_spec = copy.deepcopy(primary_spec)
    edited_spec['layers'][0]['operations'][0]['selectors'][0].update(hue_shift=48, saturation=1.3)
    alternative_spec = copy.deepcopy(primary_spec)
    alternative_spec['layers'][0]['operations'][0]['selectors'][0].update(
        feather=0, hue_shift=55, saturation=2.6, lightness=.06)
    events = [write_render(root, 'previous-recipe.json', previous_spec, 'previous.png'),
              write_render(root, 'recipe.json', primary_spec, 'output.png'),
              write_render(root, 'edit-recipe.json', edited_spec, 'edited.png'),
              write_render(root, 'alternative-recipe.json', alternative_spec, 'alternative.png')]
    save_json(root / 'render-events.json', events)
    contact_sheet(root, [('original unselected stage', 'previous.png'),
                         ('result / feathered wrap + cyan control', 'output.png'),
                         ('edited / larger warm shift', 'edited.png'),
                         ('independent alternative / hard edge + gamut stress', 'alternative.png')])
    crop_pair(root, 'previous.png', 'output.png', (0, 0, 64, 74), 'review/critical-hue-wrap.png', 5)
    crop_pair(root, 'previous.png', 'output.png', (12, 72, 250, 128), 'review/critical-skin-blue.png', 3)
    crop_pair(root, 'output.png', 'alternative.png', (0, 0, 100, 74), 'review/critical-hard-gamut.png', 4,
              labels=('feathered result', 'hard / saturated alternative'))
    mask_overlay(root, 'input.png', 'mask.png')
    alternative = {
        'id': 'COL-02-hard-gamut', 'input': 'input.png', 'previous': 'previous.png',
        'recipe': 'alternative-recipe.json', 'output': 'alternative.png', 'alternative_branch': True,
        'expected': {'size': SIZES['COL-02'], 'sha256': sha256(root / 'alternative.png'),
                     'numeric': NUMERIC['COL-02'], 'visual_evidence': VISUAL['COL-02']},
        'review': {'status': 'unreviewed', 'reviewer': None, 'date': None, 'notes': None,
                   'required': VISUAL['COL-02']},
    }
    return {'input': 'input.png', 'sources': ['input.png', 'mask.png'], 'alternatives': [alternative],
            'crop_boxes': {'review/critical-hue-wrap.png': [0, 0, 64, 74],
                           'review/critical-skin-blue.png': [12, 72, 250, 128],
                           'review/critical-hard-gamut.png': [0, 0, 100, 74]}}


def col03(root):
    rng = np.random.Generator(np.random.PCG64(SEEDS['COL-03']))
    width, height = SIZES['COL-03']
    background = np.empty((height, width, 3), dtype=np.uint8)
    for y in range(height):
        for x in range(width):
            value = int(192 + 28 * y / (height - 1) + 8 * np.sin(x / 17))
            background[y, x] = [value, value, min(255, value + 4)]
    noise = rng.integers(-1, 2, background.shape[:2] + (1,))
    background = np.clip(background.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    set_image = Image.fromarray(background, 'RGB')
    draw = ImageDraw.Draw(set_image)
    for x in (16, 48, 80, 112, 136):
        draw.line((x, 72, x, 94), fill=(126, 130, 136), width=1)
    draw.rectangle((4, 78, 17, 91), fill=(242, 242, 238))
    draw.rectangle((18, 78, 31, 91), fill=(28, 29, 32))
    draw.line((34, 13, 116, 13), fill=(112, 126, 118), width=1)
    # EXIF 6 rotates the stored 96x144 JPEG 90 degrees clockwise to 144x96.
    stored = set_image.transpose(Image.Transpose.ROTATE_90)
    exif = Image.Exif()
    exif[274] = 6
    stored.save(root / 'product.jpg', quality=95, subsampling=0, icc_profile=luma.SRGB, exif=exif)

    scale = 4
    cutout = Image.new('RGBA', (width * scale, height * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(cutout)
    def rounded(box, radius, fill):
        draw.rounded_rectangle(tuple(int(value * scale) for value in box),
                               radius=int(radius * scale), fill=fill)
    rounded((28, 12, 116, 88), 19, (72, 145, 74, 255))
    rounded((56, 4, 88, 24), 5, (76, 151, 77, 255))
    rounded((54, 1, 90, 10), 3, (184, 187, 181, 255))
    rounded((34, 20, 54, 78), 9, (113, 176, 105, 115))
    rounded((45, 42, 102, 66), 4, (218, 218, 207, 255))
    draw.line((52 * scale, 51 * scale, 95 * scale, 51 * scale), fill=(118, 122, 115, 255), width=scale)
    cutout = cutout.resize((width, height), Image.Resampling.LANCZOS)
    pixels = np.asarray(cutout).copy()
    pixels[78:94, 6:24, :3] = [255, 0, 255]
    pixels[78:94, 6:24, 3] = 0
    save_rgba(root / 'cutout.png', pixels)
    mask_spec = {'shape': 'ellipse', 'bounds': [26, 4, 118, 90], 'feather': 2}
    grade = operation('flagship.color.grade', ev=.08, contrast=1.03, saturation=1.02, mask=mask_spec)
    selective = operation('flagship.color.selective', selectors=[{
        'center': 140, 'width': 45, 'feather': 25, 'hue_shift': -62,
        'saturation': .85, 'lightness': .015}], mask=mask_spec)
    original_spec = recipe(SIZES['COL-03'], [image_layer('product.jpg'), image_layer('cutout.png')])
    previous_spec = recipe(SIZES['COL-03'], [image_layer('product.jpg'), image_layer('cutout.png', [grade])])
    primary_spec = recipe(SIZES['COL-03'], [image_layer('product.jpg'), image_layer('cutout.png', [grade, selective])])
    edited_spec = copy.deepcopy(primary_spec)
    edited_spec['layers'][1]['operations'][1]['selectors'][0].update(center=140, hue_shift=42, saturation=1.2)
    events = [write_render(root, 'original-recipe.json', original_spec, 'original.png'),
              write_render(root, 'previous-recipe.json', previous_spec, 'previous.png'),
              write_render(root, 'recipe.json', primary_spec, 'output.png'),
              write_render(root, 'edit-recipe.json', edited_spec, 'edited.png')]
    save_json(root / 'render-events.json', events)
    contact_sheet(root, [('original / EXIF set + transparent product', 'original.png'),
                         ('previous / mild protected grade', 'previous.png'),
                         ('result / selected green hue shift', 'output.png'),
                         ('edited / warmer green selection', 'edited.png')])
    crop_pair(root, 'previous.png', 'output.png', (20, 0, 124, 96), 'review/critical-product-edge.png', 5)
    crop_pair(root, 'previous.png', 'output.png', (0, 68, 48, 96), 'review/critical-hidden-neutral.png', 7)
    # Rasterize the existing compositor mask for inspection; this is evidence,
    # not an auxiliary runtime depth/normal map or a second mask dialect.
    coverage, _ = luma.render(recipe(SIZES['COL-03'], [image_layer('cutout.png')]), root, 'cpu')
    del coverage
    mask_values = luma.coverage(mask_spec, root, SIZES['COL-03'])
    Image.fromarray(np.rint(mask_values * 255).astype(np.uint8), 'L').save(root / 'mask.png')
    mask_overlay(root, 'original.png', 'mask.png')
    return {'input': 'product.jpg', 'sources': ['product.jpg', 'cutout.png', 'mask.png'],
            'alternatives': [], 'original': 'original.png', 'original_recipe': 'original-recipe.json',
            'crop_boxes': {'review/critical-product-edge.png': [20, 0, 124, 96],
                           'review/critical-hidden-neutral.png': [0, 68, 48, 96]}}


def manifest(fixture_id, root, details):
    branches = [details['alternatives'][0]] if details['alternatives'] else []
    for branch in branches:
        branch['review']['required'] = VISUAL[fixture_id]
    payload = {
        'schema_version': 1,
        'id': fixture_id,
        'family': 'color',
        'title': TITLES[fixture_id],
        'origin': {'kind': 'original-procedural', 'creator': CREATOR,
                   'description': TITLES[fixture_id] + '; authored geometry, materials, masks and set',
                   'source_url': None},
        'license_permission': {'spdx': 'CC0-1.0',
                               'permission': "Author's CC0 dedication in generate.py; no third-party artwork or network source",
                               'evidence': '../generate.py license header'},
        'attribution': f'{CREATOR} — {TITLES[fixture_id]} (CC0-1.0)',
        'generator': {'entry': 'generate.py', 'variant': fixture_id,
                      'command': f'python -B generate.py --fixture {fixture_id} --seed {SEEDS[fixture_id]} --out .',
                      'dependencies': ['Pillow>=10.1', 'numpy>=1.24'], 'algorithm_version': 1,
                      'sha256': sha256(HERE / 'generate.py')},
        'seed': SEEDS[fixture_id],
        'input': details['input'],
        'input_sha256': sha256(root / details['input']),
        'source_sha256': {name: sha256(root / name) for name in details['sources']},
        'previous': 'previous.png',
        'recipe': 'recipe.json',
        'output': 'output.png',
        'alternatives': details['alternatives'],
        'runtime': {'python': platform.python_version(), 'pillow': PIL.__version__,
                    'numpy': np.__version__, 'platform': platform.platform()},
        'expected': {'size': SIZES[fixture_id], 'sha256': sha256(root / 'output.png'),
                     'numeric': NUMERIC[fixture_id], 'visual_evidence': VISUAL[fixture_id]},
        'evidence': {'contact_sheet': 'review/contact-sheet.png',
                     'native_crops': list(details['crop_boxes']),
                     'crop_boxes_native': details['crop_boxes'],
                     'mask_overlay': 'review/mask-overlay.png', 'previous_recipe': 'previous-recipe.json',
                     'edited_recipe': 'edit-recipe.json', 'edited_output': 'edited.png',
                     'events': 'render-events.json'},
        'review': {'status': 'unreviewed', 'reviewer': None, 'date': None, 'notes': None,
                   'limitations': 'Implementation-worker review is required; no independent QA or editor parity claim.'},
    }
    if 'original' in details:
        payload['evidence']['original'] = details['original']
        payload['evidence']['original_recipe'] = details['original_recipe']
    save_json(root / 'manifest.json', payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture', choices=tuple(SEEDS), required=True)
    parser.add_argument('--seed', type=int)
    parser.add_argument('--out', type=Path, default=HERE)
    args = parser.parse_args()
    if args.seed is not None and args.seed != SEEDS[args.fixture]:
        raise SystemExit(f'{args.fixture} requires frozen seed {SEEDS[args.fixture]}')
    root = args.out / args.fixture
    root.mkdir(parents=True, exist_ok=True)
    details = {'COL-01': col01, 'COL-02': col02, 'COL-03': col03}[args.fixture](root)
    manifest(args.fixture, root, details)
    print(json.dumps({'fixture': args.fixture, 'output': str(root / 'output.png'),
                      'sha256': sha256(root / 'output.png'), 'review': 'unreviewed'}))


if __name__ == '__main__':
    main()
