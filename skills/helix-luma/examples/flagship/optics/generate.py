#!/usr/bin/env python3
# CC0-1.0 dedication: HelixSkills contributors waive all copyright and related rights in these original fixtures, to the extent permitted by law.
"""Generate the OPT-01/02/03 sources, editable recipes and rendered evidence."""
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
from PIL import Image, ImageCms, ImageDraw, ImageOps
import PIL

HERE = Path(__file__).resolve().parent
SKILL = HERE.parents[2]
SCRIPTS = SKILL / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import luma

CREATOR = 'HelixSkills contributors'
TITLES = {
    'OPT-01': 'Impulse chroma and falloff',
    'OPT-02': 'Neon receiver and protected patch',
    'OPT-03': 'Oriented cutout at a bright boundary',
}
SEEDS = {'OPT-01': 101, 'OPT-02': 102, 'OPT-03': 103}
SIZES = {'OPT-01': [65, 65], 'OPT-02': [192, 128], 'OPT-03': [120, 80]}
VISUAL = {
    'OPT-01': ['white core remains identifiable', 'warm inner halo and softer bloom are distinguishable',
               'no square kernel outline or dark frame appears', 'gray calibration pixels remain neutral'],
    'OPT-02': ['emission remains attached to separated bright bars', 'dim bars remain weaker emitters',
               'protected badge is unchanged after masked halation', 'no transparent-color or mask fringe appears'],
    'OPT-03': ['light-strip direction agrees with EXIF orientation', 'semitransparent ends have no magenta or dark fringe',
               'transparent-boundary rolloff is intentional', 'glow fits both black and mid-gray receiving backgrounds'],
}
NUMERIC = {
    'OPT-01': ['size-alpha-exact', 'center-rotation-reflection-within-one-code', 'red-halo-above-blue',
               'corner-calibration-exact', 'float-identity-exact'],
    'OPT-02': ['size-alpha-finite-bounded', 'badge-exact-after-masked-halation', 'bright-ring-luminance-increases',
               'dim-control-follows-convolution', 'mask-zero-hidden-color-exact'],
    'OPT-03': ['exif-oriented-size-exact', 'srgb-icc-present', 'alpha-and-hidden-color-exact',
               'independent-premultiplied-reference-2e-5', 'source-sha-and-no-overwrite'],
}


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def save_rgba(path, array):
    Image.fromarray(np.asarray(array, dtype=np.uint8), 'RGBA').save(path)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def operation(name, **parameters):
    return {'op': name, 'version': 1, **parameters}


def halation(sigma, amount, mask=None):
    op = operation('flagship.optics.halation', threshold=.65, knee=.2, sigma=sigma,
                   amount=amount, tint='#ff6030', source_chroma=.25)
    if mask is not None:
        op['mask'] = mask
    return op


def bloom(sigma, amount):
    return operation('flagship.optics.bloom', threshold=.55, knee=.25, sigma=sigma,
                     amount=amount, source_chroma=.75)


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
    command = [sys.executable, '-B', str(SCRIPTS/'luma.py'), 'render', str(root/recipe_name),
               str(output), '--backend', backend]
    completed = subprocess.run(command, check=True, text=True, capture_output=True)
    return {'command': command, 'stdout': json.loads(completed.stdout), 'stderr': completed.stderr}


def write_recipe_and_render(root, name, spec, output_name=None, backend='cpu'):
    save_json(root/name, spec)
    return render(root, name, output_name or name.replace('recipe.json', 'output.png'), backend)


def display_image(path, backing=(24, 28, 34)):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert('RGBA')
    background = Image.new('RGBA', image.size, (*backing, 255))
    # A checkerboard makes partially transparent cutout pixels inspectable.
    draw = ImageDraw.Draw(background)
    step = max(4, min(image.size)//12)
    for y in range(0, image.height, step):
        for x in range(0, image.width, step):
            if (x//step+y//step) % 2:
                draw.rectangle((x, y, min(image.width-1, x+step-1), min(image.height-1, y+step-1)),
                               fill=(48, 53, 61, 255))
    return Image.alpha_composite(background, image).convert('RGB')


def contact_sheet(root, entries, output):
    tiles = []
    for label, path in entries:
        image = display_image(root/path)
        scale = min(4, max(1, 300//max(image.size)))
        if image.width < 260:
            image = image.resize((image.width*scale, image.height*scale), Image.Resampling.NEAREST)
        else:
            image.thumbnail((340, 240), Image.Resampling.LANCZOS)
        tile = Image.new('RGB', (360, image.height+42), (13, 17, 23))
        tile.paste(image, ((360-image.width)//2, 30))
        ImageDraw.Draw(tile).text((10, 9), label, fill=(235, 239, 244))
        tiles.append(tile)
    columns = min(3, len(tiles))
    rows = (len(tiles)+columns-1)//columns
    row_height = max(tile.height for tile in tiles)
    sheet = Image.new('RGB', (columns*360, rows*row_height), (13, 17, 23))
    for index, tile in enumerate(tiles):
        sheet.paste(tile, ((index % columns)*360, (index//columns)*row_height))
    target = root/output
    target.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(target)


def crop_pair(root, left, right, box, output, scale=8, labels=('previous','result')):
    images = []
    for path in (left, right):
        image = display_image(root/path).crop(box)
        images.append(image.resize((image.width*scale, image.height*scale), Image.Resampling.NEAREST))
    result = Image.new('RGB', (images[0].width+images[1].width+16, max(im.height for im in images)+28), (13,17,23))
    draw = ImageDraw.Draw(result)
    for index, (label, image) in enumerate(zip(labels, images)):
        x = index*(image.width+16)
        draw.text((x+6, 7), label, fill=(235,239,244))
        result.paste(image, (x, 28))
    target = root/output
    target.parent.mkdir(parents=True, exist_ok=True)
    result.save(target)


def make_opt01(root):
    pixels = np.zeros((65, 65, 4), dtype=np.uint8); pixels[..., 3] = 255
    pixels[31:34, 31:34, :3] = 255
    for x, y in ((0,0),(64,0),(0,64),(64,64)):
        pixels[y, x] = [64, 64, 64, 255]
    save_rgba(root/'input.png', pixels)
    h = halation(2, .6)
    b = bloom(3, .25)
    layer = image_layer('input.png', [h, b])
    primary = recipe([65,65], [layer])
    previous = recipe([65,65], [image_layer('input.png', [h])])
    edited = copy.deepcopy(primary)
    edited['layers'][0]['operations'][0]['amount'] = .78
    edited['layers'][0]['operations'][0]['mask'] = {'shape':'ellipse','bounds':[5,5,60,60]}
    saves = [
        write_recipe_and_render(root, 'previous-recipe.json', previous, 'previous.png'),
        write_recipe_and_render(root, 'recipe.json', primary, 'output.png'),
        write_recipe_and_render(root, 'edit-recipe.json', edited, 'edited.png'),
    ]
    save_json(root/'render-events.json', saves)
    contact_sheet(root, [('original / four gray controls', 'input.png'),
                         ('previous / halation only', 'previous.png'),
                         ('result / halation + bloom', 'output.png'),
                         ('edited amount + ellipse mask', 'edited.png')], 'review/contact-sheet.png')
    crop_pair(root, 'previous.png', 'output.png', (20,20,45,45), 'review/critical-center.png', 8)
    crop_pair(root, 'input.png', 'output.png', (0,0,14,14), 'review/critical-corner.png', 10,
              labels=('original','result'))
    return []


def make_opt02(root):
    scale = 4
    image = Image.new('RGBA', (192*scale,128*scale), (4,28,32,255))
    draw = ImageDraw.Draw(image)
    def rectangle(box, color):
        draw.rectangle(tuple(int(v*scale) for v in box), fill=(*color,255))
    rectangle((42,32,56,100), (255,215,130))
    rectangle((88,25,102,105), (245,255,248))
    rectangle((133,34,147,98), (155,235,255))
    rectangle((20,88,30,106), (65,65,65))
    rectangle((163,88,173,106), (65,65,65))
    image = image.resize((192,128), Image.Resampling.LANCZOS)
    badge = ImageDraw.Draw(image)
    badge.rectangle((16,16,33,33), fill=(43,61,70,255))
    image.save(root/'input.png')
    mask = {'shape':'ellipse','bounds':[36,4,190,124],'feather':1}
    h = halation(7, .75, mask)
    b = bloom(10, .35)
    primary = recipe([192,128], [image_layer('input.png', [h,b])])
    previous = recipe([192,128], [image_layer('input.png', [h])])
    edited = copy.deepcopy(primary)
    edited['layers'][0]['operations'][0]['amount'] = .95
    edited['layers'][0]['operations'][0]['mask'] = {'shape':'ellipse','bounds':[48,4,190,124],'feather':2}
    saves = [
        write_recipe_and_render(root, 'previous-recipe.json', previous, 'previous.png'),
        write_recipe_and_render(root, 'recipe.json', primary, 'output.png'),
        write_recipe_and_render(root, 'edit-recipe.json', edited, 'edited.png'),
    ]
    save_json(root/'render-events.json', saves)
    coverage = luma.coverage(mask, root, (192,128))
    base = np.asarray(display_image(root/'input.png'), dtype=np.float32)
    tint = np.zeros_like(base); tint[...,1] = 180
    overlay = (base*(.45+.55*coverage[...,None])+tint*(.18*coverage[...,None])).clip(0,255).astype(np.uint8)
    overlay[:40,:40] = (base[:40,:40]*.55+np.array([130,30,30])*.45).astype(np.uint8)
    Image.fromarray(overlay, 'RGB').save(root/'review/mask-overlay.png') if (root/'review').exists() else None
    if not (root/'review/mask-overlay.png').exists():
        (root/'review').mkdir(exist_ok=True)
        Image.fromarray(overlay, 'RGB').save(root/'review/mask-overlay.png')
    contact_sheet(root, [('original / three bright + two dim bars', 'input.png'),
                         ('previous / masked halation', 'previous.png'),
                         ('result / unmasked bloom', 'output.png'),
                         ('halation mask / badge exclusion', 'review/mask-overlay.png'),
                         ('edited amount + mask', 'edited.png')], 'review/contact-sheet.png')
    crop_pair(root, 'previous.png', 'output.png', (32,18,112,112), 'review/critical-bars.png', 3)
    crop_pair(root, 'previous.png', 'output.png', (120,24,158,110), 'review/critical-cool.png', 4)
    crop_pair(root, 'input.png', 'previous.png', (12,12,40,40), 'review/critical-badge.png', 8,
              labels=('original','previous'))
    return []


def oriented_jpeg(path, oriented, gray=False):
    raw = oriented.transpose(Image.Transpose.ROTATE_90)
    exif = raw.getexif(); exif[274] = 6
    raw.save(path, format='JPEG', quality=95, subsampling=0, exif=exif, icc_profile=luma.SRGB)


def make_opt03(root):
    yy, xx = np.mgrid[:80,:120]
    noise = common_noise(xx, yy)
    base = np.zeros((80,120,3), dtype=np.uint8)
    base[...,0] = np.clip(7+noise*5+yy*.025,0,255)
    base[...,1] = np.clip(10+noise*5+yy*.035,0,255)
    base[...,2] = np.clip(16+noise*7+yy*.04,0,255)
    oriented = Image.fromarray(base, 'RGB')
    draw = ImageDraw.Draw(oriented)
    draw.line((8,62,112,62), fill=(19,27,38), width=1)
    draw.line((12,66,108,66), fill=(11,17,25), width=1)
    oriented_jpeg(root/'background.jpg', oriented)
    gray_array = np.empty_like(base)
    gray_array[...,0] = np.clip(72+yy*.18+noise*3,0,255)
    gray_array[...,1] = np.clip(74+yy*.18+noise*3,0,255)
    gray_array[...,2] = np.clip(78+yy*.18+noise*3,0,255)
    gray_oriented = Image.fromarray(gray_array, 'RGB')
    gray_draw = ImageDraw.Draw(gray_oriented)
    gray_draw.line((8,62,112,62), fill=(106,106,110), width=1)
    oriented_jpeg(root/'background-gray.jpg', gray_oriented, True)

    # A horizontal capsule is authored in the oriented 120 x 80 coordinates.
    x = xx.astype(np.float32); y = yy.astype(np.float32)
    qx = np.maximum(np.abs(x-60)-37, 0)
    distance = np.sqrt(qx*qx+(y-40)*(y-40))-3
    coverage = np.clip(.5-distance,0,1)
    left = np.clip((x-20)/9,0,1); left = left*left*(3-2*left)
    right = np.clip((x-91)/9,0,1); right = right*right*(3-2*right)
    alpha = coverage*left*(1-right)*.94
    cutout = np.empty((80,120,4),dtype=np.uint8)
    cutout[...,:3] = [123,45,67]  # Magenta hidden RGB is never a lighting source.
    cutout[...,3] = np.rint(alpha*255).astype(np.uint8)
    visible = cutout[...,3] > 0
    blend = np.clip((x-20)/80,0,1)
    cutout[...,0][visible] = np.rint(255-18*blend[visible]).astype(np.uint8)
    cutout[...,1][visible] = np.rint(239+8*blend[visible]).astype(np.uint8)
    cutout[...,2][visible] = np.rint(204+45*blend[visible]).astype(np.uint8)
    save_rgba(root/'cutout.png', cutout)
    # The operation deliberately confines glow by layer alpha. This separate
    # opaque screen-blended emission layer is the documented way to spill
    # light onto an underlying receiver while retaining the original cutout.
    glow_source = np.zeros_like(cutout)
    glow_source[...,3] = 255
    glow_source[...,:3] = np.rint(cutout[...,:3].astype(np.float32)*
                                  (cutout[...,3:4].astype(np.float32)/255)).astype(np.uint8)
    save_rgba(root/'glow-source.png', glow_source)

    h, b = halation(5,.7), bloom(8,.3)
    def spec(background, operations):
        glow = image_layer('glow-source.png', operations)
        glow['blend'] = 'screen'
        return recipe([120,80], [image_layer(background), glow, image_layer('cutout.png')])
    primary = spec('background.jpg',[h,b])
    previous = spec('background.jpg',[])
    gray = spec('background-gray.jpg',[h,b])
    gray_previous = spec('background-gray.jpg',[])
    edited = copy.deepcopy(primary)
    edited['layers'][1]['operations'][0]['amount'] = .9
    edited['layers'][1]['operations'][0]['mask'] = {'shape':'rectangle','bounds':[8,12,112,68],'feather':2}
    saves = [
        write_recipe_and_render(root, 'previous-recipe.json', previous, 'previous.png'),
        write_recipe_and_render(root, 'recipe.json', primary, 'output.png'),
        write_recipe_and_render(root, 'gray-previous-recipe.json', gray_previous, 'gray-previous.png'),
        write_recipe_and_render(root, 'gray-recipe.json', gray, 'gray-output.png'),
        write_recipe_and_render(root, 'edit-recipe.json', edited, 'edited.png'),
    ]
    save_json(root/'render-events.json', saves)
    contact_sheet(root, [('oriented JPEG receiver / EXIF 6', 'background.jpg'),
                         ('cutout on checkerboard', 'cutout.png'),
                         ('previous / black receiver', 'previous.png'),
                         ('result / black receiver', 'output.png'),
                         ('independent previous / mid-gray receiver', 'gray-previous.png'),
                         ('independent result / mid-gray receiver', 'gray-output.png'),
                         ('edited amount + mask', 'edited.png')], 'review/contact-sheet.png')
    crop_pair(root, 'previous.png', 'output.png', (12,28,52,53), 'review/critical-left-end.png', 7)
    crop_pair(root, 'gray-previous.png', 'gray-output.png', (68,28,108,53), 'review/critical-right-gray.png', 7)
    return [{
        'id':'OPT-03-mid-gray', 'input':'background-gray.jpg', 'previous':'gray-previous.png',
        'recipe':'gray-recipe.json', 'output':'gray-output.png', 'alternative_branch':True,
        'expected':{'size':[120,80]}, 'review':{'required':VISUAL['OPT-03']},
    }]


def common_noise(xx, yy):
    # A tiny integer-indexed procedural texture, with no global random state.
    values = ((xx.astype(np.uint32)*np.uint32(73)) ^ (yy.astype(np.uint32)*np.uint32(151)) ^ np.uint32(SEEDS['OPT-03']))
    values = values % np.uint32(17)
    return values.astype(np.float32)/16


def manifest(root, fixture_id, alternatives):
    expected = {
        'size':SIZES[fixture_id], 'sha256':sha256(root/'output.png'),
        'numeric':NUMERIC[fixture_id], 'visual_evidence':VISUAL[fixture_id],
    }
    for alternative in alternatives:
        alternative['expected']['sha256'] = sha256(root/alternative['output'])
        alternative['expected']['numeric'] = NUMERIC[fixture_id]
        alternative['expected']['visual_evidence'] = VISUAL[fixture_id]
    runtime = {'python':platform.python_version(), 'pillow':PIL.__version__,
               'numpy':np.__version__, 'platform':platform.platform()}
    crops = {
        'OPT-01':['review/critical-center.png','review/critical-corner.png'],
        'OPT-02':['review/critical-bars.png','review/critical-cool.png','review/critical-badge.png'],
        'OPT-03':['review/critical-left-end.png','review/critical-right-gray.png'],
    }
    input_name = 'background.jpg' if fixture_id == 'OPT-03' else 'input.png'
    auxiliary = ({'cutout':'cutout.png','glow_source':'glow-source.png','gray_input':'background-gray.jpg'}
                 if fixture_id == 'OPT-03' else {})
    value = {
        'schema_version':1, 'id':fixture_id, 'family':'optics', 'title':TITLES[fixture_id],
        'origin':{'kind':'original-procedural','creator':CREATOR,
                  'description':TITLES[fixture_id]+'; all pixels and geometry are generated locally by generate.py',
                  'source_url':None},
        'license_permission':{'spdx':'CC0-1.0','permission':'Dedicated by the generator author header',
                              'evidence':'generate.py license header'},
        'attribution':f'{CREATOR} — {TITLES[fixture_id]} (CC0-1.0)',
        'generator':{'entry':'../generate.py','variant':fixture_id,
                     'command':f'python -B generate.py --fixture {fixture_id} --seed {SEEDS[fixture_id]} --out .',
                     'dependencies':['Pillow>=10.1','numpy>=1.24'],'algorithm_version':1,
                     'sha256':sha256(HERE/'generate.py')},
        'seed':SEEDS[fixture_id], 'input':input_name, 'input_sha256':sha256(root/input_name),
        'auxiliary_inputs':{key:{'path':path,'sha256':sha256(root/path)} for key,path in auxiliary.items()},
        'previous':'previous.png', 'recipe':'recipe.json', 'output':'output.png',
        'alternatives':alternatives, 'runtime':runtime, 'expected':expected,
        'evidence':{'contact_sheet':'review/contact-sheet.png','native_crops':crops[fixture_id],
                    'mask_overlay':'review/mask-overlay.png' if fixture_id == 'OPT-02' else None,
                    'previous_recipe':'previous-recipe.json','edited_recipe':'edit-recipe.json',
                    'edited_output':'edited.png','events':'render-events.json'},
        'review':{'status':'unreviewed','reviewer':None,'date':None,'notes':None},
    }
    save_json(root/'manifest.json',value)


def generate(fixture_id, out):
    root = out if out.name == fixture_id else out/fixture_id
    root.mkdir(parents=True, exist_ok=True)
    (root/'review').mkdir(exist_ok=True)
    alternatives = {'OPT-01':make_opt01,'OPT-02':make_opt02,'OPT-03':make_opt03}[fixture_id](root)
    manifest(root,fixture_id,alternatives)
    print(json.dumps({'fixture':fixture_id,'output':str(root/'output.png'),
                      'sha256':sha256(root/'output.png'),'review':'unreviewed'}))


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
        generate(fixture_id,args.out.resolve())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
