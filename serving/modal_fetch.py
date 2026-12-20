"""Fetch public Form 20 files from Indian government sites that refuse foreign datacenter IPs, from a Modal
container in an Indian region. Only public documents; nothing is sent but a plain GET."""
import modal, os, re, subprocess, sys, json
app = modal.App("kul-fetch")
img = modal.Image.debian_slim().apt_install("curl")


@app.function(image=img, region="ap-south", timeout=900)
def fetch_one(u):
    for _ in range(3):
        r = subprocess.run(["curl", "-sk", "-L", "-m", "400", u], capture_output=True)
        if r.returncode == 0 and len(r.stdout) > 2000:
            return (u, r.stdout)
    return (u, b"")


def fetch(urls):
    return list(fetch_one.map(urls))


@app.local_entrypoint()
def main(urls_file: str, out_dir: str, links: bool = False, pattern: str = r"\.pdf"):
    urls = [l.strip() for l in open(urls_file) if l.strip()]
    os.makedirs(out_dir, exist_ok=True)
    for u, data in fetch(urls):
        if links:
            hrefs = re.findall(rb'href="([^"]+)"', data)
            from urllib.parse import urljoin
            found = sorted({urljoin(u, h.decode("utf-8", "ignore")) for h in hrefs if re.search(pattern.encode(), h, re.I)})
            print(json.dumps({"page": u, "links": found}))
            continue
        name = re.sub(r"[^A-Za-z0-9._-]+", "_", u.split("://", 1)[1])[-120:]
        open(os.path.join(out_dir, name), "wb").write(data)
        print(len(data), name)
