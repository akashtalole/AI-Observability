#!/usr/bin/env python3
"""Build docs/artifacts/otel-updates-report.pdf from docs/otel-updates/detailed-report.md.

Needs: python `markdown` (requirements.txt) and Node with Playwright + Chromium (preinstalled in the dev container).
    python scripts/build_report.py
"""
import re, subprocess, tempfile
from pathlib import Path
import markdown

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "docs/otel-updates/detailed-report.md"
OUT = ROOT / "docs/artifacts/otel-updates-report.pdf"

CSS = """
@page { size: A4; margin: 18mm 15mm 18mm 15mm; }
body { font: 10pt/1.45 -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; color: #1b1f23; }
h1 { font-size: 22pt; margin: 0 0 4pt; border-bottom: 3px solid #0b5fff; padding-bottom: 6pt; }
h2 { font-size: 14pt; margin: 18pt 0 6pt; color: #0b3a8c; break-after: avoid; }
h3 { font-size: 11.5pt; margin: 12pt 0 4pt; break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 8.6pt; break-inside: auto; }
tr { break-inside: avoid; }
th, td { border: 1px solid #c9d1d9; padding: 3.5pt 5pt; text-align: left; vertical-align: top; }
th { background: #eef3fb; }
code { font: 8.4pt "SFMono-Regular", Consolas, monospace; background: #f3f4f6; padding: 0 2pt; border-radius: 2pt; overflow-wrap: anywhere; }
pre { background: #f3f4f6; padding: 6pt; border-radius: 3pt; font-size: 8.4pt; break-inside: avoid; }
pre code { background: none; padding: 0; }
img { max-width: 100%; border: 1px solid #d0d7de; margin: 6pt 0; break-inside: avoid; }
.admonition { border-left: 4px solid #d29922; background: #fff8e6; padding: 4pt 9pt; margin: 8pt 0; break-inside: avoid; }
.admonition-title { font-weight: 700; margin: 0 0 2pt; }
a { color: #0b5fff; text-decoration: none; }
"""

text = SRC.read_text()
text = re.sub(r"^A PDF copy of this report.*\n", "", text, flags=re.M)         # self-reference makes no sense inside the PDF
text = text.replace("](../diagrams/", f"](file://{ROOT}/docs/diagrams/")
body = markdown.markdown(text, extensions=["tables", "fenced_code", "admonition", "sane_lists"])
html = f"<!doctype html><html><head><meta charset='utf-8'><title>OpenTelemetry for AI observability: detailed report</title><style>{CSS}</style></head><body>{body}</body></html>"

with tempfile.TemporaryDirectory() as d:
    h = Path(d) / "report.html"; h.write_text(html)
    js = ("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage();"
          f"await p.goto('file://{h}');await p.pdf({{path:'{OUT}',format:'A4',printBackground:true,displayHeaderFooter:true,"
          "headerTemplate:'<span></span>',footerTemplate:\"<div style='font-size:8px;width:100%;text-align:center;color:#666'>OpenTelemetry for AI observability, detailed report - page <span class='pageNumber'></span> of <span class='totalPages'></span></div>\","
          "margin:{top:'18mm',bottom:'18mm',left:'15mm',right:'15mm'}});await b.close();})()")
    subprocess.run(["node", "-e", js], check=True)
print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size // 1024} KiB)")
