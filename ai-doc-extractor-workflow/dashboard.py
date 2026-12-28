"""Render a self-contained invoice dashboard with inline CSS and JavaScript."""
from decimal import Decimal
from html import escape


def e(value) -> str:
    return escape(str(value if value is not None else ""), quote=True)


def fmt(value, currency="USD") -> str:
    if value is None:
        return "—"
    number = Decimal(str(value))
    symbol = {"USD": "$", "EUR": "€", "GBP": "£"}.get(currency)
    return f"{symbol}{number:,.2f}" if symbol else f"{e(currency)} {number:,.2f}"


def badge(status: str) -> str:
    labels = {"valid": "Validated", "flagged": "Needs review", "duplicate": "Duplicate"}
    return f'<span class="badge {e(status)}">{labels.get(status, e(status))}</span>'


def render_dashboard(data: dict) -> str:
    summary = data["summary"]
    invoices = data["invoices"]
    sample = data["dataset"] == "SAMPLE DEMO DATASET"
    colors = ["#4f46e5", "#0d9488", "#f59e0b", "#3b82f6", "#ec4899", "#8b5cf6", "#64748b", "#84a98c"]

    kpis = f"""
    <section class="kpis">
      <div class="card kpi"><span>Documents processed</span><strong>{summary["documents"]}</strong><small>All submitted documents</small></div>
      <div class="card kpi"><span>Validated</span><strong class="green">{summary["valid"]}</strong><small>Passed all validation checks</small></div>
      <div class="card kpi"><span>Needs review</span><strong class="red">{summary["flagged"]}</strong><small>Arithmetic or data issues</small></div>
      <div class="card kpi"><span>Duplicates</span><strong class="amber">{summary["duplicates"]}</strong><small>Excluded from financial totals</small></div>
    </section>"""

    financial = []
    for currency, group in summary["by_currency"].items():
        cats = group["categories"]
        maximum = max((Decimal(c["total"]) for c in cats.values()), default=Decimal(1)) or Decimal(1)
        bars = []
        for i, (category, c) in enumerate(cats.items()):
            width = Decimal(c["total"]) / maximum * 100
            count = c["count"]
            bars.append(f"""<div class="bar-row">
              <div class="bar-label"><span>{e(category)} <small>· {count} invoice{"s" if count != 1 else ""}</small></span>
              <b>{fmt(c["total"], currency)}</b></div>
              <div class="track"><div class="bar" style="width:{width:.2f}%;background:{colors[i % len(colors)]}"></div></div>
            </div>""")
        financial.append(f"""
        <section class="financial">
          <div class="card">
            <div class="section-head"><h2>Spend by category</h2><span class="muted">{e(currency)}</span></div>
            {''.join(bars)}
            <p class="note">Includes flagged invoices at their stated amounts; excludes duplicates.</p>
          </div>
          <div class="card totals">
            <h2>Financial summary</h2>
            <div class="total-label">Reported total ({e(currency)})</div>
            <div class="big-total">{fmt(group["reported_total"], currency)}</div>
            <dl>
              <div><dt>Validated amount</dt><dd>{fmt(group["validated_total"], currency)}</dd></div>
              <div><dt>Amount under review</dt><dd>{fmt(group["review_total"], currency)}</dd></div>
              <div><dt>Subtotal</dt><dd>{fmt(group["subtotal"], currency)}</dd></div>
              <div><dt>Tax</dt><dd>{fmt(group["tax"], currency)}</dd></div>
            </dl>
            <p class="note">Amounts are reported as extracted and are not automatically corrected.</p>
          </div>
        </section>""")

    anomalies = []
    for r in invoices:
        if r["issues"]:
            details = "".join(f"<li>{e(i['message'])}</li>" for i in r["issues"])
            anomalies.append(f"""<article class="anomaly {e(r['status'])}">
              <div class="anomaly-head"><div><strong>{e(r['invoice_id'] or 'Unknown invoice')}</strong>
              <span> · {e(r['vendor'] or r['source_file'])}</span></div>{badge(r['status'])}</div>
              <ul>{details}</ul></article>""")
    anomaly_html = "".join(anomalies) or '<p class="muted">No anomalies detected.</p>'

    rows = []
    for index, r in enumerate(invoices):
        items = "".join(
            f"<tr><td>{e(i['description'])}</td><td class='num'>{e(i['quantity'] if i['quantity'] is not None else '—')}</td>"
            f"<td class='num'>{fmt(i['unit_price'], r['currency'])}</td>"
            f"<td class='num'>{fmt(i['amount'], r['currency'])}</td></tr>"
            for i in r["line_items"])
        search = " ".join(str(r.get(k) or "") for k in ("invoice_id", "vendor", "category", "source_file")).lower()
        rows.append(f"""<tbody class="invoice-group" data-status="{e(r['status'])}" data-search="{e(search)}">
          <tr class="invoice">
            <td><button class="expand" aria-expanded="false" aria-controls="detail-{index}">{e(r['invoice_id'] or 'Unknown')}</button></td>
            <td>{e(r['vendor'])}</td><td>{e(r['date'])}</td><td>{e(r['category'])}</td>
            <td class="num">{fmt(r['subtotal'], r['currency'])}</td>
            <td class="num">{fmt(r['tax'], r['currency'])}</td>
            <td class="num"><strong>{fmt(r['total'], r['currency'])}</strong></td>
            <td>{badge(r['status'])}</td>
          </tr>
          <tr class="detail" id="detail-{index}" hidden><td colspan="8">
            <div class="detail-inner"><p class="muted">Source: {e(r['source_file'])} · Extraction: {e(r['extraction_method'])} · Category: {e(r['category_source'])}</p>
            <table class="inner-table"><thead><tr><th>Description</th><th class="num">Qty</th><th class="num">Unit price</th><th class="num">Amount</th></tr></thead>
            <tbody>{items}</tbody></table></div>
          </td></tr>
        </tbody>""")

    methods = ", ".join(sorted({r["extraction_method"] for r in invoices}))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Invoice Extraction Dashboard{' — Sample Demo Dataset' if sample else ''}</title>
<style>
*{{box-sizing:border-box}}
body{{margin:0;background:#f4f5fa;color:#172033;font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;line-height:1.5}}
header{{background:linear-gradient(120deg,#17153b,#312e81 65%,#4338ca);color:white;padding:42px 24px 76px}}
.wrap{{max-width:1240px;margin:auto}}
.top{{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}}
.eyebrow{{font-size:12px;letter-spacing:.14em;text-transform:uppercase;font-weight:700;color:#c7d2fe}}
h1{{font-size:36px;line-height:1.15;margin:12px 0;letter-spacing:-.03em}}
header p{{margin:0;color:#e0e7ff}}
.sample{{background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.3);padding:8px 14px;border-radius:999px;font-size:13px;font-weight:600}}
main{{padding:0 24px 48px}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:18px;margin-top:-44px;margin-bottom:22px}}
.card{{background:white;border:1px solid #e5e7ef;border-radius:16px;padding:24px;box-shadow:0 3px 12px rgba(20,24,60,.035)}}
.kpi>span{{display:block;color:#64748b;font-size:14px;font-weight:600}}
.kpi strong{{display:block;font-size:36px;line-height:1.3;letter-spacing:-.03em}}
.kpi small{{color:#64748b;font-size:12px}}
.green{{color:#15803d}}.red{{color:#dc2626}}.amber{{color:#b45309}}
h2{{font-size:18px;margin:0 0 18px;letter-spacing:-.01em}}
.financial{{display:grid;grid-template-columns:1.65fr 1fr;gap:22px;margin-bottom:22px}}
.section-head{{display:flex;justify-content:space-between;align-items:baseline}}
.muted{{color:#64748b;font-size:13px}}
.bar-row{{margin:17px 0}}
.bar-label{{display:flex;justify-content:space-between;gap:12px;font-size:14px;margin-bottom:6px}}
.bar-label small{{color:#94a3b8}}
.track{{height:9px;background:#f0f1f6;border-radius:99px;overflow:hidden}}
.bar{{height:100%;border-radius:99px}}
.note{{font-size:12px;color:#64748b;margin:20px 0 0}}
.total-label{{color:#64748b;font-size:13px}}
.big-total{{font-size:38px;font-weight:750;letter-spacing:-.04em;margin-bottom:20px}}
dl{{margin:0}}dl div{{display:flex;justify-content:space-between;gap:12px;padding:12px 0;border-top:1px solid #eef0f5;font-size:14px}}
dt{{color:#64748b}}dd{{margin:0;font-weight:650;font-variant-numeric:tabular-nums}}
.anomalies{{margin-bottom:22px}}
.anomaly{{border:1px solid #fecaca;background:#fff7f7;border-radius:12px;padding:16px 18px;margin-top:12px}}
.anomaly.duplicate{{border-color:#fde68a;background:#fffbeb}}
.anomaly-head{{display:flex;justify-content:space-between;align-items:center;gap:12px;font-size:14px}}
.anomaly ul{{margin:8px 0 0;padding-left:20px;color:#475569;font-size:13px}}
.badge{{display:inline-block;white-space:nowrap;border-radius:999px;padding:4px 10px;font-size:11px;font-weight:700}}
.badge.valid{{background:#dcfce7;color:#166534}}.badge.flagged{{background:#fee2e2;color:#b91c1c}}.badge.duplicate{{background:#fef3c7;color:#92400e}}
.controls{{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:16px}}
input,select{{font:inherit;font-size:14px;border:1px solid #d8dce7;border-radius:9px;padding:9px 12px;background:white;color:#172033}}
input{{flex:1;min-width:200px}}
.table-wrap{{overflow-x:auto}}
table{{width:100%;border-collapse:collapse;font-size:13px}}
th{{text-align:left;color:#64748b;font-size:11px;text-transform:uppercase;letter-spacing:.04em;background:#f8f9fc;padding:12px 10px;white-space:nowrap}}
td{{padding:14px 10px;border-bottom:1px solid #eef0f5;white-space:nowrap;font-variant-numeric:tabular-nums}}
.num{{text-align:right}}
.expand{{border:0;background:none;padding:0;color:#4f46e5;font:inherit;font-weight:650;cursor:pointer;text-decoration:underline;text-underline-offset:3px}}
.detail td{{background:#f8f9ff;white-space:normal}}
.detail-inner{{padding:4px 12px}}
.inner-table td{{padding:8px 10px}}
footer{{text-align:center;color:#64748b;font-size:12px;margin-top:24px}}
[hidden]{{display:none!important}}
@media(max-width:850px){{.kpis{{grid-template-columns:repeat(2,1fr)}}.financial{{grid-template-columns:1fr}}h1{{font-size:28px}}}}
@media print{{.controls{{display:none}}body{{background:white}}.card{{box-shadow:none;break-inside:avoid}}}}
</style>
</head>
<body>
<header><div class="wrap">
<div class="top"><div class="eyebrow">Automated document workflow</div>
<span class="sample">{'Sample Demo Dataset' if sample else 'User-provided documents'}</span></div>
<h1>Invoice Extraction Dashboard</h1>
<p>Structured invoice data, arithmetic validation, and duplicate detection in one place.</p>
</div></header>
<main class="wrap">
{kpis}
{''.join(financial)}
<section class="card anomalies"><h2>Flagged anomalies</h2>{anomaly_html}</section>
<section class="card">
<h2>Extracted invoices</h2>
<div class="controls">
<input id="search" type="search" placeholder="Search invoice, vendor, or category" aria-label="Search invoices">
<select id="status" aria-label="Filter by status"><option value="all">All statuses</option>
<option value="valid">Validated</option><option value="flagged">Needs review</option><option value="duplicate">Duplicate</option></select>
</div>
<div class="table-wrap"><table>
<thead><tr><th>Invoice</th><th>Vendor</th><th>Date</th><th>Category</th><th class="num">Subtotal</th><th class="num">Tax</th><th class="num">Total</th><th>Status</th></tr></thead>
{''.join(rows)}
</table></div>
<p class="note" id="count" aria-live="polite"></p>
</section>
<footer>{'Portfolio demonstration using fictional sample data. ' if sample else ''}Extraction method: {e(methods)}. Select an invoice number to view its line items.</footer>
</main>
<script>
const search = document.getElementById("search");
const status = document.getElementById("status");
function filterRows() {{
  let visible = 0;
  const query = search.value.trim().toLowerCase();
  document.querySelectorAll(".invoice-group").forEach(group => {{
    const show = (status.value === "all" || group.dataset.status === status.value)
      && group.dataset.search.includes(query);
    group.hidden = !show;
    if (show) visible++;
  }});
  document.getElementById("count").textContent = "Showing " + visible + " of " + document.querySelectorAll(".invoice-group").length + " documents.";
}}
search.addEventListener("input", filterRows);
status.addEventListener("change", filterRows);
document.querySelectorAll(".expand").forEach(button => {{
  button.addEventListener("click", () => {{
    const detail = document.getElementById(button.getAttribute("aria-controls"));
    detail.hidden = !detail.hidden;
    button.setAttribute("aria-expanded", String(!detail.hidden));
  }});
}});
filterRows();
</script>
</body>
</html>
"""
