"""Turn a scanned page upright before Patram reads it (scans are often filed sideways).
Uses Tesseract's orientation detector (open source, orientation only; Patram does all reading)."""
import re, shutil, subprocess, tempfile


def upright(img):
    if not shutil.which("tesseract"):
        return img, 0
    small = img.convert("L")
    s = 1600 / max(small.size)
    if s < 1:
        small = small.resize((int(small.width * s), int(small.height * s)))
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        small.save(f.name)
        r = subprocess.run(["tesseract", f.name, "-", "--psm", "0"], capture_output=True, text=True, timeout=60)
    m = re.search(r"Rotate: (\d+)", r.stdout + r.stderr)
    c = re.search(r"Orientation confidence: ([\d.]+)", r.stdout + r.stderr)
    rot = int(m.group(1)) if m else 0
    if rot and (not c or float(c.group(1)) >= 1.0):
        # tesseract's "Rotate" is the clockwise rotation that makes the page upright
        return img.rotate(-rot, expand=True, fillcolor="white"), rot
    return img, 0
