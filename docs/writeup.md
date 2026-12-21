# Kul: every number on India's election result sheets, checked by the sheet's own totals
Touko Ursin · Patram Innovision Hackathon by BharatGen · Track 3, Zero silent errors · https://hk-bharatgen-hackathon-20.fly.dev

## Problem
In September 2026 the author of a public archive of India's booth-level results, built from the official PDFs, audited it:
in one Uttar Pradesh table "about a third of booth rows fail basic vote accounting" (github.com/raphael-susewind/
india-religion-politics, KNOWN-ISSUES.md). Nothing in the table says which numbers are wrong.
After every Indian election, each constituency's booth-by-booth result is published as Form 20: one row per polling
station, one column per candidate, then valid votes, rejected, NOTA, total. Many states publish these as scanned PDFs —
tilted, sideways, stamped, with Hindi headings. Researchers, newsrooms and civic groups type them in by hand; one wrong
digit changes a booth's result in every table built on it. A reader that is right 98% of the time still puts thousands of
wrong numbers into a dataset of millions, silently.

## Approach
Kul returns every number with a status — accept, send for review, or abstain — from three things Patram 1.5 provides and
one thing the page provides:
1. Page geometry. Kul levels a tilted scan (projection-profile deskew). If Patram's rows do not add up, it reads the page
   turned a quarter each way and keeps the orientation whose rows add up best.
2. Two reads by Patram 1.5. A plain table prompt asks for the table as CSV, empty cells kept empty; then every band of about
   six rows is cropped, enlarged and read again. Patram's token log-probabilities come with every cell.
3. The sheet's own arithmetic, discovered per page: which column equals the sum of which run of columns (candidates ->
   valid votes; valid + rejected + NOTA -> total). No template per state.
4. A number is accepted when both reads agree, its row's sums close and Patram is confident. When the reads differ on one
   number and only one value makes the row add up, the sum chooses between the two values Patram read ("resolved"); it never
   writes a value. Otherwise the number goes to a person; if a page's sums cannot be found, every number on it does.

## Evaluation
Pages: real scanned Form 20 from the Chief Electoral Officers of Chhattisgarh (2023), Bihar (2025) and Odisha (2024).
Answer keys: every page transcribed twice, independently, by two separate AI passes (Claude reading enlarged crops, no OCR,
never seeing Kul's output); a number is a label only where both agree and its row's printed arithmetic holds; committed to
the repository before each run. Dropping the arithmetic condition changes the keys by 0-4 rows per set and no result
(eval/label_check.py), and the born-digital Kerala pages, whose key is the PDF's own text, need no transcription at all. Three rounds: each version of Kul was frozen (git tag)
and then run on pages never used before (34, 42, then 42 pages). Baselines from the same Patram reads: accept everything;
Patram's own "unclear" marks; a cut on Patram's own token confidence; the sums with one read; and Qwen2.5-VL-7B in Patram's
place. Also: born-digital Kerala 2026 sheets (text layer as answer key), Kerala sheets with synthetic photo damage, and the
public CORD v2 receipts benchmark (a receipt's items add up to its total). Cost: a median held-out page takes 5 Patram
calls and 94 s of GPU request time on one L40S (the band reads run in parallel).

## Results (numbers.json)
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

Every set, CORD and the rest: README and numbers.json (commit 580c288).
<!-- /RESULTS -->

![Trade-off on held-out set 3](tradeoff.png)

## Where it fails
- **Round 1 (v1):** 50 of 55 wrong numbers came from one sideways, low-resolution page where rows slid into each other and
  the right-hand sums still closed. Fix in v2: a page whose sums cannot be found for most columns goes entirely to a person.
- **Round 2 (v2):** most wrong numbers were zeros Patram wrote into blank printed columns (no sum can see a 0), and rows on a
  curved page that slid as a block. Fix in v3: the prompt keeps empty cells empty. Re-running round 2 with v3 still leaves
  58 wrong: 33 zeros in blank cells that no printed sum covers (101 with v2), and most of the rest on one sideways, curved
  page where a block of values slid one row and **still added up**. Curved pages remain the main limit.
- **What the sums cannot see.** A number that moves to the next column inside the same sum (the total does not change), and
  columns that no printed total covers (tendered votes). There Kul relies on the two reads agreeing. In a test of 30 files a
  user might send, two had wrong accepted numbers this way: a tendered-votes cell on a sideways Kerala scan, and two
  neighbouring candidates' votes swapped in one row of a 600-dpi Haryana page.
- **Out of scope, refused in plain words:** tables whose rows do not start with a serial number (a bill, a marksheet, a cash
  book), images under 1,000 pixels, password PDFs, non-document files.
- Patram 1.5's own abstention markup (`<illegible_partial>`, `<illegible_complete>`) did not mark a single cell inside these
  tables, under four prompt styles on three of the hardest held-out pages (eval/abstention_probe.py); it appeared only
  where a read stopped mid-row. Its token confidence does that work instead. Hindi headings and village
  names are read only as context and not scored. On receipts (CORD) the sums do not beat a confidence cut: totals there are short and clear.
- **A set with a key nobody wrote** (added after round 3, Kul unchanged and tagged frozen-copyset first): 50 unused Kerala
  2021 pages, photocopied three times and turned up to 3 degrees, with the PDF's own text as the key. Here Kul only ties
  Patram's confidence cut (97.2% accepted, 11 wrong, against 97.6% and 10), and all 11 come from two rows on one page that
  both reads attached to the wrong serial number while every sum still closed. One read plus the sums made no error at 96.3%.
- **What does the work.** The sheet's sums, not the second read: one read plus the sums gives the same 2 wrong on held-out
  set 3 at 72.7% accepted (Kul 73.3%); the second read mainly settles disagreements. And it does not win every round: on
  held-out set 2 a strict confidence cut let through fewer wrong numbers than Kul v2 (87 against 131), at lower coverage
  (81.9% against 84.9%); at matched coverage Kul is ahead in seven of nine sets, level on one and one wrong number behind on the photocopy set, and most intervals include zero.
- **Coverage is the price:** on held-out set 3 about a quarter of numbers go to a person, mostly whole pages whose sums could not be found.

## Next
Column totals on the sheet's last page as a second check; curved-page dewarping; Hindi digits; the Playground workflow for
clerks; a public Form 20 dataset with every number's status.

Built by AI agents (Claude) run by Touko Ursin. Code: MIT. Patram 1.5: BharatGen, Apache 2.0.
