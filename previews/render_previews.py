#!/usr/bin/env python3
"""Render 1600x1000 portfolio thumbnails from actual demo output using Pillow."""
import csv
import json
from collections import Counter
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from openpyxl import load_workbook
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
S = 2
FONT = "/usr/share/fonts/truetype/sand-box/google/Inter/Inter-VariableFont_opsz,wght.ttf"
INK = "#142238"
MUTED = "#627187"
BORDER = "#dfe5ed"
GREEN = ("#dcfce7", "#166534")
RED = ("#fee2e2", "#b91c1c")
AMBER = ("#fef3c7", "#92400e")


@lru_cache(None)
def font(size, weight=400):
    f = ImageFont.truetype(FONT, round(size * S))
    axes = f.get_variation_axes()
    values = []
    for axis in axes:
        name = axis["name"]
        if isinstance(name, bytes):
            name = name.decode()
        values.append(weight if name.lower() == "weight" else min(max(size, axis["minimum"]), axis["maximum"]))
    f.set_variation_by_axes(values)
    return f


def usd(value):
    return "$" + f"{Decimal(str(value)):,.2f}"


class Canvas:
    def __init__(self, start, end, accent, light):
        self.im = Image.new("RGB", (1600 * S, 1000 * S), "#f3f5f8")
        self.d = ImageDraw.Draw(self.im)
        self.accent = accent
        self.light = light
        a = tuple(int(start[i:i+2], 16) for i in (1, 3, 5))
        b = tuple(int(end[i:i+2], 16) for i in (1, 3, 5))
        for x in range(1600 * S):
            t = x / (1600 * S - 1)
            color = tuple(round(a[i] * (1-t) + b[i] * t) for i in range(3))
            self.d.line((x, 0, x, 220 * S), fill=color)

    def rect(self, box, fill="white", radius=14, outline=None, width=1):
        self.d.rounded_rectangle(tuple(round(v*S) for v in box), radius=radius*S,
                                 fill=fill, outline=outline, width=width*S)

    def line(self, xy, fill=BORDER, width=1):
        self.d.line(tuple(round(v*S) for v in xy), fill=fill, width=width*S)

    def width(self, text, size=16, weight=400):
        return self.d.textlength(str(text), font=font(size, weight)) / S

    def text(self, x, y, text, size=16, weight=400, fill=INK, align="left", maxw=None):
        text = str(text)
        w = self.width(text, size, weight)
        if maxw is not None and w > maxw:
            raise ValueError(f"Text too wide ({w:.1f} > {maxw}): {text}")
        left = x - w if align == "right" else x - w/2 if align == "center" else x
        if left < 0 or left + w > 1600 or y < 0 or y + size > 1000:
            raise ValueError(f"Text outside canvas: {text}")
        self.d.text((round(left*S), round(y*S)), text, font=font(size, weight), fill=fill, anchor="lt")

    def badge(self, right, y, text, colors, size=13):
        w = self.width(text, size, 650) + 20
        self.rect((right-w, y, right, y+28), fill=colors[0], radius=7)
        self.text(right-w/2, y+14-size/2, text, size, 650, colors[1], align="center")

    def header(self, number, title, subtitle, steps, kpis):
        self.text(52, 34, f"PORTFOLIO CASE STUDY   /   {number}", 15, 700, self.light)
        self.text(50, 72, title, 57, 750, "white", maxw=1490)
        self.text(52, 153, subtitle, 22, 400, "#e0e9f1", maxw=1490)
        label = "Sample Demo Dataset"
        w = self.width(label, 16, 600) + 48
        self.rect((1548-w, 24, 1548, 64), fill=None, radius=20, outline="#8ba5b5")
        cx = 1548-w+21
        self.d.ellipse(((cx-4)*S, 40*S, (cx+4)*S, 48*S), fill=self.light)
        self.text(cx+13, 36, label, 16, 600, "white")

        gap = 30
        sw = (1504 - 3*gap) / 4
        for i, (name, desc) in enumerate(steps):
            x = 48 + i*(sw+gap)
            self.rect((x, 242, x+sw, 330), outline=BORDER)
            self.rect((x+18, 265, x+60, 307), fill=self.accent, radius=11)
            self.text(x+39, 277, i+1, 18, 700, "white", align="center")
            self.text(x+75, 265, name, 19, 700, maxw=sw-87)
            self.text(x+75, 293, desc, 14, 400, MUTED, maxw=sw-87)
            if i < 3:
                self.text(x+sw+gap/2, 277, "›", 25, 500, "#8b98a9", align="center")

        kw = (1504 - 3*18) / 4
        for i, (label, value, color) in enumerate(kpis):
            x = 48 + i*(kw+18)
            self.rect((x, 350, x+kw, 447), outline=BORDER)
            self.text(x+22, 389, label, 17, 600, MUTED, maxw=220)
            self.text(x+kw-22, 377, value, 42, 750, color, align="right", maxw=110)

    def card(self, x, w, title, desc, tag):
        self.rect((x, 467, x+w, 950), radius=16, outline=BORDER)
        self.text(x+24, 490, title, 24, 700, maxw=w-48)
        self.text(x+24, 525, desc, 14, 400, MUTED, maxw=w-48)
        tw = self.width(tag, 12, 700)+20
        self.rect((x+w-24-tw, 489, x+w-24, 515), fill="#f0f3f7", radius=6)
        self.text(x+w-24-tw/2, 496, tag, 12, 700, MUTED, align="center")

    def bar(self, x, y, w, fraction, color, height=11):
        self.rect((x, y, x+w, y+height), fill="#edf1f5", radius=height/2)
        if fraction > 0:
            self.rect((x, y, x+max(height, w*fraction), y+height), fill=color, radius=height/2)

    def footer(self, left, filename):
        self.text(50, 969, left, 14, 500, MUTED)
        self.text(1550, 969, "Fictional data for portfolio demonstration", 14, 500, MUTED, align="right")
        self.im.resize((1600, 1000), Image.Resampling.LANCZOS).save(HERE / filename, optimize=True)
        print(HERE / filename)


def price_image():
    base = ROOT / "price-monitor-pipeline"
    with (base / "output/cleaned_prices.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    wb = load_workbook(base / "output/competitor_price_report.xlsx", data_only=True)
    ws = wb["Data Quality"]
    audit = Counter(ws.cell(r, 1).value for r in range(5, ws.max_row+1))
    wb.close()
    duplicates = audit["Exact duplicate"] + audit["Conflicting duplicate"]
    drops = sorted((r for r in rows if r["price_status"] == "Price drop"), key=lambda r: float(r["change_pct"]))
    increases = [r for r in rows if r["price_status"] == "Price increase"]
    stock = [r for r in rows if r["stock_change"] == "Newly out of stock"]

    c = Canvas("#0b2538", "#0e6b68", "#0f766e", "#99f6e4")
    c.header("01", "Competitor Price & Stock Monitor",
             "From inconsistent product pages to a clear, actionable pricing report.",
             [("Collect", "Read saved HTML product pages"),
              ("Clean & normalize", "Standardize SKUs and currencies"),
              ("Deduplicate & compare", "Detect price and stock changes"),
              ("Export reports", "CSV and formatted Excel workbook")],
             [("Unique listings", len(rows), INK), ("Price drops", len(drops), "#0f766e"),
              ("Price increases", len(increases), "#b45309"),
              ("Newly out of stock", len(stock), "#dc2626")])

    left, lw = 48, 680
    right, rw = 748, 804
    c.card(left, lw, "Largest price decreases", "Change compared with the previous day's snapshot", "DAILY CHANGE")
    c.card(right, rw, "Price & stock alerts", "Selected changes from the cleaned catalog, converted to USD", "USD")

    maximum = abs(float(drops[0]["change_pct"]))
    for i, r in enumerate(drops[:6]):
        y = 565 + i*62
        pct = float(r["change_pct"])
        c.text(left+24, y, r["product_name"], 16, 600)
        c.text(left+24+c.width(r["product_name"], 16, 600)+10, y+2, r["store"], 13, 400, MUTED)
        c.text(left+lw-24, y, f"{pct*100:.1f}%", 16, 700, "#0f766e", align="right")
        c.bar(left+24, y+27, lw-48, abs(pct)/maximum, "#0f766e", 12)

    x = right+24
    end = right+rw-24
    c.rect((x, 558, end, 594), fill="#f3f5f8", radius=7)
    prev_x, curr_x = right+490, right+615
    c.text(x+12, 570, "PRODUCT", 12, 700, MUTED)
    c.text(prev_x, 570, "PREVIOUS", 12, 700, MUTED, align="right")
    c.text(curr_x, 570, "CURRENT", 12, 700, MUTED, align="right")
    c.text(end-10, 570, "CHANGE", 12, 700, MUTED, align="right")

    selected = increases[:1] + drops[:3] + stock[:2]
    for i, r in enumerate(selected):
        y = 596 + i*57
        c.text(x+12, y+10, r["product_name"], 16, 600, maxw=345)
        c.text(x+12, y+32, f'{r["store"]}  ·  {r["sku"]}', 12, 400, MUTED, maxw=345)
        c.text(prev_x, y+20, usd(r["previous_price_usd"]), 15, 400, MUTED, align="right")
        c.text(curr_x, y+20, usd(r["price_usd"]), 15, 650, align="right")
        if r["stock_change"] == "Newly out of stock":
            c.badge(end-10, y+14, "Out of stock", RED)
        else:
            pct = float(r["change_pct"])*100
            c.badge(end-10, y+14, f"{pct:+.1f}%", GREEN if pct < 0 else AMBER)
        if i < len(selected)-1:
            c.line((x, y+56, end, y+56))
    c.footer(f"Python   ·   BeautifulSoup   ·   openpyxl   ·   {duplicates} duplicate listings removed",
             "demo1-price-monitor.png")


def invoice_image():
    data = json.loads((ROOT / "ai-doc-extractor-workflow/output/extracted_invoices.json").read_text())
    s = data["summary"]
    group = s["by_currency"]["USD"]
    cats = list(group["categories"].items())
    invoices = data["invoices"]
    c = Canvas("#191640", "#4338ca", "#4f46e5", "#d5d8ff")
    c.header("02", "Automated Invoice Extraction",
             "Structured document data with built-in validation and optional AI extraction.",
             [("Read documents", "Text, Markdown, and HTML"),
              ("Extract fields", "Offline parser or optional LLM"),
              ("Validate data", "Check amounts and duplicates"),
              ("Review results", "CSV, JSON, and HTML dashboard")],
             [("Documents processed", s["documents"], "#312e81"),
              ("Validated invoices", s["valid"], "#15803d"),
              ("Needs review", s["flagged"], "#dc2626"),
              ("Duplicates detected", s["duplicates"], "#b45309")])

    left, lw = 48, 610
    right, rw = 678, 874
    c.card(left, lw, "Spend by category", "Stated invoice amounts, excluding duplicate submissions", "USD")
    c.card(right, rw, "Extracted invoices & validation", "Structured records from text, Markdown, and HTML", "SELECTED RECORDS")
    colors = ["#4f46e5", "#6366f1", "#0d9488", "#3b82f6", "#8b5cf6", "#e59b16", "#64748b"]
    maximum = float(cats[0][1]["total"])
    for i, (name, item) in enumerate(cats):
        y = 560 + i*53
        c.text(left+24, y, name, 16, 600)
        c.text(left+lw-24, y, usd(item["total"]), 16, 700, align="right")
        c.bar(left+24, y+24, lw-48, float(item["total"])/maximum, colors[i % len(colors)], 10)

    x, end = right+24, right+rw-24
    c.rect((x, 555, end, 588), fill="#f3f5f8", radius=7)
    c.text(x+12, 565, "INVOICE / VENDOR", 12, 700, MUTED)
    c.text(right+365, 565, "CATEGORY", 12, 700, MUTED)
    c.text(right+680, 565, "TOTAL", 12, 700, MUTED, align="right")
    c.text(end-10, 565, "STATUS", 12, 700, MUTED, align="right")
    selected = [invoices[i] for i in (0, 1, 3, 6, 9)]
    for i, r in enumerate(selected):
        y = 589 + i*52
        c.text(x+12, y+8, r["invoice_id"], 15, 650)
        c.text(x+12, y+29, r["vendor"], 13, 400, MUTED)
        c.text(right+365, y+18, r["category"], 14, 400, INK, maxw=190)
        c.text(right+680, y+18, usd(r["total"]), 15, 650, align="right")
        label, colors_ = {"valid": ("Validated", GREEN), "flagged": ("Needs review", RED),
                          "duplicate": ("Duplicate", AMBER)}[r["status"]]
        c.badge(end-10, y+11, label, colors_)
        if i < len(selected)-1:
            c.line((x, y+51, end, y+51))

    bad = next(r for r in invoices if r["status"] == "flagged")
    tax = (Decimal(bad["subtotal"]) * Decimal(bad["tax_rate"])).quantize(Decimal("0.01"))
    total = Decimal(bad["subtotal"]) + tax
    c.rect((x, 858, end, 932), fill="#fff5f5", radius=10, outline="#fecaca")
    c.text(x+15, 874, f'Anomaly detected  ·  {bad["invoice_id"]}', 15, 700, "#b91c1c")
    c.text(x+15, 903, f'Tax: {usd(bad["tax"])} stated vs. {usd(tax)} expected.', 14, 400, "#713f3f", maxw=390)
    c.text(x+420, 903, f'Total: {usd(bad["total"])} stated vs. {usd(total)} expected.', 14, 400, "#713f3f", maxw=390)

    c.footer(f'Python   ·   BeautifulSoup   ·   Decimal validation   ·   Reported total: {usd(group["reported_total"])}',
             "demo2-doc-extractor.png")


if __name__ == "__main__":
    price_image()
    invoice_image()
