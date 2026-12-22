"""Disk cache for Patram calls: identical image + prompt + settings -> identical stored answer.
Lets anyone re-score every number without a GPU (eval/cache/), and makes re-runs cheap."""
import hashlib, io, json, os

DIR = os.environ.get("KUL_CACHE", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "eval", "cache"))


def key(image, prompt, **kw):
    h = hashlib.sha256()
    if os.environ.get("KUL_FAST"):          # live app: hash the pixels; the stored evaluation cache is keyed by the PNG bytes
        h.update(repr((image.size, image.mode)).encode()); h.update(image.tobytes())
    else:
        buf = io.BytesIO(); image.save(buf, format="PNG"); h.update(buf.getvalue())
    h.update(prompt.encode()); h.update(json.dumps(kw, sort_keys=True).encode())
    model = os.environ.get("KUL_MODEL_TAG", "patram")  # which reader answered (patram, or a baseline model)
    if model != "patram":
        h.update(model.encode())
    return h.hexdigest()[:32]


def get(k):
    p = os.path.join(DIR, k[:2], k + ".json")
    if os.path.exists(p):
        return json.load(open(p))
    return None


def put(k, v):
    p = os.path.join(DIR, k[:2], k + ".json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(v, open(p, "w"))
