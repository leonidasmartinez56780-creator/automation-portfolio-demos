"""Regression tests. Run with: python -m unittest -v"""
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from openpyxl import load_workbook

import monitor


class PriceMonitorTests(unittest.TestCase):
    def test_price_formats(self):
        cases = [
            ("$1,299.50", "USD", "1299.50"),
            ("1.299,50 €", "EUR", "1299.50"),
            ("EUR 89,90", "EUR", "89.90"),
            ("£45.00", "GBP", "45.00"),
            ("12.50", "USD", "12.50"),
        ]
        for raw, currency, expected in cases:
            with self.subTest(raw=raw):
                self.assertEqual(monitor.parse_price(raw, currency), (Decimal(expected), currency))
        for raw in ("Call for price", "-$4.00", "$0", "$10 €", "1,2,3"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                monitor.parse_price(raw, "USD")

    def test_sku(self):
        for raw in ("HO-1001", "ho 1001", " SKU: ho_1001 "):
            self.assertEqual(monitor.normalize_sku(raw), "HO-1001")

    def test_end_to_end(self):
        base = monitor.BASE_DIR / "sample_data"
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            result = monitor.run(base / "pages", base / "previous_snapshot.csv",
                                 base / "exchange_rates.json", output)
            s = result["stats"]
            self.assertEqual((s["extracted"], s["unique_listings"], s["duplicates"], s["rejected"]),
                             (48, 41, 6, 1))
            self.assertEqual((s["price_drops"], s["price_increases"], s["newly_out_of_stock"]), (9, 6, 5))
            self.assertEqual((s["new_listings"], s["removed_listings"], s["back_in_stock"]), (2, 1, 2))
            wb = load_workbook(output / "competitor_price_report.xlsx")
            self.assertEqual(wb.sheetnames, ["Summary", "Changes & Alerts", "Full Catalog",
                                            "Best Available Prices", "Data Quality"])
            self.assertEqual(wb["Full Catalog"].max_row, 45)
            wb.close()

            # A conflicting duplicate must be recorded, while retaining the first row.
            first = dict(result["rows"][0])
            second = dict(first, price=first["price"] + Decimal("1"))
            unique, duplicates = monitor.deduplicate([first, second])
            self.assertEqual(len(unique), 1)
            self.assertEqual(duplicates[0]["type"], "Conflicting duplicate")

            # The exported snapshot can be reused as the next baseline.
            previous = monitor.load_previous(output / "current_snapshot.csv")
            rows, removed = monitor.compare(result["rows"], previous, result["rates"])
            self.assertFalse(removed)
            self.assertTrue(all(r["price_status"] == "Unchanged" for r in rows))


if __name__ == "__main__":
    unittest.main()
