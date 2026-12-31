"""CPU effects for straight linear RGBA. Coordinates are pixel centers; outside samples are transparent.

Operations: gradient_map(stops=[[0,'#000000'],[1,'#ffffff']]), curves(points=[[0,0],[1,1]]),
levels(black=0,white=1,gamma=1), saturation(amount=1), brightness_contrast(brightness=0,contrast=1),
invert, gray, color_balance(red=0,green=0,blue=0), offset(x=0,y=0), threshold(level=.5), gaussian_blur(radius=1), box_blur(radius=1),
motion_blur(radius=1,angle=0), sharpen(radius=1,amount=1), denoise(radius=1), median(radius=1),
clone/heal(source=[x,y],target=[x,y],radius=10), wave(amplitude=5,wavelength=32),
twirl(angle=90,radius=100,center=image center), perspective(corners=[[x,y],...]),
noise(amount=.1,seed=0), posterize(levels=4), pixelate(size=8), edge,
pattern(size=8,colors=['#000000','#ffffff']), stylize(levels=4).
Gradient stops and curves use linear luminance/input on [0,1], clamped beyond endpoints.
Styles: stroke(radius=2,color='#000000'), glow(radius=5,color='#ffffff'),
overlay(color='#ffffff'), bevel(radius=2,amount=.5). Radius is in pixels.
"""
import math
import numpy as np
from PIL import ImageColor
from luma import linear, number, pair, premultiply, straight


def _num(op, key, default, lo=None, hi=None):
    return number(op.get(key, default), key, lo, hi)


def _integer(op, key, default, lo, hi):
    v = op.get(key, default)
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise ValueError(f'invalid {key}')
    return v


def _color(value):
    if not isinstance(value, str):
        raise ValueError('color must be a string')
    try:
        c = np.array(ImageColor.getcolor(value, 'RGBA'), dtype=np.float32) / 255
    except (ValueError, TypeError) as exc:
        raise ValueError('invalid color') from exc
    c[:3] = linear(c[:3])
    return c


def _points(value, colors=False):
    if not isinstance(value, list) or len(value) < 2:
        raise ValueError('at least two points required')
    xs, ys = [], []
    for p in value:
        if not isinstance(p, (list, tuple)) or len(p) != 2:
            raise ValueError('invalid point')
        x = number(p[0], 'point position', 0, 1)
        if xs and x <= xs[-1]:
            raise ValueError('point positions must increase')
        xs.append(x)
        ys.append(_color(p[1]) if colors else number(p[1], 'point value', 0, 1))
    return xs, np.array(ys)


def _luma(rgb):
    return rgb @ np.array([.2126, .7152, .0722], dtype=np.float32)


def _kernel(data, weights):
    # Transparent padding is intentional: filtering at an image edge loses coverage.
    h, w = data.shape[:2]
    ry, rx = weights.shape[0] // 2, weights.shape[1] // 2
    pad = np.pad(premultiply(data), ((ry, ry), (rx, rx), (0, 0)))
    out = np.zeros_like(data)
    for y, x in np.ndindex(weights.shape):
        if weights[y, x]:
            out += pad[y:y+h, x:x+w] * weights[y, x]
    return straight(np.clip(out, 0, 1))


def _blur(data, radius, kind='gaussian', angle=0):
    if radius == 0:
        return data.copy()
    r = int(math.ceil(radius * (3 if kind == 'gaussian' else 1)))
    yy, xx = np.mgrid[-r:r+1, -r:r+1]
    if kind == 'gaussian':
        weights = np.exp(-(xx*xx + yy*yy)/(2*radius*radius))
    elif kind == 'box':
        weights = np.ones_like(xx, dtype=float)
    else:
        theta = math.radians(angle)
        along = xx*math.cos(theta)+yy*math.sin(theta)
        across = -xx*math.sin(theta)+yy*math.cos(theta)
        weights = ((abs(along) <= radius) & (abs(across) <= .5)).astype(float)
    return _kernel(data, weights / weights.sum())


def _sample(data, x, y):
    h, w = data.shape[:2]
    x = np.asarray(x); y = np.asarray(y)
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int)
    out = np.zeros((*np.broadcast_shapes(x.shape, y.shape), 4), dtype=np.float32)
    src = premultiply(data)
    for dx, dy in ((0,0), (1,0), (0,1), (1,1)):
        xi, yi = x0+dx, y0+dy
        valid = (xi >= 0) & (xi < w) & (yi >= 0) & (yi < h)
        weight = (1-abs(x-xi))*(1-abs(y-yi))*valid
        out += src[np.clip(yi, 0, h-1), np.clip(xi, 0, w-1)] * weight[..., None]
    return straight(np.clip(out, 0, 1))


def apply(data, op, root):
    if not isinstance(op, dict) or not isinstance(op.get('op'), str):
        raise ValueError('operation must have a name')
    name = op['op']
    if name.startswith('flagship.'):
        from flagship import registry
        return registry.apply(data, op, root)
    out = data.copy(); rgb = out[..., :3]
    h, w = data.shape[:2]
    if name == 'gradient_map':
        xs, colors = _points(op.get('stops', [[0, '#000000'], [1, '#ffffff']]), True)
        lum = _luma(rgb)
        for i in range(3): rgb[..., i] = np.interp(lum, xs, colors[:, i])
    elif name == 'curves':
        xs, ys = _points(op.get('points', [[0, 0], [1, 1]]))
        rgb[:] = np.interp(rgb, xs, ys)
    elif name == 'levels':
        black = _num(op, 'black', 0, 0, 1); white = _num(op, 'white', 1, 0, 1)
        gamma = _num(op, 'gamma', 1, .01, 100)
        if black >= white: raise ValueError('black must be less than white')
        rgb[:] = np.clip((rgb-black)/(white-black), 0, 1)**(1/gamma)
    elif name == 'saturation':
        amount = _num(op, 'amount', 1, 0, 10); lum = _luma(rgb)[..., None]
        rgb[:] = lum + amount*(rgb-lum)
    elif name == 'brightness_contrast':
        rgb[:] = (rgb-.5)*_num(op, 'contrast', 1, 0, 10)+.5+_num(op, 'brightness', 0, -1, 1)
    elif name == 'color_balance':
        rgb[:] += [_num(op, c, 0, -1, 1) for c in ('red', 'green', 'blue')]
    elif name == 'offset':
        dx = _integer(op, 'x', 0, -100000, 100000); dy = _integer(op, 'y', 0, -100000, 100000)
        if dx or dy:
            yy, xx = np.mgrid[:h, :w]; out = _sample(data, xx-dx, yy-dy)
    elif name == 'median':
        radius = _integer(op, 'radius', 1, 0, 5)
        if radius:
            padded = np.pad(premultiply(data), ((radius,radius),(radius,radius),(0,0)))
            side = 2*radius+1
            tile = max(1, int(math.sqrt((8 * 1024**2) // (side*side*4*data.dtype.itemsize))))
            for y in range(0, h, tile):
                for x in range(0, w, tile):
                    th, tw = min(tile, h-y), min(tile, w-x)
                    samples = np.empty((side*side, th, tw, 4), dtype=data.dtype)
                    for i in range(side):
                        for j in range(side):
                            samples[i*side+j] = padded[y+i:y+i+th, x+j:x+j+tw]
                    out[y:y+th, x:x+tw] = straight(np.median(samples, axis=0, overwrite_input=True))
    elif name == 'invert': rgb[:] = 1-rgb
    elif name == 'gray': rgb[:] = _luma(rgb)[..., None]
    elif name == 'threshold': rgb[:] = (_luma(rgb) >= _num(op, 'level', .5, 0, 1))[..., None]
    elif name in ('gaussian_blur', 'box_blur', 'motion_blur', 'sharpen', 'denoise'):
        radius = _num(op, 'radius', 1, 0, 32)
        kind = {'box_blur':'box', 'motion_blur':'motion'}.get(name, 'gaussian')
        blurred = _blur(data, radius, kind, _num(op, 'angle', 0, -36000, 36000))
        if name == 'sharpen':
            amount = _num(op, 'amount', 1, 0, 10)
            rgb[:] = data[..., :3] + amount*(data[..., :3]-blurred[..., :3])
        else: out = blurred
    elif name in ('clone', 'heal'):
        sx, sy = pair(op.get('source'), 'source'); tx, ty = pair(op.get('target'), 'target')
        radius = _num(op, 'radius', 10, .001, 10000)
        if not (0 <= sx < w and 0 <= sy < h and 0 <= tx < w and 0 <= ty < h): raise ValueError('source or target outside image')
        yy, xx = np.mgrid[:h, :w]; selected = (xx-tx)**2+(yy-ty)**2 <= radius**2
        valid = selected & (xx+sx-tx >= 0) & (xx+sx-tx < w) & (yy+sy-ty >= 0) & (yy+sy-ty < h)
        source = data[np.clip(yy+sy-ty, 0, h-1), np.clip(xx+sx-tx, 0, w-1)].copy()
        if name == 'heal': source[..., :3] += data[ty, tx, :3] - data[sy, sx, :3]
        out[valid] = source[valid]
    elif name in ('wave', 'twirl', 'perspective'):
        yy, xx = np.mgrid[:h, :w].astype(float)
        if name == 'wave':
            amplitude = _num(op, 'amplitude', 5, -10000, 10000); wavelength = _num(op, 'wavelength', 32, .001, 100000)
            x, y = xx + amplitude*np.sin(2*np.pi*yy/wavelength), yy
        elif name == 'twirl':
            cx, cy = pair(op.get('center', [w//2, h//2]), 'center'); radius = _num(op, 'radius', 100, .001, 100000)
            angle = math.radians(_num(op, 'angle', 90, -36000, 36000))*np.maximum(0, 1-np.hypot(xx-cx, yy-cy)/radius)
            x = cx+(xx-cx)*np.cos(angle)-(yy-cy)*np.sin(angle); y = cy+(xx-cx)*np.sin(angle)+(yy-cy)*np.cos(angle)
        else:
            corners = op.get('corners')
            if not isinstance(corners, list) or len(corners) != 4: raise ValueError('corners must contain four points')
            dst = [pair(p, 'corner') for p in corners]; src = [(0,0), (w-1,0), (w-1,h-1), (0,h-1)]
            rows, vals = [], []
            for (a,b),(c,d) in zip(dst, src):
                rows += [[a,b,1,0,0,0,-a*c,-b*c], [0,0,0,a,b,1,-a*d,-b*d]]; vals += [c,d]
            try: t = np.linalg.solve(rows, vals)
            except np.linalg.LinAlgError as exc: raise ValueError('degenerate perspective') from exc
            den = t[6]*xx+t[7]*yy+1
            if np.any(np.abs(den) < 1e-8): raise ValueError('invalid perspective')
            x = (t[0]*xx+t[1]*yy+t[2])/den; y = (t[3]*xx+t[4]*yy+t[5])/den
        out = _sample(data, x, y)
    elif name == 'noise':
        amount = _num(op, 'amount', .1, 0, 1); seed = _integer(op, 'seed', 0, 0, 2**32-1)
        rgb[:] += np.random.default_rng(seed).normal(0, amount, rgb.shape)
    elif name in ('posterize', 'stylize'):
        levels = _integer(op, 'levels', 4, 2, 256); rgb[:] = np.round(rgb*(levels-1))/(levels-1)
    elif name == 'pixelate':
        size = _integer(op, 'size', 8, 1, 1024)
        for y in range(0,h,size):
            for x in range(0,w,size):
                tile = premultiply(data[y:y+size,x:x+size]).mean(axis=(0,1), keepdims=True)
                out[y:y+size,x:x+size] = straight(tile)[0,0]
    elif name == 'edge':
        blurred = _blur(data, 1); rgb[:] = np.abs(data[..., :3]-blurred[..., :3])*4
    elif name == 'pattern':
        size = _integer(op, 'size', 8, 1, 1024); colors = op.get('colors', ['#000000', '#ffffff'])
        if not isinstance(colors, list) or len(colors) != 2: raise ValueError('colors must have two entries')
        palette = np.array([_color(c) for c in colors]); yy, xx = np.mgrid[:h,:w]
        rgb[:] = palette[((xx//size+yy//size)%2), :3]
    else: raise ValueError(f'unsupported operation: {name}')
    return np.clip(out, 0, 1).astype(data.dtype, copy=False)


def layer_style(data, style, root):
    if not isinstance(style, dict): raise ValueError('style must be an object')
    name = style.get('type'); h, w = data.shape[:2]
    if name == 'overlay':
        color = _color(style.get('color', '#ffffff')); out = np.empty_like(data)
        out[..., :3] = color[:3]; out[..., 3] = data[..., 3]*color[3]
        return out, (0, 0), 'above'
    if name in ('stroke', 'glow'):
        radius = _integer(style, 'radius', 2 if name == 'stroke' else 5, 0, 32)
        color = _color(style.get('color', '#000000' if name == 'stroke' else '#ffffff'))
        pad = radius if name == 'stroke' else radius*3
        alpha = np.pad(data[..., 3], pad)
        if name == 'stroke':
            expanded = np.zeros_like(alpha)
            for y in range(-radius, radius+1):
                for x in range(-radius, radius+1):
                    if x*x+y*y <= radius*radius:
                        shifted = np.zeros_like(alpha)
                        ya, yb = max(0,y), min(alpha.shape[0],alpha.shape[0]+y)
                        xa, xb = max(0,x), min(alpha.shape[1],alpha.shape[1]+x)
                        shifted[ya:yb,xa:xb] = alpha[ya-y:yb-y,xa-x:xb-x]
                        expanded = np.maximum(expanded, shifted)
            alpha = expanded
        else:
            tmp = np.zeros((*alpha.shape,4),dtype=data.dtype); tmp[...,3] = alpha
            alpha = _blur(tmp, radius)[...,3]
        out = np.empty((*alpha.shape,4),dtype=data.dtype); out[...,:3] = color[:3]; out[...,3] = alpha*color[3]
        return out, (-pad,-pad), 'below'
    if name == 'bevel':
        radius = _integer(style, 'radius', 2, 1, 32); amount = _num(style, 'amount', .5, 0, 1)
        alpha = data[...,3]; shifted = np.pad(alpha, ((radius,0),(radius,0)))[:h,:w]
        light = np.clip((alpha-shifted)*amount, 0, 1)
        out = np.ones_like(data); out[...,3] = light
        return out, (0,0), 'above'
    raise ValueError(f'unknown layer style: {name}')
