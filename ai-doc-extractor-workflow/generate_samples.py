"""Regenerate the bundled synthetic invoices (not required for normal use)."""
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from html import escape
from pathlib import Path

BASE = Path(__file__).resolve().parent / "sample_data"
BASE.mkdir(exist_ok=True)

def rnd(x):
    return Decimal(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

# All vendors, invoice numbers, and transactions below are fictional.
INVOICES = [
    ("txt", "CL-2026-1201", "Nimbus Cloud Services", "2026-12-01", "Software", "0.08",
     [("Cloud compute - monthly", 1, "480.00"), ("Managed database", 1, "220.00")]),
    ("md", "PS-8842", "Pixel & Pine Studio", "2026-12-03", None, "0.00",
     [("Brand design services", 6, "125.00"), ("Social media graphics", 4, "75.00")]),
    ("html", "OS-10458", "Meadow Office Supply", "2026-12-05", "Office Supplies", "0.075",
     [("Recycled printer paper", 10, "8.50"), ("Ergonomic desk organizers", 4, "32.00"), ("Whiteboard markers", 6, "6.00")]),
    ("txt", "SW-77310", "SwiftRoute Logistics", "2026-12-08", None, "0.05",
     [("Regional freight shipment", 3, "185.00"), ("Express courier delivery", 2, "42.50")]),
    ("html", "AT-2026-044", "Atlas Business Travel", "2026-12-10", "Travel", "0.10",
     [("Hotel accommodation", 2, "168.00"), ("Airport transfer", 2, "45.00")]),
    ("md", "LG-5520", "Lumen Workspace", "2026-12-12", None, "0.08",
     [("Project management software seats", 12, "18.00"), ("Cloud storage subscription", 1, "60.00")]),
    ("txt", "BR-3091", "BrightSpark Media", "2026-12-15", "Marketing", "0.06",
     [("Search advertising campaign", 1, "650.00"), ("Newsletter placement", 2, "120.00")]),
    ("html", "EQ-6184", "Coreline Electronics", "2026-12-18", None, "0.08",
     [("USB-C docking station", 2, "145.00"), ("Wireless keyboard", 3, "65.00")]),
    ("md", "FC-9017", "ClearLedger Advisory", "2026-12-21", "Professional Services", "0.00",
     [("Monthly bookkeeping", 1, "540.00"), ("Financial review consultation", 2, "110.00")]),
]

def render(inv):
    kind, iid, vendor, day, category, rate, items = inv
    lines = [(d, q, rnd(p), rnd(Decimal(q) * Decimal(p))) for d, q, p in items]
    subtotal = sum((x[3] for x in lines), Decimal(0))
    tax = rnd(subtotal * Decimal(rate))
    total = subtotal + tax
    if iid == "BR-3091":
        tax += Decimal("30.00")
        total += Decimal("50.00")  # Intentional anomaly: incorrect tax and total.
    dt = datetime.strptime(day, "%Y-%m-%d")
    pct = f"{(Decimal(rate) * 100).normalize():f}%"
    note = "SAMPLE DEMO DATASET - Fictional invoice for demonstration only."
    if kind == "txt":
        out = [note, "=" * 72, "INVOICE", f"Invoice Number: {iid}", f"Vendor: {vendor}",
               f"Invoice Date: {day}", "Bill To: Demo Company (fictional)", "Currency: USD"]
        if category:
            out.append(f"Category: {category}")
        out += ["", "Item | Qty | Unit Price | Amount"]
        out += [f"{d} | {q} | {p:.2f} | {a:.2f}" for d, q, p, a in lines]
        out += ["", f"Subtotal: USD {subtotal:,.2f}", f"Tax ({pct}): USD {tax:,.2f}",
                f"Total: USD {total:,.2f}", "", "Payment terms: Net 30"]
        return "\n".join(out) + "\n"
    if kind == "md":
        out = [f"> **{note}**", "", f"# Invoice {iid}", "",
               f"**Invoice #:** {iid}", f"**Supplier:** {vendor}",
               f"**Issue Date:** {dt.strftime('%B')} {dt.day}, {dt.year}", "**Currency:** USD"]
        if category:
            out.append(f"**Category:** {category}")
        out += ["", "| Description | Quantity | Unit Price | Line Total |",
                "| --- | ---: | ---: | ---: |"]
        out += [f"| {d} | {q} | ${p:,.2f} | ${a:,.2f} |" for d, q, p, a in lines]
        out += ["", f"**Subtotal:** ${subtotal:,.2f}", f"**Sales Tax ({pct}):** ${tax:,.2f}",
                f"**Amount Due:** ${total:,.2f}", "", "Thank you for your business."]
        return "\n".join(out) + "\n"
    meta = [("Invoice No.", iid), ("Billed By", vendor), ("Date", dt.strftime("%d %b %Y")), ("Currency", "USD")]
    if category:
        meta.append(("Category", category))
    dl = "\n".join(f"    <dt>{escape(k)}</dt><dd>{escape(v)}</dd>" for k, v in meta)
    tr = "\n".join(
        f"      <tr><td>{escape(d)}</td><td>{q}</td><td>{p:.2f}</td><td>{a:.2f}</td></tr>"
        for d, q, p, a in lines)
    return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>SAMPLE DEMO DATASET - {iid}</title></head>
<body>
  <p><strong>{note}</strong></p>
  <h1>Invoice</h1>
  <dl>
{dl}
  </dl>
  <table>
    <thead><tr><th>Description</th><th>Qty</th><th>Unit Price</th><th>Amount</th></tr></thead>
    <tbody>
{tr}
    </tbody>
  </table>
  <p>Subtotal: USD {subtotal:,.2f}</p>
  <p>VAT ({pct}): USD {tax:,.2f}</p>
  <p>Total Due: USD {total:,.2f}</p>
</body>
</html>
"""

for i, inv in enumerate(INVOICES, 1):
    (BASE / f"{i:02d}_{inv[1]}.{inv[0]}").write_text(render(inv), encoding="utf-8")

# A repeated submission in a different format demonstrates cross-format duplicate detection.
dup = list(INVOICES[0])
dup[0] = "md"
(BASE / "10_CL-2026-1201_resubmitted.md").write_text(render(dup), encoding="utf-8")
print("Generated 10 sample invoices.")
