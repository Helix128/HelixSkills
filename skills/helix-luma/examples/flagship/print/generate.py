#!/usr/bin/env python3
# CC0-1.0 dedication: HelixSkills contributors waive all copyright and related rights in these original fixtures, to the extent permitted by law.
"""Generate original PRI-01/02/03 sources, recipes and local review evidence."""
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
import time

import numpy as np
import PIL
from PIL import Image, ImageDraw, ImageOps

HERE = Path(__file__).resolve().parent
SKILL = HERE.parents[2]
SCRIPTS = SKILL / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import effects
import luma

CREATOR = 'HelixSkills contributors'
TITLES = {
    'PRI-01': 'Duotone tonal endpoints and geometric facial detail',
    'PRI-02': 'Two-ink registration, ordered overprint and protected precision',
    'PRI-03': 'Angled halftone detail, orientation and transparency',
}
SEEDS = {'PRI-01': 501, 'PRI-02': 502, 'PRI-03': 503}
SIZES = {'PRI-01': [240, 160], 'PRI-02': [320, 240], 'PRI-03': [256, 256]}
PROTECTED = {
    'PRI-01': [184, 122, 236, 158],
    'PRI-02': [230, 170, 316, 236],
    'PRI-03': [172, 200, 250, 250],
}
PAPERS = {'PRI-01': '#f4eedd', 'PRI-02': '#f4eedd', 'PRI-03': '#f4eedd'}
VISUAL = {
    'PRI-01': [
        'native one-pixel eye and mouth traits remain readable',
        'the 21-step tone order and navy/warm-paper endpoints are obvious',
        'saturated patches collapse to the declared two-color interpolation, not random third inks',
        'protected type and delivery-size tonal structure remain inspectable',
    ],
    'PRI-02': [
        'orange and teal remain distinguishable with axis-aligned registration fringes',
        'overlap reads as multiply overprint rather than RGBA replacement',
        'original block lettering stays legible and grain remains fine, not blotchy',
        'the precision patch is protected in primary, zero-grain alternative and edited render',
    ],
    'PRI-03': [
        'native angled circles remain distinct without giant stair-step rosettes',
        'small source dots may be missed by cell-center sampling but do not create giant cells',
        'protected type stays clear while adjacent tone is screened',
        'delivery preview moire is observed as a resize phenomenon, not auto-fixed',
    ],
}
NUMERIC = {
    'PRI-01': ['rec709-y-gamma-reference-2e-6', 'decoded-endpoints-exact-before-png',
               'monotonic-wedge', 'alpha-hidden-and-zero-mask-rgba-exact', 'repeat-png-byte-identical'],
    'PRI-02': ['independent-offset-scalar-reference-2e-6', 'opacity-082-and-1-equations-2e-6',
               'second-ink-nonincreasing-2e-6', 'seed-changes-noise-not-registration',
               'alpha-hidden-and-zero-mask-rgba-exact'],
    'PRI-03': ['exif6-raw192x256-oriented256x192-canvas256x256', 'srgb-icc-and-alpha-exact',
               'ideal-circle-areas-0-pi16-pi4', 'independent-antialiased-disk-mean-within-003',
               'hidden-and-zero-mask-rgba-exact'],
}

# Original 5x7 block glyphs: no downloaded font or third-party artwork is used.
GLYPHS = {
    'A': ['01110','10001','10001','11111','10001','10001','10001'],
    'B': ['11110','10001','10001','11110','10001','10001','11110'],
    'C': ['01111','10000','10000','10000','10000','10000','01111'],
    'D': ['11110','10001','10001','10001','10001','10001','11110'],
    'E': ['11111','10000','10000','11110','10000','10000','11111'],
    'F': ['11111','10000','10000','11110','10000','10000','10000'],
    'G': ['01111','10000','10000','10111','10001','10001','01111'],
    'H': ['10001','10001','10001','11111','10001','10001','10001'],
    'I': ['111','010','010','010','010','010','111'],
    'J': ['00111','00010','00010','00010','10010','10010','01100'],
    'K': ['10001','10010','10100','11000','10100','10010','10001'],
    'L': ['10000','10000','10000','10000','10000','10000','11111'],
    'M': ['10001','11011','10101','10101','10001','10001','10001'],
    'N': ['10001','11001','10101','10011','10001','10001','10001'],
    'O': ['01110','10001','10001','10001','10001','10001','01110'],
    'P': ['11110','10001','10001','11110','10000','10000','10000'],
    'Q': ['01110','10001','10001','10001','10101','10010','01101'],
    'R': ['11110','10001','10001','11110','10100','10010','10001'],
    'S': ['01111','10000','10000','01110','00001','00001','11110'],
    'T': ['11111','00100','00100','00100','00100','00100','00100'],
    'U': ['10001','10001','10001','10001','10001','10001','01110'],
    'V': ['10001','10001','10001','10001','10001','01010','00100'],
    'W': ['10001','10001','10001','10101','10101','10101','01010'],
    'X': ['10001','10001','01010','00100','01010','10001','10001'],
    'Y': ['10001','10001','01010','00100','00100','00100','00100'],
    'Z': ['11111','00001','00010','00100','01000','10000','11111'],
    '0': ['01110','10001','10011','10101','11001','10001','01110'],
    '1': ['010','110','010','010','010','010','111'],
    '2': ['01110','10001','00001','00010','00100','01000','11111'],
    '3': ['11110','00001','00001','01110','00001','00001','11110'],
    '4': ['00010','00110','01010','10010','11111','00010','00010'],
    '5': ['11111','10000','10000','11110','00001','00001','11110'],
    '6': ['01110','10000','10000','11110','10001','10001','01110'],
    '7': ['11111','00001','00010','00100','01000','01000','01000'],
    '8': ['01110','10001','10001','01110','10001','10001','01110'],
    '9': ['01110','10001','10001','01111','00001','00001','01110'],
    '.': ['0','0','0','0','0','1','1'],
    '-': ['000','000','000','111','000','000','000'],
    ' ': ['000'] * 7,
}


def block_text(draw, xy, text, fill, scale=1, gap=1):
    x0, y0 = xy
    cursor = x0
    for character in text.upper():
        glyph = GLYPHS.get(character, GLYPHS[' '])
        for row, bits in enumerate(glyph):
            for column, bit in enumerate(bits):
                if bit == '1':
                    x = cursor + column * scale
                    y = y0 + row * scale
                    draw.rectangle((x, y, x + scale - 1, y + scale - 1), fill=fill)
        cursor += (len(glyph[0]) + gap) * scale
    return cursor


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def save_rgba(path, array, icc=True):
    Image.fromarray(np.asarray(array, dtype=np.uint8), 'RGBA').save(
        path, icc_profile=luma.SRGB if icc else None)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def operation(name, **parameters):
    return {'op': name, 'version': 1, **parameters}


def recipe(size, layers):
    return {'version': 1, 'size': size, 'layers': layers}


def image_layer(path, operations=None, position=None):
    layer = {'type': 'image', 'path': path}
    if operations is not None:
        layer['operations'] = operations
    if position is not None:
        layer['position'] = position
    return layer


def write_render(root, recipe_name, spec, output_name, preview=None):
    save_json(root / recipe_name, spec)
    output = root / output_name
    if output.exists():
        output.unlink()
    command = [sys.executable, '-B', str(SCRIPTS / 'luma.py'), 'render',
               str(root / recipe_name), str(output), '--backend', 'cpu']
    if preview is not None:
        command.extend(['--preview', str(preview)])
    completed = subprocess.run(command, check=True, text=True, capture_output=True)
    return {'command': command, 'stdout': json.loads(completed.stdout), 'stderr': completed.stderr}


def display_image(path):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert('RGBA')
    background = Image.new('RGBA', image.size, (28, 32, 39, 255))
    draw = ImageDraw.Draw(background)
    step = max(4, min(image.size) // 16)
    for y in range(0, image.height, step):
        for x in range(0, image.width, step):
            if (x // step + y // step) % 2:
                draw.rectangle((x, y, min(image.width - 1, x + step - 1),
                                min(image.height - 1, y + step - 1)), fill=(53, 59, 67, 255))
    return Image.alpha_composite(background, image).convert('RGB')


def contact_sheet(root, entries):
    tiles = []
    for label, path in entries:
        image = display_image(root / path)
        if image.width > 340 or image.height > 280:
            image.thumbnail((340, 280), Image.Resampling.LANCZOS)
        else:
            scale = max(1, min(2, 320 // max(image.size)))
            image = image.resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST)
        tile = Image.new('RGB', (360, image.height + 40), (13, 17, 23))
        tile.paste(image, ((360 - image.width) // 2, 28))
        ImageDraw.Draw(tile).text((10, 8), label, fill=(235, 239, 244))
        tiles.append(tile)
    columns = min(3, len(tiles))
    rows = (len(tiles) + columns - 1) // columns
    height = max(tile.height for tile in tiles)
    sheet = Image.new('RGB', (columns * 360, rows * height), (13, 17, 23))
    for index, tile in enumerate(tiles):
        sheet.paste(tile, ((index % columns) * 360, (index // columns) * height))
    sheet.save(root / 'review/contact-sheet.png')


def crop_pair(root, left, right, box, output, scale=5, labels=('previous', 'result')):
    images = [display_image(root / path).crop(box) for path in (left, right)]
    images = [image.resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST)
              for image in images]
    result = Image.new('RGB', (sum(image.width for image in images) + 16,
                               max(image.height for image in images) + 28), (13, 17, 23))
    draw = ImageDraw.Draw(result)
    x = 0
    for label, image in zip(labels, images):
        draw.text((x + 6, 7), label, fill=(235, 239, 244))
        result.paste(image, (x, 28))
        x += image.width + 16
    result.save(root / output)


def mask_image(root, protected, size):
    mask = Image.new('L', size, 255)
    ImageDraw.Draw(mask).rectangle(protected, fill=0)
    mask.save(root / 'mask.png')


def mask_overlay(root, size):
    base = np.asarray(display_image(root / 'input.png'), dtype=np.float32)
    with Image.open(root / 'mask.png') as image:
        coverage = np.asarray(image.resize(size), dtype=np.float32) / 255
    tint = np.array([45, 210, 140], dtype=np.float32)
    result = base * (.7 + .3 * coverage[..., None]) + tint * (.18 * coverage[..., None])
    Image.fromarray(np.clip(result, 0, 255).astype(np.uint8), 'RGB').save(root / 'review/mask-overlay.png')


def make_pri01(root):
    rng = np.random.Generator(np.random.PCG64(SEEDS['PRI-01']))
    yy, xx = np.mgrid[:160, :240]
    base = np.clip(28 + yy * .12 + rng.integers(0, 4, (160, 240)), 0, 255).astype(np.uint8)
    pixels = np.stack((base, base, base, np.full_like(base, 255)), axis=-1)
    image = Image.fromarray(pixels, 'RGBA')
    draw = ImageDraw.Draw(image)
    for index in range(21):
        value = round(index * 255 / 20)
        draw.rectangle((12 + index * 10, 8, 21 + index * 10, 27), fill=(value, value, value, 255))
    colors = [(220,45,45),(30,160,65),(35,80,220),(25,190,205),(205,45,180),(235,205,35)]
    for index, color in enumerate(colors):
        draw.rectangle((12 + index * 35, 34, 40 + index * 35, 48), fill=(*color, 255))
    draw.ellipse((54, 50, 180, 157), fill=(185, 158, 137, 255), outline=(55, 50, 56, 255), width=2)
    draw.polygon(((54, 89), (80, 52), (135, 45), (180, 80), (180, 54), (54, 54)), fill=(38, 37, 47, 255))
    draw.line((84, 96, 103, 96), fill=(30, 30, 35, 255), width=1)
    draw.line((132, 96, 151, 96), fill=(30, 30, 35, 255), width=1)
    draw.point((94, 97), fill=(0, 0, 0, 255))
    draw.point((141, 97), fill=(0, 0, 0, 255))
    draw.line((117, 99, 113, 119, 120, 120), fill=(92, 79, 76, 255), width=1)
    draw.line((96, 133, 116, 137, 139, 131), fill=(45, 40, 43, 255), width=1)
    draw.line((104, 141, 128, 141), fill=(224, 208, 190, 255), width=1)
    draw.rectangle((186, 124, 234, 156), fill=(65, 76, 96, 255))
    block_text(draw, (197, 135), 'TYPE', (245, 225, 190, 255), 1)
    draw.line((190, 151, 228, 151), fill=(235, 65, 60, 255), width=1)
    array = np.asarray(image).copy()
    array[148:152, 2:8] = [210, 35, 165, 0]
    array[144:148, 2:8] = [90, 190, 225, 128]
    save_rgba(root / 'input.png', array)
    mask_image(root, PROTECTED['PRI-01'], (240, 160))
    previous = recipe([240, 160], [image_layer('input.png', [
        {'op': 'brightness_contrast', 'brightness': 0, 'contrast': 1.04}])])
    duo = operation('flagship.print.duotone', dark_color='#172b45', light_color='#f4eedd',
                    gamma=.9, mask='mask.png')
    primary = recipe([240, 160], [image_layer('previous.png', [duo])])
    edited = copy.deepcopy(primary)
    edited['layers'][0]['operations'][0]['gamma'] = 1.2
    saves = [
        write_render(root, 'previous-recipe.json', previous, 'previous.png'),
        write_render(root, 'recipe.json', primary, 'output.png'),
        write_render(root, 'edit-recipe.json', edited, 'edited.png'),
        write_render(root, 'delivery-recipe.json', primary, 'review/delivery-preview.png', preview=160),
    ]
    save_json(root / 'render-events.json', saves)
    mask_overlay(root, (240, 160))
    contact_sheet(root, [('original / wedge + authored face', 'input.png'),
                         ('previous / direct contrast 1.04', 'previous.png'),
                         ('native / navy warm-paper gamma .9', 'output.png'),
                         ('edited gamma 1.2 / same protected type', 'edited.png'),
                         ('mask application / precision protected', 'review/mask-overlay.png'),
                         ('actual CLI delivery preview 160', 'review/delivery-preview.png')])
    crop_pair(root, 'previous.png', 'output.png', (72, 78, 158, 148), 'review/critical-face.png', 5)
    crop_pair(root, 'previous.png', 'output.png', (8, 4, 226, 31), 'review/critical-wedge.png', 3)
    crop_pair(root, 'previous.png', 'output.png', tuple(PROTECTED['PRI-01']), 'review/critical-protected.png', 6)
    return []


def riso_operation(grain=.12):
    return operation('flagship.print.riso', paper_color='#f4eedd', seed=502,
                     grain=grain, grain_scale=3, mask='mask.png', inks=[
        {'color': '#dd7040', 'offset': [2, -1], 'density': 1, 'opacity': .82, 'gamma': 1},
        {'color': '#287d78', 'offset': [-2, 1], 'density': .65, 'opacity': .82, 'gamma': 1},
    ])


def make_pri02(root):
    yy, xx = np.mgrid[:240, :320]
    gradient = np.clip(224 - 36 * xx / 319 + 10 * np.sin(yy / 29), 0, 255).astype(np.uint8)
    pixels = np.stack((gradient, np.clip(gradient - 4, 0, 255),
                       np.clip(gradient - 10, 0, 255), np.full_like(gradient, 255)), axis=-1)
    image = Image.fromarray(pixels, 'RGBA')
    draw = ImageDraw.Draw(image)
    draw.polygon(((0, 142), (160, 72), (320, 122), (320, 170), (0, 210)), fill=(160, 166, 174, 255))
    draw.rectangle((18, 116, 218, 162), fill=(205, 202, 196, 255))
    draw.ellipse((192, 14, 298, 120), fill=(92, 96, 110, 255), outline=(25, 28, 35, 255), width=3)
    draw.ellipse((213, 35, 277, 99), fill=(215, 211, 202, 255), outline=(40, 43, 52, 255), width=2)
    draw.line((193, 95, 296, 39), fill=(25, 28, 35, 255), width=2)
    block_text(draw, (24, 30), 'RISO', (20, 24, 32, 255), 8)
    block_text(draw, (27, 116), 'PRINT', (40, 43, 50, 255), 4)
    draw.rectangle((232, 172, 314, 234), fill=(60, 78, 100, 255), outline=(240, 225, 195, 255), width=2)
    for index, color in enumerate(((235,94,65),(50,190,168),(240,210,80),(190,90,185))):
        draw.rectangle((238 + index * 17, 180, 250 + index * 17, 197), fill=(*color, 255))
    block_text(draw, (242, 205), 'REGISTER', (235, 230, 218, 255), 1)
    draw.line((239, 228, 305, 220), fill=(30, 30, 36, 255), width=1)
    array = np.asarray(image).copy()
    array[218:222, 304:309] = [225, 45, 180, 0]
    array[214:218, 304:309] = [60, 200, 225, 128]
    save_rgba(root / 'input.png', array)
    mask_image(root, PROTECTED['PRI-02'], (320, 240))
    previous = recipe([320, 240], [image_layer('input.png', [
        {'op': 'brightness_contrast', 'brightness': 0, 'contrast': 1.06}])])
    primary = recipe([320, 240], [image_layer('previous.png', [riso_operation()])])
    zero_grain = recipe([320, 240], [image_layer('previous.png', [riso_operation(0)])])
    edited = copy.deepcopy(primary)
    edited['layers'][0]['operations'][0]['grain'] = .20
    first_ink = copy.deepcopy(primary)
    first_ink['layers'][0]['operations'][0]['inks'][1]['opacity'] = 0
    saves = [
        write_render(root, 'previous-recipe.json', previous, 'previous.png'),
        write_render(root, 'first-ink-recipe.json', first_ink, 'first-ink.png'),
        write_render(root, 'recipe.json', primary, 'output.png'),
        write_render(root, 'alternative-recipe.json', zero_grain, 'alternative.png'),
        write_render(root, 'edit-recipe.json', edited, 'edited.png'),
        write_render(root, 'delivery-recipe.json', primary, 'review/delivery-preview.png', preview=200),
    ]
    step = np.full((12, 16, 4), 255, dtype=np.uint8)
    step[:, 8:, :3] = 255
    step[:, :8, :3] = 0
    save_rgba(root / 'offset-input.png', step)
    offset_spec = recipe([16, 12], [image_layer('offset-input.png', [riso_operation(0)])])
    offset_spec['layers'][0]['operations'][0].pop('mask')
    saves.append(write_render(root, 'offset-recipe.json', offset_spec, 'offset-output.png'))
    save_json(root / 'render-events.json', saves)
    mask_overlay(root, (320, 240))
    contact_sheet(root, [('original / own block vectors and emblem', 'input.png'),
                         ('previous / direct contrast 1.06', 'previous.png'),
                         ('first ink / downstream opacity zero', 'first-ink.png'),
                         ('native / orange then teal grain .12', 'output.png'),
                         ('independent branch / grain zero', 'alternative.png'),
                         ('edited grain .20 / protected control', 'edited.png'),
                         ('mask application / precision protected', 'review/mask-overlay.png'),
                         ('actual CLI delivery preview 200', 'review/delivery-preview.png')])
    crop_pair(root, 'first-ink.png', 'output.png', (12, 16, 188, 112), 'review/critical-registration.png', 3,
              labels=('first ink', 'ordered overprint'))
    crop_pair(root, 'alternative.png', 'output.png', (8, 100, 214, 174), 'review/critical-grain.png', 3,
              labels=('grain zero', 'grain .12'))
    crop_pair(root, 'previous.png', 'output.png', tuple(PROTECTED['PRI-02']), 'review/critical-protected.png', 5)
    return [{
        'id': 'PRI-02-zero-grain-registration', 'input': 'input.png', 'previous': 'previous.png',
        'recipe': 'alternative-recipe.json', 'output': 'alternative.png', 'alternative_branch': True,
        'expected': {'size': [320, 240], 'numeric': NUMERIC['PRI-02'], 'visual_evidence': VISUAL['PRI-02']},
        'review': {'status': 'unreviewed', 'reviewer': None, 'date': None, 'notes': None},
    }]


def oriented_backing(path):
    yy, xx = np.mgrid[:192, :256]
    pixels = np.empty((192, 256, 3), dtype=np.uint8)
    pixels[..., 0] = np.clip(26 + xx * .10 + yy * .05, 0, 255)
    pixels[..., 1] = np.clip(38 + xx * .06 + yy * .10, 0, 255)
    pixels[..., 2] = np.clip(53 + xx * .12 + yy * .06, 0, 255)
    oriented = Image.fromarray(pixels, 'RGB')
    draw = ImageDraw.Draw(oriented)
    for offset in range(-100, 300, 24):
        draw.line((offset, 191, offset + 100, 0), fill=(69, 84, 103), width=1)
    raw = oriented.transpose(Image.Transpose.ROTATE_90)
    exif = raw.getexif(); exif[274] = 6
    raw.save(path, exif=exif, icc_profile=luma.SRGB)


def make_pri03(root):
    oriented_backing(root / 'backing.png')
    yy, xx = np.mgrid[:256, :256].astype(np.float64)
    radial = np.clip(1 - np.hypot(xx - 72, yy - 78) / 92, 0, 1)
    linear = .12 + .78 * xx / 255
    tone = np.where(xx < 128, radial, linear)
    neutral = np.rint(255 * (1 - tone)).astype(np.uint8)
    rgba = np.empty((256, 256, 4), dtype=np.uint8)
    rgba[..., 0] = neutral
    rgba[..., 1] = np.clip(neutral.astype(np.int16) + 4, 0, 255)
    rgba[..., 2] = np.clip(neutral.astype(np.int16) + 9, 0, 255)
    rgba[..., 3] = 255
    image = Image.fromarray(rgba, 'RGBA')
    draw = ImageDraw.Draw(image)
    for offset in (0, 9, 18):
        draw.line((12 + offset, 180, 106 + offset, 86), fill=(12, 17, 26, 255), width=1)
    for x, y in ((146, 34), (156, 52), (166, 70), (156, 102), (146, 118), (118, 154), (130, 170)):
        draw.point((x, y), fill=(0, 0, 0, 255))
    draw.rectangle((174, 202, 248, 248), fill=(205, 202, 190, 255), outline=(35, 45, 58, 255), width=1)
    block_text(draw, (186, 211), 'TYPE', (28, 36, 47, 255), 2)
    block_text(draw, (186, 232), '17.5', (120, 45, 42, 255), 1)
    array = np.asarray(image).copy()
    transparent = ((xx - 210) ** 2 + (yy - 58) ** 2) < 28 ** 2
    array[..., :3][transparent] = [215, 45, 170]
    array[..., 3][transparent] = 0
    partial = ((xx - 208) ** 2 + (yy - 126) ** 2) < 24 ** 2
    array[..., 3][partial] = 128
    save_rgba(root / 'input.png', array)
    mask_image(root, PROTECTED['PRI-03'], (256, 256))
    legacy = {'op': 'brightness_contrast', 'brightness': 0, 'contrast': 1.02}
    screen = operation('flagship.print.halftone', cell_size=7, angle=17.5, shape='circle',
                       ink_color='#172b35', paper_color='#f4eedd', dot_gain=1,
                       antialias=.8, mask='mask.png')
    def spec(operations):
        return recipe([256, 256], [image_layer('backing.png', position=[0, 32]),
                                  image_layer('input.png', operations)])
    previous = spec([legacy])
    primary = spec([legacy, screen])
    edited = copy.deepcopy(primary)
    edited['layers'][1]['operations'][1]['dot_gain'] = 1.25
    saves = [
        write_render(root, 'previous-recipe.json', previous, 'previous.png'),
        write_render(root, 'recipe.json', primary, 'output.png'),
        write_render(root, 'edit-recipe.json', edited, 'edited.png'),
        write_render(root, 'delivery-recipe.json', primary, 'review/delivery-preview.png', preview=160),
    ]
    save_json(root / 'render-events.json', saves)
    mask_overlay(root, (256, 256))
    # Native flat-darkness controls demonstrate the inscribed disk, including d=1 corners.
    panels = []
    for darkness in (0, .25, 1):
        source = np.full((56, 56, 4), 255, dtype=np.float32)
        source[..., :3] = 1 - darkness
        rendered = effects.apply(source, {'op': 'flagship.print.halftone', 'cell_size': 7,
                                         'angle': 0, 'shape': 'circle', 'antialias': .25}, root)
        panel = luma.png_image(rendered).convert('RGB').resize((168, 168), Image.Resampling.NEAREST)
        canvas = Image.new('RGB', (180, 194), (13, 17, 23))
        canvas.paste(panel, (6, 24))
        ImageDraw.Draw(canvas).text((8, 7), f'd={darkness:g}; ideal d*pi/4', fill=(235, 239, 244))
        panels.append(canvas)
    controls = Image.new('RGB', (540, 194), (13, 17, 23))
    for index, panel in enumerate(panels):
        controls.paste(panel, (index * 180, 0))
    controls.save(root / 'review/circle-controls.png')
    contact_sheet(root, [('RGBA radial/linear target on checkerboard', 'input.png'),
                         ('EXIF6 backing / oriented 256x192', 'backing.png'),
                         ('previous / direct contrast 1.02', 'previous.png'),
                         ('native / 7 px 17.5 degree circles AA .8', 'output.png'),
                         ('edited dot gain 1.25 / protected type', 'edited.png'),
                         ('flat disk controls / d1 leaves corners', 'review/circle-controls.png'),
                         ('actual CLI delivery preview 160', 'review/delivery-preview.png')])
    crop_pair(root, 'previous.png', 'output.png', (26, 26, 132, 142), 'review/critical-dots.png', 4)
    crop_pair(root, 'previous.png', 'output.png', (126, 20, 188, 182), 'review/critical-one-pixel.png', 4)
    crop_pair(root, 'previous.png', 'output.png', tuple(PROTECTED['PRI-03']), 'review/critical-protected.png', 5)
    return []


def image_dimensions(path):
    with Image.open(path) as source:
        return {'raw': list(source.size), 'oriented': list(ImageOps.exif_transpose(source).size),
                'exif_orientation': source.getexif().get(274, 1),
                'icc': 'normalized deterministic luma.SRGB' if source.info.get('icc_profile') else 'untagged sRGB input'}


def write_manifest(root, fixture_id, alternatives):
    input_name = 'input.png'
    auxiliary = {'mask': 'mask.png'}
    if fixture_id == 'PRI-02':
        auxiliary.update({'offset_input': 'offset-input.png', 'offset_output': 'offset-output.png',
                          'first_ink_previous': 'first-ink.png'})
    if fixture_id == 'PRI-03':
        auxiliary['exif_backing'] = 'backing.png'
    for alternative in alternatives:
        alternative['expected']['sha256'] = sha256(root / alternative['output'])
    crops = {
        'PRI-01': ['review/critical-face.png', 'review/critical-wedge.png', 'review/critical-protected.png'],
        'PRI-02': ['review/critical-registration.png', 'review/critical-grain.png', 'review/critical-protected.png'],
        'PRI-03': ['review/critical-dots.png', 'review/critical-one-pixel.png', 'review/critical-protected.png'],
    }
    evidence = {
        'contact_sheet': 'review/contact-sheet.png', 'native_crops': crops[fixture_id],
        'delivery_preview': 'review/delivery-preview.png', 'mask_overlay': 'review/mask-overlay.png',
        'previous_recipe': 'previous-recipe.json', 'edited_recipe': 'edit-recipe.json',
        'edited_output': 'edited.png', 'events': 'render-events.json',
        'crop_boxes_native': {path: list(box) for path, box in zip(crops[fixture_id], (
            [(72,78,158,148),(8,4,226,31),tuple(PROTECTED['PRI-01'])] if fixture_id == 'PRI-01' else
            [(12,16,188,112),(8,100,214,174),tuple(PROTECTED['PRI-02'])] if fixture_id == 'PRI-02' else
            [(26,26,132,142),(126,20,188,182),tuple(PROTECTED['PRI-03'])]))},
    }
    if fixture_id == 'PRI-02':
        evidence.update({'first_ink_recipe': 'first-ink-recipe.json', 'first_ink_previous': 'first-ink.png',
                         'offset_recipe': 'offset-recipe.json', 'offset_output': 'offset-output.png'})
    if fixture_id == 'PRI-03':
        evidence['circle_controls'] = 'review/circle-controls.png'
    value = {
        'schema_version': 1, 'id': fixture_id, 'family': 'print', 'title': TITLES[fixture_id],
        'origin': {'kind': 'original-procedural', 'creator': CREATOR,
                   'description': TITLES[fixture_id] + '; original pixels, geometry and 5x7 block glyphs from generate.py',
                   'source_url': None},
        'license_permission': {'spdx': 'CC0-1.0', 'permission': "Author's CC0 dedication; no external artwork, font or network source",
                               'evidence': '../generate.py license header'},
        'attribution': f'{CREATOR} — {TITLES[fixture_id]} (CC0-1.0)',
        'generator': {'entry': '../generate.py', 'variant': fixture_id,
                      'command': f'python -B generate.py --fixture {fixture_id} --seed {SEEDS[fixture_id]} --out .',
                      'dependencies': ['Pillow>=10.1', 'numpy>=1.24'], 'algorithm_version': 1,
                      'sha256': sha256(HERE / 'generate.py')},
        'seed': SEEDS[fixture_id], 'input': input_name, 'input_sha256': sha256(root / input_name),
        'source_dimensions': image_dimensions(root / input_name),
        'auxiliary_inputs': {key: {'path': path, 'sha256': sha256(root / path), 'dimensions': image_dimensions(root / path)}
                             for key, path in auxiliary.items()},
        'previous': 'previous.png', 'recipe': 'recipe.json', 'output': 'output.png', 'alternatives': alternatives,
        'runtime': {'python': platform.python_version(), 'pillow': PIL.__version__,
                    'numpy': np.__version__, 'platform': platform.platform()},
        'material': {'paper_color': PAPERS[fixture_id], 'working_space': 'linear-sRGB; Rec.709',
                     'input_profile': 'sRGB through established luma.load; output ICC is luma.SRGB',
                     'claim': 'local deterministic appearance only; no measured press, fluorescent ink or spectral profile'},
        'expected': {'size': SIZES[fixture_id], 'sha256': sha256(root / 'output.png'),
                     'numeric': NUMERIC[fixture_id], 'visual_evidence': VISUAL[fixture_id]},
        'evidence': evidence,
        'review': {'status': 'unreviewed', 'reviewer': None, 'date': None, 'notes': None},
    }
    save_json(root / 'manifest.json', value)


def generate(fixture_id, out):
    root = out if out.name == fixture_id else out / fixture_id
    root.mkdir(parents=True, exist_ok=True)
    (root / 'review').mkdir(exist_ok=True)
    alternatives = {'PRI-01': make_pri01, 'PRI-02': make_pri02, 'PRI-03': make_pri03}[fixture_id](root)
    write_manifest(root, fixture_id, alternatives)
    print(json.dumps({'fixture': fixture_id, 'output': str(root / 'output.png'),
                      'sha256': sha256(root / 'output.png'), 'review': 'unreviewed'}))


def benchmark():
    rows = []
    for fixture_id in TITLES:
        root = HERE / fixture_id
        spec = json.loads((root / 'recipe.json').read_text())
        durations = []
        fingerprints = []
        for _ in range(3):
            start = time.perf_counter()
            data, events = luma.render(spec, root, 'cpu')
            durations.append((time.perf_counter() - start) * 1000)
            fingerprints.append(hashlib.sha256(np.ascontiguousarray(data).tobytes()).hexdigest())
            assert all(event['backend'] == 'cpu' for event in events)
        rows.append({'fixture': fixture_id, 'seed': SEEDS[fixture_id], 'array_shape': list(data.shape),
                     'trials': 3, 'milliseconds': durations, 'median_ms': sorted(durations)[1],
                     'float32_sha256': fingerprints, 'byte_identical_float32': len(set(fingerprints)) == 1})
    save_json(HERE / 'performance.json', {
        'scope': 'three primary fixture CPU renders only; not a full-corpus or cross-runtime performance claim',
        'runtime': {'python': platform.python_version(), 'pillow': PIL.__version__,
                    'numpy': np.__version__, 'platform': platform.platform()}, 'benchmarks': rows})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture', choices=tuple(TITLES))
    parser.add_argument('--seed', type=int)
    parser.add_argument('--out', type=Path, default=HERE)
    parser.add_argument('--benchmark', action='store_true')
    args = parser.parse_args(argv)
    if args.benchmark:
        benchmark()
        return 0
    fixtures = [args.fixture] if args.fixture else list(TITLES)
    for fixture_id in fixtures:
        if args.seed is not None and args.seed != SEEDS[fixture_id]:
            parser.error(f'{fixture_id} requires normative seed {SEEDS[fixture_id]}')
        generate(fixture_id, args.out.resolve())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
