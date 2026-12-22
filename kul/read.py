"""Patram 1.5 reads: whole-page CSV and row-band CSV, each cell with Patram's own token confidence."""
import os
import re
from .patram_client import ask

PAGE_PROMPT = (
    "Read the table on this page. Output only CSV, one line per data row, no header, "
    "columns in the order they appear left to right. Copy each number exactly as printed. "
    "If a cell is empty on the page, leave it empty (nothing between the commas); never write 0 for an empty cell. "
    "If a cell is unclear, write ? for it."
)
BAND_PROMPT = (
    "This image is a horizontal slice of a table: the column headings may be on top, then a few rows. "
    "Read only the data rows (not the headings). Output only CSV, one line per data row, no header, "
    "columns in the order they appear left to right. Copy each number exactly as printed. "
    "If a cell is empty on the page, leave it empty (nothing between the commas); never write 0 for an empty cell. "
    "If a cell is unclear, write ? for it."
)
HEADER_PROMPT = (
    "List the column headings of the table on this page, left to right, one per line. "
    "For columns grouped under a common heading, write the sub-heading. Only the headings."
)


def _cells_from_tokens(text, logprobs):
    """Split CSV output into rows of (text, min_logprob over the cell's tokens)."""
    toks = [(t[0], t[1]) for t in logprobs] if logprobs else [(ch, 0.0) for ch in text]
    rows, cur, cur_lp = [[]], "", 0.0
    for tok, lp in toks:
        if tok.startswith("<|") and tok.endswith("|>"):
            continue
        for ch in tok:
            if ch == ",":
                rows[-1].append((cur.strip(), cur_lp)); cur, cur_lp = "", 0.0
            elif ch == "\n":
                rows[-1].append((cur.strip(), cur_lp)); cur, cur_lp = "", 0.0; rows.append([])
            else:
                cur += ch
                if ch.strip():
                    cur_lp = min(cur_lp, lp)
    if cur.strip() or rows[-1]:
        rows[-1].append((cur.strip(), cur_lp))
    rows = [[c for c in r] for r in rows]
    if os.environ.get("KUL_SPLIT_SERIAL"):
        # live app: a first cell like "80-पंडरीतराई" (serial joined to the village name) becomes two cells, as the
        # answer keys split it (data/reconcile_labels.py); the frozen evaluation runs never set this
        for r in rows:
            m = SERIAL_NAME.match(r[0][0]) if r else None
            if m:
                r[0:1] = [(m.group(1), r[0][1]), (m.group(2), r[0][1])]
    # drop markdown fences / empty lines
    return [r for r in rows if len(r) >= 3 and not r[0][0].startswith("```")]


def read_csv(image, prompt=PAGE_PROMPT, max_tokens=6000):
    from . import cache
    k = cache.key(image, prompt, max_tokens=max_tokens, logprobs=1)
    r = cache.get(k)
    if r is None:
        for attempt in range(3):
            try:
                r = ask(prompt, [image], max_tokens=max_tokens if attempt < 2 else max_tokens // 2, logprobs=1)
                break
            except Exception:
                if attempt == 2:
                    raise
                import time; time.sleep(5)
        r["logprobs"] = [[t[0], t[1]] for t in (r["logprobs"] or [])]
        cache.put(k, r)
    return {"text": r["text"], "finish": r["finish"], "seconds": r["seconds"], "usage": r["usage"],
            "rows": _cells_from_tokens(r["text"], r["logprobs"])}


def read_raw(image, prompt, max_tokens=6000):
    """Patram's text and token log-probabilities for one prompt (kul/table.py splits it into cells itself)."""
    from . import cache
    k = cache.key(image, prompt, max_tokens=max_tokens, logprobs=1)
    r = cache.get(k)
    if r is None:
        for attempt in range(3):
            try:
                r = ask(prompt, [image], max_tokens=max_tokens, logprobs=1)
                break
            except Exception:
                if attempt == 2:
                    raise
                import time; time.sleep(5)
        r["logprobs"] = [[t[0], t[1]] for t in (r["logprobs"] or [])]
        cache.put(k, r)
    return r


def read_header(image):
    r = ask(HEADER_PROMPT, [image], max_tokens=600)
    return [l.strip(" -*\t") for l in r["text"].splitlines() if l.strip()]


NUM = re.compile(r"^-?\d+$")
SERIAL_NAME = re.compile(r"^(\d+)\s*[-–—.]\s*(\D.*)$")


def to_int(s):
    s = s.replace(" ", "")
    return int(s) if NUM.match(s) else None
