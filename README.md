# Kul — every number on India's election result sheets, checked against the sheet's own totals

**Live:** https://hk-bharatgen-hackathon-20.fly.dev · **Track 3: Zero silent errors** · Patram Innovision Hackathon by BharatGen

In September 2026 the author of a public archive of India's booth-level election results, built from the Election
Commission's PDFs ("garbled, scanned PDFs", in its README), audited it. In one Uttar Pradesh table "about a third of booth
rows fail basic vote accounting"; in another "191 of 288 party vote columns hold another party's votes"
([KNOWN-ISSUES.md](https://github.com/raphael-susewind/india-religion-politics/blob/master/KNOWN-ISSUES.md)). Errors like these are silent: nothing in the table says which numbers are wrong.

On 18 June 2020 a PhD student asked India's DataMeet list for booth-level election returns: the official sheets exist, but as
PDFs "of varying quality" that "will probably require a decent amount of work" ([the post](https://www.mail-archive.com/datameet@googlegroups.com/msg06789.html)).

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
| Qwen2.5-VL-7B in Kul's place of Patram (same gate) | 59.6% of 19,026 | 0.69% (78) |
| Qwen2.5-VL-7B on the straightened page, accept every number | 75.6% of 19,094 | 3.61% (521) |

**Every set** (Kul against Patram alone and against Patram's best confidence cut, same reads)

| Set | Kul: accepted, wrong | Patram alone, every number accepted: wrong | Patram straightened + confidence -0.001: accepted, wrong |
|---|---|---|---|
| Held-out set 3: 42 scanned pages never seen, Kul v3 frozen before the run | 73.3%, 2 (0.01%) | 976 (6.03%) | 76.3%, 30 (0.21%) |
| Held-out set 2: 42 scanned pages, Kul v2 frozen before the run | 84.9%, 131 (0.94%) | 354 (2.62%) | 81.9%, 87 (0.65%) |
| Held-out set 1: 34 scanned pages, Kul v1 frozen before the run | 67.7%, 55 (0.56%) | 694 (6.28%) | 66.7%, 60 (0.62%) |
| Held-out set 2 re-run with Kul v3 (after the fact) | 81.1%, 58 (0.44%) | 216 (1.54%) | 78.4%, 43 (0.34%) |
| Held-out set 1 re-run with Kul v3 (after the fact) | 63.5%, 1 (0.01%) | 347 (3.01%) | 63.4%, 40 (0.43%) |
| Development set: 27 scanned pages used to build Kul | 70.6%, 0 (0.00%) | 128 (1.38%) | 63.9%, 0 (0.00%) |
| Born-digital sheets: Kerala 2026, 40 pages, text layer as answer key | 98.8%, 0 (0.00%) | 0 (0.00%) | 98.2%, 0 (0.00%) |
| Kerala 2021 pages with synthetic photo damage, 30 pages | 43.1%, 4 (0.09%) | 746 (9.99%) | 12.1%, 19 (1.52%) |
| Crooked photocopies, key nobody wrote: 50 unused Kerala 2021 pages, PDF text as the key, frozen before the run | 97.2%, 11 (0.07%) | 45 (0.29%) | 90.9%, 0 (0.00%) |

**At matched coverage** (Patram on the straightened page with the confidence cut that accepts about as many numbers as Kul; difference in wrong share with a 95% paired bootstrap interval over pages)

| Set | Kul: accepted, wrong | Patram + cut: accepted, wrong | Difference (Kul - Patram) |
|---|---|---|---|
| Held-out set 3: 42 scanned pages never seen, Kul v3 frozen before the run | 73.3%, 2 | 76.3% (cut -0.001), 30 | -0.19 points [-0.47, +0.00] |
| Held-out set 2: 42 scanned pages, Kul v2 frozen before the run | 84.9%, 131 | 87.3% (cut -0.01), 161 | -0.18 points [-0.73, +0.15] |
| Held-out set 1: 34 scanned pages, Kul v1 frozen before the run | 67.7%, 55 | 66.7% (cut -0.001), 60 | -0.06 points [-0.85, +0.89] |
| Held-out set 2 re-run with Kul v3 (after the fact) | 81.1%, 58 | 82.5% (cut -0.01), 91 | -0.24 points [-0.88, +0.23] |
| Held-out set 1 re-run with Kul v3 (after the fact) | 63.5%, 1 | 63.4% (cut -0.001), 40 | -0.42 points [-1.01, -0.01] |
| Development set: 27 scanned pages used to build Kul | 70.6%, 0 | 70.1% (cut -0.01), 7 | -0.08 points [-0.26, +0.00] |
| Born-digital sheets: Kerala 2026, 40 pages, text layer as answer key | 98.8%, 0 | 99.0% (cut -0.01), 0 | +0.00 points [+0.00, +0.00] |
| Kerala 2021 pages with synthetic photo damage, 30 pages | 43.1%, 4 | 46.1% (cut -0.03), 109 | -2.20 points [-5.64, -0.37] |
| Crooked photocopies, key nobody wrote: 50 unused Kerala 2021 pages, PDF text as the key, frozen before the run | 97.2%, 11 | 97.6% (cut -0.03), 10 | +0.01 points [-0.10, +0.14] |

**Tables tabled in the Lok Sabha on 21 December 2026: 51 pages as published** (Kul v4 frozen before any was fetched; key = the PDF's own text)

| Way of reading | Numbers accepted | Wrong among accepted |
|---|---|---|
| Patram 1.5, accept every number | 99.0% of 5,918 | 0.05% (3) |
| ... + its own confidence, at about Kul's coverage (cut -0.0001) | 69.8% of 5,918 | 0.02% (1) |
| ... + its own confidence, best cut for accuracy (cut -0.001) | 96.5% of 5,918 | 0.02% (1) |
| ... + the printed totals (one read) | 66.8% of 5,918 | 0.05% (2) |
| Kul: two Patram reads + the printed totals | 67.4% of 5,918 | 0.05% (2) |

**The same 51 pages as a photo forwarded on a phone** (synthetic damage: half resolution, blur, noise, JPEG quality 20)

| Way of reading | Numbers accepted | Wrong among accepted |
|---|---|---|
| Patram 1.5, accept every number | 97.6% of 5,926 | 16.24% (939) |
| ... + its own confidence, at about Kul's coverage (cut -0.003) | 21.9% of 5,918 | 0.15% (2) |
| ... + its own confidence, best cut for accuracy (cut -0.0001) | 2.8% of 5,918 | 0.00% (0) |
| ... + the printed totals (one read) | 18.6% of 5,918 | 0.18% (2) |
| Kul: two Patram reads + the printed totals | 18.4% of 5,918 | 0.09% (1) |

**Public benchmark: CORD v2 receipts (test split), the receipt's TOTAL**

| Way of reading | Receipts accepted | Wrong among accepted |
|---|---|---|
| Patram once, accept the total | 92 of 95 | 3 |
| Patram once + own confidence >= -0.001 | 41 of 95 | 0 |
| Patram once + own confidence >= -0.01 | 64 of 95 | 0 |
| Patram once + own confidence >= -0.1 | 77 of 95 | 0 |
| Kul: two reads agree + the receipt's sum closes | 61 of 95 | 0 |
| Kul, or Patram's confidence >= -0.001 | 73 of 95 | 0 |

All numbers: numbers.json (commit 04ddcf6). Reproduce: `python eval/reproduce.py`.
<!-- /RESULTS -->

## How it works (one page through Kul)
1. **Straighten and turn.** Scans are often tilted, so a row's right-hand columns drift into the next row. Kul levels
   the page (projection-profile deskew). If the rows Patram reads still do not add up, Kul reads the page turned a quarter
   each way and keeps the orientation whose rows add up best — the sums decide which way is up.
2. **Read twice with Patram 1.5.** A plain table prompt asks for the table as CSV, empty cells kept empty. Then each band of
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
- **Development set.** 27 other scanned pages, used to build Kul.
- **Born-digital sheets.** Kerala 2026 Form 20: the PDF text layer is the answer key.
- **Public benchmark.** CORD v2 receipts (test split): a receipt's item prices add up to its total; a receipt version of the same check (eval/cord/; the web app reads only tables with numbered rows).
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
Full account in the write-up (docs/writeup.pdf). In short:
- **A value that moves inside one sum is invisible to the sum.** A block of rows that slides by one on a curved page, or two
  neighbouring candidates' votes swapped, still add up. Curved pages caused most wrong numbers in round 2.
- **Columns no printed total covers** (tendered votes; blank columns after the total) rely only on the two reads agreeing:
  33 of the 58 wrong numbers when round 2 was re-run with v3 were zeros written into such blank cells.
- **Pages whose sums cannot be found go to a person whole** (a sideways photocopy, for example): about a quarter of numbers
  on new pages go to a person.
- **Out of scope, refused in plain words:** tables whose rows do not start with a serial number (bills, marksheets), images
  under 1,000 pixels, password PDFs. In a test of 30 files a user might send, 27 gave right answers or clear refusals;
  2 had wrong accepted numbers (the two kinds above) and 1 took 7 minutes before refusing.
- On clean born-digital pages made into crooked photocopies (50 pages, key = the PDF's text), Kul ties Patram's own
  confidence cut (11 wrong against 10 at about 97% accepted); all 11 are two rows on one page read under the wrong serial.
- Hindi headings and village names are not scored.
- The live app has two guards the frozen evaluation runs do not use: it splits a first cell like "80-पंडरीतराई" (booth
  number joined to the village name) into two cells, and it skips the three extra page turns when Patram's page read runs
  away into repeated text.

## Run it
- A Patram 1.5 server: `modal deploy serving/modal_app.py` (vLLM 0.30 with BharatGen's patch, one L40S, scales to zero),
  or BharatGen's own `vllm_patch/launch_vllm.sh` on any 24 GB+ GPU. Set `PATRAM_URL` (and `PATRAM_API_KEY` if you set one).
- `pip install -r server/requirements.txt`, then `python -m kul.try_page page.png out.json`.
- Every number in this README: `python eval/reproduce.py` (no GPU, from eval/reads). Everything again from the public PDFs:
  `python eval/reproduce.py --rerun` (needs the server; some state election sites answer only Indian IP addresses).
- Web app: `server/app.py` (FastAPI) + `web/` (React), `fly deploy`.

Built by AI agents (Claude) run by Touko Ursin. MIT licence. Patram 1.5 is © BharatGen, Apache 2.0.
