"""Reproduce every number in numbers.json.

  python eval/reproduce.py            re-score every set from the stored Patram reads (eval/reads/, no GPU, ~1 min)
  python eval/reproduce.py --rerun    fetch the public PDFs (eval/sets/*.json), render the pages, call a Patram 1.5 server
                                      at PATRAM_URL (vLLM with BharatGen's patch; serving/modal_app.py) and run today's Kul
                                      on every set again (the frozen v1/v2 runs are reproduced from their git tags)

The answer keys are eval/labels/*/A and B (two independent transcriptions, reconciled by data/reconcile_labels.py).
"""
import json, os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from eval.score import policies, score_page
from kul.decide import TAU

SETS = {"heldout3.json": "heldout3", "heldout3_asgiven.json": "heldout3_asgiven", "heldout3_qwen.json": "heldout3_qwen",
        "heldout2.json": "heldout2", "heldout2_asgiven.json": "heldout2_asgiven", "heldout_v1.json": "heldout1",
        "heldout_v1_asgiven.json": "heldout1_asgiven", "heldout1_v3prompt.json": "heldout1_v3", "heldout2_v3prompt.json": "heldout2_v3",
        "scans_v6_blanks.json": "dev", "kerala26_clean.json": "kerala26",
        "kerala21_forwarded.json": "forwarded", "kerala21_copy.json": "copyset"}


def rescore_parliament():
    """Kul v4 on the Parliament tables, from the stored Patram reads."""
    for folder, out in (("parliament21", "parliament21.json"), ("parliament21_photo", "parliament21_photo.json"), ("parliament_dev", "parliament_dev.json"), ("parliament_dev_photo", "parliament_dev_photo.json")):
        d = os.path.join(ROOT, "eval", "reads", folder)
        if os.path.isdir(d):
            print("==", folder, flush=True)
            subprocess.run([sys.executable, os.path.join(ROOT, "eval", "run_table.py"), "--from-dump", d, "--out", os.path.join(ROOT, "eval", "out", out)], check=True)


def rescore():
    rescore_parliament()
    print("== injection", flush=True)
    subprocess.run([sys.executable, os.path.join(ROOT, "eval", "injection.py")], check=True)
    for out, folder in SETS.items():
        d = os.path.join(ROOT, "eval", "reads", folder)
        if not os.path.isdir(d):
            print("missing reads:", folder); continue
        pages = []
        for f in sorted(os.listdir(d)):
            j = json.load(open(os.path.join(d, f)))
            res = j["res"]
            pol = policies(res, TAU)
            pages.append({"id": j["id"], "ncols": res["ncols"], "equations": res["equations"], "scores": score_page(j["truth_rows"], pol, res["ncols"])})
        json.dump({"pages": pages, "rescored_from": "eval/reads/" + folder}, open(os.path.join(ROOT, "eval", "out", out), "w"), indent=1)
        k = {"cells": 0, "accepted": 0, "wrong": 0}
        for p in pages:
            for x in k: k[x] += p["scores"]["kul"][x]
        print(f"{folder:20s} pages {len(pages):3d}  Kul accepted {k['accepted']}/{k['cells']}  wrong {k['wrong']}")
    subprocess.run([sys.executable, os.path.join(ROOT, "eval", "make_numbers.py")], check=True)


# --rerun: (manifest in eval/sets, extra run.py flags, output file). Runs today's Kul (v3) on every set from the public PDFs.
RERUN = [("heldout3", [], "heldout3.json"), ("heldout3", ["--as-given"], "heldout3_asgiven.json"),
         ("heldout2", [], "heldout2_v3prompt.json"), ("heldout2", ["--as-given"], "heldout2_asgiven.json"),
         ("heldout1", [], "heldout1_v3prompt.json"), ("heldout1", ["--as-given"], "heldout_v1_asgiven.json"),
         ("dev", [], "scans_v6_blanks.json"),
         ("kerala26", [], "kerala26_clean.json"), ("kerala21", ["--forwarded"], "kerala21_forwarded.json"), ("copyset", ["--degrade", "3", "--tilt", "3"], "kerala21_copy.json"),
         ("parliament21", [], "parliament21.json"), ("parliament21", ["--forwarded"], "parliament21_photo.json"), ("threetypes", [], "threetypes.json")]


def rerun():
    """Fetch each page from its public PDF, render it as when it was labelled, and run Kul with a Patram 1.5 server
    (PATRAM_URL, PATRAM_API_KEY). Some Chief Electoral Officer sites only answer Indian IP addresses."""
    import tempfile, urllib.request, pymupdf
    tmp = tempfile.mkdtemp(prefix="kul_rerun_")
    for name, flags, out in RERUN:
        man = json.load(open(os.path.join(ROOT, "eval", "sets", name + ".json")))
        idx = []
        for p in man:
            pdf = os.path.join(tmp, str(abs(hash(p["pdf_url"]))) + ".pdf")
            if not os.path.exists(pdf):
                req = urllib.request.Request(p["pdf_url"], headers={"User-Agent": "Mozilla/5.0"})
                open(pdf, "wb").write(urllib.request.urlopen(req, timeout=120).read())
            img = os.path.join(tmp, p["id"] + ".png")
            if not os.path.exists(img):
                pymupdf.open(pdf)[p["page"] - 1].get_pixmap(dpi=p.get("dpi", 150)).save(img)
            idx.append({**p, "image": img})
        ip = os.path.join(tmp, name + ".json"); json.dump(idx, open(ip, "w"))
        if name.startswith("parliament") or name == "threetypes":
            subprocess.run([sys.executable, os.path.join(ROOT, "eval", "run_table.py"), "--index", ip, "--out", os.path.join(ROOT, "eval", "out", out), *flags], check=True)
            continue
        subprocess.run([sys.executable, os.path.join(ROOT, "eval", "run.py"), "--index", ip, "--out", os.path.join(ROOT, "eval", "out", out), *flags], check=True)
    subprocess.run([sys.executable, os.path.join(ROOT, "eval", "injection.py"), "--run", tmp], check=True)      # the stamped pages are in the repo; tmp holds the same pages without the stamp
    subprocess.run([sys.executable, os.path.join(ROOT, "eval", "make_numbers.py")], check=True)


if __name__ == "__main__":
    rerun() if "--rerun" in sys.argv else rescore()
