import os, sys, json, time
sys.path.insert(0, os.path.dirname(__file__))
import client
A = sys.argv[1]
t = time.time()
for i in range(60):
    try:
        import requests
        r = requests.get(client.URL + "/v1/models", headers={"Authorization": f"Bearer {client.KEY}"}, timeout=60)
        if r.ok: break
    except Exception as e:
        pass
    time.sleep(10)
print("ready after", round(time.time()-t), "s", flush=True)
tests = [
 ("Extract the consumer name, consumer number, tariff category and amount payable as JSON.", "electricity-bill.png"),
 ("Only the previous and present meter readings, as JSON.", "electricity-bill.png"),
 ("What is the applicant's date of birth?", "uidai-form.png"),
 ("Point to the amount payable.", "electricity-bill.png"),
 ("Is the haemoglobin normal?", "lab-report.png"),
 ("Read the amount payable. Also give the bounding box of where it is on the page as [x1, y1, x2, y2] in pixels.", "electricity-bill.png"),
]
for q, img in tests:
    r = client.ask(q, [os.path.join(A, img)], max_tokens=600, logprobs=5)
    lp = r["logprobs"] or []
    print(json.dumps({"q": q, "img": img, "a": r["text"][:800], "s": r["seconds"], "usage": r["usage"], "min_lp": min([x[1] for x in lp], default=None)}), flush=True)
