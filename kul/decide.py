"""Accept / review / abstain for every cell, from two independent Patram reads and the sheet's arithmetic.

A row is keyed by its first cell (the serial number). Every other cell is data: a number, or text such as a
polling-station label "4(A)" or a state name.

Protocol (fixed: one whole-page read + one row-band read; no repeated re-reads):
  agree     = both reads give the same value for the cell
  closes    = every row equation that touches the cell holds with the agreed values
  confident = Patram's token confidence for the cell >= TAU in both reads
              (TAU_UNCHECKED, a stricter bar, for cells no printed sum covers)
  accept    : agree and closes and confident
  resolved  : the reads disagree on exactly one number of the row, and exactly one of the two readings
              makes every row equation hold; that number is accepted as 'resolved'
              (the arithmetic chooses between two values Patram read; it never writes a new one)
  review    : anything else that was read
  abstain   : nothing readable in either read
"""
from .check import row_failures, cols_in
from .read import to_int

TAU = -0.5            # frozen on calibration pages before any test set is scored (eval/README.md)
TAU_UNCHECKED = -0.05  # stricter bar for cells no printed sum checks


def norm(s):
    return s.replace(" ", "").strip()


def key_of(row):
    return norm(row[0][0]) if row else None


def align(page_rows, band_rows):
    """Match rows from the two reads by their serial; returns [(key, rowA, rowB)]."""
    B = {}
    for r in band_rows:
        k = key_of(r)
        if k and k not in B:
            B[k] = r
    out, seen = [], set()
    for r in page_rows:
        k = key_of(r)
        if not k or k in seen:
            continue
        seen.add(k)
        out.append((k, r, B.get(k)))
    for k, r in B.items():
        if k not in seen:
            out.append((k, None, r))
    return out


def _vals(r, ncols):
    if r is None or len(r) != ncols:
        return None, None, None
    ints = [to_int(c[0]) for c in r]
    txt = [norm(c[0]) for c in r]
    return ints, txt, [c[1] for c in r]


def _value(ints, txt, j):
    return ints[j] if ints[j] is not None else (txt[j] if txt[j] not in ("", "?") else None)


def decide_row(a, b, eqs, ncols, tau=TAU, use_second=True, tau_unchecked=TAU_UNCHECKED):
    ia, ta, la = _vals(a, ncols)
    ib, tb, lb = _vals(b, ncols) if use_second else (None, None, None)
    if ia is None and ib is None:
        return [{"col": j, "value": None, "status": "abstain", "why": "row not read"} for j in range(1, ncols)]
    checked = set().union(*[cols_in(e) for e in eqs]) if eqs else set()
    # Cells no printed sum covers are only trusted when the page's sums cover most of its number columns
    # (the page's structure is understood). Otherwise they go to a person.
    numeric_cols = [j for j in range(1, ncols) if (ia or ib)[j] is not None]
    understood = len(checked & set(numeric_cols)) >= 0.5 * max(len(numeric_cols), 1)
    if not understood:
        # The page's own sums could not be found for most of its columns (for example a sideways or very poor scan
        # where rows slide into each other). Then nothing on the row can be confirmed: every number goes to a person.
        out = []
        for j in range(1, ncols):
            v = _value(ia, ta, j) if ia is not None else _value(ib, tb, j)
            out.append({"col": j, "value": v, "status": "abstain" if v is None else "review",
                        "why": "Kul could not find this page's printed sums, so it cannot check these numbers"})
        return out
    if ib is None or not use_second:
        if ia is None:
            ia, ta, la = ib, tb, lb
        fails = row_failures(ia, eqs)
        bad = set().union(*[cols_in(e) for e in fails]) if fails else set()
        cells = []
        for j in range(1, ncols):
            v = _value(ia, ta, j)
            if v is None:
                cells.append({"col": j, "value": None, "status": "abstain", "why": "unreadable"}); continue
            ok = j not in bad and la[j] >= (tau if j in checked else tau_unchecked)
            cells.append({"col": j, "value": v, "lp": la[j], "status": "accept" if ok else "review",
                          "why": "" if ok else ("sum breaks" if j in bad else "low confidence")})
        return cells
    if ia is None:
        ia, ta, la = ib, tb, lb
    va = [_value(ia, ta, j) for j in range(ncols)]
    vb = [_value(ib, tb, j) for j in range(ncols)]
    choice = list(ia)
    resolved = set()
    dis = [j for j in range(1, ncols) if va[j] != vb[j]]
    if len(dis) == 1 and eqs and dis[0] in checked:
        j = dis[0]
        fits = []
        for cand in (ia[j], ib[j]):
            row = list(ia); row[j] = cand
            if cand is not None and not row_failures(row, eqs):
                fits.append(cand)
        if len(set(fits)) == 1:
            choice[j] = fits[0]; va[j] = fits[0]; resolved = {j}
    fails = row_failures(choice, eqs)
    bad = set().union(*[cols_in(e) for e in fails]) if fails else set()
    cells = []
    for j in range(1, ncols):
        v = va[j]
        if va[j] is None and vb[j] is None:
            cells.append({"col": j, "value": None, "status": "abstain", "why": "unreadable"}); continue
        conf = min(la[j] if va[j] == v else 0.0, lb[j] if vb[j] == v else 0.0)
        if j in resolved and j not in bad:
            cells.append({"col": j, "value": v, "lp": conf, "status": "resolved",
                          "why": "the two reads differ; only one makes the sums close", "reads": [va[j] if j not in resolved else _value(ia, ta, j), vb[j]]}); continue
        if va[j] != vb[j]:
            cells.append({"col": j, "value": v, "lp": conf, "status": "review", "why": "the two reads differ", "reads": [va[j], vb[j]]}); continue
        if j in bad:
            cells.append({"col": j, "value": v, "lp": conf, "status": "review", "why": "the row's sum does not close"}); continue
        if conf < (tau if j in checked else tau_unchecked):
            cells.append({"col": j, "value": v, "lp": conf, "status": "review",
                          "why": "low confidence" if j in checked else "low confidence, and no printed sum checks it"}); continue
        cells.append({"col": j, "value": v, "lp": conf, "status": "accept",
                      "why": "both reads agree and the sums close" if j in checked else "both reads agree (no sum covers this column)"})
    return cells
