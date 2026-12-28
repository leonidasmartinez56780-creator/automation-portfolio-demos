# Ready-to-Paste Portfolio Copy

Both projects below are independent portfolio demonstrations built with fictional sample data. Keep this framing when publishing them.

---

## 1. Competitor Price & Stock Monitor

**Image:** `previews/demo1-price-monitor.png`

### Upwork Portfolio

**Project Title**

Python Competitor Price & Stock Monitoring Pipeline

**Short Summary**

A portfolio demo that cleans and compares multi-currency product listings, removes duplicates, and generates an automated Excel report highlighting price and stock changes.

**Challenge**

Product data from different stores can arrive in inconsistent HTML layouts, with different currency formats, SKU conventions, and duplicate listings. This demo uses sample data from three fictional stores to show how those listings can be turned into one consistent daily comparison.

**Solution**

I built a Python pipeline that parses three types of saved HTML product pages, normalizes prices and SKUs, converts currencies using configurable exchange rates, and deduplicates listings by store and SKU. It compares the cleaned data with the previous day's snapshot to identify price drops, price increases, stock changes, and new or missing listings.

**Deliverables**

- Runnable Python project with synthetic sample data, tests, and documentation
- Cleaned CSV containing 41 unique listings from 48 extracted sample listings
- Five-sheet formatted Excel workbook with summary KPIs, highlighted changes, full catalog, best available prices, and a data quality audit

**Tech Stack**

Python, BeautifulSoup, openpyxl, HTML, CSV, Excel, Decimal

### Fiverr Gallery Description

**Project Title**

Automated Competitor Price & Stock Report

**Short Summary**

See how scattered product listings become one clean, easy-to-review pricing report.

**Challenge**

Different stores present prices, currencies, product codes, and availability in different ways, making manual comparisons repetitive and error-prone.

**Solution**

This portfolio demo uses sample data to parse product pages, standardize prices and SKUs, remove duplicates, and compare current listings with a previous snapshot.

**Deliverables**

A cleaned CSV, a formatted multi-sheet Excel report with highlighted price and stock changes, and documented Python code that can be adapted to other product page layouts.

**Tech Stack**

Python · BeautifulSoup · openpyxl · Excel · CSV

---

## 2. Automated Invoice & Document Extraction Workflow

**Image:** `previews/demo2-doc-extractor.png`

### Upwork Portfolio

**Project Title**

Automated Invoice Extraction & Validation Dashboard

**Short Summary**

A portfolio demo that extracts structured data from invoices, checks for calculation errors and duplicates, and presents the results in an interactive dashboard.

**Challenge**

Invoices often arrive in different formats and use different labels and date conventions. Manually transferring their contents into a spreadsheet makes it easy to miss incorrect amounts or enter the same invoice twice.

**Solution**

I built a Python workflow that reads text, Markdown, and HTML invoices and extracts invoice details, categories, amounts, and line items. The default parser works offline, and an optional LLM adapter can be enabled for AI-assisted extraction. Both methods use the same validation rules. The 10-document sample set includes an intentional tax and total mismatch and a duplicate submission to demonstrate these checks.

**Deliverables**

- Runnable Python project with 10 synthetic invoices, tests, and documentation
- Structured CSV and JSON exports with validation details
- Self-contained HTML dashboard showing spending by category, invoice statuses, line items, and flagged anomalies

**Tech Stack**

Python, BeautifulSoup, HTML, CSS, JavaScript, CSV, JSON, optional LLM API integration

### Fiverr Gallery Description

**Project Title**

Invoice Data Extraction & Validation Workflow

**Short Summary**

Turn invoices in different formats into structured data and a clear review dashboard.

**Challenge**

Collecting invoice information by hand takes time, and calculation errors or duplicate invoices can go unnoticed.

**Solution**

This portfolio demo processes 10 fictional invoices, extracts their key fields and line items, categorizes expenses, and flags mismatched amounts and duplicates. It runs offline by default and includes an optional AI extraction adapter.

**Deliverables**

CSV and JSON data exports, an interactive HTML dashboard, and documented Python code.

**Tech Stack**

Python · BeautifulSoup · HTML/CSS/JavaScript · CSV/JSON · Optional LLM API
