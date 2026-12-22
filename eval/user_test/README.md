# 30 files a user might send, run on the live app
A fresh agent that had seen only the product brief wrote 30 inputs a Form 20 user might upload (other states, phone photos,
handwriting, sideways and low-resolution scans, bills, marksheets, a selfie, empty and password-protected files, HEIC, a
huge image), ran each on the deployed app, and checked at least 5 accepted numbers per table against the page or its source.
inputs.jsonl holds every result and verdict; failed files were re-run after the fixes they led to (field "first_run" keeps
the first result). The test files themselves are not stored here.

## Re-run on 22 December 2026 (Kul v4, the live app)
The bill, the marksheet photo, the cash book and the village table, which the first version refused, are now read: 103 numbers accepted, all right (checked by eye against
the files), 6 sent to a person. A sheet with a SUM row went from 6 accepted numbers to 100. The 60 dpi image, the blank page, the letter and the photo of a
person are still refused in plain words, and the booth list without totals is still sent to a person whole. The verdicts in inputs.jsonl are those of 20 December.
