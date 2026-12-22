"""Kul web server: serves the app, the precomputed sheets, and runs Kul live on an uploaded page
(Patram 1.5 on a GPU that scales to zero; the first page after idle waits for the GPU to start)."""
import io, json, os, sys, time, threading, uuid, collections
from fastapi import FastAPI, UploadFile, File, Form, Request, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
STATIC = os.path.join(ROOT, "web", "dist")
SHEETS = os.path.join(ROOT, "web", "public", "sheets")
# The GPU runs on a free monthly credit. Most of December's went into the evaluation, so December has one total for all days.
DAILY_CAP = int(os.environ.get("KUL_DAILY_CAP") or 40)
PER_IP = int(os.environ.get("KUL_PER_IP", "10"))
TIGHT_MONTH, MONTH_CAP, MONTH_PER_IP = "2026-12", int(os.environ.get("KUL_MONTH_CAP", "10")), 4
LIMIT_S = int(os.environ.get("KUL_LIMIT_S", "420"))

app = FastAPI()
jobs = {}
usage = collections.Counter()
started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
last_read = [0.0]                  # when Patram last answered this app; the GPU stays up for 180 s after that


def _period():
    """(what the count runs over, reads for everyone, reads per connection)"""
    tight = time.strftime("%Y-%m", time.gmtime()) == TIGHT_MONTH
    return (TIGHT_MONTH, MONTH_CAP, MONTH_PER_IP) if tight else (time.strftime("%Y-%m-%d", time.gmtime()), DAILY_CAP, PER_IP)


day = [_period()[0]]
lock = threading.Lock()
KEEP_S, SEEN_S, READS_S = 30 * 60, 120, 10 * 60      # a visitor's page and result are deleted 2 minutes after the browser fetched them, 30 minutes after sending at the latest
turn = threading.Semaphore(3)      # pages read at the same time on this small machine; more wait their turn


def _count(ip):
    """None when the read may run, else the reason it may not (a GPU costs money; these caps keep the demo free)."""
    with lock:
        now, cap, per_ip = _period()
        if now != day[0]:
            usage.clear(); day[0] = now
        when = "on 1 January" if now == TIGHT_MONTH else "tomorrow"
        if usage["*"] >= cap:
            return "The %d live reads the free GPU credit allows are used up. The sheets above were read the same way; live reads are back %s (UTC)." % (cap, when)
        if usage[ip] >= per_ip:
            return "You have used the %d live reads for one connection. The sheets above were read the same way; you can send more %s (UTC)." % (per_ip, when)
        usage["*"] += 1; usage[ip] += 1
        return None


def _give_back(ip):
    """A file that was refused before Patram saw it costs nothing, so it does not count."""
    with lock:
        for k in ("*", ip):
            if usage[k] > 0: usage[k] -= 1


@app.get("/api/health")
def health():
    now, cap, _ = _period()
    return {"ok": True, "period": now, "reads": usage["*"] if now == day[0] else 0, "cap": cap, "since": started}


@app.get("/api/gpu")
def gpu():
    """Is the GPU awake? Answered from this app's own last read: asking the GPU server would wake it, and that costs money."""
    return {"warm": time.time() - last_read[0] < 170}


class Refuse(Exception):
    """A page Kul will not read, with the reason in plain words."""


def _open(data, name, want=0):
    """The page of an upload that holds the table as an RGB image, how many pages the file has, and which one this is."""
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
        from kul.auto import pick_page
        if want > doc.page_count:
            raise Refuse(f"This PDF has {doc.page_count} pages, so there is no page {want}.")
        at = want - 1 if want > 0 else pick_page(doc) if doc.page_count > 1 else 0
        pix = doc[at].get_pixmap(dpi=150)
        return Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB"), doc.page_count, at + 1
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
    return img.convert("RGB"), n, 1


def _note(res, pages, at=1):
    notes = []
    numbers = [c for r in res["rows"] for c in r["cells"] if c["status"] != "text" and c.get("value") is not None]
    if res.get("mode") == "none":
        notes.append("Patram sees no table on this page, so there is nothing to check. Kul is for tables that print their own totals.")
    elif not res["rows"] or not numbers:
        notes.append("Kul found no rows of numbers on this page, so it accepted nothing. It is built for tables that print their own totals: one row per booth, state or item, and a Total.")
    elif res.get("mode") == "table" and not any(c["state"] in ("exact", "rounded") for c in res["checks"]):
        notes.append("No printed total on this page equals the sum of its rows (the table may continue on another page), so nothing could be confirmed; every number needs a person.")
    elif res.get("mode") != "table" and not res["equations"]:
        notes.append("Kul found no columns that add up to a printed total on this page, so nothing could be checked against a sum; every number needs a person.")
    if res.get("restored_rows"):
        k = res["restored_rows"]
        notes.append(f"Patram's first read skipped {k} row{'s' if k > 1 else ''}; the second read had {'them' if k > 1 else 'it'}, and the printed totals close only with {'them' if k > 1 else 'it'}.")
    if pages > 1:
        notes.append(f"This file has {pages} pages; Kul read page {at}" + (", where it found the table" if res["rows"] else "") + ". To read another page, type its number under Try a page of your own and send the file again.")
    return " ".join(notes) or None


def _forget():
    """Delete finished uploads from memory and disk. The machine is suspended when idle, not stopped, so nothing goes away by itself."""
    now = time.time(); old = now - KEEP_S
    for jid in [k for k, j in list(jobs.items()) if j["sent"] < old or now - j.get("seen", now) > SEEN_S]:
        jobs.pop(jid, None)
        for ext in (".jpg", ".json"):
            try: os.remove(f"/tmp/kul_jobs/{jid}{ext}")
            except OSError: pass
    for top, limit in (("/tmp/kul_jobs", old), (os.environ.get("KUL_CACHE") or "/tmp/kul_cache", now - READS_S)):   # the pages, and Patram's raw reads of them
        for d, _, names in os.walk(top):
            for f in names:
                p = os.path.join(d, f)
                try:
                    if os.path.getmtime(p) < limit: os.remove(p)
                except OSError:
                    pass


def _sweep():
    while True:
        time.sleep(30)
        try:
            _forget()
        except Exception as e:
            print("sweep:", e, flush=True)


threading.Thread(target=_sweep, daemon=True).start()


def _finish(jid, img, out):
    buf = io.BytesIO(); img.convert("RGB").save(buf, "JPEG", quality=85)
    os.makedirs("/tmp/kul_jobs", exist_ok=True)
    open(f"/tmp/kul_jobs/{jid}.jpg", "wb").write(buf.getvalue())
    out = {"id": jid, "image": f"/api/job/{jid}/image", "width": img.width, "height": img.height, **out}
    json.dump({"stage": "done", "result": out}, open(f"/tmp/kul_jobs/{jid}.json", "w"))
    jobs[jid].update(stage="done", result=out)


def _work(jid, data, name, want=0, ip=None):
    with turn:
        jobs[jid].update(stage="starting", t0=time.time())
        _read(jid, data, name, want, ip)


def _read(jid, data, name, want, ip=None):
    from PIL import Image
    from kul.auto import read_any, web
    try:
        img, pages, at = _open(data, name, want)
        if min(img.size) < 300 or max(img.size) < 800:
            raise Refuse(f"The image is too small to read ({img.width} x {img.height} pixels). Send the page at full size: at least 800 pixels on its long side, such as a scan at 150 dpi.")
        if max(img.size) > 2400:
            s = 2400 / max(img.size); img = img.resize((int(img.width * s), int(img.height * s)))
        jobs[jid]["stage"] = "reading"
        t = time.time()
        res = read_any(img, workers=6)
        last_read[0] = time.time()
        img = res.pop("image", img)
        if res["mode"] != "form20":
            w = web(res, img) if res["rows"] else {"rows": [], "findings": [], "headers": None, "stats": None}
            _finish(jid, img, {"mode": res["mode"], "ncols": res["ncols"], "equations": [], **w, "bands": res["bands"], "calls": res["calls"],
                               "seconds": round(time.time() - t, 1), "pages": pages, "page": at, "note": _note(res, pages, at)})
            return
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
        _finish(jid, img, {"mode": "form20", "ncols": res["ncols"], "equations": res["equations"], "rows": res["rows"],
                           "bands": [list(map(int, b)) for b in res.get("bands", [])], "calls": res["calls"],
                           "seconds": round(time.time() - t, 1), "pages": pages, "page": at, "note": _note(res, pages, at)})
    except Refuse as e:            # only raised before the page goes to Patram
        if ip:
            _give_back(ip)
        jobs[jid].update(stage="error", error=str(e))
    except Exception as e:
        jobs[jid].update(stage="error", error="Kul could not read this page (" + str(e)[:200] + "). Try a clearer scan or a PNG/JPG of the page.")


@app.post("/api/run")
async def run(request: Request, file: UploadFile = File(...), page: int = Form(0)):
    data = await file.read()
    if not data:
        raise HTTPException(400, "The file is empty.")
    if len(data) > 8 * 1024 * 1024:
        raise HTTPException(413, "File too large (max 8 MB).")
    ip = request.headers.get("fly-client-ip") or request.client.host
    test = os.environ.get("KUL_TEST_TOKEN")
    sent = (request.headers.get("x-kul-test") or "").strip()
    counted = not (test and sent and sent == test.strip())
    if counted:
        why = _count(ip)
        if why:
            raise HTTPException(429, why)
    jid = uuid.uuid4().hex[:12]
    jobs[jid] = {"stage": "queued", "t0": time.time(), "sent": time.time()}
    threading.Thread(target=_work, args=(jid, data, file.filename or "", max(0, page), ip if counted else None), daemon=True).start()
    return {"id": jid}


def re_ok(jid):
    return len(jid) == 12 and all(ch in "0123456789abcdef" for ch in jid)


@app.get("/api/job/{jid}")
def job(jid: str):
    _forget()
    j = jobs.get(jid)
    if not j:
        p = f"/tmp/kul_jobs/{jid}.json"
        if re_ok(jid) and os.path.exists(p):
            return json.load(open(p)) | {"elapsed": 0}
        raise HTTPException(404, "This read is no longer here: the server deletes a page and its result once a browser has them. Send the page again.")
    el = time.time() - j["t0"]
    if j["stage"] in ("starting", "reading") and el > LIMIT_S:
        j.update(stage="error", error="Kul could not finish reading this page within %d minutes. The page may be very blurry, very small or very large; try a sharper scan, or a PNG of one page." % (LIMIT_S // 60))
    if j["stage"] == "done":
        j.setdefault("seen", time.time())
    return {k: v for k, v in j.items() if k not in ("t0", "sent", "seen")} | {"elapsed": round(el, 1)}


@app.get("/api/job/{jid}/image")
def job_image(jid: str):
    _forget()
    p = f"/tmp/kul_jobs/{jid}.jpg"
    if not os.path.exists(p):
        raise HTTPException(404)
    return FileResponse(p, media_type="image/jpeg")


if os.path.isdir(STATIC):
    app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
