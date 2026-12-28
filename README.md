# Python Automation Portfolio Demos

This repository showcases two independent Python demos covering **automation**, **web scraping**, **data cleaning**, and **AI document workflows**. Each project is self-contained, documented, and runnable offline with the bundled sample files.

> **Portfolio demonstrations only.** Both projects use synthetic sample data. Stores, products, prices, invoices, and vendors are fictional. These demos illustrate the workflow and code quality; they are not live production systems.

## Demos

### 1. Competitor Price & Stock Monitor

![Competitor Price and Stock Monitor preview](previews/demo1-price-monitor.png)

A price and stock monitoring pipeline that reads saved HTML product pages from three fictional stores, normalizes mixed currencies and SKUs, removes duplicate listings, and compares the cleaned catalog with the previous day's snapshot.

**What it demonstrates**

- HTML parsing with BeautifulSoup across three store layouts
- Price, currency, and SKU normalization with `Decimal` arithmetic
- Deduplication, data-quality quarantine, and snapshot comparison
- CSV export plus a formatted multi-sheet Excel workbook

**Sample results:** 48 extracted listings → 41 unique valid listings, with price drops, restocks, and newly out-of-stock items highlighted in the report.

[Read the price monitor README](price-monitor-pipeline/README.md)

### 2. Automated Invoice Extraction & Validation

![Automated Invoice Extraction preview](previews/demo2-doc-extractor.png)

A document workflow that extracts structured invoice data from text, Markdown, and HTML files, validates amounts and duplicates, and exports CSV, JSON, and an interactive HTML dashboard. The default parser runs offline; an optional LLM adapter is included for AI-assisted extraction.

**What it demonstrates**

- Multi-format document ingestion and field extraction
- Arithmetic, required-field, and duplicate validation
- Category inference and structured CSV / JSON exports
- A self-contained review dashboard, with optional LLM extraction

**Sample results:** 10 fictional invoices → 8 validated, 1 flagged for a tax/total mismatch, and 1 duplicate submission.

[Read the invoice extractor README](ai-doc-extractor-workflow/README.md)

## Repository layout

```text
.
├── price-monitor-pipeline/       # Competitor price and stock monitoring demo
├── ai-doc-extractor-workflow/    # Invoice extraction and validation demo
├── previews/                     # Portfolio preview images
├── PORTFOLIO_COPY.md             # Upwork and Fiverr listing copy
└── README.md
```

| Path | Description |
| --- | --- |
| [`price-monitor-pipeline/`](price-monitor-pipeline/README.md) | Parses saved product pages, cleans listings, and writes CSV and Excel reports |
| [`ai-doc-extractor-workflow/`](ai-doc-extractor-workflow/README.md) | Extracts and validates invoice data, then builds a review dashboard |
| [`previews/demo1-price-monitor.png`](previews/demo1-price-monitor.png) | Preview image for the price monitor demo |
| [`previews/demo2-doc-extractor.png`](previews/demo2-doc-extractor.png) | Preview image for the invoice extraction demo |
| [`PORTFOLIO_COPY.md`](PORTFOLIO_COPY.md) | Ready-to-paste portfolio titles, summaries, and deliverables |

## Quick start

Both demos require Python 3.10 or later and run offline by default. No API key is needed unless you enable the optional LLM adapter in the invoice workflow.

```bash
# Price monitor
cd price-monitor-pipeline
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python monitor.py
python -m unittest -v

# Invoice extractor (in a new shell)
cd ai-doc-extractor-workflow
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python extract.py
python -m unittest -v
```

Each project README includes Windows setup steps, command-line options, expected outputs, and notes on adapting the demo to other inputs.

## Skills covered

- Python automation and command-line pipelines
- Web scraping from saved HTML product pages
- Data cleaning, normalization, and deduplication
- Spreadsheet and structured-data reporting (CSV, JSON, Excel)
- Document extraction, validation, and review dashboards
- Optional LLM-assisted extraction with deterministic fallbacks

## Notes

- Sample inputs live in each project's `sample_data/` directory and are safe to commit.
- Generated reports live in each project's `output/` directory so reviewers can inspect results without running the code first.
- Preview images can be regenerated with Pillow by running `python previews/render_previews.py` after both demos have produced their outputs.
