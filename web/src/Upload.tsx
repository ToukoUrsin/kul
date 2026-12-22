import { useRef, useState } from "react";
import type { Sheet } from "./types";

type Phase = "idle" | "sending" | "queued" | "waking" | "reading" | "done" | "error";

export function toSheet(res: any, name: string): Sheet {
  const cells = res.rows.flatMap((x: any) => x.cells).filter((c: any) => c.status !== "text");
  const count = (s: string) => cells.filter((c: any) => c.status === s).length;
  return {
    id: res.id, title: name, place: name, election: "Your page", page: res.page ?? 1, mode: res.mode, findings: res.findings ?? undefined, headers: res.headers ?? null, source_url: "#", source_name: "your upload",
    image: res.image, width: res.width, height: res.height, ncols: res.ncols, rows: res.rows, bands: res.bands, equations: res.equations,
    stats: { numbers: cells.length, accept: count("accept"), resolved: count("resolved"), review: count("review"), abstain: count("abstain") },
    note: res.note ?? undefined,
  };
}

export function Upload({ onResult }: { onResult: (s: Sheet) => void }) {
  const [phase, setPhase] = useState<Phase>("idle");
  const [msg, setMsg] = useState("");
  const [secs, setSecs] = useState(0);
  const [page, setPage] = useState("");
  const input = useRef<HTMLInputElement>(null);

  const busy = ["sending", "queued", "waking", "reading"].includes(phase);

  async function send(f: File) {
    if (f.size > 8 * 1024 * 1024) { setPhase("error"); setMsg("That file is over 8 MB. Send one page as a PDF, PNG or JPG."); return; }
    setPhase("sending"); setMsg(""); setSecs(0);
    const warm = await fetch("/api/gpu").then(r => r.json()).then(j => j.warm).catch(() => false);
    const fd = new FormData(); fd.append("file", f); if (/^\d+$/.test(page)) fd.append("page", page);
    const r = await fetch("/api/run", { method: "POST", body: fd });
    if (!r.ok) { const j = await r.json().catch(() => ({})); setPhase("error"); setMsg(j.detail || "The page could not be sent. Try again."); return; }
    const { id } = await r.json();
    history.replaceState(null, "", "#job=" + id);
    setPhase(warm ? "reading" : "waking");
    const t0 = Date.now();
    const tick = setInterval(async () => {
      setSecs(Math.round((Date.now() - t0) / 1000));
      const resp = await fetch(`/api/job/${id}`).catch(() => null);
      if (resp && resp.status === 404) { clearInterval(tick); setPhase("error"); setMsg("The server restarted while reading your page, so the read was lost. Please send the page again."); return; }
      const j = resp && resp.ok ? await resp.json().catch(() => null) : null;
      if (!j) return;
      if (j.stage === "queued") setPhase("queued");
      if (j.stage === "starting") setPhase(warm ? "reading" : "waking");
      if (j.stage === "reading") setPhase(p => (p === "waking" ? p : "reading"));
      if (j.stage === "error") { clearInterval(tick); setPhase("error"); setMsg(j.error); }
      if (j.stage === "done") {
        clearInterval(tick); setPhase("done");
        // the server deletes its copy of the page soon after this, so the browser keeps the picture too
        const image = await fetch(j.result.image).then(r => r.ok ? r.blob() : Promise.reject(r.status)).then(b => new Promise<string>((ok, no) => {
          const fr = new FileReader(); fr.onload = () => ok(String(fr.result)); fr.onerror = no; fr.readAsDataURL(b);
        })).catch(() => j.result.image);
        const result = { ...j.result, image };
        try { localStorage.setItem("kul_job_" + id, JSON.stringify({ name: f.name, result })); } catch {}
        onResult(toSheet(result, f.name));
      }
    }, 2500);
  }

  return (
    <section id="try" className="try">
      <h2>Try a page of your own</h2>
      <p>A Form 20 result sheet, an answer from Parliament, or any other table that prints its own total. PDF or image, up to 8 MB; from a longer PDF Kul reads the page with the table. Pages are read live by Patram 1.5 on a GPU. The result stays in this browser so you can reload it. The server deletes its copy a few minutes after your browser has it, and uses pages for nothing else.</p>
      <div className={"drop" + (busy ? " busy" : "")}
        onDragOver={e => e.preventDefault()}
        onDrop={e => { e.preventDefault(); const f = e.dataTransfer.files[0]; if (f) send(f); }}>
        <input ref={input} type="file" accept=".pdf,image/*,.heic" hidden onChange={e => { const f = e.target.files?.[0]; if (f) send(f); e.target.value = ""; }} />
        <button className="btn" onClick={() => input.current?.click()} disabled={busy}>
          Choose a page
        </button>
        <span className="drop-hint">or drop it here</span>
        <label className="drop-page">Page <input value={page} onChange={e => setPage(e.target.value.replace(/\D/g, "").slice(0, 3))} inputMode="numeric" placeholder="auto" aria-label="Page of the PDF to read; leave empty and Kul finds the table" /></label>
      </div>
      <p className="status" aria-live="polite">
        {phase === "sending" && "Sending the page…"}
        {phase === "queued" && `Other pages are being read first; yours is next in line. (${secs} s)`}
        {phase === "waking" && `The GPU sleeps when nobody uses it: about two minutes to start, then Patram reads the page. (${secs} s)`}
        {phase === "reading" && `Patram is reading the page, then every few rows again, enlarged. (${secs} s)`}
        {phase === "done" && "Done. The result is shown above."}
        {phase === "error" && <span className="err">{msg}</span>}
      </p>
    </section>
  );
}
