"""Kul web server: serves the app, the precomputed sheets, and runs Kul live on an uploaded page
(Patram 1.5 on a GPU that scales to zero; the first page after idle waits for the GPU to start)."""
import io, json, os, sys, time, threading, uuid, collections
from fastapi import FastAPI, UploadFile, File, Request, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
STATIC = os.path.join(ROOT, "web", "dist")
SHEETS = os.path.join(ROOT, "web", "public", "sheets")
DAILY_CAP = int(os.environ.get("KUL_DAILY_CAP", "60"))
PER_IP = int(os.environ.get("KUL_PER_IP", "10"))
LIMIT_S = int(os.environ.get("KUL_LIMIT_S", "300"))

app = FastAPI()
jobs = {}
usage = collections.Counter()
day = [time.strftime("%Y-%m-%d")]
lock = threading.Lock()


def _count(ip):
    """None when the read may run, else the reason it may not (a GPU costs money; these caps keep the demo free)."""
    with lock:
        today = time.strftime("%Y-%m-%d")
        if today != day[0]:
            usage.clear(); day[0] = today
        if usage["*"] >= DAILY_CAP:
            return "Today's %d live reads for everyone are used up. The sheets above were read the same way; try again tomorrow (UTC)." % DAILY_CAP
        if usage[ip] >= PER_IP:
            return "You have used today's %d live reads from this connection. The sheets above were read the same way." % PER_IP
        usage["*"] += 1; usage[ip] += 1
        return None


@app.get("/api/health")
def health():
    return {"ok": True, "runs_today": usage["*"], "cap": DAILY_CAP}


@app.get("/api/gpu")
def gpu():
    import requests
    url = os.environ.get("PATRAM_URL", "")
    try:
        r = requests.get(url + "/v1/models", headers={"Authorization": "Bearer " + os.environ.get("PATRAM_API_KEY", "")}, timeout=4)
        return {"warm": r.ok}
    except Exception:
        return {"warm": False}


class Refuse(Exception):
    """A page Kul will not read, with the reason in plain words."""


def _open(data, name):
    """The first page of an upload as an RGB image, and how many pages the file has."""
    from PIL import Image
    if name.lower().endswith(".pdf") or data[:4] == b"%PDF":
        import pymupdf
        try:
            doc = pymupdf.open(stream=data, filetype="pdf")
        except Exception:
            raise Refuse("This PDF could not be opened; it may be damaged. Send the page as a PNG or JPG instead.")
        if doc.needs_pass:
            raise Refuse("This PDF is password-protected. Send an unlocked copy of the page.")
        if doc.page_count == 0:
            raise Refuse("This PDF has no pages.")
        pix = doc[0].get_pixmap(dpi=150)
        return Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB"), doc.page_count
    try:
        try:
            import pillow_heif; pillow_heif.register_heif_opener()
        except Exception:
            pass
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception:
        raise Refuse("This file is not a PDF or an image Kul can open (PDF, PNG, JPG, WebP, TIFF or HEIC). Send one page as a PDF or image.")
    n = getattr(img, "n_frames", 1)
    return img.convert("RGB"), n


def _note(res, pages):
    notes = []
    numbers = [c for r in res["rows"] for c in r["cells"] if isinstance(c.get("value"), int)]
    if not res["rows"] or not numbers:
        notes.append("Kul found no numbered rows on this page (rows that start with a serial number, like a booth number), so it accepted nothing. It is built for tables such as Form 20 result sheets: one numbered row per booth, with printed totals to check against.")
    elif not res["equations"]:
        notes.append("Kul found no columns that add up to a printed total on this page, so nothing could be checked against a sum; every number needs a person.")
    if pages > 1:
        notes.append(f"This file has {pages} pages; Kul read the first. Send other pages one at a time.")
    return " ".join(notes) or None


def _work(jid, data, name):
    from PIL import Image
    from kul.pipeline import run_page
    try:
        img, pages = _open(data, name)
        if min(img.size) < 300 or max(img.size) < 1000:
            raise Refuse(f"The image is too small to read ({img.width} x {img.height} pixels). Send the page at full size: at least 1000 pixels on its long side, such as a scan at 150 dpi.")
        if max(img.size) > 2400:
            s = 2400 / max(img.size); img = img.resize((int(img.width * s), int(img.height * s)))
        jobs[jid]["stage"] = "reading"
        t = time.time()
        res = run_page(img, workers=3)
        img = res.pop("image", img)
        from kul.render import row_spans
        rows = [r for r in res["rows"] if any(c.get("value") not in (None, "") for c in r["cells"])]   # drop rows nothing was read in
        for r in rows:
            for c in r["cells"]:
                if c.get("value") not in (None, "") and not isinstance(c.get("value"), int):
                    c["status"] = "text"; c["why"] = "words are shown as read and never checked"
        placed = [r for r in rows if sum(isinstance(c.get("value"), int) for c in r["cells"]) >= 0.5 * max(res["ncols"], 1)]
        spans = row_spans(img, len(placed)) if placed else None
        for r, sp in zip(placed, spans or []):
            r["y"] = [int(sp[0]), int(sp[1])]
        res["rows"] = rows
        for r in rows:   # the reason in plain numbers, as the sample sheets show it
            if any(c["status"] == "review" for c in r["cells"]):
                vals = {c["col"]: c.get("value") for c in r["cells"]}
                sums = []
                for t, s in res["equations"]:
                    run = [vals.get(j) for j in range(s, t)]
                    if all(isinstance(v, int) for v in run) and isinstance(vals.get(t), int) and sum(run) != vals[t]:
                        sums.append({"target": t, "from": s, "to": t - 1, "sum": sum(run), "printed": vals[t]})
                r["note"] = {"sums": sums, "differ": [{"col": c["col"], "reads": c.get("reads")} for c in r["cells"] if c.get("reads") and c["status"] == "review"]}
        buf = io.BytesIO(); img.save(buf, "JPEG", quality=85)
        os.makedirs("/tmp/kul_jobs", exist_ok=True)
        open(f"/tmp/kul_jobs/{jid}.jpg", "wb").write(buf.getvalue())
        out = {"id": jid, "image": f"/api/job/{jid}/image", "width": img.width, "height": img.height,
               "ncols": res["ncols"], "equations": res["equations"], "rows": res["rows"],
               "bands": [list(map(int, b)) for b in res.get("bands", [])], "calls": res["calls"],
               "seconds": round(time.time() - t, 1), "pages": pages, "note": _note(res, pages)}
        jobs[jid].update(stage="done", result=out)
        json.dump({"stage": "done", "result": out}, open(f"/tmp/kul_jobs/{jid}.json", "w"))
    except Refuse as e:
        jobs[jid].update(stage="error", error=str(e))
    except Exception as e:
        jobs[jid].update(stage="error", error="Kul could not read this page (" + str(e)[:200] + "). Try a clearer scan or a PNG/JPG of the page.")


@app.post("/api/run")
async def run(request: Request, file: UploadFile = File(...)):
    data = await file.read()
    if not data:
        raise HTTPException(400, "The file is empty.")
    if len(data) > 8 * 1024 * 1024:
        raise HTTPException(413, "File too large (max 8 MB).")
    ip = request.headers.get("fly-client-ip") or request.client.host
    test = os.environ.get("KUL_TEST_TOKEN")
    sent = (request.headers.get("x-kul-test") or "").strip()
    if not (test and sent and sent == test.strip()):
        why = _count(ip)
        if why:
            raise HTTPException(429, why)
    jid = uuid.uuid4().hex[:12]
    jobs[jid] = {"stage": "queued", "t0": time.time()}
    threading.Thread(target=_work, args=(jid, data, file.filename or ""), daemon=True).start()
    return {"id": jid}


def re_ok(jid):
    return len(jid) == 12 and all(ch in "0123456789abcdef" for ch in jid)


@app.get("/api/job/{jid}")
def job(jid: str):
    j = jobs.get(jid)
    if not j:
        p = f"/tmp/kul_jobs/{jid}.json"
        if re_ok(jid) and os.path.exists(p):
            return json.load(open(p)) | {"elapsed": 0}
        raise HTTPException(404, "This read is no longer here: the server keeps a result only until it restarts. Send the page again.")
    el = time.time() - j["t0"]
    if j["stage"] in ("queued", "reading") and el > LIMIT_S:
        j.update(stage="error", error="Kul could not finish reading this page within %d minutes. The page may be very blurry, very small or very large; try a sharper scan, or a PNG of one page." % (LIMIT_S // 60))
    return {k: v for k, v in j.items() if k != "t0"} | {"elapsed": round(el, 1)}


@app.get("/api/job/{jid}/image")
def job_image(jid: str):
    p = f"/tmp/kul_jobs/{jid}.jpg"
    if not os.path.exists(p):
        raise HTTPException(404)
    return FileResponse(p, media_type="image/jpeg")


if os.path.isdir(STATIC):
    app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
