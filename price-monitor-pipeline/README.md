# Competitor Price & Stock Monitor

A Python portfolio demo that turns saved product pages from multiple stores into a cleaned CSV and a formatted Excel report. It normalizes mixed currencies and SKUs, removes duplicate listings, and flags price drops, price increases, and stock changes.

> **Sample Demo Dataset:** All included stores, products, prices, and exchange rates are fictional or illustrative. The demo runs entirely offline on saved HTML files; it does not crawl live websites.

## Setup

Requires Python 3.10 or later.

macOS / Linux:

```bash
cd price-monitor-pipeline
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows (PowerShell):

```powershell
cd price-monitor-pipeline
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Usage

```bash
python monitor.py
```

Default paths are relative to the script, so the command also works when launched from another directory. Use custom inputs with:

```bash
python monitor.py --pages path/to/pages --previous path/to/previous_snapshot.csv --rates path/to/exchange_rates.json --output path/to/output
```

Run the tests:

```bash
python -m unittest -v
```

To recreate the original synthetic inputs, run `python generate_samples.py`. This overwrites the bundled sample files.

## Expected demo results

| Metric | Result |
| --- | ---: |
| HTML pages | 6 |
| Listings extracted | 48 |
| Unique valid listings | 41 |
| Duplicates removed | 6 |
| Invalid listings quarantined | 1 |
| Price drops | 9 |
| Price increases | 6 |
| Newly out of stock | 5 |
| Back in stock | 2 |
| New listings | 2 |
| Previously seen listings no longer present | 1 |

The rejected listing is intentional: one sample product says "Call for price". The pipeline logs a warning and records it in the Data Quality sheet.

## Outputs

- `output/cleaned_prices.csv` — one row per store and normalized SKU, including original and converted prices, changes, and alerts. `change_pct` is stored as a fraction (for example, `-0.12` means −12%).
- `output/competitor_price_report.xlsx` — formatted workbook:
  - **Summary:** KPIs, comparison by store, chart, and processing statistics.
  - **Changes & Alerts:** highlighted price and stock changes, plus new listings.
  - **Full Catalog:** all cleaned listings, with filters and frozen panes.
  - **Best Available Prices:** lowest USD price among in-stock offers for each SKU.
  - **Data Quality:** duplicates, rejected listings, and missing listings.
- `output/current_snapshot.csv` — current data in the same format as the previous snapshot. Copy this file to a separate location and pass it as `--previous` on the next run.

## Architecture

```text
Saved HTML pages
      |
      v
Layout-specific parsing (BeautifulSoup)
      |
      v
Normalization and validation ----> Data Quality audit
      |
      v
Deduplication by (store, SKU)
      |
      +---- Previous snapshot CSV
      |
      v
Price and stock comparison
      |
      v
CSV + Excel workbook + current snapshot
```

| File | Purpose |
| --- | --- |
| `monitor.py` | Parsing, normalization, comparison, reporting, and command-line interface |
| `generate_samples.py` | Reproducible generator for the synthetic sample data |
| `test_monitor.py` | Unit and end-to-end regression tests |
| `sample_data/pages/` | Six HTML pages using three different store layouts |
| `sample_data/previous_snapshot.csv` | Prior-day snapshot dated 2026-12-27 |
| `sample_data/exchange_rates.json` | Fixed illustrative conversion rates to USD |

## Processing rules

- **Prices:** Supports USD, EUR, and GBP, including US-style `$1,299.00` and European `1.299,00 €`. Calculations use Python's `Decimal` type. A bare `$` is interpreted as USD.
- **SKUs:** Uppercases values, removes an optional `SKU:` prefix, and standardizes separators.
- **Duplicates:** The first valid listing in filename order is retained for each store and SKU. The same SKU at different stores remains separate. Conflicting duplicates are logged.
- **Price changes:** Compared in the original currency. If a listing changes currency, converted USD values are compared instead. Both snapshots use the same exchange rates.
- **Stock:** Distinguishes newly out-of-stock products from products that were already unavailable, and also detects restocks.
- **Export safety:** Text is written to Excel as literal values, and potentially unsafe CSV text is escaped to reduce spreadsheet formula injection.

## Adapting to another website

1. Save the website's HTML pages locally, or collect them through a permitted API or a separate downloader that respects the site's terms and rate limits.
2. Add `store`, `currency`, and `snapshot-date` metadata to each page, following the bundled examples.
3. Add the site's CSS selectors to `LAYOUTS` in `monitor.py`.
4. Update the exchange rates as needed.

For recurring reports, schedule the command with cron, Windows Task Scheduler, or another job runner, rotating snapshots between runs.
