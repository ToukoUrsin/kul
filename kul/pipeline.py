"""Run Kul on one page image: two Patram reads, discovered arithmetic, a status for every cell."""
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from .read import read_csv, BAND_PROMPT, PAGE_PROMPT, to_int
from .render import row_bands, band_image
from .deskew import deskew
from .check import discover_row_equations, row_failures
from .decide import align, decide_row, TAU, key_of


def _mode_len(rows):
    c = Counter(len(r) for r in rows if r and to_int(r[0][0]) is not None)
    return c.most_common(1)[0][0] if c else 0


def _runaway(read):
    """Patram ran into the token limit repeating one short pattern (e.g. ',0,0,0...')."""
    t = read.get("text", "")
    if read.get("finish") != "length" or len(t) < 2000:
        return False
    tail = t[-1200:]
    return len(set(tail[i:i + 8] for i in range(0, len(tail) - 8, 4))) < 30


def run_page(img, second_read=True, tau=TAU, header_px=None, workers=6, equations=None, third_read=False, orient=True, straighten=True):
    """Returns dict with reads, equations, rows [{key, cells:[...]}] and timing."""
    skew = 0.0
    if straighten:
        img, skew = deskew(img)
    page = read_csv(img, PAGE_PROMPT)
    # Which way is up? Scans are often filed sideways. If the page read does not produce rows whose own sums close,
    # read the page turned a quarter each way and keep the orientation whose rows add up best (the sums decide).
    def _closing(rows):
        n = _mode_len(rows)
        vals = [[to_int(c[0]) for c in r] for r in rows if len(r) == n]
        eq = discover_row_equations(vals, min_share=0.35)
        return sum(1 for v in vals if eq and not row_failures(v, eq)), len(vals)
    if os.environ.get("KUL_STOP_RUNAWAY") and _runaway(page):
        # live app only: Patram repeated itself to the token limit on this page; reading it three more ways up takes
        # minutes and on our test pages never helped, so go straight to the band reads (the evaluation never sets this)
        orient = False
    good, total = _closing(page["rows"])
    rotated = 0
    if orient and good < max(3, 0.6 * max(total, 1)):
        for ang in (90, 270, 180):
            im2 = img.rotate(ang, expand=True, fillcolor="white")
            pg2 = read_csv(im2, PAGE_PROMPT)
            g2, _ = _closing(pg2["rows"])
            if g2 > good:
                good, page, img, rotated = g2, pg2, im2, ang
            if good >= 3:
                break
    band_reads = []
    bands = []
    if second_read:
        bands = row_bands(img)
        hdr = header_px
        imgs = [band_image(img, y0, y1, header=hdr) for (y0, y1) in bands]
        with ThreadPoolExecutor(workers) as ex:
            band_reads = list(ex.map(lambda im: read_csv(im, BAND_PROMPT, max_tokens=1500), imgs))
    band_rows = [r for br in band_reads for r in br["rows"]]
    row_band = {}
    for bi, br in enumerate(band_reads):
        for r in br["rows"]:
            if r:
                row_band.setdefault(key_of(r), bi)
    ncols = _mode_len(page["rows"]) or _mode_len(band_rows)
    if ncols > 64:  # a runaway read (the model looped); nothing on this page can be trusted
        page["rows"] = []; band_rows = []
        ncols = _mode_len(band_rows)
    # the sheet's arithmetic, discovered from every row either read produced (or given for the document)
    pairs = align(page["rows"], band_rows)
    pool = [[to_int(c[0]) for c in r] for r in page["rows"] + band_rows if len(r) == ncols]
    eqs = equations if equations is not None else discover_row_equations(pool, min_share=0.35)
    rows = []
    unsettled = {}
    for k, a, b in pairs:
        if to_int(k) is None:
            continue
        cells = decide_row(a, b, eqs, ncols, tau=tau, use_second=second_read)
        rows.append({"key": k, "cells": cells, "a": a, "b": b, "band": row_band.get(k)})
        if second_read and third_read and any(c["status"] == "review" for c in cells) and k in row_band:
            unsettled.setdefault(row_band[k], []).append(len(rows) - 1)
    third = []
    for row in rows:
        row.pop("a", None); row.pop("b", None)
    secs = page["seconds"] + sum(b["seconds"] for b in band_reads) + sum(t["seconds"] for t in third)
    return {"image": img, "skew": skew, "rotated": rotated, "image_size": list(img.size), "ncols": ncols, "equations": eqs, "rows": rows, "bands": bands if second_read else [], "page_read": page, "band_reads": band_reads,
            "calls": 1 + len(band_reads) + len(third), "third_reads": third, "gpu_seconds_serial": round(secs, 1)}
