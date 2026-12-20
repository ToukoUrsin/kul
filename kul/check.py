"""The sheet's own arithmetic, discovered from the sheet itself.

A result sheet (or any Indian government table) prints numbers that must add up:
  - row equations: one column equals the sum of a contiguous run of columns before it
    (Form 20: candidates -> total valid; valid + rejected + NOTA -> total)
  - column equations: the printed Total row equals the sum of the rows above it.
We discover row equations from the reads themselves: an equation is kept if it holds on most rows
where both reads agree. Nothing here invents a value; it only says whether values are consistent.
"""
from collections import Counter


def discover_row_equations(rows, min_rows=4, min_share=0.6):
    """rows: list of int lists (same length). Returns [(target_col, start_col)] meaning
    row[target] == sum(row[start:target])."""
    if not rows:
        return []
    n = len(rows[0])
    eqs = []
    for t in range(2, n):
        best = None
        for s in range(0, t - 1):
            ok = tot = trivial = 0
            for r in rows:
                vals = r[s:t + 1]
                if any(v is None for v in vals):
                    continue
                tot += 1
                hit = sum(r[s:t]) == r[t] and r[t] != 0
                ok += int(hit)
                trivial += int(hit and sum(1 for v in r[s:t] if v) <= 1)
            # an equation that only "holds" because one summand carries the whole total (other columns zero or a
            # copy of the target column) checks nothing: skip it
            if tot >= min_rows and ok / tot >= min_share and trivial <= 0.5 * ok:
                if best is None or ok > best[0] or (ok == best[0] and s < best[1]):
                    best = (ok, s)
        if best:
            eqs.append((t, best[1]))
    # drop equations whose target is inside another equation's summed run when redundant
    return eqs


def row_failures(row, eqs):
    """Return list of (target, start) equations that fail (or cannot be checked) on this row."""
    bad = []
    for t, s in eqs:
        vals = row[s:t + 1]
        if t >= len(row) or any(v is None for v in vals) or sum(row[s:t]) != row[t]:
            bad.append((t, s))
    return bad


def cols_in(eq):
    t, s = eq
    return set(range(s, t + 1))


def column_check(rows, total_row):
    """Compare column sums of rows with a printed total row. Returns per-column (sum, printed, ok)."""
    out = []
    for j, p in enumerate(total_row):
        vals = [r[j] for r in rows if j < len(r)]
        if p is None or any(v is None for v in vals):
            out.append((None, p, None)); continue
        sm = sum(vals)
        out.append((sm, p, sm == p))
    return out
