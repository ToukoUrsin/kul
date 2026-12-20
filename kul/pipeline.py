"""Run Kul on one page image: two Patram reads, discovered arithmetic, a status for every cell."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from .read import read_csv, BAND_PROMPT, PAGE_PROMPT, to_int
from .render import row_bands, band_image
from .check import discover_row_equations
from .decide import align, decide_row, TAU, key_of


def _mode_len(rows):
    c = Counter(len(r) for r in rows if r and to_int(r[0][0]) is not None)
    return c.most_common(1)[0][0] if c else 0


def run_page(img, second_read=True, tau=TAU, header_px=None, workers=6, equations=None, third_read=False):
    """Returns dict with reads, equations, rows [{key, cells:[...]}] and timing."""
    page = read_csv(img, PAGE_PROMPT)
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
    return {"ncols": ncols, "equations": eqs, "rows": rows, "bands": bands if second_read else [], "page_read": page, "band_reads": band_reads,
            "calls": 1 + len(band_reads) + len(third), "third_reads": third, "gpu_seconds_serial": round(secs, 1)}
