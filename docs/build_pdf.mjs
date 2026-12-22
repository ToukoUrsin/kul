// docs/writeup.md -> docs/writeup.pdf (A4, two pages). Run: node docs/build_pdf.mjs (needs marked + playwright)
import fs from 'node:fs'
import { createRequire } from 'node:module'
const req = createRequire(import.meta.url)
const { marked } = req('marked')
const { chromium } = req('playwright')
const md = fs.readFileSync('docs/writeup.md', 'utf8').replace(/<!--.*?-->/g, '')
const img = 'data:image/png;base64,' + fs.readFileSync('docs/tradeoff.png').toString('base64')
const img2 = 'data:image/jpeg;base64,' + fs.readFileSync('docs/question1939.jpg').toString('base64')
const body = marked.parse(md).replace('src="tradeoff.png"', 'src="' + img + '"').replace('src="question1939.jpg"', 'src="' + img2 + '"')
const css = `@page { size: A4; margin: 11mm 12mm; }
body { font: 8.2pt/1.28 "DejaVu Sans", sans-serif; color: #1d1b17; }
h1 { font-size: 13.5pt; margin: 0 0 2pt; } h2 { font-size: 10pt; margin: 7pt 0 2pt; color: #1d6a46; }
p, li { margin: 2pt 0; } ul, ol { margin: 2pt 0; padding-left: 14pt; }
table { border-collapse: collapse; width: 100%; margin: 3pt 0; font-size: 7.0pt; }
td, th { border-bottom: 0.5pt solid #ddd5c6; padding: 1.2pt 3pt; text-align: left; } th { background: #f3eee4; }
img { width: 62%; display: block; margin: 3pt auto; } code { font-size: 7.6pt; }`
fs.writeFileSync('docs/writeup.html', '<!doctype html><meta charset="utf-8"><style>' + css + '</style>' + body)
const b = await chromium.launch(); const p = await b.newPage()
await p.goto('file://' + process.cwd() + '/docs/writeup.html')
await p.pdf({ path: 'docs/writeup.pdf', format: 'A4', printBackground: true, margin: { top: '11mm', bottom: '11mm', left: '12mm', right: '12mm' } })
await b.close(); console.log('pdf ok')
