"""Real scanned Form 20 sheets (Chhattisgarh AE2023, Bihar AE2025, Odisha AE2024) -> upright page images,
a frozen random sample of test pages, and zoomed crops for the human-style labelling pass.
Sources: ceochhattisgarh.nic.in, ceoelection.bihar.gov.in, ceoodisha.nic.in (Chief Electoral Officers)."""
import json, os, random, re, sys
import pymupdf
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kul.orient import upright

SRC = {"ceochhattisgarh": ("cg23", "https://ceochhattisgarh.nic.in/assets/pdf%20for%20website/2023Form20Hin/AC{n:02d}Form20.pdf"),
       "ceoelection.bihar": ("br25", "https://ceoelection.bihar.gov.in/PDF/Year_2025/Form20/Bihar_Assembly2025_ACWISE/form_20_{n}.pdf"),
       "ceoodisha": ("od24", "https://ceoodisha.nic.in/repo/docs/form20_2024/vidhansabha/{n:03d}.pdf")}


def main(raw, out, per_doc=2, seed=2026):
    os.makedirs(os.path.join(out, "png"), exist_ok=True)
    os.makedirs(os.path.join(out, "crops"), exist_ok=True)
    rng = random.Random(seed)
    idx = []
    for f in sorted(os.listdir(raw)):
        key = next((k for k in SRC if f.startswith(k)), None)
        if not key or not f.endswith(".pdf"):
            continue
        pfx, url = SRC[key]
        n = int(re.findall(r"(\d+)(?:Form20)?\.pdf$", f)[0])
        if os.path.getsize(os.path.join(raw, f)) < 2000:
            continue  # download failed
        doc = pymupdf.open(os.path.join(raw, f))
        if len(doc[0].get_text().strip()) > 200:   # skip documents with a text layer (not scans)
            continue
        pages = list(range(1, len(doc) + 1))
        pick = sorted(rng.sample(pages[:-1] if len(pages) > 2 else pages, min(per_doc, max(1, len(pages) - 1))))
        for p in pick:
            pid = f"{pfx}_{n:03d}-{p:02d}"
            img = os.path.join(out, "png", pid + ".png")
            if not os.path.exists(img):
                pix = doc[p - 1].get_pixmap(dpi=200)
                im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                im, rot = upright(im)
                im.save(img)
            im = Image.open(img)
            w, h = im.size
            # crops for labelling: top half and bottom half (overlapping), each 2x
            crops = []
            for k, (a, b) in enumerate([(0, 0.55), (0.45, 1.0)]):
                c = im.crop((0, int(a * h), w, int(b * h)))
                cp = os.path.join(out, "crops", f"{pid}_part{k + 1}.png")
                c.save(cp); crops.append(cp)
            idx.append({"id": pid, "state": pfx, "ac": n, "page": p, "image": img, "crops": crops,
                        "pdf_url": url.format(n=n)})
    json.dump(idx, open(os.path.join(out, "index_unlabelled.json"), "w"), indent=1)
    print(len(idx), "pages")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], per_doc=int(sys.argv[3]) if len(sys.argv) > 3 else 2, seed=int(sys.argv[4]) if len(sys.argv) > 4 else 2026)
