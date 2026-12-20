# Kul — every number on India's election result sheets, checked against the sheet's own totals

**Live:** https://hk-bharatgen-hackathon-20.fly.dev · **Track 3: Zero silent errors** · Patram Innovision Hackathon by BharatGen

After every Indian election, the result of each polling booth is published as Form 20, a "final result sheet" per
constituency: one row per booth, one column per candidate, then valid votes, rejected, NOTA, total. Many states publish
these as scanned PDFs — tilted, sideways, stamped, in Hindi or English. Researchers and newsrooms type them in by hand.

Kul has BharatGen's **Patram 1.5** read every sheet, and returns every number with a status — **accept**, **send for
review**, or **abstain** — decided by something the model cannot fake: the sheet's own arithmetic. Each row's candidate
votes must add up to its printed total of valid votes; valid + rejected + NOTA must add up to its printed total.

<!-- RESULTS -->

**Held-out set 3: 42 scanned pages never seen, Kul v3 frozen before the run**

| Way of reading | Numbers accepted | Wrong among accepted |
|---|---|---|
| Patram 1.5 on the page as published, accept every number | 84.2% of 19,214 | 6.03% (976) |
| Patram 1.5 as published + its own confidence (cut -0.01) | 74.4% of 19,090 | 3.36% (477) |
| Patram 1.5 on the straightened page, accept every number | 91.8% of 19,092 | 1.44% (252) |
| ... + its own confidence (cut -0.01) | 85.2% of 19,050 | 0.37% (60) |
| ... + its own confidence (cut -0.001) | 76.3% of 19,032 | 0.21% (30) |
| ... + the sheet's sums (one read) | 72.7% of 19,018 | 0.01% (2) |
| Kul: two Patram reads + the sheet's sums | 73.3% of 19,018 | 0.01% (2) |

**Held-out set 2: 42 scanned pages, Kul v2 frozen before the run**

| Way of reading | Numbers accepted | Wrong among accepted |
|---|---|---|
| Patram 1.5 on the page as published, accept every number | 82.6% of 16,366 | 2.62% (354) |
| Patram 1.5 as published + its own confidence (cut -0.01) | 81.2% of 16,361 | 2.09% (277) |
| Patram 1.5 on the straightened page, accept every number | 91.1% of 16,484 | 1.94% (292) |
| ... + its own confidence (cut -0.01) | 87.3% of 16,447 | 1.12% (161) |
| ... + its own confidence (cut -0.001) | 81.9% of 16,411 | 0.65% (87) |
| ... + the sheet's sums (one read) | 84.6% of 16,454 | 0.94% (131) |
| Kul: two Patram reads + the sheet's sums | 84.9% of 16,454 | 0.94% (131) |

**Held-out set 1: 34 scanned pages, Kul v1 frozen before the run**

| Way of reading | Numbers accepted | Wrong among accepted |
|---|---|---|
| Patram 1.5 on the page as published, accept every number | 75.5% of 14,641 | 6.28% (694) |
| Patram 1.5 as published + its own confidence (cut -0.01) | 68.1% of 14,592 | 3.96% (393) |
| Patram 1.5 on the straightened page, accept every number | 81.8% of 14,614 | 3.52% (421) |
| ... + its own confidence (cut -0.01) | 74.8% of 14,579 | 1.43% (156) |
| ... + its own confidence (cut -0.001) | 66.7% of 14,555 | 0.62% (60) |
| ... + the sheet's sums (one read) | 66.8% of 14,530 | 0.71% (69) |
| Kul: two Patram reads + the sheet's sums | 67.7% of 14,529 | 0.56% (55) |

**Development set: 28 scanned pages used to build Kul**

| Way of reading | Numbers accepted | Wrong among accepted |
|---|---|---|
| Patram 1.5 on the page as published, accept every number | 71.3% of 12,179 | 2.07% (180) |
| Patram 1.5 as published + its own confidence (cut -0.01) | 68.3% of 12,177 | 1.40% (116) |
| Patram 1.5 on the straightened page, accept every number | 76.1% of 12,154 | 1.38% (128) |
| ... + its own confidence (cut -0.01) | 70.1% of 12,148 | 0.08% (7) |
| ... + its own confidence (cut -0.001) | 63.9% of 12,147 | 0.00% (0) |
| ... + the sheet's sums (one read) | 64.5% of 12,148 | 0.01% (1) |
| Kul: two Patram reads + the sheet's sums | 70.6% of 12,147 | 0.00% (0) |

**Public benchmark: CORD v2 receipts (test split), the receipt's TOTAL**

| Way of reading | Receipts accepted | Wrong among accepted |
|---|---|---|
| Patram once, accept the total | 92 of 95 | 3 |
| Patram once + own confidence >= -0.001 | 41 of 95 | 0 |
| Patram once + own confidence >= -0.01 | 64 of 95 | 0 |
| Patram once + own confidence >= -0.1 | 77 of 95 | 0 |
| Kul: two reads agree + the receipt's sum closes | 61 of 95 | 0 |
| Kul, or Patram's confidence >= -0.001 | 73 of 95 | 0 |

All numbers: numbers.json (commit 3bbbcfc). Reproduce: `python eval/reproduce.py`.
<!-- /RESULTS -->

## How it works (one page through Kul)
1. **Straighten and turn.** Scans are often tilted, so a row's right-hand columns drift into the next row. Kul levels
   the page (projection-profile deskew). If the rows Patram reads still do not add up, Kul reads the page turned a quarter
   each way and keeps the orientation whose rows add up best — the sums decide which way is up.
2. **Read twice with Patram 1.5.** An OCR 3.0 prompt asks for the table as CSV, empty cells kept empty. Then each band of
   about six rows is cropped, enlarged and read again as a second, independent read. Patram's own token
   log-probabilities come back with every cell.
3. **Find the sheet's arithmetic.** Kul discovers which column is the sum of which run of columns by testing every
   candidate equation on the rows it read (no template per state; it works on any table that prints its own totals).
4. **Decide every cell.** Accept when both reads agree, the row's sums close and Patram is confident; "resolved" when
   the reads differ on one number and only one of the two values makes the sums close (the arithmetic chooses between
   two values Patram read — it never writes a value); review otherwise; abstain when nothing is readable. If a page's
   sums cannot be found for most of its columns, every number on it goes to a person.

Patram does all the reading, including choosing which way up a page is: no other OCR or vision model runs anywhere in Kul.

## Evaluation
- **Real scanned sheets, held out, in three rounds.** 118 pages never used while building Kul (Chhattisgarh 2023,
  Bihar 2025, Odisha 2024), drawn at random: 34, then 42, then 42 pages. Before each round every page was transcribed twice,
  independently, both transcriptions were committed (eval/labels/), and that version of Kul was frozen with a git tag
  (frozen-heldout-v1, -v2, -v3). Each round's failures gave one fix, tested only on the next round's new pages. A number is a label only
  where both transcriptions agree and the row's printed arithmetic holds.
- **Development set.** 28 other scanned pages, used to build Kul.
- **Born-digital sheets.** Kerala 2026 Form 20: the PDF text layer is the answer key.
- **Public benchmark.** CORD v2 receipts (test split): a receipt's item prices add up to its total; same method.
- **Baselines, from the same Patram reads.** Patram once, accept everything; Patram once with its own "unclear" marks;
  Patram once with a cut on its own token confidence; the sheet's sums with a single read; and Qwen2.5-VL-7B through
  the same gate.

Reproduce: `python eval/reproduce.py` re-scores every number from the stored Patram reads (eval/reads, no GPU);
`python eval/reproduce.py --rerun` fetches every page from its public PDF (eval/sets/), calls a Patram 1.5 server
(PATRAM_URL) and runs today's Kul on every set again; the frozen rounds run from their git tags.

## What is real, synthetic, or simulated
- Every Form 20 page is a real public document from a Chief Electoral Officer's website (links in eval/labels and in the app).
- The "forwarded photo" stress set is real Kerala pages with synthetic damage (half resolution, blur, noise, JPEG 20).
- The answer keys for scanned pages were transcribed by AI agents (Claude) reading the images; they are test labels only.

## Limits (where it fails)
See the write-up. In short: curved pages where rows slide without breaking any sum; blank printed cells read as 0; pages
whose sums cannot be found (these go entirely to a person); Patram reads English and code-mixed pages, so Hindi headings
and village names are not scored.

## Run it
- Patram 1.5 server: `serving/modal_app.py` (vLLM 0.30.0 with BharatGen's patch, one L40S, scales to zero), or
  BharatGen's own `vllm_patch/launch_vllm.sh` on any 24 GB+ GPU.
- `pip install -r server/requirements.txt`, then `PATRAM_URL=... python -m kul.try_page page.png out.json`.
- Web app: `server/app.py` (FastAPI) + `web/` (React); `fly deploy`.

Built by AI agents (Claude) run by Touko Ursin. MIT licence. Patram 1.5 is © BharatGen, Apache 2.0.
