"""Every number shown anywhere (app, README, write-up, film) comes from numbers.json, built here from eval/out.
  python eval/make_numbers.py   -> numbers.json, web/public/numbers.json, README results table"""
import json, os, random, re, subprocess, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "eval", "out")

# (key, label, main file, as-published file, qwen file)
SETS = [
    ("heldout3", "Held-out set 3: {n} scanned pages never seen, Kul v3 frozen before the run", "heldout3.json", "heldout3_asgiven.json", "heldout3_qwen.json"),
    ("heldout2", "Held-out set 2: {n} scanned pages, Kul v2 frozen before the run", "heldout2.json", "heldout2_asgiven.json", None),
    ("heldout1", "Held-out set 1: {n} scanned pages, Kul v1 frozen before the run", "heldout_v1.json", "heldout_v1_asgiven.json", None),
    ("heldout1_v3", "Held-out set 1 re-run with Kul v3 (after the fact)", "heldout1_v3prompt.json", None, None),
    ("heldout2_v3", "Held-out set 2 re-run with Kul v3 (after the fact)", "heldout2_v3prompt.json", None, None),
    ("dev", "Development set: {n} scanned pages used to build Kul", "scans_v6_blanks.json", None, None),
    ("kerala26", "Born-digital sheets: Kerala 2026, {n} pages, text layer as answer key", "kerala26_clean.json", None, None),
    ("forwarded", "Kerala 2021 pages with synthetic photo damage, {n} pages", "kerala21_forwarded.json", None, None),
    ("copyset", "Crooked photocopies, key nobody wrote: {n} unused Kerala 2021 pages, PDF text as the key, frozen before the run", "kerala21_copy.json", None, None),
]
SYSTEMS = [  # (id, name, which file, policy)
    ("published_raw", "Patram 1.5 on the page as published, accept every number", "asgiven", "raw_patram"),
    ("published_conf", "Patram 1.5 as published + its own confidence (cut -0.01)", "asgiven", "logprob@-0.01"),
    ("straight_raw", "Patram 1.5 on the straightened page, accept every number", "main", "raw_patram"),
    ("straight_selfflag", "... + Patram's own 'unclear' marks", "main", "patram_self_abstain"),
    ("straight_conf01", "... + its own confidence (cut -0.01)", "main", "logprob@-0.01"),
    ("straight_conf001", "... + its own confidence (cut -0.001)", "main", "logprob@-0.001"),
    ("sums_once", "... + the sheet's sums (one read)", "main", "sums_single_read"),
    ("kul", "Kul: two Patram reads + the sheet's sums", "main", "kul"),
    ("qwen_kul", "Qwen2.5-VL-7B in Kul's place of Patram (same gate)", "qwen", "kul"),
    ("qwen_raw", "Qwen2.5-VL-7B on the straightened page, accept every number", "qwen", "raw_patram"),
]


def load(f):
    if not f or not os.path.exists(os.path.join(OUT, f)):
        return None
    return [p for p in json.load(open(os.path.join(OUT, f)))["pages"] if "scores" in p]


def tot(pages, pol):
    t = {"cells": 0, "accepted": 0, "wrong": 0, "review": 0}
    for p in pages:
        s = p["scores"].get(pol)
        if s:
            for k in t: t[k] += s[k]
    return t


def ci(pages, pol, n=2000, seed=0):
    rng = random.Random(seed); v = []
    for _ in range(n):
        smp = [pages[rng.randrange(len(pages))] for _ in pages]
        t = tot(smp, pol); v.append(t["wrong"] / t["accepted"] if t["accepted"] else 0.0)
    v.sort(); return [v[int(0.025 * n)], v[int(0.975 * n) - 1]]


def paired(a, pa, b, pb, n=5000, seed=0):
    A = {p["id"]: p["scores"][pa] for p in a}; B = {p["id"]: p["scores"][pb] for p in b if pb in p["scores"]}
    ids = sorted(set(A) & set(B)); rng = random.Random(seed); d = []
    def r(D, s):
        acc = sum(D[i]["accepted"] for i in s); return sum(D[i]["wrong"] for i in s) / acc if acc else 0.0
    for _ in range(n):
        s = [ids[rng.randrange(len(ids))] for _ in ids]; d.append(r(A, s) - r(B, s))
    d.sort(); return {"pages": len(ids), "diff": r(A, ids) - r(B, ids), "ci95": [d[int(0.025 * n)], d[int(0.975 * n) - 1]]}


sets = {}
for key, label, fm, fa, fq in SETS:
    main = load(fm)
    if not main:
        continue
    files = {"main": main, "asgiven": load(fa), "qwen": load(fq)}
    rows = []
    for sid, name, which, pol in SYSTEMS:
        pages = files[which]
        if not pages:
            continue
        t = tot(pages, pol)
        if not t["cells"]:
            continue
        rows.append({"id": sid, "system": name, **t, "accepted_share": t["accepted"] / t["cells"],
                     "wrong_share": t["wrong"] / t["accepted"] if t["accepted"] else 0.0, "wrong_share_ci95": ci(pages, pol)})
    cmp = {}
    if files["asgiven"]:
        cmp["kul_vs_published_conf"] = paired(main, "kul", files["asgiven"], "logprob@-0.01")
        cmp["kul_vs_published_raw"] = paired(main, "kul", files["asgiven"], "raw_patram")
    cmp["kul_vs_straight_conf001"] = paired(main, "kul", main, "logprob@-0.001")
    cmp["kul_vs_straight_conf01"] = paired(main, "kul", main, "logprob@-0.01")
    curve = {"patram": [], "kul": []}
    for cut in ("-3.0", "-1.0", "-0.3", "-0.1", "-0.03", "-0.01", "-0.001"):
        t = tot(main, "logprob@" + cut)
        if t["accepted"]: curve["patram"].append({"cut": float(cut), "accepted_share": t["accepted"] / t["cells"], "wrong_share": t["wrong"] / t["accepted"], "wrong": t["wrong"]})
    for pol, cut in (("kul", -0.5), ("kul@-0.1", -0.1), ("kul@-0.03", -0.03), ("kul@-0.01", -0.01), ("kul@-0.001", -0.001)):
        t = tot(main, pol)
        if t["accepted"]: curve["kul"].append({"cut": cut, "accepted_share": t["accepted"] / t["cells"], "wrong_share": t["wrong"] / t["accepted"], "wrong": t["wrong"]})
    label = label.replace("{n}", str(len(main)))
    # at matched coverage: the straightened-page confidence cut accepting about as many numbers as Kul, paired bootstrap over pages
    kul_t = tot(main, "kul")
    if kul_t["cells"] and curve["patram"]:
        ks = kul_t["accepted"] / kul_t["cells"]
        best = min(curve["patram"], key=lambda p: abs(p["accepted_share"] - ks))
        cmp["matched_coverage"] = {"cut": best["cut"], "patram_accepted_share": best["accepted_share"], "patram_wrong": best["wrong"],
                                   "kul_accepted_share": ks, "kul_wrong": kul_t["wrong"],
                                   **paired(main, "kul", main, "logprob@" + str(best["cut"]))}
    label = label.replace("{n}", str(len(main)))
    sets[key] = {"label": label, "pages": len(main), "rows": rows, "compare": cmp, "curve": curve}

cord = None
cp = os.path.join(OUT, "cord_scores.json")
if os.path.exists(cp):
    cord = json.load(open(cp))
cost = None
rd = os.path.join(ROOT, "eval", "reads", "heldout3")
if os.path.isdir(rd):
    import statistics
    gs = [json.load(open(os.path.join(rd, f)))["res"] for f in sorted(os.listdir(rd))]
    cost = {"pages": len(gs), "median_patram_calls": statistics.median(r.get("calls", 0) for r in gs),
            "median_gpu_request_seconds": round(statistics.median(r.get("gpu_seconds_serial", 0) for r in gs), 1),
            "gpu": "one NVIDIA L40S (vLLM 0.30, BharatGen's patch)"}
# what kind of numbers were accepted wrong (from the stored reads): a 0 written where the page is blank, or anything else
import sys
sys.path.insert(0, ROOT)
from eval.score import policies, score_page
from kul.decide import TAU
wrong_kinds = {}
for key, folder in (("heldout3", "heldout3"), ("heldout2_v3", "heldout2_v3"), ("heldout1_v3", "heldout1_v3"), ("heldout2", "heldout2"), ("heldout1", "heldout1")):
    d = os.path.join(ROOT, "eval", "reads", folder)
    if not os.path.isdir(d): continue
    k = {"zero_in_blank": 0, "other": 0, "pages_with_wrong": 0, "worst_page_wrong": 0}
    for f in sorted(os.listdir(d)):
        j = json.load(open(os.path.join(d, f))); w = []
        score_page(j["truth_rows"], policies(j["res"], TAU), j["res"]["ncols"], w)
        if w: k["pages_with_wrong"] += 1; k["worst_page_wrong"] = max(k["worst_page_wrong"], len(w))
        for x in w:
            k["zero_in_blank" if x.get("truth") is None and x.get("got") == 0 else "other"] += 1
    wrong_kinds[key] = k
user_test = None
ut = os.path.join(ROOT, "eval", "user_test", "inputs.jsonl")
if os.path.exists(ut):
    L = [json.loads(l) for l in open(ut) if l.strip()]
    user_test = {"files": len(L), "ok": sum(1 for x in L if x.get("verdict") == "OK"), "fail": [x.get("file") for x in L if x.get("verdict") != "OK"]}
label_check = json.loads(subprocess.run([sys.executable, os.path.join(ROOT, "eval", "label_check.py")], capture_output=True, text=True).stdout or "null")
from eval.parliament import numbers as parliament_numbers
parliament = parliament_numbers()
from eval.matched import numbers as matched_numbers
if parliament: parliament["matched"] = matched_numbers()
from eval.injection import numbers as injection_numbers
injection = injection_numbers()
commit = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
out = {"generated": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "commit": commit, "sets": sets, "cord": cord, "cost": cost, "wrong_kinds": wrong_kinds, "label_check": label_check, "user_test": user_test, "parliament": parliament, "injection": injection,
       "notes": ["Wrong among accepted = accepted numbers that differ from the answer key. Brackets: 95% bootstrap intervals over pages.",
                 "Scanned pages: two independent transcriptions, committed before each frozen run (eval/labels). Kerala: the PDF text layer.",
                 "The forwarded-photo sets are real pages with synthetic damage.",
                 "Parliament set: the key is the PDF's own text; no arithmetic filters it."]}
json.dump(out, open(os.path.join(ROOT, "numbers.json"), "w"), indent=1)
os.makedirs(os.path.join(ROOT, "web", "public"), exist_ok=True)
json.dump(out, open(os.path.join(ROOT, "web", "public", "numbers.json"), "w"))


def pct(x, d=1):
    return f"{100 * x:.{d}f}%"


lines = []
if "heldout3" in sets:
    st = sets["heldout3"]
    lines.append(f"\n**{st['label']}**\n\n| Way of reading | Numbers accepted | Wrong among accepted |\n|---|---|---|")
    for r in st["rows"]:
        if r["id"] in ("straight_selfflag",): continue
        lines.append(f"| {r['system']} | {pct(r['accepted_share'])} of {r['cells']:,} | {pct(r['wrong_share'], 2)} ({r['wrong']:,}) |")
lines.append("\n**Every set** (Kul against Patram alone and against Patram's best confidence cut, same reads)\n\n| Set | Kul: accepted, wrong | Patram alone, every number accepted: wrong | Patram straightened + confidence -0.001: accepted, wrong |\n|---|---|---|---|")
for key in ("heldout3", "heldout2", "heldout1", "heldout2_v3", "heldout1_v3", "dev", "kerala26", "forwarded", "copyset"):
    if key not in sets: continue
    st = sets[key]; R_ = {r["id"]: r for r in st["rows"]}
    k = R_.get("kul"); p = R_.get("published_raw") or R_.get("straight_raw"); c = R_.get("straight_conf001")
    if not k: continue
    lines.append(f"| {st['label']} | {pct(k['accepted_share'])}, {k['wrong']:,} ({pct(k['wrong_share'], 2)}) | "
                 + (f"{p['wrong']:,} ({pct(p['wrong_share'], 2)})" if p else "-") + " | "
                 + (f"{pct(c['accepted_share'])}, {c['wrong']:,} ({pct(c['wrong_share'], 2)})" if c else "-") + " |")
lines.append("\n**At matched coverage** (Patram on the straightened page with the confidence cut that accepts about as many numbers as Kul; difference in wrong share with a 95% paired bootstrap interval over pages)\n\n| Set | Kul: accepted, wrong | Patram + cut: accepted, wrong | Difference (Kul - Patram) |\n|---|---|---|---|")
for key in ("heldout3", "heldout2", "heldout1", "heldout2_v3", "heldout1_v3", "dev", "kerala26", "forwarded", "copyset"):
    m = sets.get(key, {}).get("compare", {}).get("matched_coverage")
    if not m: continue
    lines.append(f"| {sets[key]['label']} | {pct(m['kul_accepted_share'])}, {m['kul_wrong']:,} | {pct(m['patram_accepted_share'])} (cut {m['cut']}), {m['patram_wrong']:,} | {100 * m['diff']:+.2f} points [{100 * m['ci95'][0]:+.2f}, {100 * m['ci95'][1]:+.2f}] |")
plines = []
for key, title in (("published", "**Tables tabled in the Lok Sabha on 21 December 2026: {n} pages as published** (Kul v4 frozen before any was fetched; key = the PDF's own text)"),
                   ("photo", "**The same {n} pages as a photo forwarded on a phone** (synthetic damage: half resolution, blur, noise, JPEG quality 20)")):
    b = (parliament or {}).get(key)
    if not b: continue
    plines.append("\n" + title.replace("{n}", str(b["pages"])) + "\n\n| Way of reading | Numbers accepted | Wrong among accepted |\n|---|---|---|")
    for r in b["rows"]:
        plines.append(f"| {r['system']} | {pct(r['accepted_share'])} of {r['cells']:,} | {pct(r['wrong_share'], 2)} ({r['wrong']:,}) |")
lines += plines
if cord:
    lines.append("\n**Public benchmark: CORD v2 receipts (test split), the receipt's TOTAL**\n\n| Way of reading | Receipts accepted | Wrong among accepted |\n|---|---|---|")
    for k, v in cord.items():
        lines.append(f"| {k} | {v['accepted']} of {v['receipts']} | {v['wrong']} |")
table = "\n".join(lines) + f"\n\nAll numbers: numbers.json (commit {commit}). Reproduce: `python eval/reproduce.py`.\n"
rp = os.path.join(ROOT, "README.md")
md = open(rp).read()
md = re.sub(r"<!-- RESULTS -->.*<!-- /RESULTS -->", "<!-- RESULTS -->\n" + table.replace("\\", "\\\\") + "<!-- /RESULTS -->", md, flags=re.S)
open(rp, "w").write(md)
wp = os.path.join(ROOT, "docs", "writeup.md")
if os.path.exists(wp):
    w = open(wp).read()
    short = "\n".join(l for l in lines if not l.startswith("\n**Every set") and "|" not in l or l.startswith("|"))
    # the 2-page write-up keeps held-out set 3 and the matched-coverage table; the README has every table
    keep, cur = [], None
    for l in lines:
        if l.startswith("\n**"): cur = l
        if cur and ("Held-out set 3" in cur and "Every set" not in cur or "same " in cur and "forwarded" in cur): keep.append(l)
    wt = "\n".join(keep) + f"\n\nEvery set, CORD and the rest: README and numbers.json (commit {commit}).\n"
    w = re.sub(r"<!-- RESULTS -->.*<!-- /RESULTS -->", "<!-- RESULTS -->\n" + wt.replace("\\", "\\\\") + "<!-- /RESULTS -->", w, flags=re.S)
    open(wp, "w").write(w)
print(json.dumps({k: [(r["id"], r["accepted"], r["wrong"]) for r in v["rows"]] for k, v in sets.items()}, indent=0)[:3000])
