"""PDF pages -> PNG, and row-band crops for the second read."""
import io
import numpy as np
import pymupdf as fitz
from PIL import Image


def render_pdf(pdf_path, dpi=150, pages=None):
    doc = fitz.open(pdf_path)
    out = []
    for i, page in enumerate(doc):
        if pages and (i + 1) not in pages:
            continue
        pix = page.get_pixmap(dpi=dpi)
        out.append((i + 1, Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")))
    return out


def _dark_rows(gray, frac=0.5):
    """y positions of long horizontal rules (rows where > frac of pixels are dark)."""
    dark = (gray < 128).mean(axis=1)
    ys = np.where(dark > frac)[0]
    lines, start = [], None
    for y in ys:
        if start is None or y > prev + 2:
            if start is not None:
                lines.append((start + prev) // 2)
            start = y
        prev = y
    if start is not None:
        lines.append((start + prev) // 2)
    return lines


def row_bands(img, rows_per_band=6, min_gap=12):
    """Split the table area into horizontal bands of a few ruled rows each (with one row of overlap).
    Falls back to equal slices when no ruling is found. Returns list of (y0, y1)."""
    g = np.asarray(img.convert("L"))
    h = g.shape[0]
    lines = [y for y in _dark_rows(g, 0.45)]
    # keep rules that are at least min_gap apart
    rules = []
    for y in lines:
        if not rules or y - rules[-1] >= min_gap:
            rules.append(y)
    if len(rules) >= 6:
        bands = []
        step = rows_per_band
        for i in range(0, len(rules) - 1, step):
            j = min(i + step + 1, len(rules) - 1)
            y0 = max(0, rules[max(i - 1, 0)] - 4)
            y1 = min(h, rules[j] + 4)
            bands.append((y0, y1))
            if j == len(rules) - 1:
                break
        return bands
    n = 6
    step = h // n
    return [(max(0, k * step - step // 6), min(h, (k + 1) * step + step // 6)) for k in range(n)]


def band_image(img, y0, y1, header=None, scale=2.0, pad_to=1.0):
    """Crop a band; optionally stack the header strip above it so columns keep their names; upscale;
    pad onto a white canvas with aspect >= pad_to (width/height) so the reader sees a page-like image."""
    w = img.width
    crop = img.crop((0, y0, w, y1))
    if header is not None:
        hy0, hy1 = header
        hdr = img.crop((0, hy0, w, hy1))
        stacked = Image.new("RGB", (w, hdr.height + crop.height), "white")
        stacked.paste(hdr, (0, 0)); stacked.paste(crop, (0, hdr.height))
        crop = stacked
    crop = crop.resize((int(crop.width * scale), int(crop.height * scale)), Image.LANCZOS)
    H = max(crop.height, int(crop.width / max(pad_to, 0.1)) if pad_to else crop.height)
    canvas = Image.new("RGB", (crop.width, H), "white")
    canvas.paste(crop, (0, 0))
    return canvas


def row_spans(img, n):
    """Where the n data rows sit on a ruled page: the longest run of evenly spaced ruled lines (header lines excluded).
    Returns [(top, bottom)] * n, or None when the ruling does not account for exactly the rows read."""
    import numpy as np
    g = np.asarray(img.convert("L"))
    for level in (128, 175):                # faint ruling: accept lighter and shorter lines
        for share in (0.45, 0.3, 0.2):
            got = _row_spans_at(g if level == 128 else np.where(g < level, 0, 255), n, share)
            if got:
                return got
    return None


def _row_spans_at(g, n, share):
    rules = []
    for y in _dark_rows(g, share):
        if not rules or y - rules[-1] >= 8:
            rules.append(int(y))
    iv = list(zip(rules, rules[1:]))
    if not iv or not n:
        return None
    med = sorted(b - a for a, b in iv)[len(iv) // 2]
    best, cur = [], []
    for a, b in iv:
        if 0.8 * med <= b - a <= 1.25 * med and (not cur or cur[-1][1] == a):
            cur.append((a, b))
        else:
            cur = [(a, b)] if 0.8 * med <= b - a <= 1.25 * med else []
        if len(cur) > len(best):
            best = list(cur)
    if len(best) == n - 1:          # the table's bottom border was not found
        best.append((best[-1][1], best[-1][1] + med))
    return best if len(best) == n else None
