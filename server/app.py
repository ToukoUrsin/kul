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
DAILY_CAP = int(os.environ.get("KUL_DAILY_CAP", "80"))
PER_IP = int(os.environ.get("KUL_PER_IP", "8"))

app = FastAPI()
jobs = {}
usage = collections.Counter()
day = [time.strftime("%Y-%m-%d")]
lock = threading.Lock()


def _count(ip):
    with lock:
        today = time.strftime("%Y-%m-%d")
        if today != day[0]:
            usage.clear(); day[0] = today
        if usage["*"] >= DAILY_CAP or usage[ip] >= PER_IP:
            return False
        usage["*"] += 1; usage[ip] += 1
        return True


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


def _work(jid, data, name):
    from PIL import Image
    from kul.pipeline import run_page
    try:
        if name.lower().endswith(".pdf") or data[:4] == b"%PDF":
            import pymupdf
            doc = pymupdf.open(stream=data, filetype="pdf")
            pix = doc[0].get_pixmap(dpi=150)
            img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
        else:
            img = Image.open(io.BytesIO(data)).convert("RGB")
        if max(img.size) > 2600:
            s = 2600 / max(img.size); img = img.resize((int(img.width * s), int(img.height * s)))
        jobs[jid]["stage"] = "reading"
        t = time.time()
        res = run_page(img)
        img = res.pop("image", img)
        buf = io.BytesIO(); img.save(buf, "JPEG", quality=85)
        os.makedirs("/tmp/kul_jobs", exist_ok=True)
        open(f"/tmp/kul_jobs/{jid}.jpg", "wb").write(buf.getvalue())
        out = {"id": jid, "image": f"/api/job/{jid}/image", "width": img.width, "height": img.height,
               "ncols": res["ncols"], "equations": res["equations"], "rows": res["rows"],
               "bands": [list(map(int, b)) for b in res.get("bands", [])], "calls": res["calls"],
               "seconds": round(time.time() - t, 1)}
        jobs[jid].update(stage="done", result=out)
    except Exception as e:
        jobs[jid].update(stage="error", error=str(e)[:300])


@app.post("/api/run")
async def run(request: Request, file: UploadFile = File(...)):
    data = await file.read()
    if len(data) > 8 * 1024 * 1024:
        raise HTTPException(413, "File too large (max 8 MB).")
    ip = request.headers.get("fly-client-ip") or request.client.host
    if not _count(ip):
        raise HTTPException(429, "Today's limit for live reads is reached. The sheets below were read the same way.")
    jid = uuid.uuid4().hex[:12]
    jobs[jid] = {"stage": "queued", "t0": time.time()}
    threading.Thread(target=_work, args=(jid, data, file.filename or ""), daemon=True).start()
    return {"id": jid}


@app.get("/api/job/{jid}")
def job(jid: str):
    j = jobs.get(jid)
    if not j:
        raise HTTPException(404, "Unknown job")
    return {k: v for k, v in j.items() if k != "t0"} | {"elapsed": round(time.time() - j["t0"], 1)}


@app.get("/api/job/{jid}/image")
def job_image(jid: str):
    p = f"/tmp/kul_jobs/{jid}.jpg"
    if not os.path.exists(p):
        raise HTTPException(404)
    return FileResponse(p, media_type="image/jpeg")


if os.path.isdir(STATIC):
    app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
