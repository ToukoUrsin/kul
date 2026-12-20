# Kul — every number on India's election result sheets, checked against the sheet's own totals

**Live:** https://hk-bharatgen-hackathon-20.fly.dev · **Track 3: Zero silent errors** · Patram Innovision Hackathon by BharatGen

After every Indian election, the result of each polling booth is published as Form 20, a "final result sheet" per
constituency: one row per booth, one column per candidate, then valid votes, rejected, NOTA, total. Many states publish
these as scanned PDFs — tilted, sideways, stamped, in Hindi or English. Researchers and newsrooms type them in by hand.

Kul has BharatGen's **Patram 1.5** read every sheet, and returns every number with a status — **accept**, **send for
review**, or **abstain** — decided by something the model cannot fake: the sheet's own arithmetic. Each row's candidate
votes must add up to its printed total of valid votes; valid + rejected + NOTA must add up to its printed total.

<!-- RESULTS -->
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

Patram does all the reading. The only other open tool is the page-turn fallback's Tesseract orientation detector
in the web app's upload path (orientation only, no reading).

## Evaluation
- **Real scanned sheets, held out.** 78 pages from 39 documents never used while building Kul (Chhattisgarh 2023,
  Bihar 2025, Odisha 2024), chosen at random. Each page was transcribed twice, independently, and the two transcriptions
  were committed (eval/labels/) before Kul's settings were frozen and before Kul ran on them. A number is a label only
  where both transcriptions agree and the row's printed arithmetic holds.
- **Development set.** 28 other scanned pages, used to build Kul.
- **Born-digital sheets.** Kerala 2026 Form 20: the PDF text layer is the answer key.
- **Public benchmark.** CORD v2 receipts (test split): a receipt's item prices add up to its total; same method.
- **Baselines, from the same Patram reads.** Patram once, accept everything; Patram once with its own "unclear" marks;
  Patram once with a cut on its own token confidence; the sheet's sums with a single read; and Qwen2.5-VL-7B through
  the same gate.

Reproduce: `python eval/reproduce.py` re-scores every number from the stored Patram outputs (eval/cache, no GPU);
`python eval/reproduce.py --rerun` calls a Patram 1.5 server (PATRAM_URL) and runs everything again.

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

Built by Touko Ursin with AI agents (Claude). MIT licence. Patram 1.5 is © BharatGen, Apache 2.0.
