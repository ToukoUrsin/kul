import { useEffect, useMemo, useRef, useState } from "react";
import type { Cell, Row, Sheet, SheetCard } from "./types";
import { Upload } from "./Upload";
import { Evidence, useNumbers, pct, n as fmtN } from "./Evidence";

const STATUS_LABEL: Record<string, string> = {
  accept: "Checked",
  resolved: "Settled by the sum",
  review: "Needs a person",
  abstain: "Not readable",
};

function fmt(v: number | string | null | undefined) {
  if (v === null || v === undefined) return "·";
  return typeof v === "number" ? v.toLocaleString("en-IN") : v;
}

export default function App() {
  const [cards, setCards] = useState<SheetCard[]>([]);
  const [sheet, setSheet] = useState<Sheet | null>(null);
  const [loadErr, setLoadErr] = useState("");
  const nums = useNumbers();
  const h3 = nums?.sets["heldout3"];
  const kul = h3?.rows.find(r => r.id === "kul");
  const pub = h3?.rows.find(r => r.id === "published_raw");
  const best = h3?.rows.find(r => r.id === "straight_conf001");

  useEffect(() => {
    fetch("/sheets/index.json").then(r => r.json()).then((c: SheetCard[]) => {
      setCards(c);
      if (c.length) open(c[0].id);
    }).catch(() => setLoadErr("The sheets could not be loaded. Reload the page."));
  }, []);

  function open(id: string) {
    fetch(`/sheets/${id}.json`).then(r => r.json()).then(setSheet).catch(() => setLoadErr("That sheet could not be loaded."));
  }

  return (
    <div className="page">
      <header className="top">
        <a className="mark" href="/" aria-label="Kul home">
          <span className="mark-en">Kul</span><span className="mark-hi" lang="hi">कुल</span>
        </a>
        <nav className="nav">
          <a href="#sheets">Sheets</a>
          <a href="#try">Try a sheet</a>
          <a href="#evidence">How well it works</a>
          <a href="https://github.com/ToukoUrsin/kul" rel="noopener">Code</a>
        </nav>
      </header>

      <section className="intro">
        <h1>Every number on India's election result sheets, checked against the sheet's own totals.</h1>
        <p className="lede">
          Each booth's votes in Form 20 must add up to the printed total. Kul has BharatGen's Patram 1.5 read the page twice,
          lets that arithmetic referee, and sends only the numbers that do not add up to a person.
        </p>
        {kul && pub && (
          <p className="proof">
            On {h3!.pages} scanned pages it had never seen, Kul accepted <b>{pct(kul.accepted_share, 0)}</b> of {fmtN(kul.cells)} numbers and got <b>{kul.wrong}</b> wrong.
            Patram alone, on the pages as published, got <b className="bad">{fmtN(pub.wrong)}</b> wrong ({pct(pub.wrong_share, 1)}){best && <>; on straightened pages with its own confidence, <b className="bad">{fmtN(best.wrong)}</b> wrong at {pct(best.accepted_share, 0)} accepted</>}.
          </p>
        )}
      </section>

      {loadErr && <p className="err" role="alert">{loadErr}</p>}
      {sheet ? <SheetView sheet={sheet} /> : !loadErr && <div className="skeleton" aria-busy="true" />}

      <section id="sheets" className="cards">
        <h2>Real sheets, read by Kul</h2>
        <div className="card-row">
          {cards.map(c => (
            <button key={c.id} className={"card" + (sheet?.id === c.id ? " on" : "")} onClick={() => { open(c.id); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
              <img src={c.thumb} alt="" loading="lazy" />
              <span className="card-title">{c.place}</span>
              <span className="card-sub">{c.election}</span>
              <span className="card-stat"><b>{c.stats.review}</b> of {c.stats.numbers.toLocaleString("en-IN")} need a person</span>
              {c.synthetic && <span className="tag">{c.synthetic}</span>}
            </button>
          ))}
        </div>
      </section>

      <Upload onResult={s => { setSheet(s); window.scrollTo({ top: 0, behavior: "smooth" }); }} />
      <Evidence nums={nums} />

      <footer className="foot">
        <p>Patram 1.5 (BharatGen, Apache 2.0) does all the reading. Form 20 sheets are public records from the Chief Electoral Officers' websites; each sheet links to its source.</p>
        <p>Built by AI agents (Claude) run by Touko Ursin.</p>
      </footer>
    </div>
  );
}

function rowReason(r: Row, headers?: string[] | null): string {
  const n = r.note;
  if (n && n.sums.length) {
    const e = n.sums[0];
    return `these add up to ${e.sum.toLocaleString("en-IN")}, the sheet says ${e.printed.toLocaleString("en-IN")}`;
  }
  if (n && n.differ.length) return `the two reads differ in ${n.differ.length === 1 ? "one number" : n.differ.length + " numbers"}`;
  const c = r.cells.find(x => x.status === "review");
  return c?.why || "needs a look";
}

function SheetView({ sheet }: { sheet: Sheet }) {
  const [sel, setSel] = useState<{ row: Row; cell: Cell } | null>(null);
  const scanRef = useRef<HTMLDivElement>(null);
  const flaggedRows = useMemo(() => sheet.rows.filter(r => r.cells.some(c => c.status === "review")), [sheet]);
  const flagged = useMemo(() => flaggedRows.map(r => ({ row: r, cell: r.cells.find(c => c.status === "review")! })), [flaggedRows]);
  useEffect(() => { setSel(flagged[0] ?? null); }, [sheet, flagged]);
  const s = sheet.stats;
  const bandOf = sel && sel.row.band != null ? sheet.bands[sel.row.band] : null;
  const band = sel ? (sel.row.y ?? bandOf) : null;
  const cols = Array.from({ length: sheet.ncols - 1 }, (_, i) => i + 1);

  return (
    <section className="sheet" aria-label={sheet.title}>
      <div className="sheet-head">
        <div>
          <h2 className="sheet-title">{sheet.place}</h2>
          <p className="sheet-sub">{sheet.election} · page {sheet.page} · <a href={sheet.source_url} rel="noopener">source PDF</a>{sheet.synthetic && <> · <span className="tag">{sheet.synthetic}</span></>}</p>
        </div>
        <p className="tally">
          <span><b>{s.numbers.toLocaleString("en-IN")}</b> numbers read</span>
          <span className="ok"><b>{(s.accept + s.resolved).toLocaleString("en-IN")}</b> agree with the sheet's sums</span>
          <span className="look"><b>{s.review}</b> {s.review === 1 ? "needs" : "need"} a person</span>
          {s.abstain > 0 && <span className="na"><b>{s.abstain}</b> not readable</span>}
        </p>
      </div>
      {sheet.note && <p className="note">{sheet.note}</p>}

      <div className="split">
        <div className="scan" ref={scanRef}>
          <div className="scan-inner" style={{ aspectRatio: `${sheet.width} / ${sheet.height}` }}>
            <img src={sheet.image} alt={`Scanned Form 20 page: ${sheet.place}`} />
            {band && (
              <div className="band-mark" style={{ top: `${(band[0] / sheet.height) * 100}%`, height: `${((band[1] - band[0]) / sheet.height) * 100}%` }} />
            )}
          </div>
        </div>

        <div className="read">
          {flagged.length > 0 ? (
            <div className="flags">
              <h3>{flaggedRows.length === 1 ? "One row" : `${flaggedRows.length} rows`} for a person to check</h3>
              <ul>
                {flagged.slice(0, 8).map((f, i) => (
                  <li key={i}>
                    <button className={"flag" + (sel?.row === f.row ? " on" : "")} onClick={() => setSel(f)}>
                      <span>Row {f.row.key}</span>
                      <span className="flag-why">{rowReason(f.row)}</span>
                    </button>
                  </li>
                ))}
                {flagged.length > 8 && <li className="more">and {flagged.length - 8} more rows, marked in the table</li>}
              </ul>
            </div>
          ) : (
            <p className="clean">Every number on this page agrees with the sheet's own sums.</p>
          )}

          {sel && <Detail sheet={sheet} sel={sel} band={bandOf ?? band} />}

          <div className="table-wrap" tabIndex={0} aria-label="Numbers as read, with their status">
            <table className="grid">
              <thead>
                <tr><th>Row</th>{cols.map(c => <th key={c} title={sheet.headers?.[c] ?? ""}>{sheet.headers?.[c] ? sheet.headers[c].slice(0, 10) : c}</th>)}</tr>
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
          <ul className="legend" aria-label="Legend">
            <li><i className="c-accept" />Checked: both reads agree and the sums close</li>
            <li><i className="c-resolved" />Settled: the reads differed and only one made the sum close</li>
            <li><i className="c-review" />Needs a person</li>
            <li><i className="c-abstain" />Not readable</li>
          </ul>
        </div>
      </div>
    </section>
  );
}

function Detail({ sheet, sel, band }: { sheet: Sheet; sel: { row: Row; cell: Cell }; band: [number, number] | null }) {
  const { row, cell } = sel;
  return (
    <div className={"detail d-" + cell.status} aria-live="polite">
      {band && (
        <div className="crop" style={{
          backgroundImage: `url(${sheet.image})`,
          backgroundSize: "100% auto",
          backgroundPosition: `0 ${(band[0] / (sheet.height - (band[1] - band[0]))) * 100}%`,
          aspectRatio: `${sheet.width} / ${band[1] - band[0]}`,
        }} role="img" aria-label={`The part of the scan that holds row ${row.key}`} />
      )}
      <p className="detail-line">
        <b>Row {row.key}</b>{cell.status === "review" ? <> — {rowReason(row)}.</> : <>, column {cell.col}: <b>{fmt(cell.value)}</b> — {STATUS_LABEL[cell.status]}.</>}
      </p>
      {row.note?.differ?.slice(0, 3).map((d, i) => (
        <p key={i} className="detail-why">Column {d.col}: first read <b>{fmt(d.reads?.[0])}</b>, second read <b>{fmt(d.reads?.[1])}</b></p>
      ))}
      {cell.status !== "review" && cell.why && <p className="detail-why">{cell.why}</p>}
    </div>
  );
}
