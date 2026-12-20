"""Straighten a slightly tilted scan so each printed row is level (otherwise the right-hand columns of a row
drift into the next row). Projection-profile search over small angles; pure numpy."""
import numpy as np
from PIL import Image


def skew_angle(img, max_deg=3.0, step=0.1):
    g = img.convert("L")
    s = 1000 / max(g.size)
    if s < 1:
        g = g.resize((int(g.width * s), int(g.height * s)))
    a = (np.asarray(g) < 128).astype(np.float32)
    best, best_ang = -1.0, 0.0
    im = Image.fromarray((a * 255).astype(np.uint8))
    for ang in np.arange(-max_deg, max_deg + 1e-9, step):
        r = np.asarray(im.rotate(float(ang), resample=Image.NEAREST, fillcolor=0)) / 255.0
        prof = r.sum(axis=1)
        score = float(np.square(np.diff(prof)).sum())
        if score > best:
            best, best_ang = score, float(ang)
    return best_ang


def deskew(img, min_deg=0.25):
    ang = skew_angle(img)
    if abs(ang) < min_deg:
        return img, 0.0
    return img.rotate(ang, resample=Image.BICUBIC, expand=True, fillcolor="white"), ang
