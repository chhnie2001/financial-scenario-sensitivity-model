import csv
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt

from model.projection_model import calculate_break_even_revenue, project_financials

ROOT = Path(__file__).resolve().parents[1]
REPORTS = (
    "scenario_summary.csv",
    "scenario_summary_with_breakeven.csv",
    "growth_sensitivity.csv",
    "revenue_scenario.png",
    "gross_profit_heatmap.png",
    "break_even_analysis.png",
)


class ProjectionTests(unittest.TestCase):
    def test_invalid_projection_assumptions(self):
        for inputs, name in [
            ((100, 0.2, 34), "gross_margin"),
            ((100, 0.2, float("nan")), "gross_margin"),
            ((100, 0.2, "0.34"), "gross_margin"),
            ((100, -1.01, 0.3), "growth_rate"),
            ((100, True, 0.3), "growth_rate"),
            ((100, float("inf"), 0.3), "growth_rate"),
            ((0, 0.2, 0.3), "last_revenue"),
            ((10**500, 0.2, 0.3), "last_revenue"),
        ]:
            with self.subTest(inputs=inputs), self.assertRaisesRegex(ValueError, name):
                project_financials(*inputs)

    def test_invalid_break_even_assumptions_and_overflow(self):
        for fixed, margin, name in [
            (100, float("inf"), "gross_margin"),
            (100, 34, "gross_margin"),
            (-1, 0, "fixed_cost_pool"),
            (float("nan"), 0.3, "fixed_cost_pool"),
            (191.515, 1e-310, "break-even revenue"),
        ]:
            with self.subTest(fixed=fixed, margin=margin), self.assertRaisesRegex(ValueError, name):
                calculate_break_even_revenue(fixed, margin)

    def test_projection_overflow_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "projected revenue"):
            project_financials(1e308, 10, 0.3)
        with self.assertRaisesRegex(ValueError, "projected cost"):
            project_financials(1e308, 0, -1)

    def test_valid_boundaries(self):
        self.assertEqual(project_financials(100, -1, 1)["revenue"], 0)
        self.assertEqual(project_financials(100, 2, -0.5)["gross_profit"], -150)
        self.assertIsNone(calculate_break_even_revenue(100, -0.5))
        self.assertIsNone(calculate_break_even_revenue(100, 0))
        self.assertEqual(calculate_break_even_revenue(0, 1), 0)


class NotebookAssumptionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.root)
        self.addCleanup(plt.close, "all")
        (self.root / "data").mkdir()
        shutil.copyfile(ROOT / "data/aaoi_financials.csv", self.root / "data/aaoi_financials.csv")
        self.outputs = self.root / "outputs"
        self.outputs.mkdir()

    def run_notebook(self, replacements):
        notebook = json.loads((ROOT / "notebooks/scenario_model.ipynb").read_text())
        env = {}
        with patch.object(plt, "show", lambda: plt.close("all")), patch.object(sys, "path", list(sys.path)):
            for i, cell in enumerate(notebook["cells"]):
                if cell["cell_type"] != "code":
                    continue
                source = "".join(cell["source"])
                if source.startswith("scenarios ="):
                    for old, new in replacements.items():
                        self.assertIn(old, source)
                        source = source.replace(old, new)
                exec(compile(source, f"scenario_model.ipynb:{i}", "exec"), env)
        return env

    def rows(self, name):
        with (self.outputs / name).open(newline="") as handle:
            return list(csv.DictReader(handle))

    def test_bad_input_or_break_even_overflow_preserves_all_reports(self):
        for edited in ("34", 'float("nan")', "1e-310"):
            with self.subTest(edited=edited):
                for name in REPORTS:
                    (self.outputs / name).write_bytes(b"existing report")
                with self.assertRaises(ValueError):
                    self.run_notebook({'"margin": 0.34': f'"margin": {edited}'})
                for name in REPORTS:
                    self.assertEqual((self.outputs / name).read_bytes(), b"existing report")

    def test_duplicate_revenue_snapshot_preserves_all_reports(self):
        path = self.root / "data/aaoi_financials.csv"
        with path.open(newline="") as handle:
            rows = list(csv.reader(handle))
        rows[0].insert(1, "revenue")
        for row in rows[1:]:
            row.insert(1, "600.000" if row[0] == "2025" else row[1])
        with path.open("w", newline="") as handle:
            csv.writer(handle).writerows(rows)
        for name in REPORTS:
            (self.outputs / name).write_bytes(b"existing report")
        with self.assertRaisesRegex(ValueError, "duplicate columns: revenue"):
            self.run_notebook({})
        for name in REPORTS:
            self.assertEqual((self.outputs / name).read_bytes(), b"existing report")

    def test_extra_field_in_every_record_preserves_all_reports(self):
        path = self.root / "data/aaoi_financials.csv"
        path.write_text(
            "year,revenue,gross_profit,net_income,operating_expenses\n"
            "2024,2024,400,80,190,240\n"
            "2025,2025,450,100,200,250\n"
        )
        for name in REPORTS:
            (self.outputs / name).write_bytes(b"existing report")
        with self.assertRaisesRegex(ValueError, "expected 5 fields, got 6"):
            self.run_notebook({})
        for name in REPORTS:
            self.assertEqual((self.outputs / name).read_bytes(), b"existing report")

    def test_growth_sweep_uses_base_margin_without_changing_heatmap_range(self):
        env = self.run_notebook({'"margin": 0.30': '"margin": 0.32'})
        row = next(row for row in self.rows("growth_sensitivity.csv") if row["growth_rate"] == "0.100000")
        self.assertAlmostEqual(float(row["gross_profit"]), 455.715 * 1.1 * 0.32, places=6)
        self.assertAlmostEqual(env["heatmap_array"][5, 2], 455.715 * 1.1 * 0.30, places=6)
        self.assertEqual(len(self.rows("scenario_summary.csv")[0]), 5)

    def test_blank_break_even_for_mixed_and_all_nonpositive_margins(self):
        for all_undefined in (False, True):
            with self.subTest(all_undefined=all_undefined):
                replacements = {'"margin": 0.26': '"margin": -0.2'}
                if all_undefined:
                    replacements.update({'"margin": 0.30': '"margin": 0', '"margin": 0.34': '"margin": -0.01'})
                self.run_notebook(replacements)
                rows = self.rows("scenario_summary_with_breakeven.csv")
                self.assertEqual(rows[0]["break_even_revenue"], "")
                self.assertEqual(rows[0]["break_even_gap"], "")
                if all_undefined:
                    self.assertTrue(all(row["break_even_revenue"] == row["break_even_gap"] == "" for row in rows))
                else:
                    self.assertAlmostEqual(float(rows[2]["break_even_gap"]), -16.421412, places=6)
                self.assertTrue((self.outputs / "break_even_analysis.png").stat().st_size > 0)
