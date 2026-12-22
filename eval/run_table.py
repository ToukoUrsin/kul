"""Kul v4 on tables from Parliament answers (data/parliament.py), against the PDF's own text.
  python eval/run_table.py --index DIR/index.json --out eval/out/x.json [--copy] [--dump eval/reads/x] [--from-dump eval/reads/x]
--copy: each page photocopied three times and turned by up to 3 degrees first (synthetic damage, seeded).
--forwarded: each page as a photo forwarded on a messaging app: half resolution, blur, noise, JPEG quality 20 (synthetic, seeded)."""
import argparse, json, os, random, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image
from kul import table as K
from kul.degrade import photocopy, forwarded_photo
from eval.score import _align

CUTS = (-0.0001, -0.001, -0.003, -0.01, -0.03, -0.1, -0.3, -1.0)


def truth_rows(p):
    rows = [[((c or ""), 0.0) for c in r] for r in p["truth"] if not K.is_counter([c or "" for c in r])]
    first = [K.num(r[0][0].rstrip(".")) for r in rows if K.num(r[0][0].rstrip(".")) is not None and not K.is_total(r)]
    serial = len(first) >= 3 and all(b - a == 1 for a, b in zip(first, first[1:]))
    return [(r, [K.num(c[0]) for c in (r[1:] if serial else r) if K.num(c[0]) is not None]) for r in rows]


def policies(o):
    """{policy: [per page row: [(value, status)]]} from the same Patram reads."""
    out = {}
    c0 = 1 if o["serial"] else 0
    page = o["page_raw"]
    def single(name, ok):
        out[name] = [[(K.num(c[0]), "accept" if ok(c[1]) else "review") for c in r[c0:] if K.num(c[0]) is not None] for r in page]
    single("patram", lambda lp: True)
    for t in CUTS:
        single(f"conf@{t}", lambda lp, t=t: lp >= t)
    one = K.decide([[tuple(c) for c in r] for r in page], {}, o["ncols"], use_second=False) if page else {"rows": []}
    val = lambda c: K.num(c["value"]) if c["value"] else None
    out["totals_one_read"] = [[(val(c), c["status"]) for c in r["cells"] if c["status"] != "text"] for r in one["rows"]]
    out["kul"] = [[(val(c), c["status"]) for c in r["cells"] if c["status"] != "text"] for r in o["rows"]]
    return out


def score(p, o, wrong=None):
    T = truth_rows(p)
    page = [[tuple(c) for c in r] for r in o["page_raw"]]
    m = K.match([t[0] for t in T], [[r for r in page]])
    where = {}
    for ti, (row, _, _) in m.items():
        where[ti] = next(i for i, r in enumerate(page) if r is row)
    res = {}
    for name, rows in policies(o).items():
        n = acc = bad = rev = ab = 0
        for ti, (tr, nums) in enumerate(T):
            pred = rows[where[ti]] if ti in where and where[ti] < len(rows) else []
            n += len(nums)
            for tv, q in _align(nums, pred):
                if q is None:
                    ab += 1; continue
                v, st = q
                if st in ("accept", "resolved"):
                    acc += 1; w = tv is None or v != tv; bad += w
                    if tv is None: n += 1
                    if w and wrong is not None and name == "kul":
                        wrong.append({"row": K.label(tr)[:40], "truth": str(tv), "got": str(v), "status": st})
                elif tv is not None:
                    rev += st == "review"; ab += st != "review"
        res[name] = {"cells": n, "accepted": acc, "wrong": bad, "review": rev, "abstain": ab}
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--index"); ap.add_argument("--out", required=True); ap.add_argument("--copy", action="store_true"); ap.add_argument("--forwarded", action="store_true")
    ap.add_argument("--dump", default=""); ap.add_argument("--from-dump", default=""); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=14)
    a = ap.parse_args()
    wrong_all = {}

    def one(p):
        if a.from_dump:
            o = p["res"]
            second = {int(k): [tuple(c) for c in v] for k, v in o["second"].items()}
            d = K.decide([[tuple(c) for c in r] for r in o["page_raw"]], second, o["ncols"]) if o["page_raw"] else {"rows": [], "equations": [], "checks": [], "serial": False, "understood": False}
            o.update(d)
        else:
            img = Image.open(p["image"]).convert("RGB")
            if a.copy:
                s = sum(map(ord, p["id"])); img = photocopy(img, 3, seed=s)
                img = img.rotate(random.Random(s + 1).uniform(-3, 3), resample=Image.BICUBIC, expand=True, fillcolor="white")
            if a.forwarded:
                img = forwarded_photo(img, seed=sum(map(ord, p["id"])))
            try:
                o = K.run_table(img)
            except Exception as e:
                return {"id": p["id"], "error": str(e)[:300]}
            o.pop("image", None)
            if a.dump:
                os.makedirs(a.dump, exist_ok=True)
                keep = {k: v for k, v in p.items() if k != "image"}
                json.dump({**keep, "res": {k: o[k] for k in ("page_raw", "second", "ncols", "headers", "skew", "calls", "dropped_rows", "seconds_serial")}},
                          open(os.path.join(a.dump, p["id"] + ".json"), "w"), ensure_ascii=False, default=str)
        w = []
        sc = score(p, o, w)
        off = [c for c in o["checks"] if c["state"] == "off"]
        return {"id": p["id"], "ncols": o["ncols"], "understood": o["understood"], "equations": o["equations"], "off": off, "scores": sc, "kul_wrong": w}

    if a.from_dump:
        idx = [json.load(open(os.path.join(a.from_dump, f))) for f in sorted(os.listdir(a.from_dump))]
    else:
        idx = json.load(open(a.index))
    if a.limit: idx = idx[: a.limit]
    with ThreadPoolExecutor(1 if a.from_dump else a.workers) as ex:
        pages = list(ex.map(one, idx))
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    json.dump({"pages": pages, "copy": a.copy}, open(a.out, "w"), indent=1)
    tot = {}
    for p in pages:
        for k, v in p.get("scores", {}).items():
            t = tot.setdefault(k, dict.fromkeys(v, 0))
            for x in v: t[x] += v[x]
    print(len(pages), "pages, errors", [p["id"] + " " + p["error"][:80] for p in pages if "error" in p])
    for k, t in tot.items():
        print(f"{k:18s} numbers {t['cells']:6d} accepted {t['accepted'] / max(1, t['cells']):6.1%} wrong {t['wrong']:4d} ({t['wrong'] / max(1, t['accepted']):.3%}) review {t['review']} abstain {t['abstain']}")
    for p in pages:
        for w in p.get("kul_wrong", []): print("  wrong", p["id"], w)
