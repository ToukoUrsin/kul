"""Minimal client for a Patram 1.5 vLLM server (OpenAI-compatible)."""
import base64, io, json, os, time, mimetypes
import requests

URL = os.environ.get("PATRAM_URL", "http://localhost:8000")
KEY = os.environ.get("PATRAM_API_KEY", "")


def _data_url(img):
    if isinstance(img, (bytes, bytearray)):
        return "data:image/png;base64," + base64.b64encode(img).decode()
    if hasattr(img, "save"):  # PIL image
        buf = io.BytesIO(); img.save(buf, format="PNG", compress_level=1 if os.environ.get("KUL_FAST") else 6)   # same pixels either way
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    mime = mimetypes.guess_type(img)[0] or "image/png"
    with open(img, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode()


def ask(prompt, images=(), max_tokens=2048, logprobs=0, temperature=0.0, history=(), timeout=900):
    """One question about one or more page images. Returns dict(text, finish, logprobs, seconds, usage)."""
    media = [{"type": "image_url", "image_url": {"url": _data_url(i)}} for i in images]
    messages = []
    for i, (q, a) in enumerate([*history, (prompt, None)]):
        messages.append({"role": "user", "content": (media if i == 0 else []) + [{"type": "text", "text": q}]})
        if a is not None:
            messages.append({"role": "assistant", "content": a})
    body = {"model": "patram", "messages": messages, "max_tokens": max_tokens, "temperature": temperature}
    if logprobs:
        body.update({"logprobs": True, "top_logprobs": logprobs})
    t = time.time()
    r = requests.post(f"{URL}/v1/chat/completions", json=body, timeout=timeout,
                      headers={"Authorization": f"Bearer {KEY}"} if KEY else {})
    r.raise_for_status()
    j = r.json(); c = j["choices"][0]
    lp = None
    if logprobs and c.get("logprobs"):
        lp = [(x["token"], x["logprob"], [(y["token"], y["logprob"]) for y in x.get("top_logprobs", [])]) for x in c["logprobs"]["content"]]
    return {"text": c["message"]["content"].strip(), "finish": c.get("finish_reason"), "logprobs": lp,
            "seconds": round(time.time() - t, 2), "usage": j.get("usage")}
