"""Kul for any ruled table that prints its own totals (Kul v4): state-wise tables in Parliament answers, budgets, registers.

Form 20 sheets (kul/pipeline.py) have numbered rows whose own sums must close. Most other government tables are checked the
other way: every column must add up to the Total row at the bottom, and some columns are sums or differences of others.
Same rule as before: two Patram reads, the page's own arithmetic, and a value is only ever one that Patram read.

  read 1   the whole page as a Markdown table
  read 2   every band of about six rows, enlarged, with the number of columns told to Patram
  checks   column totals (Total, Sub-total, Grand Total, All India; bottom or top) and row equations found on the page
           (one column = the sum of a run of columns, or of two others)
  accept   both reads agree, a printed total confirms the cell, Patram is confident
  resolved the reads differ and exactly one choice among Patram's own readings makes the printed total close
  review   everything else, with the reason in numbers ("the rows add up to 99,86,929, the page prints 1,04,87,626")
"""
import difflib, itertools, re
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import numpy as np
from PIL import Image
from .deskew import deskew
from .render import row_bands, band_image, _dark_rows
from .read import read_raw

TAU = -0.5              # same cuts as Form 20 (kul/decide.py), not tuned again
TAU_UNCHECKED = -0.05
MAX_FLIPS = 3

PAGE_PROMPT = (
    "Read the table on this page. Output only the table, in Markdown, one line per printed row, columns in the order they "
    "appear left to right. Keep the serial number column and every Total row. Copy each number exactly as printed, with its "
    "commas and decimal point. If a cell is empty on the page, leave it empty; never write 0 for an empty cell. "
    "If a cell is unclear, write ? for it."
)
BAND_PROMPT = (
    "This image is a horizontal slice of a table with {n} columns{heads}. Output the rows you see as a Markdown table: every "
    "line starts with | and has exactly {n} cells separated by |, one line per printed row, no heading, no blank rows. Copy "
    "each number exactly as printed, with its commas and decimal point. If a cell is empty on the page, leave it empty; never "
    "write 0 for an empty cell. If a cell is unclear, write ? for it."
)
LONG_SIDE = 2000        # a small photo is enlarged to this before Patram reads it
ROWS_PER_BAND = 7

NUM = re.compile(r"^[(+\-−–]?\s*(?:₹|Rs\.?)?\s*(\d[\d,]*(?:\.\d+)?|\.\d+)\s*\)?\s*[%*#@^$]*$")
NIL = re.compile(r"^(-+|–+|—+|nil|na|n\.?a\.?|n/a|\.|)$", re.I)
TOTAL = re.compile(r"\b(grand|sub|state|all india|over\s*all)?\s*-?\s*tot[ae]l\b|^\s*(all\s*india|india)\s*$", re.I)


def num(s):
    """'1,04,87,626' -> Decimal; None when the cell is not one number."""
    s = (s or "").replace("\\", "").replace("**", "").strip()
    m = NUM.match(s)
    if not m:
        return None
    v = Decimal(m.group(1).replace(",", ""))
    return -v if s[:1] in "-−–" else v


def places(v):
    return max(0, -v.as_tuple().exponent)


def cells_from_tokens(text, logprobs):
    """Markdown rows -> [[(text, lowest token log-probability in the cell)]]"""
    toks = [(t[0], t[1]) for t in logprobs] if logprobs else [(text, 0.0)]
    rows, cur, lp = [[]], "", 0.0
    for tok, p in toks:
        if tok.startswith("<|") and tok.endswith("|>"):
            continue
        for ch in tok:
            if ch in "|\n":
                rows[-1].append((cur.strip().strip("*").strip(), lp)); cur, lp = "", 0.0
                if ch == "\n":
                    rows.append([])
            else:
                cur += ch
                if ch.strip():
                    lp = min(lp, p)
    rows[-1].append((cur.strip().strip("*").strip(), lp))
    out = []
    for r in rows:
        if r and r[0][0] == "":
            r = r[1:]
        if r and r[-1][0] == "":
            r = r[:-1]
        if len(r) >= 2 and not all(re.fullmatch(r":?-{2,}:?", c[0]) for c in r):
            out.append(r)
    return out


def is_counter(r):
    """A printed row of column numbers (1, 2, 3 ...) or of years is part of the heading."""
    v = [re.sub(r"[()]", "", c) for c in r if c]
    v = [x for x in v if re.fullmatch(r"\d+", x)]
    if len(v) < 2 or len(v) < 0.6 * sum(1 for c in r if c):
        return False
    n = [int(x) for x in v]
    return all(b - a == 1 for a, b in zip(n, n[1:])) and n[0] <= 3 or all(1950 <= x <= 2040 for x in n)


def is_data(r):
    t = [c[0] for c in r]
    return sum(num(c) is not None for c in t) >= 1 and not is_counter(t)


def label(r):
    return " ".join(c[0] for c in r if c[0] and c[0] != "?" and num(c[0].rstrip(".)")) is None and not NIL.match(c[0]))


def is_total(r):
    return any(TOTAL.search(c[0]) for c in r[:3] if num(c[0]) is None)


def fit(r, n):
    """A Total row often spans the first columns: give back the cells the merged heading swallowed."""
    if len(r) == n:
        return r
    if len(r) < n and r and is_total(r):
        i = next((k for k, c in enumerate(r[:3]) if TOTAL.search(c[0])), 0)
        return r[: i + 1] + [("", 0.0)] * (n - len(r)) + r[i + 1:]
    return None


def _sim(a, b):
    la, lb = re.sub(r"\W+", "", label(a)).lower(), re.sub(r"\W+", "", label(b)).lower()
    s = 1.0 if la == lb else difflib.SequenceMatcher(None, la, lb).ratio()
    na = [num(c[0]) for c in a if num(c[0]) is not None]; nb = [num(c[0]) for c in b if num(c[0]) is not None]
    k = sum(x == y for x, y in zip(na, nb)) / max(len(na), len(nb), 1)
    return 0.5 * s + 0.5 * k


def match(page, bands):
    """Second read of each page row: every band's rows are laid along the page's rows in order."""
    got = {}
    for bi, rows in enumerate(bands):
        n, m = len(page), len(rows)
        if not m:
            continue
        S = [[_sim(p, r) for r in rows] for p in page]
        D = [[0.0] * (m + 1) for _ in range(n + 1)]
        for i in range(1, n + 1):
            for j in range(1, m + 1):
                s = S[i - 1][j - 1]
                D[i][j] = max(D[i - 1][j], D[i][j - 1], D[i - 1][j - 1] + (s if s >= 0.5 else -1))
        i, j = n, m
        while i and j:
            s = S[i - 1][j - 1]
            if s >= 0.5 and abs(D[i][j] - (D[i - 1][j - 1] + s)) < 1e-9:
                if i - 1 not in got or s > got[i - 1][2]:
                    got[i - 1] = (rows[j - 1], bi, s)
                i -= 1; j -= 1
            elif D[i][j] == D[i - 1][j]:
                i -= 1
            else:
                j -= 1
    return got


def skipped(page, bands, got):
    """Rows that a band read shows but the page read skipped: [(place in the page, row)]. Patram now and then drops a line."""
    where = {}
    for i, (row, bi, _) in got.items():
        where[(bi, id(row))] = i
    out = []
    for bi, rows in enumerate(bands):
        at = None
        for k, r in enumerate(rows):
            hit = next((i for i, p in enumerate(page) if _sim(p, r) >= 0.5), None)
            if hit is not None:
                at = hit; continue
            if at is None:                # first row of the band: place it before the next row that is known
                nxt = next((i for q in rows[k + 1:] for i, p in enumerate(page) if _sim(p, q) >= 0.5), None)
                at = nxt - 1 if nxt is not None else None
            if at is None or not label(r) or sum(num(c[0]) is not None for c in r) < 2:
                continue
            if not any(_sim(r, q) >= 0.8 for _, q in out):
                out.append((at, r))
    return sorted(out, key=lambda x: x[0])


def is_serial(page, s):
    v = [num(r[0][0].rstrip(".")) for r in page if not is_total(r)]
    return num(s.rstrip(".")) is not None and len(v) >= 3 and all(x is not None for x in v) and all(0 < b - a <= 3 for a, b in zip(v, v[1:]))


def with_skipped(page, second, extra):
    """The page with those rows put back; the page read's side of them is marked unread, so each number was read once."""
    P, S, k = [], {}, 0
    def add(r):
        S[len(P)] = r
        # words and the row's serial number come along as its name; its numbers count as read once
        P.append([(c[0], c[1]) if c[0] and num(c[0]) is None or j == 0 and is_serial(page, c[0]) else ("?", 0.0) if num(c[0]) is not None else ("", 0.0) for j, c in enumerate(r)])
    for at, r in [e for e in extra if e[0] < 0]:
        add(r)
    for i, r in enumerate(page):
        if i in second: S[len(P)] = second[i]
        P.append(r)
        for at, e in extra:
            if at == i: add(e)
    return P, S


def closed(out):
    return sum(c["kind"] == "col" and c["state"] == "exact" for c in out["checks"])


def closes(parts, target):
    """'exact', 'rounded' (decimals only: within half a unit of the last printed place per term) or None."""
    s = sum(parts, Decimal(0))
    if s == target:
        return "exact"
    d = max([places(target)] + [places(p) for p in parts])
    if d and abs(s - target) <= Decimal(5).scaleb(-places(target) - 1) + Decimal(5).scaleb(-d - 1) * min(len(parts), 12):
        return "rounded"
    return None


def row_equations(V, body):
    """[(target, [cols])] found on the page: target = sum of a run of columns next to it, or of two other columns."""
    if not body:
        return []
    n = len(V[body[0]])
    cand = []
    numeric = [j for j in range(n) if sum(V[i][j] is not None for i in body) >= max(4, 0.5 * len(body))]
    for t in numeric:
        runs = []
        k = numeric.index(t)
        for s in range(0, k - 1):
            runs.append(numeric[s:k])
        for e in range(k + 3, len(numeric) + 1):
            runs.append(numeric[k + 1:e])
        for a, b in itertools.combinations([x for x in numeric if x != t], 2):
            if [a, b] not in runs:
                runs.append([a, b])
        for step in (2, 3, 4):
            r = numeric[k % step:k:step] if k >= 2 * step else []
            if len(r) >= 2 and r not in runs:
                runs.append(r)
        best = None
        for r in runs:
            ok = tot = 0
            for i in body:
                vals = [V[i][j] if V[i][j] is not None else Decimal(0) for j in r]
                if V[i][t] is None or sum(1 for v in vals if v) < 2:
                    continue
                tot += 1; ok += closes(vals, V[i][t]) is not None
            if ok >= 4 and ok >= 0.6 * tot and (best is None or ok > best[0]):
                best = (ok, r)
        if best:
            cand.append((t, best[1], best[0]))
    # the same identity seen from two sides (a+b=c, c-b=a) is one equation
    seen, out = set(), []
    for t, r, _ in sorted(cand, key=lambda x: -x[2]):
        s = frozenset([t] + r)
        if s not in seen:
            seen.add(s); out.append((t, r))
    return out


def column_groups(V, totals, nrows):
    """For every total row, which rows it adds up: {total row: [rows]}, chosen by how many columns close."""
    out = {}
    body = [i for i in range(nrows) if i not in totals]
    for t in totals:
        prev = [x for x in totals if x < t]
        opts = [[i for i in body if (prev[-1] if prev else -1) < i < t], [i for i in body if i < t], prev,
                [i for i in body if i > t]]
        best = (0, None)
        for g in opts:
            if len(g) < 2:
                continue
            k = 0
            for j in range(len(V[t])):
                if V[t][j] is None:
                    continue
                vals = [V[i][j] if V[i][j] is not None else Decimal(0) for i in g]
                if sum(1 for v in vals if v) >= 2 and closes(vals, V[t][j]):
                    k += 1
            if k > best[0]:
                best = (k, g)
        if best[1]:
            out[t] = best[1]
        elif opts[0] and len(opts[0]) >= 2:
            out[t] = opts[0]
    return out


def show(v):
    """Indian grouping, as the page prints it."""
    if v is None:
        return ""
    s = f"{abs(v):f}"; i, _, d = s.partition(".")
    if len(i) > 3:
        h, t = i[:-3], i[-3:]
        i = ",".join([h[max(0, k - 2):k] for k in range(len(h), 0, -2)][::-1] + [t])
    return ("-" if v < 0 else "") + i + ("." + d if d else "")


def one_digit(v, gap):
    """Would changing a single digit of this value close the gap? Only a hint for the person; never used to accept anything."""
    if v is None or v < 0 or v + gap < 0:
        return False
    d = max(places(v), places(gap)); a, b = f"{v:.{d}f}", f"{v + gap:.{d}f}"
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    a, b = sorted((a, b), key=len)
    return len(a) >= 4 and len(b) == len(a) + 1 and (b[1:] == a or b[2:] == a[1:])


def search(V, alts, s):
    """Which of Patram's own readings make this sum close? Fewest changes first; a set of changes counts only when it is the
    only one of its size that closes, and when far fewer sets were tried than the sum has room for (else chance would do it)."""
    cells = [c for c in s[0] + [s[1]] if c in alts]
    if not cells or len(cells) > 14:
        return None
    sign = lambda c: -1 if c == s[1] else 1
    gap = V[s[1][0]][s[1][1]] - sum((V[i][j] if V[i][j] is not None else Decimal(0) for i, j in s[0]), Decimal(0))
    unit = Decimal(10) ** -max([places(V[i][j]) for i, j in s[0] + [s[1]] if V[i][j] is not None] + [0])
    moves = [(c, v, sign(c) * (v - V[c[0]][c[1]])) for c in cells for v in alts[c] if v != V[c[0]][c[1]]]
    room = sum((abs(m[2]) for m in moves), Decimal(0)) / unit
    tried = 0
    for k in range(1, MAX_FLIPS + 1):
        fits = []
        for combo in itertools.combinations(moves, k):
            if len({m[0] for m in combo}) < k:
                continue
            tried += 1
            if sum(m[2] for m in combo) == gap:
                fits.append(combo)
        if fits:
            return {m[0]: m[1] for m in fits[0]} if len(fits) == 1 and (len(moves) <= 2 or tried * 5 <= room) else None
    return None


def decide(page, second, n, tau=TAU, tau_unchecked=TAU_UNCHECKED, use_second=True):
    """page: rows of read 1 (all fitted to n cells); second: {row index: row of read 2}. Returns rows of cells + checks."""
    A = [[num(c[0]) for c in r] for r in page]
    B = [[num(c[0]) for c in second[i]] if i in second else [None] * n for i in range(len(page))]
    # the serial column is a row's name, not a number to check
    first = [A[i][0] for i in range(len(page)) if A[i][0] is not None and not is_total(page[i])]
    serial = len(first) >= 3 and all(b - a == 1 for a, b in zip(first, first[1:])) and len(first) >= 0.6 * len(page)
    every = [A[i][0] for i in range(len(page)) if A[i][0] is not None]      # spreadsheets number the Total row too
    serial = serial or len(every) >= 5 and all(b - a == 1 for a, b in zip(every, every[1:])) and len(every) >= 0.9 * len(page)
    c0 = 1 if serial else 0
    totals = [i for i, r in enumerate(page) if is_total(r)]
    V = [list(r) for r in A]
    for i in range(len(page)):
        for j in range(n):
            if V[i][j] is None and B[i][j] is not None and use_second and not NIL.match(page[i][j][0] or ""):
                V[i][j] = B[i][j]
        if serial:
            V[i][0] = None
    body = [i for i in range(len(page)) if i not in totals]
    reqs = row_equations(V, body)
    groups = column_groups(V, totals, len(page))
    sums = []                                     # (cells that are added, target cell, kind, id)
    for t, g in groups.items():
        for j in range(c0, n):
            if V[t][j] is not None and sum(1 for i in g if V[i][j]) >= 2:
                sums.append(([(i, j) for i in g], (t, j), "col"))
    for i in range(len(page)):
        for t, r in reqs:
            if V[i][t] is not None and sum(1 for j in r if V[i][j] is not None) >= 1:
                sums.append(([(i, j) for j in r], (i, t), "row"))

    def state(s):
        return closes([V[i][j] if V[i][j] is not None else Decimal(0) for i, j in s[0]], V[s[1][0]][s[1][1]])
    alts = {}
    for i in range(len(page)):
        for j in range(c0, n):
            v = {x for x in (A[i][j], B[i][j]) if x is not None}
            if use_second and len(v) > 1:
                alts[(i, j)] = v
    resolved = {}
    for s in sums:
        if state(s) == "exact":
            continue
        got = search(V, {c: v for c, v in alts.items() if c not in resolved}, s)
        for (i, j), v in (got or {}).items():
            V[i][j] = v; resolved[(i, j)] = True
    good, weak, bad = set(), set(), {}
    checks = []
    for s in sums:
        st = state(s); cells = set(s[0]) | {s[1]}
        if not st and s[2] == "col":
            # a rate, an average or a share is printed in the Total row too, but it is not a sum of the rows: nothing to check
            v = [V[i][j] for i, j in s[0] if V[i][j] is not None]; p = V[s[1][0]][s[1][1]]
            if min(v) <= p <= max(v) and 2 * p < sum(v, Decimal(0)):
                checks.append({"kind": "col", "target": list(s[1]), "state": "not a sum"}); continue
        if st == "exact": good |= cells
        elif st == "rounded": weak |= cells
        else:
            tot = sum((V[i][j] if V[i][j] is not None else Decimal(0) for i, j in s[0]), Decimal(0))
            for c in cells:
                bad.setdefault(c, (s[2], tot, V[s[1][0]][s[1][1]]))
        c = {"kind": s[2], "target": list(s[1]), "state": st or "off"}
        if not st:
            gap = V[s[1][0]][s[1][1]] - tot
            c.update(sum=show(tot), printed=show(V[s[1][0]][s[1][1]]), off=show(abs(gap)),
                     suspects=[list(x) for x in s[0] + [s[1]] if one_digit(V[x[0]][x[1]], -gap if x == s[1] else gap)][:3])
        checks.append(c)
    numcells = [(i, j) for i in range(len(page)) for j in range(c0, n) if V[i][j] is not None]
    understood = sum(c in good or c in weak for c in numcells) >= 0.5 * max(1, len(numcells))
    rows = []
    for i, r in enumerate(page):
        cells = []
        for j in range(c0, n):
            ta = r[j][0]; tb = second[i][j][0] if i in second else None
            v = V[i][j]
            if v is None:
                if ta.strip() == "?" or tb == "?":
                    cells.append({"col": j, "value": None, "status": "abstain", "why": "unreadable"})
                elif ta:
                    cells.append({"col": j, "value": ta, "status": "text", "why": "words are shown as read and never checked"})
                continue
            seen = [(A[i][j], r[j][1])] + ([(B[i][j], second[i][j][1])] if use_second and i in second else [])
            votes = [p for x, p in seen if x == v]
            lp = min(votes)
            reads = [show(x) for x, _ in seen]
            c = {"col": j, "value": show(v), "lp": lp}
            b = bad.get((i, j)); ok = (i, j) in good; near = (i, j) in weak
            why = b and (f"the rows above add up to {show(b[1])}, the page prints {show(b[2])}" if b[0] == "col" else
                         f"these columns give {show(b[1])}, the page prints {show(b[2])}")
            if (i, j) in resolved and ok and not b:
                c.update(status="resolved", why="the reads differ; only this value makes the page add up", reads=reads)
            elif use_second and len(votes) < 2 and ok and lp >= tau_unchecked and (i, j) not in alts:
                c.update(status="accept", why="read once, and the printed total confirms it")
            elif use_second and len(votes) < 2 and (i, j) not in alts:
                c.update(status="review", why="only one read has this number")
            elif use_second and len(votes) < 2:
                c.update(status="review", why="the reads differ", reads=reads)
            elif (i, j) in resolved:
                c.update(status="review", why="the reads differ, and the page's sums do not agree on which is right", reads=reads)
            elif ok and lp >= tau:
                c.update(status="accept", why="both reads agree and the printed total confirms it")
            elif b and not near and not ok:
                c.update(status="review", why=why, sum=show(b[1]), printed=show(b[2]), off=show(abs(b[1] - b[2])))
            elif (i, j) in alts:
                c.update(status="review", why="the reads differ", reads=reads)
            elif near and lp >= tau_unchecked:
                c.update(status="accept", why="both reads agree and the printed total confirms it, to the rounding")
            elif not b and understood and lp >= tau_unchecked:
                c.update(status="accept", why="both reads agree (no sum covers this column)")
            elif not understood:
                c.update(status="review", why="Kul could not find this page's printed sums, so it cannot check these numbers")
            else:
                c.update(status="review", why="low confidence")
            cells.append(c)
        name = label(r) or (r[0][0] if r[0][0] else str(i + 1))
        rows.append({"key": name[:60], "i": i, "total": i in totals, "cells": cells})
    return {"rows": rows, "equations": [[t, r] for t, r in reqs], "groups": {str(k): v for k, v in groups.items()}, "checks": checks,
            "understood": understood, "serial": serial}


def run_table(img, workers=6, straighten=True, second_read=True):
    skew = 0.0
    if straighten:
        img, skew = deskew(img)
    img = enlarge(img)
    pg = read_raw(img, PAGE_PROMPT, max_tokens=6000)
    raw = cells_from_tokens(pg["text"], pg["logprobs"])
    if not any(is_data(r) and len(r) <= 40 for r in raw):
        # Patram lost itself in the page's title (or found no table): show it the ruled area only, once
        rules = _dark_rows(np.asarray(img.convert("L")), 0.45)
        if len(rules) >= 3 and rules[-1] - rules[0] > 0.1 * img.height:
            crop = img.crop((0, max(0, rules[0] - 6), img.width, min(img.height, rules[-1] + 6)))
            pg = read_raw(crop, PAGE_PROMPT, max_tokens=6000)
            raw = cells_from_tokens(pg["text"], pg["logprobs"])
    raw = [r for r in raw if len(r) <= 40]
    return run_from(img, pg, raw, skew, workers, second_read)


def slices(img, rows):
    """Bands for the second read: by the ruled lines when they are found, else equal slices, about seven rows each."""
    want = max(2, -(-rows // ROWS_PER_BAND))
    b = [(int(y0), int(y1)) for y0, y1 in row_bands(img)]
    if len(b) >= 0.7 * want and max(y1 - y0 for y0, y1 in b) <= 0.45 * img.height:
        return b
    step = img.height / (want + 1)
    return [(max(0, int(k * step - step / 6)), min(img.height, int((k + 1) * step + step / 6))) for k in range(want + 1)]


def enlarge(img):
    s = LONG_SIDE / max(img.size)
    return img.resize((int(img.width * s), int(img.height * s)), Image.LANCZOS) if s > 1.15 else img


def split_loose(text, logprobs, n):
    """A band sometimes comes back as '5, Goa, 3, 4' or '5 Goa 3 4' instead of Markdown: split it when that gives n cells."""
    rows = cells_from_tokens(text, logprobs)
    if any(len(r) >= 2 for r in rows) or not logprobs:
        return rows
    chars = [(ch, t[1]) for t in logprobs if not t[0].startswith("<|") for ch in t[0]]
    out, line = [], []
    for ch, lp in chars + [("\n", 0.0)]:
        if ch != "\n":
            line.append((ch, lp)); continue
        s = "".join(c for c, _ in line)
        for pat in (r"\s*,\s+", r"\s+"):
            words = [(m.start(), m.end()) for m in re.finditer(r"(?:(?!" + pat + r").)+", s) if s[m.start():m.end()].strip()]
            if pat == r"\s+":        # words of the name belong together: merge neighbours that are not numbers
                merged = []
                for a, b in words:
                    if merged and num(s[a:b]) is None and s[a:b] != "?" and num(s[merged[-1][0]:merged[-1][1]]) is None and s[merged[-1][0]:merged[-1][1]] != "?":
                        merged[-1] = (merged[-1][0], b)
                    else:
                        merged.append((a, b))
                words = merged
            if len(words) == n:
                out.append([(s[a:b].strip(), min([lp for c, lp in line[a:b] if c.strip()] or [0.0])) for a, b in words]); break
        line = []
    return out


def width(rows):
    n = {}
    for r in rows:
        if is_data(r):
            n[len(r)] = n.get(len(r), 0) + 1
    return max(n, key=lambda k: (n[k], k)) if n else 0


def run_from(img, pg, raw, skew, workers=6, second_read=True):
    n = width(raw)
    first = next((i for i, r in enumerate(raw) if is_data(r)), len(raw))
    heads = [r for r in raw[:first] if len(r) == n]
    headers = [c[0] for c in heads[-1]] if heads else None
    page = [f for f in (fit(r, n) for r in raw if is_data(r)) if f] if n else []
    dropped = sum(1 for r in raw if is_data(r)) - len(page)
    bands, reads, calls = [], [], 1
    if second_read and page:
        bands = slices(img, len(page))
        heads_ = [h[:40] for h in headers or []]
        prompt = BAND_PROMPT.format(n=n, heads=": " + " | ".join(heads_) if sum(bool(h) for h in heads_) >= 0.6 * n else "")
        with ThreadPoolExecutor(workers) as ex:
            reads = list(ex.map(lambda b: read_raw(band_image(img, b[0], b[1]), prompt, max_tokens=1800), bands))
        calls += len(reads)
    rb = [[f for f in (fit(r, n) for r in split_loose(x["text"], x["logprobs"], n) if is_data(r)) if f] for x in reads]
    m = match(page, rb)
    second = {i: v[0] for i, v in m.items()}
    out = decide(page, second, n, use_second=second_read)
    extra = skipped(page, rb, m) if any(c["state"] == "off" and c["kind"] == "col" for c in out["checks"]) else []
    out["skipped_rows"] = len(extra)
    if extra:
        P, S = with_skipped(page, second, extra)
        alt = decide(P, S, n, use_second=second_read)
        if closed(alt) > closed(out):               # the printed totals decide whether the row belongs
            page, second, out = P, S, {**alt, "skipped_rows": 0, "restored_rows": len(extra)}
            m = {i: (r, next((bi for bi, rows in enumerate(rb) if any(x is r for x in rows)), None), 1.0) for i, r in S.items()}
    for r in out["rows"]:
        r["band"] = m[r["i"]][1] if r["i"] in m else None
    out.update({"mode": "table", "image": img, "skew": skew, "ncols": n, "headers": headers, "bands": [list(map(int, b)) for b in bands],
                "calls": calls, "dropped_rows": dropped, "page_raw": page, "second": second,
                "seconds_serial": round(pg["seconds"] + sum(x["seconds"] for x in reads), 1)})
    return out
