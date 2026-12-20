"""A seeded, reproducible office-photocopy chain (misregistration, blur, resolution loss, toner contrast, noise).
Generation g = the page copied g times. Used only for the stress set; labelled as synthetic wherever shown."""
import numpy as np
from PIL import Image, ImageFilter


def _copy_once(im, rng):
    im = im.rotate(rng.uniform(-0.35, 0.35), resample=Image.BICUBIC, fillcolor=255,
                   translate=(rng.uniform(-1, 1), rng.uniform(-1, 1)))
    im = im.filter(ImageFilter.GaussianBlur(rng.uniform(0.45, 0.6)))
    w, h = im.size
    im = im.resize((int(w * 0.88), int(h * 0.88)), Image.BILINEAR).resize((w, h), Image.BILINEAR)
    a = np.asarray(im).astype(np.float32)
    a = (a - 150) * 1.25 + 150 + rng.uniform(-10, 6)
    a += rng.normal(0, 7, a.shape)
    sp = rng.random(a.shape)
    a[sp < 0.0008] = 0
    a[sp > 0.9985] = 255
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def photocopy(img, generations=4, seed=7):
    rng = np.random.default_rng(seed)
    im = img.convert("L")
    for _ in range(generations):
        im = _copy_once(im, rng)
    return im.convert("RGB")


def forwarded_photo(img, seed=7, scale=0.5, quality=20):
    """A low-resolution, compressed copy, like a sheet photographed and forwarded on a messaging app:
    half resolution, small rotation, blur, salt-and-pepper noise, JPEG quality 20. Synthetic: labelled as such."""
    import io, random
    rnd = random.Random(seed)
    im = img.convert("L")
    w, h = im.size
    im = im.resize((int(w * scale), int(h * scale)), Image.BILINEAR)
    im = im.rotate(rnd.uniform(-0.8, 0.8), fillcolor=255, expand=False)
    im = im.filter(ImageFilter.GaussianBlur(0.6))
    px = im.load(); W, H = im.size
    for _ in range(int(W * H * 0.01)):
        x, y = rnd.randrange(W), rnd.randrange(H)
        px[x, y] = rnd.choice([0, 255])
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=quality); buf.seek(0)
    return Image.open(buf).convert("RGB")
