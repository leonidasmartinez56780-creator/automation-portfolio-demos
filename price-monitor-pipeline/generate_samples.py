"""Generate the synthetic sample dataset for the price monitor demo.

This helper is only needed to recreate the bundled samples; monitor.py runs
directly on the files already included in sample_data/.
"""
import csv
import html
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

BASE = Path(__file__).resolve().parent / "sample_data"
PAGES = BASE / "pages"
PAGES.mkdir(parents=True, exist_ok=True)

RATES = {"USD": "1.00", "EUR": "1.08", "GBP": "1.27"}
STORES = {
    "Northline Supply": ("USD", "northline"),
    "Alpenwerk Home": ("EUR", "alpenwerk"),
    "Harbor & Co.": ("GBP", "harbor"),
}

# SKU, name, category, baseline USD price
PRODUCTS = [
    ("HO-1001", "Ergo Mesh Office Chair", "Furniture", "249.00"),
    ("HO-1002", "Electric Standing Desk 140 cm", "Furniture", "429.00"),
    ("HO-1003", "Adjustable Monitor Arm", "Accessories", "89.00"),
    ("HO-1004", "Mechanical Keyboard K75", "Electronics", "129.00"),
    ("HO-1005", "Wireless Ergonomic Mouse", "Electronics", "59.00"),
    ("HO-1006", "27-inch QHD Monitor", "Electronics", "319.00"),
    ("HO-1007", "USB-C Docking Station", "Electronics", "149.00"),
    ("HO-1008", "Noise-Canceling Headset", "Electronics", "179.00"),
    ("HO-1009", "LED Desk Lamp Pro", "Lighting", "64.00"),
    ("HO-1010", "Aluminum Laptop Stand", "Accessories", "45.00"),
    ("HO-1011", "Felt Desk Mat XL", "Accessories", "32.00"),
    ("HO-1012", "Full HD Webcam", "Electronics", "79.00"),
    ("HO-1013", "Oak Bookshelf", "Furniture", "189.00"),
    ("HO-1014", "Smart Floor Lamp", "Lighting", "119.00"),
]

def money(value):
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def fmt(value, currency, index):
    if currency == "EUR":
        s = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return f"{s} €" if index % 2 == 0 else f"EUR {s}"
    if currency == "GBP":
        return f"£{value:,.2f}" if index % 2 == 0 else f"GBP {value:,.2f}"
    return f"${value:,.2f}" if index % 2 == 0 else f"USD {value:,.2f}"

# (store index, product index) -> percentage change
CHANGES = {
    (0, 0): "-0.12", (0, 3): "-0.15", (0, 5): "0.04", (0, 7): "-0.08",
    (0, 10): "0.06", (1, 1): "-0.10", (1, 2): "0.05", (1, 5): "-0.18",
    (1, 8): "-0.07", (1, 12): "0.03", (2, 0): "-0.06", (2, 4): "-0.20",
    (2, 6): "0.08", (2, 9): "-0.11", (2, 11): "0.02",
}
NEWLY_OUT = {(0, 1), (0, 6), (1, 3), (2, 5), (2, 7)}
STILL_OUT = {(1, 10)}
BACK_IN = {(0, 12), (2, 2)}
NEW = {(1, 13), (2, 13)}
REMOVED = {(0, 13)}

previous, current = [], {0: [], 1: [], 2: []}
for si, (store, (currency, slug)) in enumerate(STORES.items()):
    for pi, (sku, name, category, base) in enumerate(PRODUCTS):
        key = (si, pi)
        factor = [Decimal("1.00"), Decimal("1.03"), Decimal("0.98")][si]
        factor += Decimal((pi * (si + 1)) % 5 - 2) / Decimal(100)
        prior = money(Decimal(base) * factor / Decimal(RATES[currency]))
        now = money(prior * (1 + Decimal(CHANGES.get(key, "0"))))
        prior_stock = "out_of_stock" if key in STILL_OUT | BACK_IN else "in_stock"
        stock = "out_of_stock" if key in NEWLY_OUT | STILL_OUT else "in_stock"
        if key not in NEW:
            previous.append({
                "snapshot_date": "2026-12-27", "store": store, "sku": sku,
                "product_name": name, "category": category, "currency": currency,
                "price": f"{prior:.2f}", "stock_status": prior_stock,
                "dataset": "SAMPLE DEMO DATASET",
            })
        if key in REMOVED:
            continue
        messy = [sku, sku.lower().replace("-", " "), f" SKU: {sku.replace('-', '_')} "][ (pi + si) % 3 ]
        current[si].append(dict(sku=messy, name=name, category=category,
                                price=fmt(now, currency, pi), stock=stock))

def stock_label(status, si):
    if status == "out_of_stock":
        return ["Out of stock", "Ausverkauft", "Sold out"][si]
    return ["In stock", "Verfügbar", "Available"][si]

def render_item(item, si):
    e = html.escape
    stock = stock_label(item["stock"], si)
    if si == 0:
        return (f'  <article class="product" data-sku="{e(item["sku"])}">\n'
                f'    <h2 class="product-name">  {e(item["name"])}  </h2>\n'
                f'    <span class="category">{e(item["category"])}</span>\n'
                f'    <span class="price">{e(item["price"])}</span>\n'
                f'    <span class="availability">{stock}</span>\n'
                f'  </article>')
    if si == 1:
        return (f'  <li class="catalog-item">\n'
                f'    <div class="title">{e(item["name"])}</div>\n'
                f'    <dl><dt>Article</dt><dd class="article-no">{e(item["sku"])}</dd>'
                f'<dt>Group</dt><dd class="group">{e(item["category"])}</dd></dl>\n'
                f'    <div class="amount">{e(item["price"])}</div>\n'
                f'    <div class="stock">{stock}</div>\n'
                f'  </li>')
    return (f'  <tr class="listing"><td class="code">{e(item["sku"])}</td>'
            f'<td class="name">{e(item["name"])}</td>'
            f'<td class="department">{e(item["category"])}</td>'
            f'<td class="cost">{e(item["price"])}</td>'
            f'<td class="state">{stock}</td></tr>')

def write_page(si, number, items):
    store, (currency, slug) = list(STORES.items())[si]
    body = "\n".join(render_item(i, si) for i in items)
    if si == 1:
        body = f"<ul>\n{body}\n</ul>"
    elif si == 2:
        body = ("<table><thead><tr><th>Code</th><th>Product</th><th>Department</th>"
                f"<th>Price</th><th>Availability</th></tr></thead><tbody>\n{body}\n</tbody></table>")
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>SAMPLE DEMO DATASET — {html.escape(store)} — Page {number}</title>
<meta name="store" content="{html.escape(store)}">
<meta name="currency" content="{currency}">
<meta name="snapshot-date" content="2026-12-28">
<meta name="dataset" content="SAMPLE DEMO DATASET">
</head>
<body>
<aside><strong>SAMPLE DEMO DATASET</strong> — Fictional store, products, and prices. Not a live website.</aside>
<h1>{html.escape(store)} — Home Office Collection</h1>
{body}
</body>
</html>
"""
    (PAGES / f"{slug}_page_{number}.html").write_text(doc, encoding="utf-8")

for si in range(3):
    items = current[si]
    duplicates = [dict(items[0]), dict(items[4])]
    duplicates[0]["sku"] = PRODUCTS[0][0].lower()
    write_page(si, 1, items[:7])
    second = items[7:] + duplicates
    if si == 0:
        second.append(dict(sku="HO-9999", name="Unpriced Display Item", category="Accessories",
                           price="Call for price", stock="in_stock"))
    write_page(si, 2, second)

with (BASE / "previous_snapshot.csv").open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(previous[0]))
    writer.writeheader()
    writer.writerows(previous)

(BASE / "exchange_rates.json").write_text(json.dumps({
    "dataset": "SAMPLE DEMO DATASET",
    "note": "Fixed illustrative exchange rates for the demo; not live market rates.",
    "base_currency": "USD",
    "usd_per_unit": RATES,
}, indent=2) + "\n", encoding="utf-8")
print("Sample data generated.")
