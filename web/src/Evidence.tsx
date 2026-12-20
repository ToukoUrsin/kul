import { useEffect, useState } from "react";

type Row = { set: string; system: string; cells: number; accepted: number; wrong: number; review: number };
type Numbers = { generated: string; commit: string; rows: Row[]; notes: string[] };

const pct = (a: number, b: number) => (b ? (100 * a / b).toFixed(a && a / b < 0.01 ? 2 : 1) : "0") + "%";

export function Evidence() {
  const [n, setN] = useState<Numbers | null>(null);
  useEffect(() => { fetch("/numbers.json").then(r => r.json()).then(setN).catch(() => {}); }, []);
  if (!n) return null;
  const sets = Array.from(new Set(n.rows.map(r => r.set)));
  return (
    <section id="evidence" className="evidence">
      <h2>How well it works</h2>
      <p>Measured on sheets whose every number is known, by running Kul and simpler ways of reading the same pages. One command reproduces every number here (see the code).</p>
      {sets.map(set => (
        <div key={set} className="ev-set">
          <h3>{set}</h3>
          <table className="ev">
            <thead><tr><th>Way of reading</th><th>Numbers accepted</th><th>Wrong among accepted</th><th>Sent to a person</th></tr></thead>
            <tbody>
              {n.rows.filter(r => r.set === set).map(r => (
                <tr key={r.system} className={r.system.startsWith("Kul") ? "kul" : ""}>
                  <th scope="row">{r.system}</th>
                  <td>{pct(r.accepted, r.cells)}</td>
                  <td>{pct(r.wrong, r.accepted)} <span className="muted">({r.wrong} of {r.accepted.toLocaleString("en-IN")})</span></td>
                  <td>{pct(r.review, r.cells)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
      <ul className="ev-notes">{n.notes.map((x, i) => <li key={i}>{x}</li>)}</ul>
      <p className="muted">Numbers from numbers.json, commit {n.commit}, generated {n.generated}.</p>
    </section>
  );
}
