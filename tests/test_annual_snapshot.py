import tempfile
import unittest
from pathlib import Path

from model.annual_snapshot import load_annual_snapshot

ROOT = Path(__file__).resolve().parents[1]
HEADER = "year,revenue,gross_profit,net_income,operating_expenses\n"
BASELINE = "2025,455.715,136.913,-38.228,191.515\n"


class AnnualSnapshotTests(unittest.TestCase):
    def load(self, contents):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "financials.csv"
            path.write_text(contents)
            return load_annual_snapshot(path, 2025)

    def test_published_snapshot(self):
        frame, baseline = load_annual_snapshot(ROOT / "data/aaoi_financials.csv", 2025)
        self.assertEqual(frame.year.tolist(), list(range(2013, 2026)))
        self.assertEqual(baseline["revenue"], 455.715)
        self.assertEqual(baseline["operating_expenses"], 191.515)

    def test_valid_unsorted_rows_with_losses_and_zero_expenses(self):
        frame, baseline = self.load(
            HEADER + "2025,100,-1,-2,0\n" + "2024,90,0,-1,20\n"
        )
        self.assertEqual(frame.year.tolist(), [2024, 2025])
        self.assertEqual(baseline["gross_profit"], -1)
        self.assertEqual(baseline["net_income"], -2)
        self.assertEqual(baseline["operating_expenses"], 0)

    def test_missing_column(self):
        with self.assertRaisesRegex(ValueError, "missing columns: operating_expenses"):
            self.load("year,revenue,gross_profit,net_income\n2025,100,20,-5\n")

    def test_empty_snapshot(self):
        with self.assertRaisesRegex(ValueError, "no data rows"):
            self.load(HEADER)

    def test_missing_baseline_year(self):
        with self.assertRaisesRegex(ValueError, "FY2025 baseline row"):
            self.load(HEADER + BASELINE.replace("2025", "2024"))

    def test_duplicate_historical_year(self):
        row = "2024,90,20,0,25\n"
        with self.assertRaisesRegex(ValueError, "year must be unique"):
            self.load(HEADER + BASELINE + row + row)

    def test_fractional_year(self):
        with self.assertRaisesRegex(ValueError, "four-digit whole years"):
            self.load(HEADER + BASELINE + "2024.5,90,20,0,25\n")

    def test_invalid_revenue_and_expenses(self):
        for revenue, expense, message in [
            ("", "191.515", "revenue.*finite"),
            ("0", "191.515", "revenue must be positive"),
            ("True", "191.515", "revenue.*finite"),
            ("mixed", "191.515", "revenue.*finite"),
            ("455.715", "-1", "operating_expenses must be nonnegative"),
            ("455.715", "inf", "operating_expenses.*finite"),
        ]:
            with self.subTest(revenue=revenue, expense=expense):
                with self.assertRaisesRegex(ValueError, message):
                    self.load(HEADER + f"2025,{revenue},136.913,-38.228,{expense}\n")

    def test_missing_historical_gross_profit(self):
        with self.assertRaisesRegex(ValueError, "gross_profit.*finite"):
            self.load(HEADER + BASELINE + "2024,90,,-1,20\n")


    def test_duplicate_revenue_cannot_select_wrong_baseline(self):
        with self.assertRaisesRegex(ValueError, "duplicate columns: revenue"):
            self.load(
                HEADER.replace("revenue,", "revenue,revenue,")
                + BASELINE.replace("455.715,", "600.000,455.715,")
            )

    def test_duplicate_year(self):
        with self.assertRaisesRegex(ValueError, "duplicate columns: year"):
            self.load(HEADER.replace("year,", "year,year,") + BASELINE.replace("2025,", "2025,2024,"))

    def test_duplicate_quoted_optional_column(self):
        with self.assertRaisesRegex(ValueError, "duplicate columns: source, note"):
            self.load(
                HEADER.rstrip() + ',"source, note","source, note"\n'
                + BASELINE.rstrip() + ",a,b\n"
            )

    def test_distinct_suffix_is_not_duplicate(self):
        frame, baseline = self.load(
            HEADER.rstrip() + ",revenue.1\n" + BASELINE.rstrip() + ",600\n"
        )
        self.assertEqual(baseline["revenue"], 455.715)
        self.assertEqual(baseline["revenue.1"], 600)

    def test_bom_quoted_header_and_blank_lines(self):
        _, baseline = self.load(
            '\ufeff\n\n' + HEADER.replace("revenue,", '"revenue",') + BASELINE
        )
        self.assertEqual(baseline["revenue"], 455.715)

    def test_duplicate_header_without_rows(self):
        with self.assertRaisesRegex(ValueError, "duplicate columns: revenue"):
            self.load(HEADER.replace("revenue,", "revenue,revenue,"))
