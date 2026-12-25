"""Connected-color and optional GrabCut mask selection."""
import numpy as np
from PIL import Image, ImageDraw


def wand(pixels, seeds, tolerance):
    if (not isinstance(tolerance, (int, float)) or isinstance(tolerance, bool)
            or not np.isfinite(tolerance) or not 0 <= tolerance <= 255):
        raise ValueError('wand tolerance must be between 0 and 255')
    if not isinstance(seeds, list) or not seeds:
        raise ValueError('wand needs at least one seed')
    height, width = pixels.shape[:2]
    selected = np.zeros((height, width), dtype=bool)
    rgb = pixels[..., :3].astype(np.int16)
    visible = pixels[..., 3] > 0
    for seed in seeds:
        if (not isinstance(seed, list) or len(seed) != 2
                or any(isinstance(n, bool) or not isinstance(n, int) for n in seed)):
            raise ValueError('wand seed must be two integers')
        x, y = seed
        if not (0 <= x < width and 0 <= y < height):
            raise ValueError('wand seed is outside image')
        if not visible[y, x]:
            raise ValueError('wand seed must be visible')
        eligible = (np.max(np.abs(rgb - rgb[y, x]), axis=2) <= tolerance) & visible
        image = Image.fromarray(eligible.astype(np.uint8)).copy()
        ImageDraw.floodfill(image, (x, y), 2)
        selected |= np.asarray(image) == 2
    return selected.astype(np.float32)


def grabcut(pixels, bounds, foreground=None, background=None):
    try:
        import cv2
    except ImportError as exc:
        raise ValueError('GrabCut requires optional opencv-python-headless') from exc

    height, width = pixels.shape[:2]
    if (not isinstance(bounds, list) or len(bounds) != 4
            or any(isinstance(n, bool) or not isinstance(n, int) for n in bounds)):
        raise ValueError('GrabCut bounds must be four integers')
    left, top, right, bottom = bounds
    if not (0 <= left < right <= width and 0 <= top < bottom <= height):
        raise ValueError('GrabCut bounds must be within the image')
    if left == top == 0 and right == width and bottom == height:
        raise ValueError('GrabCut bounds must leave some background outside')

    markers = np.full((height, width), cv2.GC_BGD, dtype=np.uint8)
    markers[top:bottom, left:right] = cv2.GC_PR_FGD
    if foreground is not None and background is not None and np.any((foreground > .5) & (background > .5)):
        raise ValueError('GrabCut foreground and background cues overlap')
    if foreground is not None:
        markers[foreground > .5] = cv2.GC_FGD
    if background is not None:
        markers[background > .5] = cv2.GC_BGD
    markers[pixels[..., 3] == 0] = cv2.GC_BGD
    if not np.any((markers == cv2.GC_FGD) | (markers == cv2.GC_PR_FGD)):
        raise ValueError('GrabCut requires foreground pixels')
    if not np.any((markers == cv2.GC_BGD) | (markers == cv2.GC_PR_BGD)):
        raise ValueError('GrabCut requires background pixels')

    image = np.ascontiguousarray(pixels[..., :3][..., ::-1])
    background_model = np.zeros((1, 65), dtype=np.float64)
    foreground_model = np.zeros((1, 65), dtype=np.float64)
    try:
        cv2.setRNGSeed(0)
        cv2.grabCut(image, markers, None, background_model, foreground_model, 3, cv2.GC_INIT_WITH_MASK)
    except cv2.error as exc:
        raise ValueError(f'GrabCut selection failed: {exc}') from exc
    return np.isin(markers, [cv2.GC_FGD, cv2.GC_PR_FGD]).astype(np.float32)
