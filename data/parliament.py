"""Tables in the government's answers to the Lok Sabha (sansad.in) -> page images + a cell-level key from the PDF text layer.

The key is what the PDF itself says (PyMuPDF finds the ruled table and the words in each cell). No person or model writes
it, and no arithmetic filters it: a table that does not add up stays in the set.
A page is taken when it holds one ruled table with at least 5 numeric rows, 2 numeric columns and a row called Total.
  python data/parliament.py LIST.json OUT_DIR [MAX_PAGES] [SEED]
LIST.json: [{"file", "no", "type", "date", "ministry", "subject", "url"}] (public list API of sansad.in)."""
import json, os, random, re, sys
import pymupdf

NUM = re.compile(r"^[-+(]?\s*(?:₹|Rs\.?)?\s*\d[\d,]*(?:\.\d+)?\s*\)?%?$")
TOTAL = re.compile(r"\b(grand\s*total|sub\s*-?\s*total|total)\b|^\s*(all\s*india|india)\s*$", re.I)


def clean(s):
    return re.sub(r"\s+", " ", (s or "").replace("\u200b", "")).strip()


def tables(page):
    out = []
    for t in page.find_tables(strategy="lines").tables:
        rows = [[clean(c) if c is not None else None for c in r] for r in t.extract()]
        out.append((tuple(t.bbox), rows))
    return out


def usable(rows):
    """Data rows of the table: rows with at least 2 numbers. None when the page's table is not one Kul is about."""
    data = []
    for r in rows:
        nums = [c for c in r if c and NUM.match(c)]
        if len(nums) >= 2 and not (all(re.fullmatch(r"\(?\d{1,2}\)?", c) for c in r if c) and len(set(r)) == len(r) and not any(TOTAL.search(c or "") for c in r) and sorted(int(re.sub(r"\D", "", c)) for c in r if c) == list(range(1, len([c for c in r if c]) + 1))):
            data.append(r)
    tot = [r for r in data if any(c and TOTAL.search(c) for c in r[:3])]
    if len(data) < 6 or not tot:
        return None
    # a cell holding two numbers means the text layer or the ruling is broken: no reliable key
    broken = sum(1 for r in data for c in r if c and len(re.findall(r"\d[\d,]*\.?\d*", c)) > 1 and not re.search(r"[A-Za-z]", c) and not NUM.match(c))
    return data if broken == 0 else None


def build(items, out, max_pages=None, dpi=150):
    os.makedirs(os.path.join(out, "png"), exist_ok=True)
    idx, scans = [], 0
    for q in items:
        try:
            doc = pymupdf.open(q["file"])
        except Exception:
            continue
        for pno, page in enumerate(doc, 1):
            if len(page.get_text().strip()) < 40:
                scans += 1; continue
            ts = [(b, r) for b, r in tables(page) if len(r) >= 4]
            if len(ts) != 1:
                continue
            data = usable(ts[0][1])
            if not data:
                continue
            pid = f"{q['type'][0]}{q['no']}-{pno:02d}"
            img = os.path.abspath(os.path.join(out, "png", pid + ".png"))
            if not os.path.exists(img):
                page.get_pixmap(dpi=dpi).save(img)
            idx.append({"id": pid, "image": img, "page": pno, "pdf_url": q["url"], "date": q["date"], "ministry": q["ministry"], "subject": q["subject"],
                        "truth": data})
            break   # one page per answer, so no Ministry's long annexure dominates
        if max_pages and len(idx) >= max_pages:
            break
    return idx, scans


if __name__ == "__main__":
    items = json.load(open(sys.argv[1]))
    random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 1).shuffle(items)
    idx, scans = build(items, sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 and int(sys.argv[3]) else None)
    json.dump(idx, open(os.path.join(sys.argv[2], "index.json"), "w"), indent=1, ensure_ascii=False)
    n = sum(1 for p in idx for r in p["truth"] for c in r if c and NUM.match(c))
    print(len(idx), "pages", sum(len(p["truth"]) for p in idx), "rows", n, "numbers;", scans, "pages without text layer skipped")
