# 30 files a user might send, run on the live app
A fresh agent that had seen only the product brief wrote 30 inputs a Form 20 user might upload (other states, phone photos,
handwriting, sideways and low-resolution scans, bills, marksheets, a selfie, empty and password-protected files, HEIC, a
huge image), ran each on the deployed app, and checked at least 5 accepted numbers per table against the page or its source.
inputs.jsonl holds every result and verdict; failed files were re-run after the fixes they led to (field "first_run" keeps
the first result). The test files themselves are not stored here.
