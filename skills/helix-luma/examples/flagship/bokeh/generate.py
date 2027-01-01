#!/usr/bin/env python3
# CC0-1.0 dedication: HelixSkills contributors waive all copyright and related rights in these original fixtures, to the extent permitted by law.
"""Generate original BOK-01/02/03 assets, editable recipes and real CPU renders."""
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
from PIL import Image, ImageDraw, ImageOps

HERE = Path(__file__).resolve().parent
SKILL = HERE.parents[2]
SCRIPTS = SKILL / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import luma

CREATOR = 'HelixSkills contributors'
SEEDS = {'BOK-01': 301, 'BOK-02': 302, 'BOK-03': 303}
SIZES = {'BOK-01': [161, 161], 'BOK-02': [240, 160], 'BOK-03': [192, 128]}
TITLES = {
    'BOK-01': 'Aperture highlights and calibration',
    'BOK-02': 'Three authored raw-depth planes',
    'BOK-03': 'Transparent near/far boundary on two backings',
}
VISUAL = {
    'BOK-01': [
        'five warm/cool highlights read as soft sampled circular bokeh, not Gaussian blobs or shifted pairs',
        'rotation produces no image translation and the aperture remains softly sampled without a faceted-shape claim',
        'the opaque gray ramp and thin foreground line retain understandable source structure',
    ],
    'BOK-02': [
        'the white-depth near silhouette remains sharp at focus 1 while far point lights defocus',
        'the code-140 middle panel has intermediate blur and the raw three-plane layout remains legible',
        'the protected checker is exact; residual contour spill is inspected without claiming correct occlusion',
    ],
    'BOK-03': [
        'the sharp teal near silhouette does not acquire an obvious background-colored hole',
        'antialiased edges show neither magenta hidden-RGB fringe nor a straight-RGB dark halo on white or charcoal',
        'one-pixel layer/depth boundaries and independently filtered emissive details remain inspectable on both backings',
    ],
}
NUMERIC = {
    'BOK-01': [
        'independent-73-tap-impulse-reference-2e-6-before-quantization',
        'flat-opaque-interior-mean-2e-5', 'radius-zero-exact', 'rotation-energy-invariant',
        'quadratic-linear-energy-and-lower-continuity-variation', 'sampled-compatibility-default',
        'outside-image-alpha-fixed-denominator', 'source-sha-no-overwrite',
    ],
    'BOK-02': [
        'literal-raw-codes-255-140-25-no-gamma', 'focus-plane-r-o-zero-exact',
        'r255-zero-r140-1495/153-r25-13', 'independent-normalized-depth-gather-2e-5',
        'exact-code-focus-hidden-rgb-and-nonzero-radius-neighbors', 'quadratic-depth-scalar-reference',
        'background-variance-and-mean', 'mask-zero-exact', 'bad-map-cli-exit-2-no-output',
    ],
    'BOK-03': [
        'independent-same-tap-premultiplied-rgba-2e-5', 'quadratic-linear-rgba-continuity',
        'transparent-output-rgb-zero',
        'zero-and-partial-mask-current-compositor', 'hidden-123-45-67-exact-at-zero-mask',
        'white-and-charcoal-independent-branches', 'source-sha-no-overwrite',
    ],
}
LIMITATIONS = (
    'Screen-space sampled scatter-as-gather only: no measured lens PSF, physical optics, '
    'occlusion/disocclusion recovery or transparent-optics simulation. Depth-map edges '
    'can retain spill and aperture aliases; one-pixel layer boundaries are not semantic geometry.'
)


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


def render(root, recipe_name, output_name, backend='cpu'):
    output = root / output_name
    if output.exists():
        output.unlink()
    command = [sys.executable, '-B', str(SCRIPTS / 'luma.py'), 'render',
               str(root / recipe_name), str(output), '--backend', backend]
    completed = subprocess.run(command, check=True, text=True, capture_output=True)
    result = json.loads(completed.stdout)
    return {
        'recipe': recipe_name,
        'output': output_name,
        'backend_requested': backend,
        'command': command,
        'delivery_dimensions': result['size'],
        'result': result,
        'stderr': completed.stderr,
    }


def write_render(root, recipe_name, spec, output_name):
    save_json(root / recipe_name, spec)
    return render(root, recipe_name, output_name)


def display(path, backing=(29, 32, 38)):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert('RGBA')
    background = Image.new('RGBA', image.size, (*backing, 255))
    draw = ImageDraw.Draw(background)
    step = max(4, min(image.size) // 12)
    for y in range(0, image.height, step):
        for x in range(0, image.width, step):
            if (x // step + y // step) % 2:
                draw.rectangle((x, y, min(image.width - 1, x + step - 1),
                                min(image.height - 1, y + step - 1)), fill=(55, 60, 68, 255))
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
    columns = 2 if len(tiles) < 7 else 3
    rows = (len(tiles) + columns - 1) // columns
    row_height = max(tile.height for tile in tiles)
    sheet = Image.new('RGB', (columns * 440, rows * row_height), (13, 17, 23))
    for index, tile in enumerate(tiles):
        sheet.paste(tile, ((index % columns) * 440, (index // columns) * row_height))
    target = root / 'review/contact-sheet.png'
    target.parent.mkdir(exist_ok=True)
    sheet.save(target)


def crop_pair(root, left, right, box, output, scale=5, labels=('previous', 'result')):
    images = [display(root / filename).crop(box) for filename in (left, right)]
    images = [image.resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST)
              for image in images]
    result = Image.new('RGB', (sum(image.width for image in images) + 16,
                               max(image.height for image in images) + 42), (13, 17, 23))
    draw = ImageDraw.Draw(result)
    x = 0
    for label, image in zip(labels, images):
        draw.text((x + 6, 7), f'{label} | native crop {box} | _observed self-review', fill=(235, 239, 244))
        result.paste(image, (x, 28))
        x += image.width + 16
    target = root / output
    target.parent.mkdir(exist_ok=True)
    result.save(target)


def save_mask(path, coverage):
    coverage = np.asarray(coverage, dtype=np.uint8)
    rgba = np.zeros((*coverage.shape, 4), dtype=np.uint8)
    rgba[..., 0] = coverage
    rgba[..., 3] = 255
    Image.fromarray(rgba, 'RGBA').save(path)


def mask_overlay(root, source, mask, output='review/mask-overlay.png'):
    base = display(root / source).convert('RGBA')
    coverage = luma.coverage(mask, root, list(base.size))
    red = np.zeros((*coverage.shape, 4), dtype=np.uint8)
    red[..., 0] = 255
    red[..., 3] = np.rint((1 - coverage) * 90).astype(np.uint8)
    target = root / output
    target.parent.mkdir(exist_ok=True)
    Image.alpha_composite(base, Image.fromarray(red, 'RGBA')).convert('RGB').save(target)


def bok01(root):
    rng = np.random.Generator(np.random.PCG64(SEEDS['BOK-01']))
    pixels = np.zeros((161, 161, 4), dtype=np.uint8)
    pixels[..., 3] = 255
    # Each light has an authored 2x2 bilinear sub-pixel footprint with four
    # emissive sub-samples. Expected energy is measured from the actual linear
    # pixels, so the authored gain does not alter the independent kernel check.
    lights = [
        (27, 28, (255, 236, 202)),
        (78, 23, (205, 239, 255)),
        (131, 42, (255, 244, 215)),
        (31, 124, (185, 225, 255)),
        (126, 126, (255, 214, 184)),
    ]
    energies = rng.uniform(.82, 1.0, len(lights))
    phases = rng.uniform(.2, .8, (len(lights), 2))
    for (x, y, color), energy, (phase_x, phase_y) in zip(lights, energies, phases):
        color = np.asarray(color, dtype=np.float64) * energy * 4
        for dy in range(2):
            for dx in range(2):
                weight = (1 - abs(dx - phase_x)) * (1 - abs(dy - phase_y))
                pixels[y+dy, x+dx, :3] = np.rint(color * weight).astype(np.uint8)
    for index in range(16):
        value = round(18 + index * 222 / 15)
        pixels[78:87, 6 + index * 5:11 + index * 5, :3] = value
    image = Image.fromarray(pixels, 'RGBA')
    draw = ImageDraw.Draw(image)
    draw.line((85, 100, 153, 69), fill=(164, 173, 183, 255), width=1)
    draw.line((87, 102, 155, 71), fill=(55, 62, 73, 255), width=1)
    image.save(root / 'input.png')

    sampled = operation('flagship.bokeh.lens', radius=10, samples=36, rotation=11)
    smooth = operation('flagship.bokeh.lens', radius=10, aperture='quadratic')
    previous_spec = recipe(SIZES['BOK-01'], [image_layer('input.png')])
    baseline_spec = recipe(SIZES['BOK-01'], [image_layer('input.png', [sampled])])
    primary_spec = recipe(SIZES['BOK-01'], [image_layer('input.png', [smooth])])
    coverage = np.full((161, 161), 255, dtype=np.uint8)
    coverage[74:91, 3:84] = 0
    save_mask(root / 'mask.png', coverage)
    edited_spec = copy.deepcopy(primary_spec)
    edited_spec['layers'][0]['operations'][0].update(radius=14, mask='mask.png')
    events = [
        write_render(root, 'previous-recipe.json', previous_spec, 'previous.png'),
        write_render(root, 'baseline-recipe.json', baseline_spec, 'baseline.png'),
        write_render(root, 'recipe.json', primary_spec, 'output.png'),
        write_render(root, 'edit-recipe.json', edited_spec, 'edited.png'),
    ]
    save_json(root / 'render-events.json', events)
    mask_overlay(root, 'input.png', 'mask.png')
    contact_sheet(root, [
        ('original / five isolated lights, ramp, line', 'input.png'),
        ('previous / actual no-op source stage', 'previous.png'),
        ('sampled baseline / golden-angle r10 s36 rot11', 'baseline.png'),
        ('quadratic / continuous finite radial aperture r10', 'output.png'),
        ('edited / quadratic r14 + canonical red mask', 'edited.png'),
        ('mask / protected ramp in red', 'review/mask-overlay.png'),
    ])
    crops = {
        'review/critical-aperture.png': [11, 11, 46, 46],
        'review/critical-ramp-line.png': [0, 68, 161, 110],
    }
    crop_pair(root, 'baseline.png', 'output.png', crops['review/critical-aperture.png'],
              'review/critical-aperture.png', 9, labels=('sampled baseline', 'quadratic'))
    crop_pair(root, 'previous.png', 'edited.png', crops['review/critical-ramp-line.png'],
              'review/critical-ramp-line.png', 4, labels=('source', 'edited / protected ramp'))
    alternative = {
        'id': 'BOK-01-sampled-baseline', 'input': 'input.png', 'previous': 'previous.png',
        'recipe': 'baseline-recipe.json', 'output': 'baseline.png', 'alternative_branch': True,
        'expected': {'size': SIZES['BOK-01'], 'sha256': sha256(root / 'baseline.png'),
                     'numeric': NUMERIC['BOK-01'], 'visual_evidence': VISUAL['BOK-01']},
        'review': {'status': 'unreviewed', 'reviewer': None, 'date': None, 'notes': None},
    }
    return {'sources': ['input.png', 'mask.png'], 'alternatives': [alternative], 'crop_boxes': crops,
            'input': 'input.png'}


def bok02(root):
    rng = np.random.Generator(np.random.PCG64(SEEDS['BOK-02']))
    height, width = 160, 240
    noise = rng.integers(0, 5, (height, width, 1), dtype=np.uint8)
    base = np.array([6, 10, 18], dtype=np.uint8)
    pixels = np.empty((height, width, 4), dtype=np.uint8)
    pixels[...,:3] = np.clip(base + noise, 0, 255)
    pixels[..., 3] = 255
    far_lights = [
        (18, 24, (255, 210, 133)), (155, 18, (145, 211, 255)),
        (218, 28, (255, 230, 179)), (178, 119, (138, 197, 255)),
        (222, 129, (255, 178, 112)), (137, 26, (238, 242, 255)),
        (17, 111, (172, 215, 255)),
    ]
    for x, y, color in far_lights:
        pixels[y, x, :3] = color
    pixels[29, 220, :3] = (255, 214, 160)
    pixels[28:31, 219:222, 3] = 255

    near_image = Image.new('L', (width, height), 0)
    near_draw = ImageDraw.Draw(near_image)
    near_draw.ellipse((51, 17, 87, 53), fill=255)
    near_draw.polygon([(59, 48), (82, 48), (98, 77), (94, 124), (111, 151),
                       (48, 151), (55, 116), (43, 86)], fill=255)
    near = np.asarray(near_image) == 255
    panel = np.zeros((height, width), dtype=bool)
    panel[43:140, 104:208] = True
    pixels[panel, :3] = (27, 36, 50)
    panel_image = Image.fromarray(pixels, 'RGBA')
    draw = ImageDraw.Draw(panel_image)
    draw.rectangle((104, 43, 207, 139), outline=(75, 91, 110, 255), width=1)
    for x in (118, 145, 174, 197):
        draw.line((x, 49, x, 132), fill=(42, 55, 71, 255), width=1)
    for x, y, color in ((123, 62, (255, 190, 111)), (151, 89, (188, 220, 255)),
                        (188, 116, (255, 215, 147)), (131, 118, (150, 206, 255))):
        draw.point((x, y), fill=(*color, 255))
    pixels = np.asarray(panel_image).copy()
    yy = np.arange(height, dtype=np.float32)[:, None]
    shade = np.clip(.78 + yy / 480, 0, 1)
    teal = np.array([56, 171, 166], dtype=np.float32)
    shade = np.broadcast_to(shade, (height, width))
    pixels[near, :3] = np.rint(teal[None, :] * shade[near][:, None]).astype(np.uint8)
    # Fine authored near-plane marks make the exact focal identity visible.
    source = Image.fromarray(pixels, 'RGBA')
    draw = ImageDraw.Draw(source)
    draw.line((58, 67, 86, 67), fill=(172, 232, 218, 255), width=1)
    draw.line((54, 96, 92, 96), fill=(31, 104, 110, 255), width=1)
    draw.point((64, 34), fill=(225, 246, 225, 255))
    for y in (139, 145):
        for x in range(12, 35, 4):
            draw.rectangle((x, y, x + 3, y + 5), fill=(224, 230, 224, 255) if (x // 4 + y) % 2 else (20, 25, 30, 255))
    source.save(root / 'input.png')

    depth = np.full((height, width), 25, dtype=np.uint8)
    depth[panel] = 140
    depth[near] = 255
    raw = Image.fromarray(depth, 'L')
    exif = Image.Exif()
    exif[274] = 6
    raw.transpose(Image.Transpose.ROTATE_90).save(root / 'depth.png', exif=exif)
    # Literal encoded values after EXIF transposition, not color/gamma expectations.
    with Image.open(root / 'depth.png') as check:
        assert check.size == (160, 240) and check.getexif().get(274) == 6
        assert check.mode == 'L' and not check.info.get('icc_profile')
        oriented_codes = np.asarray(ImageOps.exif_transpose(check))
        assert int(oriented_codes[34, 64]) == 255
        assert int(oriented_codes[62, 123]) == 140
        assert int(oriented_codes[18, 155]) == 25

    mask = np.full((height, width), 255, dtype=np.uint8)
    mask[136:158, 9:38] = 0
    save_mask(root / 'mask.png', mask)
    preparation = operation('brightness_contrast', brightness=.01, contrast=1.03)
    depth_op = operation('flagship.bokeh.depth', depth='depth.png', focus=1.0,
                         depth_scale=.60, max_radius=13, samples=24, rotation=0,
                         depth_tolerance=.025, mask='mask.png')
    smooth_op = operation('flagship.bokeh.depth', depth='depth.png', focus=1.0,
                          depth_scale=.60, max_radius=13, aperture='quadratic',
                          depth_tolerance=.025, mask='mask.png')
    previous_spec = recipe(SIZES['BOK-02'], [image_layer('input.png', [preparation])])
    baseline_spec = recipe(SIZES['BOK-02'], [image_layer('input.png', [preparation, depth_op])])
    primary_spec = recipe(SIZES['BOK-02'], [image_layer('input.png', [preparation, smooth_op])])
    edited_spec = copy.deepcopy(primary_spec)
    edited_spec['layers'][0]['operations'][1]['max_radius'] = 17
    edited_mask = mask.copy()
    edited_mask[103:151, 45:104] = 0
    save_mask(root / 'edit-mask.png', edited_mask)
    edited_spec['layers'][0]['operations'][1]['mask'] = 'edit-mask.png'
    events = [
        write_render(root, 'previous-recipe.json', previous_spec, 'previous.png'),
        write_render(root, 'baseline-recipe.json', baseline_spec, 'baseline.png'),
        write_render(root, 'recipe.json', primary_spec, 'output.png'),
        write_render(root, 'edit-recipe.json', edited_spec, 'edited.png'),
    ]
    save_json(root / 'render-events.json', events)
    mask_overlay(root, 'previous.png', 'mask.png')
    contact_sheet(root, [
        ('original / three authored visual planes', 'input.png'),
        ('raw L depth / literal 255, 140, 25', 'depth.png'),
        ('previous / real preparation stage', 'previous.png'),
        ('sampled baseline / focus 1 r13 s24', 'baseline.png'),
        ('quadratic / continuous depth aperture r13', 'output.png'),
        ('mask / tiny protected checker', 'review/mask-overlay.png'),
        ('edited / quadratic r17 + near control mask', 'edited.png'),
    ])
    crops = {
        'review/critical-focus-contour.png': [35, 8, 116, 158],
        'review/critical-mid-far.png': [112, 8, 237, 145],
        'review/critical-protected-control.png': [6, 130, 42, 160],
    }
    crop_pair(root, 'baseline.png', 'output.png', crops['review/critical-focus-contour.png'],
              'review/critical-focus-contour.png', 3, labels=('sampled baseline', 'quadratic'))
    crop_pair(root, 'baseline.png', 'output.png', crops['review/critical-mid-far.png'],
              'review/critical-mid-far.png', 3, labels=('sampled baseline', 'quadratic'))
    crop_pair(root, 'previous.png', 'output.png', crops['review/critical-protected-control.png'],
              'review/critical-protected-control.png', 8)
    alternative = {
        'id': 'BOK-02-sampled-baseline', 'input': 'input.png', 'previous': 'previous.png',
        'recipe': 'baseline-recipe.json', 'output': 'baseline.png', 'alternative_branch': True,
        'expected': {'size': SIZES['BOK-02'], 'sha256': sha256(root / 'baseline.png'),
                     'numeric': NUMERIC['BOK-02'], 'visual_evidence': VISUAL['BOK-02']},
        'review': {'status': 'unreviewed', 'reviewer': None, 'date': None, 'notes': None},
    }
    return {'sources': ['input.png', 'depth.png', 'mask.png', 'edit-mask.png'],
            'alternatives': [alternative], 'crop_boxes': crops, 'input': 'input.png'}


def bok03(root):
    width, height = SIZES['BOK-03']
    rng = np.random.Generator(np.random.PCG64(SEEDS['BOK-03']))
    scale = 4
    geometry_hi = Image.new('L', (width * scale, height * scale), 0)
    geometry_draw = ImageDraw.Draw(geometry_hi)
    geometry_draw.rounded_rectangle((45*scale, 17*scale, 140*scale, 108*scale),
                                    radius=25*scale, fill=255)
    geometry_draw.polygon([(49*scale, 49*scale), (143*scale, 49*scale),
                           (143*scale, 88*scale), (49*scale, 88*scale)], fill=255)
    geometry = np.asarray(geometry_hi.resize((width, height), Image.Resampling.LANCZOS))
    cutout_hi = Image.new('RGBA', (width*scale, height*scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(cutout_hi)
    draw.rounded_rectangle((45*scale, 17*scale, 140*scale, 108*scale),
                           radius=25*scale, fill=(48, 174, 164, 255))
    draw.polygon([(49*scale, 49*scale), (143*scale, 49*scale),
                  (143*scale, 88*scale), (49*scale, 88*scale)], fill=(48, 174, 164, 255))
    draw.rounded_rectangle((59*scale, 31*scale, 94*scale, 92*scale), radius=9*scale,
                           fill=(82, 207, 192, 135))
    draw.line((61*scale, 65*scale, 132*scale, 65*scale), fill=(163, 233, 214, 255), width=scale)
    draw.line((67*scale, 69*scale, 128*scale, 69*scale), fill=(25, 111, 117, 255), width=scale)
    cutout = np.asarray(cutout_hi.resize((width, height), Image.Resampling.LANCZOS)).copy()
    cutout[..., :3][cutout[..., 3] == 0] = (123, 45, 67)
    Image.fromarray(cutout, 'RGBA').save(root / 'cutout.png')

    background_hi = Image.new('RGBA', (width*scale, height*scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(background_hi)
    draw.ellipse((17*scale, 20*scale, 37*scale, 40*scale), fill=(255, 198, 101, 255))
    draw.rectangle((23*scale, 16*scale, 31*scale, 44*scale), fill=(255, 232, 173, 255))
    draw.ellipse((158*scale, 73*scale, 180*scale, 95*scale), fill=(132, 209, 255, 255))
    draw.rectangle((151*scale, 81*scale, 187*scale, 87*scale), fill=(197, 234, 255, 255))
    background = np.asarray(background_hi.resize((width, height), Image.Resampling.LANCZOS)).copy()
    visible = background[..., 3] > 0
    # Seed 303 is a real fixture input: it varies only the two independently
    # authored emitter gains, never alpha, depth, hidden color or operation RNG.
    emitter_gain = rng.integers(-2, 3, (visible.sum(), 1), dtype=np.int16)
    rgb = background[..., :3].astype(np.int16)
    rgb[visible] = np.clip(rgb[visible] + emitter_gain, 0, 255)
    background[..., :3] = rgb.astype(np.uint8)
    background[..., :3][background[..., 3] == 0] = 0
    Image.fromarray(background, 'RGBA').save(root / 'background.png')

    # Normal image receivers take the established ICC + EXIF route. Their
    # orientation is independent of the adjacent non-color depth maps.
    for filename, color in (('white-receiver.jpg', (255, 255, 255)),
                            ('charcoal-receiver.jpg', (36, 38, 43))):
        receiver = Image.new('RGB', (width, height), color)
        stored = receiver.transpose(Image.Transpose.ROTATE_90)
        exif = Image.Exif()
        exif[274] = 6
        stored.save(root / filename, quality=100, subsampling=0,
                    icc_profile=luma.SRGB, exif=exif)

    # Near code 255 meets far code 25 at a literal one-pixel horizontal step.
    cutout_depth = np.full((height, width), 25, dtype=np.uint8)
    cutout_depth[geometry >= 128] = 255
    cutout_depth[64, 140] = 255
    cutout_depth[64, 141] = 25
    assert int(cutout_depth[64, 140]) - int(cutout_depth[64, 141]) == 230
    Image.fromarray(cutout_depth, 'L').save(root / 'depth-cutout.png')
    Image.fromarray(np.full((height, width), 25, dtype=np.uint8), 'L').save(root / 'depth-background.png')

    mask = np.full((height, width), 255, dtype=np.uint8)
    mask[96:123, 7:32] = 0
    mask[22:112, 39:49] = 128
    save_mask(root / 'mask.png', mask)
    edit_mask = mask.copy()
    edit_mask[51:74, 58:135] = 0
    save_mask(root / 'edit-mask.png', edit_mask)

    def depth_background(radius=9, mode='quadratic'):
        parameters = dict(depth='depth-background.png', focus=1, depth_scale=.55,
                          max_radius=radius, depth_tolerance=.025)
        if mode == 'sampled':
            parameters.update(samples=24, rotation=7)
        else:
            parameters['aperture'] = mode
        return operation('flagship.bokeh.depth', **parameters)

    def depth_cutout(radius=9, mask_path='mask.png', mode='quadratic'):
        parameters = dict(depth='depth-cutout.png', focus=1, depth_scale=.55,
                          max_radius=radius, depth_tolerance=.025, mask=mask_path)
        if mode == 'sampled':
            parameters.update(samples=24, rotation=7)
        else:
            parameters['aperture'] = mode
        return operation('flagship.bokeh.depth', **parameters)

    def composite(backing, filtered, radius=9, mask_path='mask.png', mode='quadratic'):
        layers = [image_layer(backing)]
        background_layer = image_layer('background.png', [depth_background(radius, mode)] if filtered else [])
        cutout_layer = image_layer('cutout.png', [depth_cutout(radius, mask_path, mode)] if filtered else [])
        layers.extend((background_layer, cutout_layer))
        return recipe(SIZES['BOK-03'], layers)

    previous_spec = composite('white-receiver.jpg', False)
    baseline_spec = composite('white-receiver.jpg', True, mode='sampled')
    primary_spec = composite('white-receiver.jpg', True)
    charcoal_previous_spec = composite('charcoal-receiver.jpg', False)
    charcoal_baseline_spec = composite('charcoal-receiver.jpg', True, mode='sampled')
    charcoal_spec = composite('charcoal-receiver.jpg', True)
    edited_spec = composite('white-receiver.jpg', True, radius=13, mask_path='edit-mask.png')
    cutout_baseline_spec = recipe(SIZES['BOK-03'], [image_layer('cutout.png', [depth_cutout(mode='sampled')])])
    cutout_layer_spec = recipe(SIZES['BOK-03'], [image_layer('cutout.png', [depth_cutout()])])
    background_baseline_spec = recipe(SIZES['BOK-03'], [image_layer('background.png', [depth_background(mode='sampled')])])
    background_layer_spec = recipe(SIZES['BOK-03'], [image_layer('background.png', [depth_background()])])
    events = [
        write_render(root, 'previous-recipe.json', previous_spec, 'previous.png'),
        write_render(root, 'baseline-recipe.json', baseline_spec, 'baseline.png'),
        write_render(root, 'recipe.json', primary_spec, 'output.png'),
        write_render(root, 'charcoal-previous-recipe.json', charcoal_previous_spec, 'charcoal-previous.png'),
        write_render(root, 'charcoal-baseline-recipe.json', charcoal_baseline_spec, 'charcoal-baseline.png'),
        write_render(root, 'charcoal-recipe.json', charcoal_spec, 'charcoal-output.png'),
        write_render(root, 'edit-recipe.json', edited_spec, 'edited.png'),
        write_render(root, 'cutout-baseline-recipe.json', cutout_baseline_spec, 'cutout-baseline.png'),
        write_render(root, 'cutout-layer-recipe.json', cutout_layer_spec, 'cutout-output.png'),
        write_render(root, 'background-baseline-recipe.json', background_baseline_spec, 'background-baseline.png'),
        write_render(root, 'background-layer-recipe.json', background_layer_spec, 'background-output.png'),
    ]
    save_json(root / 'render-events.json', events)
    mask_overlay(root, 'cutout.png', 'mask.png')
    contact_sheet(root, [
        ('source cutout / AA teal + hidden magenta', 'cutout.png'),
        ('raw cutout depth / one-pixel 255-to-25 step', 'depth-cutout.png'),
        ('white previous / independent source-over stage', 'previous.png'),
        ('white sampled baseline / golden-angle', 'baseline.png'),
        ('white quadratic / continuous depth aperture', 'output.png'),
        ('charcoal previous / independent branch', 'charcoal-previous.png'),
        ('charcoal sampled baseline / golden-angle', 'charcoal-baseline.png'),
        ('charcoal quadratic / same continuous aperture', 'charcoal-output.png'),
        ('cutout sampled / checker', 'cutout-baseline.png'),
        ('cutout quadratic / checker', 'cutout-output.png'),
        ('emitter sampled / checker', 'background-baseline.png'),
        ('emitter quadratic / checker', 'background-output.png'),
        ('edited / quadratic r13 + line protection', 'edited.png'),
    ])
    crops = {
        'review/critical-white-boundary.png': [38, 10, 150, 116],
        'review/critical-charcoal-boundary.png': [38, 10, 150, 116],
        'review/critical-hidden-control.png': [0, 89, 43, 128],
        'review/critical-emissive-detail.png': [4, 7, 48, 52],
    }
    crop_pair(root, 'baseline.png', 'output.png', crops['review/critical-white-boundary.png'],
              'review/critical-white-boundary.png', 4, labels=('white sampled', 'white quadratic'))
    crop_pair(root, 'charcoal-baseline.png', 'charcoal-output.png', crops['review/critical-charcoal-boundary.png'],
              'review/critical-charcoal-boundary.png', 4, labels=('charcoal sampled', 'charcoal quadratic'))
    crop_pair(root, 'cutout-baseline.png', 'cutout-output.png', crops['review/critical-hidden-control.png'],
              'review/critical-hidden-control.png', 8, labels=('sampled / zero-mask exact', 'quadratic / zero-mask exact'))
    crop_pair(root, 'background-baseline.png', 'background-output.png', crops['review/critical-emissive-detail.png'],
              'review/critical-emissive-detail.png', 7, labels=('sampled detail', 'quadratic detail'))

    def alternative(identifier, previous, recipe_name, output_name):
        return {
            'id': identifier, 'input': 'cutout.png', 'previous': previous,
            'recipe': recipe_name, 'output': output_name, 'alternative_branch': True,
            'expected': {'size': SIZES['BOK-03'], 'sha256': sha256(root / output_name),
                         'numeric': NUMERIC['BOK-03'], 'visual_evidence': VISUAL['BOK-03']},
            'review': {'status': 'unreviewed', 'reviewer': None, 'date': None, 'notes': None},
        }

    alternatives = [
        alternative('BOK-03-charcoal', 'charcoal-previous.png', 'charcoal-recipe.json', 'charcoal-output.png'),
        alternative('BOK-03-sampled-baseline', 'previous.png', 'baseline-recipe.json', 'baseline.png'),
        alternative('BOK-03-charcoal-sampled-baseline', 'charcoal-previous.png',
                    'charcoal-baseline-recipe.json', 'charcoal-baseline.png'),
    ]
    return {
        'sources': ['cutout.png', 'background.png', 'white-receiver.jpg', 'charcoal-receiver.jpg',
                    'depth-cutout.png', 'depth-background.png', 'mask.png', 'edit-mask.png'],
        'alternatives': alternatives, 'crop_boxes': crops, 'input': 'cutout.png',
    }


def manifest(root, fixture_id, details):
    expected = {
        'size': SIZES[fixture_id],
        'sha256': sha256(root / 'output.png'),
        'numeric': NUMERIC[fixture_id],
        'visual_evidence': VISUAL[fixture_id],
    }
    value = {
        'schema_version': 1,
        'id': fixture_id,
        'family': 'bokeh',
        'title': TITLES[fixture_id],
        'origin': {
            'kind': 'original-procedural', 'creator': CREATOR,
            'description': TITLES[fixture_id] + '; every source pixel, map and mask is authored locally by generate.py; no borrowed asset, network or depth model',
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
        'input': details['input'], 'input_sha256': sha256(root / details['input']),
        'source_sha256': {name: sha256(root / name) for name in details['sources']},
        'previous': 'previous.png', 'recipe': 'recipe.json', 'output': 'output.png',
        'alternatives': details['alternatives'],
        'runtime': {
            'python': platform.python_version(), 'pillow': PIL.__version__, 'numpy': np.__version__,
            'platform': platform.platform(),
        },
        'expected': expected,
        'evidence': {
            'contact_sheet': 'review/contact-sheet.png',
            'native_crops': list(details['crop_boxes']),
            'crop_boxes_native': details['crop_boxes'],
            'delivery_dimensions': SIZES[fixture_id],
            'mask_overlay': 'review/mask-overlay.png',
            'previous_recipe': 'previous-recipe.json',
            'edited_recipe': 'edit-recipe.json', 'edited_output': 'edited.png',
            'events': 'render-events.json',
            'render_command': f'python -B luma.py render {fixture_id}/recipe.json {fixture_id}/output.png --backend cpu',
            'limitations': LIMITATIONS,
        },
        'review': {'status': 'unreviewed', 'reviewer': None, 'date': None, 'notes': None},
    }
    save_json(root / 'manifest.json', value)


def generate(fixture_id, out):
    root = out if out.name == fixture_id else out / fixture_id
    root.mkdir(parents=True, exist_ok=True)
    (root / 'review').mkdir(exist_ok=True)
    details = {'BOK-01': bok01, 'BOK-02': bok02, 'BOK-03': bok03}[fixture_id](root)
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
