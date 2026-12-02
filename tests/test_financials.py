import csv
import tempfile
import unittest
from datetime import date
from pathlib import Path

from data.fetch_aaoi_financials import METRICS, refresh_snapshot, select_annual_fact
from model.projection_model import calculate_break_even_revenue, project_financials

ROOT = Path(__file__).resolve().parents[1]
CUT_OFF = date(2026, 2, 26)


def fact(val, *, start="2020-01-01", end="2020-12-31", filed="2021-02-25",
         fy=2020, form="10-K", accn="0001437749-21-004108"):
    return dict(val=val, start=start, end=end, filed=filed, fy=fy, form=form, accn=accn)


def units(*facts):
    return {"units": {"USD": list(facts)}}


class SecRefreshTests(unittest.TestCase):
    def test_excludes_quarter_and_ytd_and_preserves_comparative_year(self):
        tags = METRICS["revenue"]
        def for_tag(*facts):
            return {tags[0]: units(*facts)}
        result = select_annual_fact(for_tag(
            fact(234_623_000),
            fact(52_300_000, start="2020-10-01"),
            fact(182_323_000, end="2020-09-30"),
            fact(240_000_000, filed="2023-02-27", fy=2022, accn="0001437749-23-004648"),
        ), tags, 2020, CUT_OFF)
        self.assertEqual(result[2:], (240_000_000, tags[0], "0001437749-23-004648"))

    def test_as_of_amendment_and_legacy_revenue_tag(self):
        tags = METRICS["revenue"]
        taxonomy = {
            tags[0]: units(fact(234_623_000, filed="2026-02-27", form="10-K/A")),
            tags[1]: units(fact(234_620_000), fact(234_620_100, filed="2021-05-01", form="10-K/A")),
        }
        self.assertEqual(select_annual_fact(taxonomy, tags, 2020, CUT_OFF)[2:4], (234_620_100, tags[1]))

    def test_ambiguous_top_rank_fails(self):
        tag = "GrossProfit"
        with self.assertRaisesRegex(ValueError, "Conflicting annual USD"):
            select_annual_fact({tag: units(fact(1), fact(2))}, (tag,), 2020, CUT_OFF)

    def test_non_usd_or_non_annual_filings_are_not_candidates(self):
        tag = "GrossProfit"
        taxonomy = {tag: {"units": {"EUR": [fact(1)], "USD": [fact(1, form="10-Q")]}}}
        with self.assertRaisesRegex(ValueError, "No audited annual USD"):
            select_annual_fact(taxonomy, (tag,), 2020, CUT_OFF)

    def test_missing_metric_preserves_existing_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "annual.csv"
            existing = b"year,revenue\n2013,7\n"
            path.write_bytes(existing)
            data = {"cik": 1158114, "facts": {"us-gaap": {}}}
            with self.assertRaisesRegex(ValueError, "No audited annual"):
                refresh_snapshot(data, path, 2013, CUT_OFF)
            self.assertEqual(path.read_bytes(), existing)
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_wrong_company_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Expected AAOI"):
            refresh_snapshot({"cik": 1}, Path("unused.csv"), 2013, CUT_OFF)

    def test_snapshot_matches_filing_anchors(self):
        with (ROOT / "data/aaoi_financials.csv").open() as handle:
            rows = {int(row["year"]): row for row in csv.DictReader(handle)}
        self.assertEqual(sorted(rows), list(range(2013, 2026)))
        self.assertEqual(rows[2020]["revenue"], "234.623")
        self.assertEqual(rows[2025]["operating_expenses"], "191.515")
        self.assertAlmostEqual(float(rows[2020]["gross_margin"]), 50.541 / 234.623 * 100, places=6)

    def test_upside_operating_break_even_shortfall(self):
        scenario = project_financials(455.715, 0.20, 0.34)
        threshold = calculate_break_even_revenue(191.515, 0.34)
        self.assertAlmostEqual(scenario["revenue"], 546.858, places=3)
        self.assertAlmostEqual(threshold, 563.279, places=3)
        self.assertAlmostEqual(scenario["revenue"] - threshold, -16.421, places=3)
        self.assertIsNone(calculate_break_even_revenue(191.515, 0))
        with (ROOT / "outputs/scenario_summary_with_breakeven.csv").open() as handle:
            upside = next(row for row in csv.DictReader(handle) if row["scenario"] == "Upside")
        self.assertAlmostEqual(float(upside["break_even_gap"]), -16.421, places=3)


if __name__ == "__main__":
    unittest.main()
