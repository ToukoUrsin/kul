"""Public benchmark: CORD v2 receipts (test split, 100 images; CC BY 4.0, naver-clova-ix/cord-v2).
The receipt carries its own sum: the item prices add up to the subtotal/total. Same idea as Kul on Form 20:
Patram reads the receipt twice (JSON, then the price column alone); the TOTAL is accepted only if both reads give the
same total and the item prices (plus tax/service, minus discount, as printed) add up to it. Baselines from the same reads:
Patram once (accept all) and Patram once + its own token confidence on the total.
Runs anywhere with internet and a Patram server: PATRAM_URL/PATRAM_API_KEY. Writes eval/out/cord.json."""
import io, json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from huggingface_hub import hf_hub_download
import pyarrow.parquet as pq
from PIL import Image
from kul.patram_client import ask

P1 = ("Read this receipt. Reply with JSON only: {\"items\": [{\"name\": ..., \"price\": ...}], \"subtotal\": ..., "
      "\"tax\": ..., \"service\": ..., \"discount\": ..., \"total\": ...}. Copy every amount exactly as printed; "
      "use null for anything not printed.")
P2 = ("List the amounts in the price column of this receipt from top to bottom, one per line, exactly as printed, "
      "and finish with a line 'TOTAL: <amount>' for the total amount due.")


def num(s):
    if s is None:
        return None
    s = re.sub(r"[^0-9]", "", str(s))
    return int(s) if s else None


def total_lp(text, logprobs, total_str):
    if not logprobs or total_str is None:
        return -99.0
    digits = re.sub(r"[^0-9]", "", str(total_str))
    # min logprob over the tokens that spell the total's digits (last occurrence)
    toks = [(t, l) for t, l, *_ in logprobs]
    best = -99.0
    for i in range(len(toks)):
        acc, lp, j = "", 0.0, i
        while j < len(toks) and len(acc) < len(digits) + 6:
            d = re.sub(r"[^0-9]", "", toks[j][0])
            if d:
                acc += d; lp = min(lp, toks[j][1])
                if acc == digits:
                    best = lp
                    break
                if not digits.startswith(acc):
                    break
            j += 1
    return best


def one(row):
    img = Image.open(io.BytesIO(row["image"]["bytes"])).convert("RGB")
    gt = json.loads(row["ground_truth"])["gt_parse"]
    truth = num((gt.get("total") or {}).get("total_price"))
    r1 = ask(P1, [img], max_tokens=1500, logprobs=1)
    r2 = ask(P2, [img], max_tokens=800)
    try:
        j = json.loads(re.search(r"\{.*\}", r1["text"], re.S).group(0))
    except Exception:
        j = {}
    t1 = num(j.get("total"))
    m = re.search(r"TOTAL\s*:\s*([0-9.,]+)", r2["text"], re.I)
    t2 = num(m.group(1)) if m else None
    items = [num(it.get("price")) for it in (j.get("items") or []) if isinstance(it, dict)]
    items = [x for x in items if x is not None]
    adds = sum(x for x in (num(j.get("tax")), num(j.get("service"))) if x)
    disc = num(j.get("discount")) or 0
    sums = {"items": sum(items), "items+tax-discount": sum(items) + adds - disc}
    sub = num(j.get("subtotal"))
    closes = t1 is not None and (sums["items"] == t1 or sums["items+tax-discount"] == t1 or (sub is not None and sub + adds - disc == t1 and sum(items) == sub))
    return {"truth": truth, "t1": t1, "t2": t2, "lp": total_lp(r1["text"], r1["logprobs"], j.get("total")),
            "closes": bool(closes), "agree": t1 is not None and t1 == t2}


def report(res):
    res = [r for r in res if r["truth"] is not None]  # receipts whose annotation has no total are not scored
    n = len(res)
    out = {}
    def pol(name, acc):
        A = [r for r in res if acc(r)]; W = [r for r in A if r["t1"] != r["truth"]]
        out[name] = {"receipts": n, "accepted": len(A), "wrong": len(W)}
        print(f"{name:52s} accepted {len(A)}/{n} wrong {len(W)} ({len(W)/max(len(A),1):.1%})")
    pol("Patram once, accept the total", lambda r: r["t1"] is not None)
    for t in (-0.001, -0.01, -0.1):
        pol(f"Patram once + own confidence >= {t}", lambda r, t=t: r["t1"] is not None and r["lp"] >= t)
    pol("Kul: two reads agree + the receipt's sum closes", lambda r: r["agree"] and r["closes"])
    pol("Kul, or Patram's confidence >= -0.001", lambda r: (r["agree"] and r["closes"]) or (r["t1"] is not None and r["lp"] >= -0.001))
    return out


def main():
    if "--rescore" in sys.argv:
        res = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out", "cord.json")))
        json.dump(report(res), open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out", "cord_scores.json"), "w"), indent=1)
        return
    path = hf_hub_download("naver-clova-ix/cord-v2", "data/test-00000-of-00001-9c204eb3f4e11791.parquet", repo_type="dataset")
    rows = pq.read_table(path).to_pylist()
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(one, rows))
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out", "cord.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(res, open(out, "w"), indent=1)
    json.dump(report(res), open(os.path.join(os.path.dirname(out), "cord_scores.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
