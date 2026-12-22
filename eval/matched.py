"""Kul's table path against Patram's own confidence at exactly matched coverage: the confidence cut is chosen, after the fact,
so that it accepts as many numbers as Kul does. 95% intervals: bootstrap over pages. Reads eval/reads/, no GPU.
  python eval/matched.py"""
import json, os, random, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from kul import table as K
from eval import run_table as R


def load(folder):
    out, d = [], os.path.join(ROOT, "eval", "reads", folder)
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        p = json.load(open(os.path.join(d, f))); o = p["res"]
        sec = {int(k): [tuple(c) for c in v] for k, v in o["second"].items()}
        o.update(K.decide([[tuple(c) for c in r] for r in o["page_raw"]], sec, o["ncols"]) if o["page_raw"]
                 else {"rows": [], "equations": [], "checks": [], "serial": False, "understood": False})
        out.append(p)
    return out


def scores(ps, cut):
    R.CUTS = (cut,)
    return [R.score(p, p["res"]) for p in ps]


def tot(S, k):
    return [sum(s[k][x] for s in S) for x in ("cells", "accepted", "wrong")]


def compare(ps):
    want = tot(scores(ps, 0.0), "kul")[1]
    lps = sorted({c[1] for p in ps for r in p["res"]["page_raw"] for c in r if K.num(c[0]) is not None}, reverse=True)
    acc = lambda i: tot(scores(ps, lps[i]), f"conf@{lps[i]}")[1]
    lo, hi = 0, len(lps) - 1
    while lo < hi:
        m = (lo + hi) // 2
        if acc(m) < want: lo = m + 1
        else: hi = m
    cut = lps[min({max(0, lo - 1), lo}, key=lambda i: abs(acc(i) - want))]
    S = scores(ps, cut); k = f"conf@{cut}"; share = lambda t: t[2] / t[1] if t[1] else 0.0
    rnd = random.Random(7); D = []
    for _ in range(4000):
        q = [S[rnd.randrange(len(S))] for _ in S]; D.append(share(tot(q, "kul")) - share(tot(q, k)))
    D.sort(); name = ("cells", "accepted", "wrong")
    return {"pages": len(ps), "pages_with_sums": sum(bool(p["res"]["understood"]) for p in ps), "cut": cut,
            "patram_all": dict(zip(name, tot(S, "patram"))), "kul": dict(zip(name, tot(S, "kul"))), "patram_cut": dict(zip(name, tot(S, k))),
            "diff": share(tot(S, "kul")) - share(tot(S, k)), "ci95": [D[int(.025 * len(D))], D[int(.975 * len(D)) - 1]]}


def numbers():
    out = {}
    for key, folder in (("parliament", "parliament21"), ("parliament_photo", "parliament21_photo"), ("three_types", "threetypes")):
        ps = load(folder)
        if not ps: continue
        out[key] = compare(ps)
        types = sorted({p.get("type") or "" for p in ps})
        if len(types) > 1:
            out[key]["types"] = {t: compare([p for p in ps if p.get("type") == t]) for t in types}
    return out


if __name__ == "__main__":
    print(json.dumps(numbers(), indent=1))
