import { useEffect, useState } from "react";

type Row = { id: string; system: string; cells: number; accepted: number; wrong: number; accepted_share: number; wrong_share: number; wrong_share_ci95: [number, number] };
type Pt = { cut: number; accepted_share: number; wrong_share: number; wrong: number };
type Set = { label: string; pages: number; rows: Row[]; compare: Record<string, { pages: number; diff: number; ci95: [number, number] }>; curve?: { patram: Pt[]; kul: Pt[] } };
export type Numbers = { generated: string; commit: string; sets: Record<string, Set>; cord?: Record<string, { receipts: number; accepted: number; wrong: number }>; notes: string[];
  parliament?: { matched?: { three_types?: Match }; photo?: { pages: number; rows: Row[] } | null; published?: { pages: number; rows: Row[] } | null;
    totals?: { both: Tot; december?: Tot & { list: { id: string; ministry: string; subject: string; page: number; url: string; heading: string; rows_add_up_to: string; page_prints: string; off: string }[] } } } };
type Cnt = { cells: number; accepted: number; wrong: number };
type Match = { pages: number; kul: Cnt; patram_cut: Cnt };
type Tot = { tables_with_a_closing_total: number; tables_flagged: number; totals_flagged: number; totals_confirmed_by_text: number };

export const pct = (x: number, d = 1) => (100 * x).toFixed(d) + "%";
export const n = (x: number) => x.toLocaleString("en-IN");

export function useNumbers() {
  const [nums, setN] = useState<Numbers | null>(null);
  useEffect(() => { fetch("/numbers.json").then(r => r.json()).then(setN).catch(() => {}); }, []);
  return nums;
}

const SHOW = ["published_raw", "published_conf", "straight_raw", "straight_conf001", "qwen_kul", "kul"];

export function Evidence({ nums }: { nums: Numbers | null }) {
  if (!nums) return null;
  const main = nums.sets["heldout3"];
  if (!main) return null;
  const rows = SHOW.map(id => main.rows.find(r => r.id === id)).filter(Boolean) as Row[];
  const max = Math.max(...rows.map(r => r.wrong_share));
  const hist = ["heldout1", "heldout2"].map(k => nums.sets[k]).filter(Boolean);
  return (
    <section id="evidence" className="evidence">
      <h2>How well it works</h2>
      <p>On {main.pages} scanned result pages from Chhattisgarh, Bihar and Odisha that Kul had never seen. Every number on them was transcribed twice, independently, by two separate AI passes reading the page images, before Kul ran; a number counts only where both agree. Kul's settings were frozen first.</p>
      <div className="bars" role="table" aria-label="Wrong numbers among the numbers each way of reading accepted">
        <div className="bars-head" role="row"><span role="columnheader">Way of reading</span><span role="columnheader">Accepted</span><span role="columnheader">Wrong among accepted</span></div>
        {rows.map(r => (
          <div key={r.id} className={"bar-row" + (r.id === "kul" ? " kul" : "")} role="row">
            <span className="bar-name" role="cell">{r.system}</span>
            <span className="bar-acc" role="cell">{pct(r.accepted_share, 0)}</span>
            <span className="bar-cell" role="cell">
              <span className="bar" style={{ width: `${Math.max(0.6, (100 * r.wrong_share) / max)}%` }} />
              <b>{pct(r.wrong_share, 2)}</b> <span className="muted">({n(r.wrong)} of {n(r.accepted)})</span>
            </span>
          </div>
        ))}
      </div>
      {main.curve && <TradeOff curve={main.curve} />}
      {nums.parliament?.totals?.both && <Parliament p={nums.parliament} />}
      <h3 className="ev-h3">Election sheets: earlier rounds, each frozen before it ran</h3>
      <ul className="ev-notes">
        {hist.map(h => { const k = h.rows.find(r => r.id === "kul")!; const p = h.rows.find(r => r.id === "published_raw"); return (
          <li key={h.label}>{h.label}: Kul {pct(k.wrong_share, 2)} wrong at {pct(k.accepted_share, 0)} accepted{p ? <>; Patram as published {pct(p.wrong_share, 1)} wrong</> : null}.</li>
        ); })}
        <li>What each round taught is in the write-up: sideways pages whose rows slide, then blank cells read as 0. Each fix was tested on new pages.</li>
      </ul>
      {nums.cord && (
        <>
          <h3 className="ev-h3">Public benchmark: CORD receipts (the total)</h3>
          <ul className="ev-notes">
            {Object.entries(nums.cord).map(([k, v]) => <li key={k}>{k.replace(/>=/g, "≥")}: {v.accepted} of {v.receipts} accepted, {v.wrong} wrong.</li>)}
          </ul>
        </>
      )}
      <p className="muted">From numbers.json, commit {nums.commit}, generated {nums.generated}. One command reproduces every number: see the code.</p>
    </section>
  );
}

function Parliament({ p }: { p: NonNullable<Numbers["parliament"]> }) {
  const b = p.totals!.both, d = p.totals!.december, ph = p.photo;
  const m = p.matched?.three_types;
  const k = ph?.rows.find(r => r.id === "kul"), raw = ph?.rows.find(r => r.id === "patram");
  return (
    <div className="parl">
      <h3 className="ev-h3">Tables given to Parliament that do not add up</h3>
      <p><b>{b.tables_flagged} of {b.tables_with_a_closing_total}</b> whole tables from Lok Sabha answers (July, August and 21 December 2026) print a total their own rows miss: {b.totals_flagged} totals. The PDF's own text, added up without any model, confirms {b.totals_confirmed_by_text} of {b.totals_flagged}. Six of the gaps are 2 or less and may be rounding.</p>
      {d && <div className="table-wrap parl-t"><table className="ev">
        <thead><tr><th>Tabled 21 December 2026</th><th>Column</th><th>Rows add up to</th><th>Page prints</th><th>Off by</th></tr></thead>
        <tbody>{d.list.map((x, i) => <tr key={i}><td><a href={x.url} rel="noopener">{x.subject}</a>, page {x.page}</td><td>{x.heading}</td><td>{x.rows_add_up_to}</td><td>{x.page_prints}</td><td>{x.off}</td></tr>)}</tbody>
      </table></div>}
      {k && raw && <p className="muted">The same {ph!.pages} December pages as a blurred phone photo (synthetic damage): Patram alone {n(raw.wrong)} wrong of {n(raw.accepted)}; Kul accepts {pct(k.accepted_share, 0)}, {n(k.wrong)} wrong, and sends the rest to a person.</p>}
      {m && <p className="muted">On {m.pages} pages of state accounts, coal statistics and the Union Budget, Kul accepts {pct(m.kul.accepted / m.kul.cells, 0)} with {m.kul.wrong} wrong; Patram's own confidence, cut afterwards to accept as many, lets {m.patram_cut.wrong} through. That is no clear lead: outside election sheets, what Kul adds is the totals that do not add up.</p>}
    </div>
  );
}

const KUL = "#1f7a4d", PAT = "#c2700f";
function TradeOff({ curve }: { curve: { patram: Pt[]; kul: Pt[] } }) {
  const [hov, setHov] = useState<{ x: number; y: number; t: string } | null>(null);
  const W = 640, H = 300, L = 64, R = 150, T = 16, B = 44;
  const x0 = 0.5, x1 = 1.0, lo = Math.log10(0.00005), hi = Math.log10(0.1);
  const X = (a: number) => L + ((a - x0) / (x1 - x0)) * (W - L - R);
  const Y = (w: number) => T + (1 - (Math.log10(Math.max(w, 0.00005)) - lo) / (hi - lo)) * (H - T - B);
  const series = [
    { name: "Patram + its own confidence", pts: [...curve.patram].sort((a, b) => a.accepted_share - b.accepted_share), c: PAT },
    { name: "Kul: + the sheet's sums", pts: [...curve.kul].sort((a, b) => a.accepted_share - b.accepted_share), c: KUL },
  ];
  const yt = [0.0001, 0.001, 0.01, 0.1];
  return (
    <figure className="tradeoff">
      <figcaption>The trade-off: more numbers accepted (right) against more wrong ones among them (up). Each point is one confidence cut; the sums move Kul's whole curve down.</figcaption>
      <div className="tradeoff-wrap" onMouseLeave={() => setHov(null)}>
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Accepted share against wrong share, Kul and Patram with its own confidence">
          {yt.map(v => <g key={v}><line x1={L} x2={W - R} y1={Y(v)} y2={Y(v)} className="grid-l" /><text x={L - 8} y={Y(v) + 4} textAnchor="end" className="ax">{(100 * v).toString()}%</text></g>)}
          {[0.5, 0.6, 0.7, 0.8, 0.9, 1].map(v => <text key={v} x={X(v)} y={H - B + 18} textAnchor="middle" className="ax">{Math.round(100 * v)}%</text>)}
          <text x={(L + W - R) / 2} y={H - 6} textAnchor="middle" className="ax-t">numbers accepted</text>
          <text x={14} y={(T + H - B) / 2} textAnchor="middle" className="ax-t" transform={`rotate(-90 14 ${(T + H - B) / 2})`}>wrong among accepted</text>
          {series.map(s => (
            <g key={s.name}>
              <polyline fill="none" stroke={s.c} strokeWidth={2} points={s.pts.map(p => `${X(p.accepted_share)},${Y(p.wrong_share)}`).join(" ")} />
              {s.pts.map(p => {
                const t = `${s.name}, cut ${p.cut}: ${pct(p.accepted_share, 1)} accepted, ${n(p.wrong)} wrong (${pct(p.wrong_share, 3)})`;
                return <g key={p.cut} onMouseEnter={() => setHov({ x: X(p.accepted_share), y: Y(p.wrong_share), t })}>
                  <circle cx={X(p.accepted_share)} cy={Y(p.wrong_share)} r={12} fill="transparent" />
                  <circle cx={X(p.accepted_share)} cy={Y(p.wrong_share)} r={4.5} fill={s.c} stroke="#f6f2ea" strokeWidth={2}><title>{t}</title></circle>
                </g>;
              })}
              {(() => { const e = s.pts[s.pts.length - 1]; return e && <text x={X(e.accepted_share) + 10} y={Y(e.wrong_share) + 4} className="lab">{s.name}</text>; })()}
            </g>
          ))}
        </svg>
        {hov && <div className="tip" style={{ left: `${(100 * hov.x) / W}%`, top: `${(100 * hov.y) / H}%` }}>{hov.t}</div>}
      </div>
    </figure>
  );
}
