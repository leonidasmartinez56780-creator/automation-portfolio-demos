#!/usr/bin/env python3
"""Competitor Price & Stock Monitor.

Pipeline: read saved HTML pages -> parse store layouts -> normalize fields ->
deduplicate -> compare with a previous snapshot -> export CSV and Excel.
The default run is fully offline and uses only the bundled synthetic samples.
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import re
import sys
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

from bs4 import BeautifulSoup
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.filters import AutoFilter
from openpyxl.worksheet.table import Table, TableStyleInfo

BASE_DIR = Path(__file__).resolve().parent
LOG = logging.getLogger("price_monitor")

# Each store layout maps normalized fields to CSS selectors. Add a layout here
# to support another saved website without changing the rest of the pipeline.
LAYOUTS = [
    {"name": "product cards", "item": "article.product", "sku_attr": "data-sku",
     "product_name": ".product-name", "category": ".category",
     "price": ".price", "stock": ".availability"},
    {"name": "catalog list", "item": "li.catalog-item", "sku": ".article-no",
     "product_name": ".title", "category": ".group",
     "price": ".amount", "stock": ".stock"},
    {"name": "listing table", "item": "tr.listing", "sku": ".code",
     "product_name": ".name", "category": ".department",
     "price": ".cost", "stock": ".state"},
]

CURRENCY_TOKENS = {
    "USD": "USD", "US$": "USD", "$": "USD",
    "EUR": "EUR", "€": "EUR", "GBP": "GBP", "£": "GBP",
}
STOCK_VALUES = {
    "in stock": "in_stock", "in_stock": "in_stock", "available": "in_stock",
    "verfügbar": "in_stock", "low stock": "in_stock",
    "out of stock": "out_of_stock", "out_of_stock": "out_of_stock",
    "sold out": "out_of_stock", "ausverkauft": "out_of_stock",
    "unavailable": "out_of_stock",
}

FIELDS = [
    "snapshot_date", "store", "sku", "product_name", "category", "currency",
    "price", "price_usd", "previous_price", "previous_price_usd",
    "change_usd", "change_pct", "price_status", "stock_status",
    "previous_stock_status", "stock_change", "alerts", "source_file",
]


def clean_text(value: str) -> str:
    """Collapse whitespace, including non-breaking spaces."""
    return " ".join(str(value).split())


def money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def normalize_sku(raw: str) -> str:
    """Normalize variants such as 'SKU: ho_1001' and 'ho 1001' to 'HO-1001'."""
    value = clean_text(raw).upper()
    value = re.sub(r"^SKU\s*[:#-]?\s*", "", value)
    value = re.sub(r"[\s_\-]+", "-", value).strip("-")
    if not re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*", value):
        raise ValueError(f"Invalid SKU: {raw!r}")
    return value


def parse_price(raw: str, default_currency: str = "") -> tuple[Decimal, str]:
    """Parse US and European price formats into a Decimal and ISO currency.

    Examples: '$1,299.00', '1.299,00 €', 'EUR 89,50', 'GBP 45.00'.
    A lone comma followed by three digits is treated as a thousands separator;
    otherwise a lone comma is treated as a decimal separator.
    """
    text = clean_text(raw).upper()
    match = re.fullmatch(
        r"(US$|USD|EUR|GBP|[$€£])?\s*([0-9][0-9.,]*)\s*(US$|USD|EUR|GBP|[$€£])?",
        text,
    )
    if not match:
        raise ValueError(f"Invalid price: {raw!r}")
    prefix, number, suffix = match.groups()
    tokens = {CURRENCY_TOKENS[t] for t in (prefix, suffix) if t}
    if len(tokens) > 1:
        raise ValueError(f"Conflicting currencies: {raw!r}")
    currency = next(iter(tokens), default_currency.upper())
    if currency not in {"USD", "EUR", "GBP"}:
        raise ValueError(f"Unsupported or missing currency: {raw!r}")

    if "." in number and "," in number:
        decimal_sep = "." if number.rfind(".") > number.rfind(",") else ","
        group_sep = "," if decimal_sep == "." else "."
        pattern = rf"\d{{1,3}}(?:{re.escape(group_sep)}\d{{3}})+{re.escape(decimal_sep)}\d{{1,2}}"
        if not re.fullmatch(pattern, number):
            raise ValueError(f"Invalid price separators: {raw!r}")
        number = number.replace(group_sep, "").replace(decimal_sep, ".")
    elif "," in number:
        if re.fullmatch(r"\d{1,3}(?:,\d{3})+", number):
            number = number.replace(",", "")
        elif re.fullmatch(r"\d+,\d{1,2}", number):
            number = number.replace(",", ".")
        else:
            raise ValueError(f"Invalid price separators: {raw!r}")
    elif "." in number:
        if re.fullmatch(r"\d{1,3}(?:\.\d{3}){2,}", number):
            number = number.replace(".", "")
        elif currency == "EUR" and re.fullmatch(r"\d{1,3}\.\d{3}", number):
            number = number.replace(".", "")
        elif not re.fullmatch(r"\d+\.\d{1,2}", number):
            raise ValueError(f"Invalid price separators: {raw!r}")
    try:
        price = money(Decimal(number))
    except InvalidOperation as exc:
        raise ValueError(f"Invalid price: {raw!r}") from exc
    if price <= 0:
        raise ValueError(f"Price must be positive: {raw!r}")
    return price, currency


def normalize_stock(raw: str) -> str:
    value = clean_text(raw).lower()
    if value not in STOCK_VALUES:
        raise ValueError(f"Unknown stock status: {raw!r}")
    return STOCK_VALUES[value]


def load_rates(path: Path) -> dict[str, Decimal]:
    data = json.loads(path.read_text(encoding="utf-8"))
    rates = {k.upper(): Decimal(str(v)) for k, v in data["usd_per_unit"].items()}
    if any(not v.is_finite() or v <= 0 for v in rates.values()):
        raise ValueError("Exchange rates must be positive finite numbers.")
    if rates.get("USD") != Decimal("1"):
        raise ValueError("The USD exchange rate must be 1.")
    return rates


def read_pages(folder: Path, rates: dict[str, Decimal]):
    """Extract and normalize listings; quarantine invalid rows for review."""
    paths = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in {".html", ".htm"})
    if not paths:
        raise ValueError(f"No HTML pages found in {folder}")
    records, rejected = [], []
    total = 0
    sample = True
    for path in paths:
        soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")

        def meta(name: str) -> str:
            tag = soup.find("meta", attrs={"name": name})
            return clean_text(tag.get("content", "")) if tag else ""

        store, default_currency, snapshot = meta("store"), meta("currency"), meta("snapshot-date")
        if not store or not snapshot:
            raise ValueError(f"{path.name}: missing store or snapshot-date metadata.")
        date.fromisoformat(snapshot)
        sample = sample and meta("dataset") == "SAMPLE DEMO DATASET"
        found = 0
        for layout in LAYOUTS:
            for index, item in enumerate(soup.select(layout["item"]), start=1):
                found += 1
                total += 1
                try:
                    def field(name: str) -> str:
                        selector = layout.get(name)
                        node = item.select_one(selector) if selector else None
                        if node is None:
                            raise ValueError(f"Missing field: {name}")
                        value = clean_text(node.get_text(" ", strip=True))
                        if not value:
                            raise ValueError(f"Empty field: {name}")
                        return value

                    sku = item.get(layout["sku_attr"], "") if "sku_attr" in layout else field("sku")
                    price, currency = parse_price(field("price"), default_currency)
                    if currency not in rates:
                        raise ValueError(f"No exchange rate for {currency}")
                    records.append({
                        "snapshot_date": snapshot, "store": store,
                        "sku": normalize_sku(sku), "product_name": field("product_name"),
                        "category": field("category"), "currency": currency,
                        "price": price, "price_usd": money(price * rates[currency]),
                        "stock_status": normalize_stock(field("stock")),
                        "source_file": path.name,
                    })
                except ValueError as exc:
                    rejected.append({"source_file": path.name, "listing": index,
                                     "reason": str(exc), "content": clean_text(item.get_text(" ", strip=True))})
                    LOG.warning("%s listing %s rejected: %s", path.name, index, exc)
        if not found:
            raise ValueError(f"{path.name}: no supported product listings found.")
    if len({r["snapshot_date"] for r in records}) > 1:
        raise ValueError("Current pages contain multiple snapshot dates.")
    return records, rejected, total, len(paths), sample


def deduplicate(records: list[dict]):
    """Keep the first valid listing per (store, SKU) and audit later duplicates."""
    unique, duplicates = {}, []
    for record in records:
        key = (record["store"], record["sku"])
        if key not in unique:
            unique[key] = record
            continue
        kept = unique[key]
        conflict = any(kept[f] != record[f] for f in ("price", "currency", "stock_status"))
        duplicates.append({
            "store": key[0], "sku": key[1], "kept_source": kept["source_file"],
            "removed_source": record["source_file"],
            "type": "Conflicting duplicate" if conflict else "Exact duplicate",
            "kept_price": f'{kept["currency"]} {kept["price"]:.2f}',
            "removed_price": f'{record["currency"]} {record["price"]:.2f}',
        })
        if conflict:
            LOG.warning("Conflicting duplicate for %s / %s; kept first listing.", *key)
    return list(unique.values()), duplicates


def load_previous(path: Path) -> dict:
    previous = {}
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        required = {"snapshot_date", "store", "sku", "product_name", "category",
                    "currency", "price", "stock_status"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"Previous snapshot is missing columns: {sorted(required - set(reader.fieldnames or []))}")
        for row in reader:
            date.fromisoformat(row["snapshot_date"])
            sku = normalize_sku(row["sku"])
            price = Decimal(row["price"])
            if not price.is_finite() or price <= 0:
                raise ValueError(f"Invalid previous price for {sku}")
            row.update(sku=sku, price=money(price), currency=row["currency"].upper(),
                       stock_status=normalize_stock(row["stock_status"]))
            key = (clean_text(row["store"]), sku)
            if key in previous:
                raise ValueError(f"Duplicate key in previous snapshot: {key}")
            previous[key] = row
    return previous


def compare(records: list[dict], previous: dict, rates: dict[str, Decimal]):
    """Compare listings by store and SKU, using original-currency price changes."""
    results = []
    for record in records:
        row = dict(record)
        old = previous.get((row["store"], row["sku"]))
        alerts = []
        row.update(previous_price=None, previous_price_usd=None, change_usd=None,
                   change_pct=None, previous_stock_status="", stock_change="")
        if old is None:
            row["price_status"] = "New listing"
            alerts.append("New listing")
        else:
            if old["snapshot_date"] > row["snapshot_date"]:
                raise ValueError("Previous snapshot is newer than the current pages.")
            if old["currency"] not in rates:
                raise ValueError(f'No exchange rate for {old["currency"]}')
            # Both days use the same configured rates, isolating actual price changes.
            row["previous_price"] = old["price"]
            row["previous_price_usd"] = money(old["price"] * rates[old["currency"]])
            row["previous_stock_status"] = old["stock_status"]
            if old["currency"] == row["currency"]:
                delta = row["price"] - old["price"]
                pct = delta / old["price"]
            else:
                delta = row["price_usd"] - row["previous_price_usd"]
                pct = delta / row["previous_price_usd"]
                alerts.append("Currency changed")
            row["change_usd"] = row["price_usd"] - row["previous_price_usd"]
            row["change_pct"] = pct.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
            row["price_status"] = "Price drop" if delta < 0 else "Price increase" if delta > 0 else "Unchanged"
            if delta:
                alerts.append(row["price_status"])
            if old["stock_status"] == "in_stock" and row["stock_status"] == "out_of_stock":
                row["stock_change"] = "Newly out of stock"
            elif old["stock_status"] == "out_of_stock" and row["stock_status"] == "in_stock":
                row["stock_change"] = "Back in stock"
            if row["stock_change"]:
                alerts.append(row["stock_change"])
        row["alerts"] = "; ".join(alerts)
        results.append(row)
    current_keys = {(r["store"], r["sku"]) for r in records}
    removed = [dict(v) for k, v in previous.items() if k not in current_keys]
    results.sort(key=lambda r: (r["sku"], r["store"]))
    return results, removed


def safe_csv(value):
    """Prevent spreadsheet applications from interpreting text as formulas."""
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return "" if value is None else value


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: safe_csv(row.get(k)) for k in fields})


NAVY = "102A43"
BLUE = "176B87"
TEAL = "0F766E"
LIGHT = "F1F5F9"
GREEN = "DCFCE7"
RED = "FEE2E2"
AMBER = "FEF3C7"

# (field, header, width, number format)
CATALOG_COLUMNS = [
    ("store", "Store", 23, None), ("sku", "SKU", 13, None),
    ("product_name", "Product", 33, None), ("category", "Category", 17, None),
    ("currency", "Currency", 11, None), ("price", "Current Price", 15, "#,##0.00"),
    ("previous_price", "Previous Price", 16, "#,##0.00"),
    ("price_usd", "Current USD", 15, '"$"#,##0.00'),
    ("previous_price_usd", "Previous USD", 15, '"$"#,##0.00'),
    ("change_usd", "Change USD", 15, '+$#,##0.00;-$#,##0.00;$0.00'),
    ("change_pct", "Change %", 13, "+0.0%;-0.0%;0.0%"),
    ("price_status", "Price Status", 17, None),
    ("stock_status", "Stock Status", 17, None),
    ("stock_change", "Stock Change", 22, None),
    ("alerts", "Alerts", 40, None), ("source_file", "Source File", 25, None),
    ("snapshot_date", "Snapshot Date", 16, None),
]


def put(ws, row: int, col: int, value):
    """Write a cell; force user-provided strings to remain literal text."""
    if isinstance(value, Decimal):
        value = float(value)
    cell = ws.cell(row=row, column=col, value=value)
    if isinstance(value, str):
        cell.data_type = "s"
    return cell


def setup_sheet(ws, title: str, subtitle: str, columns: int) -> None:
    ws.sheet_view.showGridLines = False
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=columns)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=columns)
    put(ws, 1, 1, title)
    put(ws, 2, 1, subtitle)
    for r, color, size in ((1, NAVY, 18), (2, BLUE, 10)):
        for c in range(1, columns + 1):
            cell = ws.cell(r, c)
            cell.fill = PatternFill("solid", fgColor=color)
            cell.font = Font(name="Calibri", size=size, bold=(r == 1), color="FFFFFF")
            cell.alignment = Alignment(vertical="center", indent=1)
        ws.row_dimensions[r].height = 36 if r == 1 else 23
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = "$1:$4"


def write_table(ws, columns, rows, start=4, table_name=None) -> int:
    for c, (_, header, width, _) in enumerate(columns, 1):
        cell = put(ws, start, c, header)
        cell.fill = PatternFill("solid", fgColor="243B53")
        cell.font = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(c)].width = width
    ws.row_dimensions[start].height = 30
    for offset, row in enumerate(rows, 1):
        r = start + offset
        ws.row_dimensions[r].height = 23
        for c, (key, _, _, fmt) in enumerate(columns, 1):
            value = row.get(key)
            if key in {"stock_status", "previous_stock_status"} and value:
                value = value.replace("_", " ").capitalize()
            cell = put(ws, r, c, value)
            cell.font = Font(name="Calibri", size=11, color="243B53")
            cell.alignment = Alignment(vertical="center", horizontal="center" if fmt else "left",
                                       indent=0 if fmt else 1)
            cell.border = Border(bottom=Side(style="thin", color="E2E8F0"))
            if offset % 2 == 0:
                cell.fill = PatternFill("solid", fgColor="F8FAFC")
            if fmt:
                cell.number_format = fmt
    end = start + len(rows)
    if rows:
        if table_name:
            table = Table(displayName=table_name,
                          ref=f"A{start}:{get_column_letter(len(columns))}{end}")
            table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=False)
            ws.add_table(table)
        else:
            ws.auto_filter.ref = f"A{start}:{get_column_letter(len(columns))}{end}"
    return end


def highlight(ws, columns, rows, start=4) -> None:
    if not rows:
        return
    end = start + len(rows)
    for c, (key, *_) in enumerate(columns, 1):
        letter = get_column_letter(c)
        area = f"{letter}{start + 1}:{letter}{end}"
        rules = []
        if key in {"change_usd", "change_pct"}:
            rules = [
                CellIsRule(operator="lessThan", formula=["0"], fill=PatternFill("solid", fgColor=GREEN),
                           font=Font(color="166534", bold=True)),
                CellIsRule(operator="greaterThan", formula=["0"], fill=PatternFill("solid", fgColor=AMBER),
                           font=Font(color="92400E", bold=True)),
            ]
        else:
            mapping = {
                "price_status": [("Price drop", GREEN, "166534"), ("Price increase", AMBER, "92400E"),
                                 ("New listing", "DBEAFE", "1D4ED8")],
                "stock_status": [("Out of stock", RED, "991B1B")],
                "stock_change": [("Newly out of stock", RED, "991B1B"), ("Back in stock", GREEN, "166534")],
            }.get(key, [])
            for text, bg, fg in mapping:
                rules.append(FormulaRule(formula=[f'{letter}{start + 1}="{text}"'],
                                         fill=PatternFill("solid", fgColor=bg),
                                         font=Font(color=fg, bold=True)))
        for rule in rules:
            ws.conditional_formatting.add(area, rule)


def write_workbook(path: Path, result: dict) -> None:
    rows, stats = result["rows"], result["stats"]
    label = "SAMPLE DEMO DATASET — Fictional stores and illustrative exchange rates" if result["sample"] else "Price monitoring report"
    subtitle = f'{label} | Previous: {stats["previous_date"]} | Current: {stats["current_date"]}'
    wb = Workbook()
    summary = wb.active
    summary.title = "Summary"
    setup_sheet(summary, "Competitor Price & Stock Monitor", subtitle, 8)
    summary.sheet_properties.tabColor = NAVY

    kpis = [
        ("Unique listings", stats["unique_listings"]),
        ("Price drops", stats["price_drops"]),
        ("Price increases", stats["price_increases"]),
        ("Newly out of stock", stats["newly_out_of_stock"]),
    ]
    for i, (name, value) in enumerate(kpis):
        c = 1 + i * 2
        for r in (4, 5):
            summary.merge_cells(start_row=r, start_column=c, end_row=r, end_column=c + 1)
            for cc in (c, c + 1):
                summary.cell(r, cc).fill = PatternFill("solid", fgColor=LIGHT)
        put(summary, 4, c, name).font = Font(name="Calibri", size=11, color="486581")
        put(summary, 5, c, value).font = Font(name="Calibri", size=26, bold=True, color=NAVY)
        for r in (4, 5):
            summary.cell(r, c).alignment = Alignment(horizontal="center", vertical="center")
    summary.row_dimensions[4].height = 24
    summary.row_dimensions[5].height = 43

    store_rows = []
    for store in sorted({r["store"] for r in rows}):
        group = [r for r in rows if r["store"] == store]
        store_rows.append({
            "store": store, "listings": len(group),
            "average": money(sum((r["price_usd"] for r in group), Decimal(0)) / len(group)),
            "drops": sum(r["price_status"] == "Price drop" for r in group),
            "increases": sum(r["price_status"] == "Price increase" for r in group),
            "out": sum(r["stock_status"] == "out_of_stock" for r in group),
            "new_out": sum(r["stock_change"] == "Newly out of stock" for r in group),
            "new": sum(r["price_status"] == "New listing" for r in group),
        })
    store_cols = [
        ("store", "Store", 25, None), ("listings", "Listings", 15, "0"),
        ("average", "Average USD", 17, '"$"#,##0.00'), ("drops", "Price Drops", 15, "0"),
        ("increases", "Price Increases", 17, "0"), ("out", "Out of Stock", 15, "0"),
        ("new_out", "Newly Out of Stock", 19, "0"), ("new", "New Listings", 15, "0"),
    ]
    put(summary, 7, 1, "Performance by competitor").font = Font(name="Calibri", size=14, bold=True, color=NAVY)
    end = write_table(summary, store_cols, store_rows, start=8)
    summary.auto_filter = AutoFilter()

    quality_start = end + 2
    put(summary, quality_start, 1, "Data quality & processing").font = Font(name="Calibri", size=14, bold=True, color=NAVY)
    quality = [
        ("HTML pages processed", stats["pages"]),
        ("Listings extracted", stats["extracted"]),
        ("Duplicates removed", stats["duplicates"]),
        ("Conflicting duplicates", stats["conflicting_duplicates"]),
        ("Invalid listings quarantined", stats["rejected"]),
        ("Back in stock", stats["back_in_stock"]),
        ("New listings", stats["new_listings"]),
        ("Listings no longer present", stats["removed_listings"]),
    ]
    for i, (name, value) in enumerate(quality, quality_start + 1):
        summary.merge_cells(start_row=i, start_column=1, end_row=i, end_column=2)
        put(summary, i, 1, name).font = Font(name="Calibri", size=11, color="243B53")
        put(summary, i, 3, value).font = Font(name="Calibri", size=11, bold=True, color=NAVY)
        summary.cell(i, 3).alignment = Alignment(horizontal="center")
        summary.row_dimensions[i].height = 22

    if store_rows:
        chart = BarChart()
        chart.type = "col"
        chart.style = 10
        chart.title = "Price and stock changes by store"
        chart.y_axis.title = "Number of listings"
        chart.add_data(Reference(summary, min_col=4, max_col=5, min_row=8, max_row=end), titles_from_data=True)
        chart.add_data(Reference(summary, min_col=7, max_col=7, min_row=8, max_row=end), titles_from_data=True)
        chart.set_categories(Reference(summary, min_col=1, min_row=9, max_row=end))
        for series, color in zip(chart.series, ["0D9488", "F59E0B", "E11D48"]):
            series.graphicalProperties.solidFill = color
            series.graphicalProperties.line.solidFill = color
        chart.height, chart.width = 8.2, 17
        chart.legend.position = "b"
        chart.x_axis.delete = False
        chart.y_axis.delete = False
        summary.add_chart(chart, f"E{quality_start}")

    notes_row = quality_start + max(len(quality), 17) + 2
    rate_text = ", ".join(f"1 {k} = {v} USD" for k, v in result["rates"].items())
    notes = [
        f"Conversion rates: {rate_text}. The same rates are applied to both snapshots.",
        "Price changes compare original-currency prices. Green = price drop or back in stock; amber = price increase; red = out of stock.",
        "Duplicates: the first valid listing per store and SKU is retained. Review the Data Quality sheet for details.",
    ]
    for i, note in enumerate(notes, notes_row):
        summary.merge_cells(start_row=i, start_column=1, end_row=i, end_column=8)
        put(summary, i, 1, note).font = Font(name="Calibri", size=10, italic=True, color="486581")
        summary.row_dimensions[i].height = 21
    summary.freeze_panes = "A3"
    summary.page_setup.fitToHeight = 1
    summary.print_title_rows = None

    changes = [r for r in rows if r["alerts"]]
    changes.sort(key=lambda r: (r["stock_change"] != "Newly out of stock",
                                r["change_pct"] if r["change_pct"] is not None else Decimal(0)))
    for title, data, name, color in [
        ("Changes & Alerts", changes, "ChangesTable", "E11D48"),
        ("Full Catalog", rows, "CatalogTable", TEAL),
    ]:
        ws = wb.create_sheet(title)
        setup_sheet(ws, title, subtitle, len(CATALOG_COLUMNS))
        write_table(ws, CATALOG_COLUMNS, data, table_name=name)
        highlight(ws, CATALOG_COLUMNS, data)
        ws.freeze_panes = "D5"
        ws.sheet_properties.tabColor = color

    # Lowest available offer for each product across competitors.
    best = []
    for sku in sorted({r["sku"] for r in rows}):
        offers = [r for r in rows if r["sku"] == sku]
        available = [r for r in offers if r["stock_status"] == "in_stock"]
        winner = min(available, key=lambda r: r["price_usd"]) if available else None
        best.append({
            "sku": sku, "product_name": offers[0]["product_name"],
            "store": winner["store"] if winner else "No available offer",
            "price_usd": winner["price_usd"] if winner else None,
            "offers": len(offers), "available": len(available),
        })
    ws = wb.create_sheet("Best Available Prices")
    cols = [("sku", "SKU", 14, None), ("product_name", "Product", 35, None),
            ("store", "Lowest-priced available store", 32, None),
            ("price_usd", "Price USD", 16, '"$"#,##0.00'),
            ("offers", "Total Offers", 15, "0"), ("available", "Available Offers", 18, "0")]
    setup_sheet(ws, "Best Available Prices", subtitle, len(cols))
    write_table(ws, cols, best, table_name="BestPricesTable")
    ws.freeze_panes = "A5"

    audit = []
    for d in result["duplicates"]:
        audit.append({"type": d["type"], "source": d["removed_source"],
                      "reference": f'{d["store"]} / {d["sku"]}',
                      "detail": f'Kept {d["kept_price"]} from {d["kept_source"]}; removed {d["removed_price"]}.'})
    for d in result["rejected"]:
        audit.append({"type": "Rejected listing", "source": d["source_file"],
                      "reference": f'Listing {d["listing"]}', "detail": d["reason"]})
    for d in result["removed"]:
        audit.append({"type": "No longer present", "source": "Previous snapshot",
                      "reference": f'{d["store"]} / {d["sku"]}',
                      "detail": f'{d["product_name"]} was present previously but is absent from current valid listings.'})
    ws = wb.create_sheet("Data Quality")
    cols = [("type", "Issue", 24, None), ("source", "Source", 25, None),
            ("reference", "Reference", 34, None), ("detail", "Details", 100, None)]
    setup_sheet(ws, "Data Quality Audit", subtitle, len(cols))
    write_table(ws, cols, audit, table_name="DataQualityTable")
    ws.freeze_panes = "A5"
    wb.active = 0
    wb.save(path)


def run(pages: Path, previous_path: Path, rates_path: Path, output: Path) -> dict:
    rates = load_rates(rates_path)
    records, rejected, total, page_count, sample = read_pages(pages, rates)
    unique, duplicates = deduplicate(records)
    if not unique:
        raise ValueError("No valid product listings were found.")
    previous = load_previous(previous_path)
    rows, removed = compare(unique, previous, rates)
    counts = Counter(r["price_status"] for r in rows)
    stats = {
        "pages": page_count, "extracted": total, "unique_listings": len(rows),
        "duplicates": len(duplicates),
        "conflicting_duplicates": sum(d["type"] == "Conflicting duplicate" for d in duplicates),
        "rejected": len(rejected), "price_drops": counts["Price drop"],
        "price_increases": counts["Price increase"],
        "newly_out_of_stock": sum(r["stock_change"] == "Newly out of stock" for r in rows),
        "out_of_stock": sum(r["stock_status"] == "out_of_stock" for r in rows),
        "back_in_stock": sum(r["stock_change"] == "Back in stock" for r in rows),
        "new_listings": counts["New listing"], "removed_listings": len(removed),
        "previous_date": ", ".join(sorted({r["snapshot_date"] for r in previous.values()})) or "N/A",
        "current_date": rows[0]["snapshot_date"],
    }
    result = dict(rows=rows, stats=stats, duplicates=duplicates, rejected=rejected,
                  removed=removed, rates=rates, sample=sample)
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "cleaned_prices.csv", rows, FIELDS)
    write_workbook(output / "competitor_price_report.xlsx", result)
    # A separate next-day snapshot keeps the bundled baseline unchanged.
    snapshot = [{**r, "dataset": "SAMPLE DEMO DATASET" if sample else ""} for r in rows]
    write_csv(output / "current_snapshot.csv", snapshot,
              ["snapshot_date", "store", "sku", "product_name", "category",
               "currency", "price", "stock_status", "dataset"])
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pages", type=Path, default=BASE_DIR / "sample_data" / "pages",
                        help="Directory containing saved HTML product pages")
    parser.add_argument("--previous", type=Path, default=BASE_DIR / "sample_data" / "previous_snapshot.csv",
                        help="Previous snapshot CSV")
    parser.add_argument("--rates", type=Path, default=BASE_DIR / "sample_data" / "exchange_rates.json",
                        help="JSON file with USD conversion rates")
    parser.add_argument("--output", type=Path, default=BASE_DIR / "output", help="Output directory")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        result = run(args.pages, args.previous, args.rates, args.output)
    except (OSError, ValueError, KeyError, InvalidOperation) as exc:
        LOG.error("%s", exc)
        return 1
    s = result["stats"]
    print(f'Processed {s["pages"]} pages and {s["extracted"]} listings: '
          f'{s["unique_listings"]} unique, {s["duplicates"]} duplicates removed, {s["rejected"]} rejected.')
    print(f'{s["price_drops"]} price drops, {s["price_increases"]} price increases, '
          f'{s["newly_out_of_stock"]} newly out of stock.')
    print(f"Reports written to {args.output.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
