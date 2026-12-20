# Kul: every number on India's election result sheets, checked by the sheet's own totals
Touko Ursin · Patram Innovision Hackathon by BharatGen · Track 3, Zero silent errors · https://hk-bharatgen-hackathon-20.fly.dev

## Problem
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
2. Two reads by Patram 1.5. An OCR 3.0 prompt asks for the table as CSV, empty cells kept empty; then every band of about
   six rows is cropped, enlarged and read again. Patram's token log-probabilities come with every cell.
3. The sheet's own arithmetic, discovered per page: which column equals the sum of which run of columns (candidates ->
   valid votes; valid + rejected + NOTA -> total). No template per state.
4. A number is accepted when both reads agree, its row's sums close and Patram is confident. When the reads differ on one
   number and only one value makes the row add up, the sum chooses between the two values Patram read ("resolved"); it never
   writes a value. Otherwise the number goes to a person; if a page's sums cannot be found, every number on it does.

## Evaluation
Pages: real scanned Form 20 from the Chief Electoral Officers of Chhattisgarh (2023), Bihar (2025) and Odisha (2024).
Answer keys: every page transcribed twice, independently, by eye; a number is a label only where both agree and its row's
printed arithmetic holds; committed to the repository before each run. Three rounds: each version of Kul was frozen (git tag)
and then run on pages never used before (34, 42, then 42 pages). Baselines from the same Patram reads: accept everything;
Patram's own "unclear" marks; a cut on Patram's own token confidence; the sums with one read; and Qwen2.5-VL-7B in Patram's
place. Also: born-digital Kerala 2026 sheets (text layer as answer key), Kerala sheets with synthetic photo damage, and the
public CORD v2 receipts benchmark (a receipt's items add up to its total).

## Results (numbers.json)
{{RESULTS}}

## Where it fails
- Round 1 (v1): 50 of 55 wrong numbers came from one sideways, low-resolution page where rows slid into each other and the
  right-hand sums still closed. Fix in v2: a page whose sums cannot be found for most columns goes entirely to a person.
- Round 2 (v2): most wrong numbers were zeros Patram wrote into blank printed columns (no sum can see a 0), and rows on a
  curved page that slid as a block. Fix in v3: the prompt keeps empty cells empty. Curved pages remain a limit.
- Patram's own "unclear" marks almost never fire inside tables; its token confidence does the work.
- Patram reads English and code-mixed pages; Hindi headings and village names are read only as context and not scored.
- On receipts (CORD) the sums do not beat a confidence cut: totals there are short and printed clearly.
- Coverage is the price: on held-out set 3 about a quarter of numbers go to a person, mostly whole pages whose sums could not be found.

## Next
Column totals on the sheet's last page as a second check; curved-page dewarping; Hindi digits; the Playground workflow for
clerks; a public Form 20 dataset with every number's status.

Built by AI agents (Claude) run by Touko Ursin. Code: MIT. Patram 1.5: BharatGen, Apache 2.0.
