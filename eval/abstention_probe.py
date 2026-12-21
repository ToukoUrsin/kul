"""Does Patram 1.5's own abstention markup (<illegible_partial>, <illegible_complete>) mark unreadable cells in these
tables? Runs one page read per prompt style on the given pages and counts the marks.
  PATRAM_URL=... python eval/abstention_probe.py page.png [...]"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image
from kul import read
from kul.deskew import deskew
PROMPTS = {
    "kul (CSV, ? for unclear)": read.PAGE_PROMPT,
    "CSV, mark as illegible": "Read the table on this page. Output only CSV, one line per data row, no header, columns in the order they appear left to right. Copy each number exactly as printed. If a cell is empty on the page, leave it empty. If you cannot read a cell with certainty, do not guess: mark it as illegible.",
    "Markdown parse": "Parse this document to Markdown.",
    "plain words": "Read every number in the table as CSV. Where the image does not let you read a number, say so instead of guessing.",
}
for p in sys.argv[1:]:
    img, _ = deskew(Image.open(p).convert("RGB"))
    for name, prompt in PROMPTS.items():
        t = read.read_csv(img, prompt)["text"]
        print(os.path.basename(p), "|", name, "| illegible marks:", len(re.findall("illegible", t)), "| '?' cells:", len(re.findall(r"(^|,)\?(,|$)", t, re.M)))
