import { useEffect, useMemo, useRef, useState } from "react";
import type { Cell, Row, Sheet, SheetCard } from "./types";
import { Upload } from "./Upload";
import { Evidence } from "./Evidence";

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
      <Evidence />

      <footer className="foot">
        <p>Patram 1.5 (BharatGen, Apache 2.0) does all the reading. Form 20 sheets are public records from the Chief Electoral Officers' websites; each sheet links to its source.</p>
        <p>Built by Touko Ursin with AI agents (Claude).</p>
      </footer>
    </div>
  );
}

function SheetView({ sheet }: { sheet: Sheet }) {
  const [sel, setSel] = useState<{ row: Row; cell: Cell } | null>(null);
  const scanRef = useRef<HTMLDivElement>(null);
  const flagged = useMemo(() => {
    const out: { row: Row; cell: Cell }[] = [];
    sheet.rows.forEach(r => r.cells.forEach(c => { if (c.status === "review") out.push({ row: r, cell: c }); }));
    return out;
  }, [sheet]);
  useEffect(() => { setSel(flagged[0] ?? null); }, [sheet, flagged]);
  const s = sheet.stats;
  const band = sel && sel.row.band != null ? sheet.bands[sel.row.band] : null;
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
              <h3>For a person to check</h3>
              <ul>
                {flagged.slice(0, 12).map((f, i) => (
                  <li key={i}>
                    <button className={"flag" + (sel?.cell === f.cell ? " on" : "")} onClick={() => setSel(f)}>
                      <span>Row {f.row.key}, column {f.cell.col}</span>
                      <span className="flag-why">{f.cell.why}</span>
                    </button>
                  </li>
                ))}
                {flagged.length > 12 && <li className="more">and {flagged.length - 12} more, marked in the table</li>}
              </ul>
            </div>
          ) : (
            <p className="clean">Every number on this page agrees with the sheet's own sums.</p>
          )}

          {sel && <Detail sheet={sheet} sel={sel} band={band} />}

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
        <b>Row {row.key}, column {cell.col}: {fmt(cell.value)}</b> — {STATUS_LABEL[cell.status]}.
      </p>
      {cell.reads && <p className="detail-line">First read: <b>{fmt(cell.reads[0])}</b> · second read: <b>{fmt(cell.reads[1])}</b></p>}
      {cell.why && <p className="detail-why">{cell.why}</p>}
    </div>
  );
}
