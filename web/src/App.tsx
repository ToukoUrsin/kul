import { useEffect, useMemo, useRef, useState } from "react";
import type { Cell, Finding, Row, Sheet, SheetCard } from "./types";
import { Upload, toSheet } from "./Upload";
import { Evidence, useNumbers, pct, n as fmtN } from "./Evidence";

const STATUS_LABEL: Record<string, string> = {
  accept: "Checked",
  resolved: "Settled by the sum",
  review: "Needs a person",
  abstain: "Not readable",
  text: "Words, shown as read",
};

function fmt(v: number | string | null | undefined) {
  if (v === null || v === undefined) return "·";
  return typeof v === "number" ? v.toLocaleString("en-IN") : v;
}

const rowName = (sheet: Sheet, r: Row) => (sheet.mode === "table" ? r.key : `Row ${r.key}`);

function Findings({ list }: { list: Finding[] }) {
  const same = list.every(f => f.same_twice || f.read_once === 1);      // at most one number of the column was read only once
  const cut = !same && list.some(f => f.cut);       // no column total closes: the table may have started on another page
  const why = (f: Finding) => f.cut ? "" : (same ? "" : f.same_twice || (f.kind === "row" && f.differ === false) ? "Read the same way twice, so look at the page itself." : "The two reads differ somewhere here, so it may be the reading.")
    + (f.suspects.length > 0 && f.suspects.length < 3 ? ` One changed digit would close the gap in: ${f.suspects.join(", ")}.` : "");
  const once = same && list.some(f => !f.same_twice);
  // the page's own totals that its own rows do not reach: said in the page's numbers, nothing corrected
  return (
    <div className="findings" role="note">
      <h3>{same ? <>{list.length === 1 ? "One printed total does" : `${list.length} printed totals do`} not match the rows</> : <>{list.length === 1 ? "One total does" : `${list.length} totals do`} not close as read</>}</h3>
      <ul>
        {list.slice(0, 4).map((f, i) => (
          <li key={i}>
            <span className="f-name">{f.kind === "col" ? (f.name || `Column ${f.col + 1}`) : f.row}</span>
            <span className="f-nums">rows add up to <b>{f.sum}</b> · page prints <b className="bad">{f.printed}</b> · off by <b>{f.off}</b></span>
            {why(f) && <span className="f-why">{why(f)}</span>}
          </li>
        ))}
        {list.length > 4 && <li className="muted">and {list.length - 4} more</li>}
      </ul>
      {cut && <p className="f-all">No column total on this page equals the rows above it, so part of the table may be on another page. Sums inside a row are still checked.</p>}
      {same && <p className="f-all">Patram read every number in {list.length === 1 ? "this column" : "these columns"} the same way twice{once ? ", except one row that it read once" : ""}, so look at the page itself.</p>}
    </div>
  );
}

function ReviewMode({ sheet, onClose }: { sheet: Sheet; onClose: () => void }) {
  // one flagged row at a time, large: the way a person works through what Kul sent them
  const flagged = sheet.rows.filter(r => r.cells.some(c => c.status === "review"));
  const [i, setI] = useState(0);
  const r = flagged[i];
  if (!r) return null;
  const y = r.y ?? (r.band != null ? sheet.bands[r.band] : null);
  const pad = y ? (y[1] - y[0]) * (r.y ? 1.4 : 0) : 0;
  const y0 = y ? Math.max(0, y[0] - pad) : 0, y1 = y ? Math.min(sheet.height, y[1] + pad) : 0;
  const n = r.note?.sums?.[0];
  return (
    <section className="review" aria-label="Rows for a person to check, one at a time">
      <p className="review-top"><span>{sheet.place}</span><span>{i + 1} of {flagged.length}</span></p>
      {y && (
        <div className="review-zoom" style={{ aspectRatio: `${sheet.width * 0.55} / ${y1 - y0}` }}>
          <div style={{ position: "absolute", inset: 0, backgroundImage: `url(${sheet.image})`, backgroundRepeat: "no-repeat",
            backgroundSize: `${100 / 0.55}% auto`, backgroundPosition: `22% ${(y0 / Math.max(1, sheet.height - (y1 - y0))) * 100}%` }} />
        </div>
      )}
      <h2 className="review-row">{rowName(sheet, r)}</h2>
      {n ? <p className="review-why">These add up to <b>{n.sum.toLocaleString("en-IN")}</b>. The sheet says <b className="bad">{n.printed.toLocaleString("en-IN")}</b>.</p>
         : <p className="review-why">{rowReason(r)}.</p>}
      <p className="review-nav">
        <button className="btn ghost" onClick={() => setI(Math.max(0, i - 1))} disabled={i === 0}>Previous</button>
        <button className="btn" onClick={() => (i + 1 < flagged.length ? setI(i + 1) : onClose())}>{i + 1 < flagged.length ? "Next row" : "Done"}</button>
      </p>
      <button className="link review-close" onClick={onClose}>Back to the whole sheet</button>
    </section>
  );
}

export default function App() {
  const [cards, setCards] = useState<SheetCard[]>([]);
  const [sheet, setSheet] = useState<Sheet | null>(null);
  const [loadErr, setLoadErr] = useState("");
  const [review, setReview] = useState(() => location.hash === "#review");
  const nums = useNumbers();
  const h3 = nums?.sets["heldout3"];
  const kul = h3?.rows.find(r => r.id === "kul");
  const pub = h3?.rows.find(r => r.id === "published_raw");
  const best = h3?.rows.find(r => r.id === "straight_conf001");

  useEffect(() => {
    const load = () => {
      const m = location.hash.match(/^#job=([0-9a-f]{12})$/);
      if (!m) return;
      try { const c = localStorage.getItem("kul_job_" + m[1]); if (c) { const j = JSON.parse(c); setLoadErr(""); setSheet(toSheet(j.result, j.name || "Your page")); return; } } catch {}
      fetch(`/api/job/${m[1]}`).then(r => r.ok ? r.json() : Promise.reject(r.status))
        .then(j => { if (j?.stage === "done") { setLoadErr(""); setSheet(toSheet(j.result, "Your page")); } })
        .catch(() => setLoadErr("That read is not in this browser and the server no longer has it. Send the page again below."));
    };
    load();
    window.addEventListener("hashchange", load);
    return () => window.removeEventListener("hashchange", load);
  }, []);

  useEffect(() => {
    fetch("/sheets/index.json").then(r => r.json()).then((c: SheetCard[]) => {
      setCards(c);
      if (c.length) open(c[0].id, true);
    }).catch(() => setLoadErr("The sheets could not be loaded. Reload the page."));
  }, []);

  function open(id: string, initial = false) {
    fetch(`/sheets/${id}.json`).then(r => r.json()).then(s => { if (!(initial && location.hash.startsWith("#job="))) setSheet(s); else setSheet(cur => cur ?? s); }).catch(() => setLoadErr("That sheet could not be loaded."));
  }

  return (
    <div className="page">
      <header className="top">
        <a className="mark" href="/" aria-label="Kul home">
          <span className="mark-en">Kul</span><span className="mark-hi" lang="hi">कुल</span>
        </a>
        <nav className="nav">
          <a href="#sheets">Pages</a>
          <a href="#try">Try a page</a>
          <a href="#evidence">How well it works</a>
          <a href="https://github.com/ToukoUrsin/kul" rel="noopener">Code</a>
        </nav>
      </header>

      <section className="intro">
        <h1>Every number in India's public tables, checked against the table's own total.</h1>
        <p className="case">
          July 2026: a table given to Parliament says 9,238 pedestrians were killed in Uttarakhand in 2025. The year before it
          was 303. One page earlier, the same answer counts 1,288 road deaths there in all: the rows of Uttarakhand and Uttar
          Pradesh look swapped. No sum can see a swap, but this column also misses its own printed total by 922, so Kul accepts
          no number in it.{" "}
          <a href="https://sansad.in/getFile/lsapps/loksabhaquestions/annex/188/AU1939_spQtse.pdf?source=lsapps" rel="noopener">The answer, page 7</a>
        </p>
        <p className="lede">
          Official tables print their own totals. Kul has BharatGen's Patram 1.5 read the page twice, adds the numbers up, and
          sends only what does not add up to a person. It reads election result sheets (Form 20), answers tabled in Parliament
          and other tables that print a total.
        </p>
        {kul && pub && (
          <>
            <div className="stats" aria-label={`On ${h3!.pages} scanned pages Kul had never seen`}>
              <div className="stat"><b className="ok">{pct(kul.accepted_share, 0)}</b><span>of {fmtN(kul.cells)} numbers accepted, on {h3!.pages} pages Kul had never seen</span></div>
              <div className="stat"><b className="ok">{kul.wrong}</b><span>wrong among the {fmtN(kul.accepted)} it accepted</span></div>
              <div className="stat"><b className="bad">{fmtN(pub.wrong)}</b><span>wrong for Patram alone on the same pages{best ? `; ${fmtN(best.wrong)} with its own confidence cut` : ""}</span></div>
            </div>
            <p className="cta"><a className="btn" href="#try">Try a page of your own</a><a className="link" href="#sheet">See a flagged row ↓</a></p>
          </>
        )}
      </section>

      {loadErr && <p className="err" role="alert">{loadErr}</p>}
      {sheet && review ? <ReviewMode sheet={sheet} onClose={() => { setReview(false); history.replaceState(null, "", " "); }} />
        : sheet ? <SheetView sheet={sheet} onReview={() => { setReview(true); setTimeout(() => document.querySelector(".review")?.scrollIntoView({ block: "start" }), 50); }} />
        : !loadErr && <div className="skeleton" aria-busy="true" />}

      <section id="sheets" className="cards">
        <h2>Real pages, read by Kul</h2>
        <div className="card-row">
          {cards.map(c => (
            <button key={c.id} className={"card" + (sheet?.id === c.id ? " on" : "")} onClick={() => { open(c.id); setTimeout(() => document.getElementById("sheet")?.scrollIntoView({ behavior: "smooth", block: "start" }), 120); }}>
              <img src={c.thumb} alt="" loading="lazy" />
              <span className="card-title">{c.place}</span>
              <span className="card-sub">{c.election}</span>
              <span className="card-stat">{c.off ? <><b>{c.off}</b> printed {c.off === 1 ? "total does" : "totals do"} not match the rows</> : <><b>{c.stats.review}</b> of {c.stats.numbers.toLocaleString("en-IN")} need a person</>}</span>
              {c.synthetic && <span className="tag">{c.synthetic}</span>}
            </button>
          ))}
        </div>
      </section>

      <Upload onResult={s => { setSheet(s); setTimeout(() => document.getElementById("sheet")?.scrollIntoView({ behavior: "smooth", block: "start" }), 120); }} />
      <Evidence nums={nums} />

      <footer className="foot">
        <p>Patram 1.5 (BharatGen, Apache 2.0) does all the reading. Form 20 sheets are public records from the Chief Electoral Officers' websites, Parliament answers from sansad.in; each page links to its source.</p>
        <p>Built by AI agents (Claude) run by Touko Ursin.</p>
      </footer>
    </div>
  );
}

function rowShort(r: Row) {
  const n = r.note;
  if (n?.why) return <>{n.why}</>;
  if (n && n.sums.length) {
    const e = n.sums[0];
    return <><span className="num">sum {e.sum.toLocaleString("en-IN")}</span> · <span className="num bad">sheet {e.printed.toLocaleString("en-IN")}</span></>;
  }
  if (n && n.differ.length) return <>reads differ in {n.differ.length === 1 ? "1 number" : n.differ.length + " numbers"}</>;
  return <>{r.cells.find(x => x.status === "review")?.why || "needs a look"}</>;
}

function rowReason(r: Row, headers?: string[] | null): string {
  const n = r.note;
  if (n?.why) return n.why;
  if (n && n.sums.length) {
    const e = n.sums[0];
    return `these add up to ${e.sum.toLocaleString("en-IN")}, the sheet says ${e.printed.toLocaleString("en-IN")}`;
  }
  if (n && n.differ.length) return `the two reads differ in ${n.differ.length === 1 ? "one number" : n.differ.length + " numbers"}`;
  const c = r.cells.find(x => x.status === "review");
  return c?.why || "needs a look";
}

function SheetView({ sheet, onReview }: { sheet: Sheet; onReview: () => void }) {
  const [sel, setSel] = useState<{ row: Row; cell: Cell } | null>(null);
  const [all, setAll] = useState(false);
  const scanRef = useRef<HTMLDivElement>(null);
  const flaggedRows = useMemo(() => sheet.rows.filter(r => r.cells.some(c => c.status === "review")), [sheet]);
  const flagged = useMemo(() => flaggedRows.map(r => ({ row: r, cell: r.cells.find(c => c.status === "review")! })), [flaggedRows]);
  useEffect(() => {
    // a page whose own total is off opens on that Total row
    const f = sheet.findings?.find(x => x.kind === "col");
    const at = f && flagged.find(x => x.row.key === f.row);
    setSel(at ? { row: at.row, cell: at.row.cells.find(c => c.col === f!.col) ?? at.cell } : flagged[0] ?? null); setAll(false);
  }, [sheet, flagged]);
  const shown = all ? flagged : flagged.slice(0, 5);
  const s = sheet.stats;
  const bandOf = sel && sel.row.band != null ? sheet.bands[sel.row.band] : null;
  const band = sel?.row.y ?? null;   // only where the ruled lines place the row; a band from a turned page would point at the wrong place
  const table = sheet.mode === "table";
  const cols = table
    ? Array.from({ length: sheet.ncols }, (_, i) => i).filter(c => sheet.rows.some(r => r.cells.some(x => x.col === c && x.status !== "text")))
    : Array.from({ length: sheet.ncols - 1 }, (_, i) => i + 1);
  const unchecked = useMemo(() => sheet.rows.reduce((n, r) => n + r.cells.filter(c => c.status === "accept" && /no sum covers/.test(c.why ?? "")).length, 0), [sheet]);
  function downloadCsv() {
    const q = (v: unknown) => { const t = v == null ? "" : String(v); return /[",\n]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t; };
    const head = ["row", ...cols.flatMap(c => [`col${c}`, `col${c}_status`])];
    const lines = [head.join(",")].concat(sheet.rows.map(r => [r.key, ...cols.flatMap(c => { const cell = r.cells.find(x => x.col === c); return [cell?.value ?? "", cell?.status ?? ""]; })].map(q).join(",")));
    const blob = new Blob([lines.join("\n") + "\n"], { type: "text/csv" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `${sheet.id}.csv`; a.click(); URL.revokeObjectURL(a.href);
  }

  return (
    <section className="sheet" id="sheet" aria-label={sheet.title}>
      <div className="sheet-head">
        <div>
          <h2 className="sheet-title">{sheet.place}</h2>
          <p className="sheet-sub">{sheet.election} · page {sheet.page}{sheet.source_url && sheet.source_url !== "#" && <> · <a href={sheet.source_url} rel="noopener">source PDF</a></>}{sheet.synthetic && <> · <span className="tag">{sheet.synthetic}</span></>}</p>
        </div>
        <p className="tally">
          <span><b>{s.numbers.toLocaleString("en-IN")}</b> numbers read</span>
          <span className="ok"><b>{(s.accept + s.resolved - unchecked).toLocaleString("en-IN")}</b> agree with the page's sums</span>
          {unchecked > 0 && <span><b>{unchecked.toLocaleString("en-IN")}</b> no sum covers (both reads agree)</span>}
          <span className="look"><b>{s.review}</b> {s.review === 1 ? "needs" : "need"} a person</span>
          {s.abstain > 0 && <span className="na"><b>{s.abstain}</b> not readable</span>}
        </p>
      </div>
      {sheet.note && <p className="note">{sheet.note}</p>}
      {sheet.findings && sheet.findings.length > 0 && <Findings list={sheet.findings} />}

      <div className="split">
        <div className="scan" ref={scanRef}>
          <div className="scan-inner" style={{ aspectRatio: `${sheet.width} / ${sheet.height}` }}>
            <img src={sheet.image} alt={`The page as published: ${sheet.place}`} />
            {band && (
              <div className="band-mark" style={{ top: `${(band[0] / sheet.height) * 100}%`, height: `${((band[1] - band[0]) / sheet.height) * 100}%` }} />
            )}
          </div>
        </div>

        <div className="read">
          {sel && <Detail sheet={sheet} sel={sel} rowY={sel.row.y ?? null} band={bandOf} />}
          {flagged.length > 0 ? (
            <div className="flags">
              <h3 className="flags-h">{flaggedRows.length === 1 ? "One row" : `${flaggedRows.length} rows`} for a person to check <button className="link" onClick={onReview}>Check them one by one →</button></h3>
              <ul>
                {shown.map((f, i) => (
                  <li key={i}>
                    <button className={"flag" + (sel?.row === f.row ? " on" : "")} onClick={() => setSel(f)} aria-label={`${rowName(sheet, f.row)}: ${rowReason(f.row)}`}>
                      <span className="flag-row">{rowName(sheet, f.row)}</span>
                      <span className="flag-why">{rowShort(f.row)}</span>
                    </button>
                  </li>
                ))}
                {!all && flagged.length > 5 && <li><button className="more" onClick={() => setAll(true)}>Show {flagged.length - 5} more</button></li>}
              </ul>
            </div>
          ) : s.numbers > 0 && s.abstain === 0 ? (
            <p className="clean">Every number on this page agrees with the page's own sums.</p>
          ) : null}

          <div className="table-wrap" tabIndex={0} aria-label="Numbers as read, with their status">
            <table className="grid">
              <thead>
                <tr><th>Row</th>{cols.map(c => <th key={c} title={sheet.headers?.[c] ?? ""}>{sheet.headers?.[c] ? (table ? <span className="th-long">{sheet.headers[c].slice(0, 40)}</span> : sheet.headers[c].slice(0, 10)) : c}</th>)}</tr>
              </thead>
              <tbody>
                {sheet.rows.map(r => (
                  <tr key={r.key} className={sel?.row === r ? "row-on" : ""}>
                    <th scope="row">{r.key}</th>
                    {cols.map(c => {
                      const cell = r.cells.find(x => x.col === c);
                      const st = cell?.status ?? "abstain";
                      return (
                        <td key={c} className={"c-" + st} title={STATUS_LABEL[st] + (cell?.why ? ": " + cell.why : "")}
                          onClick={() => cell && setSel({ row: r, cell })}>
                          {fmt(cell?.value)}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="export"><button className="btn ghost" onClick={downloadCsv}>Download as CSV</button> <span className="muted">every number with its status, so only the flagged ones need typing</span></p>
          <ul className="legend" aria-label="Legend">
            <li title="Both reads agree and the row's sums close"><i className="c-accept" />Checked</li>
            <li title="The two reads differed and only one of them made the row add up"><i className="c-resolved" />Settled by the sum</li>
            <li><i className="c-review" />Needs a person</li>
            <li><i className="c-abstain" />Not readable</li>
          </ul>
        </div>
      </div>
    </section>
  );
}

function Detail({ sheet, sel, band, rowY }: { sheet: Sheet; sel: { row: Row; cell: Cell }; band: [number, number] | null; rowY: [number, number] | null }) {
  const { row, cell } = sel;
  const zoomRef = useRef<HTMLDivElement>(null);
  // the row itself, one row of context above and below, enlarged so its digits can be read; scroll sideways for the rest
  const r = rowY ?? band;
  const pad = rowY ? (rowY[1] - rowY[0]) * 1.1 : 0;
  const y0 = r ? Math.max(0, r[0] - pad) : 0, y1 = r ? Math.min(sheet.height, r[1] + pad) : 0;
  const scale = 2.4;
  useEffect(() => {
    const el = zoomRef.current; if (!el) return;
    const frac = (cell.col + 0.5) / Math.max(1, sheet.ncols);
    el.scrollLeft = Math.max(0, frac * (el.scrollWidth - el.clientWidth) * 1.05 - 40);
  }, [sel, sheet]);
  return (
    <div className={"detail d-" + cell.status} aria-live="polite">
      {r && (
        <div className="zoom" ref={zoomRef} tabIndex={0} aria-label={`${rowName(sheet, row)} on the scan, enlarged; scroll sideways`}>
          <div className="zoom-inner" style={{
            width: `${scale * 100}%`,
            aspectRatio: `${sheet.width} / ${y1 - y0}`,
            backgroundImage: `url(${sheet.image})`,
            backgroundSize: "100% auto",
            backgroundPosition: `0 ${(y0 / Math.max(1, sheet.height - (y1 - y0))) * 100}%`,
          }}>
            {rowY && <div className="zoom-row" style={{ top: `${((rowY[0] - y0) / (y1 - y0)) * 100}%`, height: `${((rowY[1] - rowY[0]) / (y1 - y0)) * 100}%` }} />}
          </div>
        </div>
      )}
      <p className="detail-line">
        <b>{rowName(sheet, row)}</b>{cell.status === "review" ? <> — {rowReason(row)}.</> : <>, column {cell.col}: <b>{fmt(cell.value)}</b> — {STATUS_LABEL[cell.status]}.</>}
      </p>
      {row.note?.differ?.slice(0, 3).map((d, i) => (
        <p key={i} className="detail-why">Column {d.col}: first read <b>{fmt(d.reads?.[0])}</b>, second read <b>{fmt(d.reads?.[1])}</b></p>
      ))}
      {cell.status === "resolved" && cell.reads && <p className="detail-reads">First read <b className={fmt(cell.reads[0]) === fmt(cell.value) ? "ok" : "bad"}>{fmt(cell.reads[0])}</b>, second read <b className={fmt(cell.reads[1]) === fmt(cell.value) ? "ok" : "bad"}>{fmt(cell.reads[1])}</b>. {(() => { const eq = sheet.equations.find(([t, s]) => cell.col >= s && cell.col <= t); const tot = eq && row.cells.find(c => c.col === eq[0])?.value; return tot != null && eq ? <>Only {fmt(cell.value)} makes the row add up to its printed {fmt(tot)}.</> : <>Only {fmt(cell.value)} makes the page add up.</>; })()}</p>}
      {cell.status !== "review" && cell.status !== "resolved" && cell.why && <p className="detail-why">{cell.why}</p>}
    </div>
  );
}
