# Automated Invoice & Document Extraction Workflow

A Python portfolio demo that extracts structured invoice data from text, Markdown, and HTML documents, validates the results, and generates CSV, JSON, and an interactive HTML dashboard.

> **Sample Demo Dataset:** The 10 included invoices are fictional. One invoice intentionally contains incorrect tax and total amounts, and another is a duplicate submission in a different format.

The default workflow is deterministic and runs completely offline. No API key is required.

## Setup

Requires Python 3.10 or later.

macOS / Linux:

```bash
cd ai-doc-extractor-workflow
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows (PowerShell):

```powershell
cd ai-doc-extractor-workflow
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Usage

```bash
python extract.py
```

Open `output/invoice_dashboard.html` in any modern browser. The dashboard is self-contained and requires no internet connection. You can search invoices, filter by status, and select an invoice number to expand its line items.

Process your own documents:

```bash
python extract.py --input path/to/documents --output path/to/output
```

Use `--strict` to return exit code 2 when any document needs review. By default, validation anomalies are reported while the command exits successfully. Extraction failures return exit code 1.

Run the tests:

```bash
python -m unittest -v
```

To regenerate the original samples, run `python generate_samples.py`.

## Optional LLM extraction

Enable the included adapter for an OpenAI-compatible chat-completions API:

```bash
export LLM_API_KEY="your-api-key"
export LLM_MODEL="your-model-name"
# Optional; defaults to https://api.openai.com/v1
export LLM_BASE_URL="https://api.openai.com/v1"

python extract.py --mode llm
```

On Windows PowerShell, set environment variables with `$env:LLM_API_KEY = "your-api-key"` and `$env:LLM_MODEL = "your-model-name"`.

LLM mode sends document contents to the configured provider. Both extraction backends pass through the same validation checks. Add `--fallback` to use the offline parser if an API request fails; fallback results are flagged for review.

To connect another provider, implement the `Extractor` protocol in `extract.py`: provide a `name` attribute and an `extract(text)` method that returns a dictionary, then pass the implementation to `run()`.

## Architecture

```text
TXT / Markdown / HTML documents
              |
              v
     Convert to common text
              |
       +------+-------+
       |              |
       v              v
 Offline parser   Optional LLM adapter
       |              |
       +------+-------+
              |
              v
 Normalize fields and infer missing categories
              |
              v
 Arithmetic, required-field, and duplicate checks
              |
              v
 CSV + JSON + HTML dashboard
```

| File | Purpose |
| --- | --- |
| `extract.py` | Extraction backends, normalization, validation, aggregation, and CLI |
| `dashboard.py` | Self-contained HTML dashboard renderer |
| `generate_samples.py` | Reproducible synthetic invoice generator |
| `test_extract.py` | Regression tests, including a mocked LLM adapter |
| `sample_data/` | 10 fictional invoices across three formats |

## Validation rules

- Required fields: invoice ID, vendor, date, currency, subtotal, tax, and total.
- Dates must be valid; supported formats include ISO dates and written English dates.
- Each line item must have a positive quantity, and quantity × unit price must equal its amount.
- The sum of line items must equal the subtotal.
- If a tax rate is provided, subtotal × tax rate must equal the stated tax.
- Subtotal plus stated tax must equal the total.
- Duplicate invoices are identified by normalized vendor and invoice ID. A different invoice ID with the same vendor, date, total, and line items is flagged as a possible duplicate.
- Monetary calculations use `Decimal`, with a tolerance of 0.01 for rounding differences.

Original extracted amounts are preserved rather than silently corrected. Financial summaries exclude confirmed duplicate submissions and keep different currencies separate. Flagged, non-duplicate invoices remain in reported totals and are also shown separately as amounts under review.

## Outputs

- `output/extracted_invoices.csv` — one row per document, with line items stored as JSON in a single column.
- `output/extracted_invoices.json` — summary and complete structured records, including validation issues and source filenames. Monetary values are decimal strings to preserve precision.
- `output/invoice_dashboard.html` — interactive summary dashboard.

## Expected demo results

| Status | Documents |
| --- | ---: |
| Validated | 8 |
| Needs review | 1 |
| Duplicate | 1 |
| **Total** | **10** |

Invoice **BR-3091** from BrightSpark Media contains the intentional arithmetic anomaly. The final document resubmits **CL-2026-1201** and is detected as a duplicate.

## Input format and limitations

The offline parser recognizes labeled fields such as `Invoice Number:`, `Supplier:`, and `Issue Date:`, plus four-column line-item tables (description, quantity, unit price, amount). HTML definition lists and tables are also supported. See the files in `sample_data/` for examples.

Categories are taken from the document when present; otherwise, keyword rules infer them from line items. Extend `DeterministicParser.aliases` or `CATEGORY_KEYWORDS` to support additional labels and categories.

The bundled demo supports text-based documents only. Scanned images and PDFs would require an additional OCR or PDF text-extraction step. Discounts, shipping charges, and multiple tax lines are not modeled in this demo.
