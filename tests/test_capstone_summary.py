import csv
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from scripts.summarize_capstone import ROOT, build, load_inputs


class CapstoneSummaryTest(unittest.TestCase):
    def test_published_results_rebuild_from_recorded_inputs(self):
        with tempfile.TemporaryDirectory() as work:
            out = Path(work)
            summary = build(ROOT, out)
            self.assertEqual(summary["overall"]["fold_count"], 50)
            self.assertAlmostEqual(summary["overall"]["esn_mean_return_pct"], 6.527)
            self.assertAlmostEqual(summary["overall"]["xgboost_mean_return_pct"], 4.9106)
            self.assertAlmostEqual(summary["overall"]["buy_hold_mean_return_pct"], 19.424)
            self.assertEqual(summary["mean_of_ticker_mdd_pct"], {
                "esn": -12.30201, "xgboost": -9.87211,
            })
            for file in out.rglob("*"):
                if file.is_file():
                    expected = ROOT / file.relative_to(out)
                    self.assertEqual(file.read_text("utf-8"), expected.read_text("utf-8"))
            self.assertEqual(len(list((out / "figures").glob("*.svg"))), 3)
            for chart in (out / "figures").glob("*.svg"):
                ET.parse(chart)

    def test_outperformance_is_distinct_from_a_positive_return(self):
        with tempfile.TemporaryDirectory() as work:
            summary = build(ROOT, Path(work))
        loss = summary["buy_hold_negative"]
        self.assertEqual(loss["fold_count"], 14)
        self.assertEqual(loss["esn_above_buy_hold"], 14)
        self.assertEqual(loss["esn_positive"], 5)
        self.assertEqual(summary["buy_hold_positive"]["esn_above_buy_hold"], 4)

    def test_duplicate_fold_cannot_replace_a_missing_fold(self):
        with tempfile.TemporaryDirectory() as work:
            base = Path(work)
            (base / "archived_mdd.csv").write_bytes((ROOT / "archived_mdd.csv").read_bytes())
            with (ROOT / "fold_metrics.csv").open(encoding="utf-8") as stream:
                records = list(csv.reader(stream))
            records[2] = records[1]
            with (base / "fold_metrics.csv").open("w", newline="", encoding="utf-8") as stream:
                csv.writer(stream).writerows(records)
            with self.assertRaisesRegex(ValueError, "five unique folds"):
                load_inputs(base)
