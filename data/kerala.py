"""Kerala GE 2021 Form 20 (born-digital) -> page images + cell-level truth from the PDF text layer.

Truth rows are kept only when the sheet's own arithmetic holds on the text-layer values
(candidates -> total valid; valid + rejected + NOTA -> total), so a parsing slip can never become a label.
Source: https://www.ceo.kerala.gov.in/pdf/BOOTH_WISE_RESULTS/GE2021/NNN.pdf (Chief Electoral Officer, Kerala).
"""
import json, os, re, sys, subprocess
import pymupdf

URLS = {"k21": "https://www.ceo.kerala.gov.in/pdf/BOOTH_WISE_RESULTS/GE2021/{:03d}.pdf",
        "k26": "https://www.ceo.kerala.gov.in/ceokerala/pdf/govt_orders/legislative-assembly-2026/form-20/AC{:03d}.pdf"}
URL = URLS["k21"]
PFX = "k21"
ROW = re.compile(r"^\d+$")
PS = re.compile(r"^\d+(\s*\([A-Z]\))?$")


def fetch(ac, out_dir):
    path = os.path.join(out_dir, f"{PFX}_{ac:03d}.pdf")
    if not os.path.exists(path) or os.path.getsize(path) < 1000:
        subprocess.run(["curl", "-sk", "-L", "-m", "120", "-o", path, URLS[PFX].format(ac)], check=False)
    return path


def page_rows(page):
    words = page.get_text("words")  # x0, y0, x1, y1, text, block, line, wno
    lines = {}
    for w in words:
        yc = round((w[1] + w[3]) / 2 / 3)  # 3-pt buckets
        lines.setdefault(yc, []).append(w)
    rows = []
    for yc in sorted(lines):
        ws = sorted(lines[yc], key=lambda w: w[0])
        toks = [w[4] for w in ws]
        # merge "4" "(A)" into "4(A)"
        merged = []
        for t in toks:
            if merged and re.match(r"^\([A-Z]\)$", t):
                merged[-1] += t
            else:
                merged.append(t)
        if len(merged) >= 7 and ROW.match(merged[0]) and all(ROW.match(t) for t in merged[2:]) and (ROW.match(merged[1]) or PS.match(merged[1])):
            ps_col = not ROW.match(merged[1]) or PFX == "k21"
            cells = ([merged[1].replace(" ", "")] if ps_col else [int(merged[1])]) + [int(t) for t in merged[2:]]
            nums = [c for c in cells if isinstance(c, int)] if not ps_col else cells[1:]
            rows.append({"serial": merged[0], "cells": cells, "nums": nums,
                         "y0": min(w[1] for w in ws), "y1": max(w[3] for w in ws)})
    return rows


def consistent(nums):
    if len(nums) < 6:
        return False
    cands, (tv, rej, nota, tot, ten) = nums[:-5], nums[-5:]
    return sum(cands) == tv and tv + rej + nota == tot


def build(acs, out_dir, dpi=150, max_pages=None):
    os.makedirs(os.path.join(out_dir, "png"), exist_ok=True)
    index = []
    for ac in acs:
        pdf = fetch(ac, out_dir)
        try:
            doc = pymupdf.open(pdf)
        except Exception as e:
            print("skip", ac, e); continue
        for pno, page in enumerate(doc, 1):
            if max_pages and pno > max_pages:
                break
            rows = page_rows(page)
            if len(rows) < 5:
                continue
            ncol = max(set(len(r["cells"]) for r in rows), key=[len(r["cells"]) for r in rows].count)
            good = [r for r in rows if len(r["cells"]) == ncol and consistent(r["nums"])]
            img = os.path.join(out_dir, "png", f"{PFX}_{ac:03d}-{pno:02d}.png")
            if not os.path.exists(img):
                page.get_pixmap(dpi=dpi).save(img)
            index.append({"id": f"{PFX}_{ac:03d}-{pno:02d}", "ac": ac, "page": pno, "image": img, "ncols": ncol + 1,
                          "rows_on_page": len(rows), "truth_rows": good, "pdf_url": URLS[PFX].format(ac)})
    return index


if __name__ == "__main__":
    if len(sys.argv) > 4:
        PFX = sys.argv[4]
    out = sys.argv[1]; acs = [int(x) for x in sys.argv[2].split(",")]
    idx = build(acs, out, max_pages=int(sys.argv[3]) if len(sys.argv) > 3 else None)
    json.dump(idx, open(os.path.join(out, "index.json"), "w"))
    print(len(idx), "pages", sum(len(p["truth_rows"]) for p in idx), "truth rows")
