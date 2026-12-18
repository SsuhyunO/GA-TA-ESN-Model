import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.summarize_backtests import extract_fold_metrics


class ArchivedMetricsTest(unittest.TestCase):
    def metrics(self, signals, replay=True):
        prices = [100, 100, 100, 90, 120]
        source = {c: prices for c in ("Open", "High", "Low", "Close")}
        source.update(datetime=[86400000 * i for i in range(5)], Volume=[100] * 5)
        if signals is not None:
            source["signal_0_0"] = signals
        with patch("scripts.summarize_backtests.parse_document", return_value=[source]):
            return extract_fold_metrics(Path("fold_1.html"), "DEMO", replay_missing=replay)

    def test_missing_curve_requires_confirmation(self):
        with self.assertRaisesRegex(ValueError, "자산 곡선 누락"):
            self.metrics([0] * 5, replay=False)

    def test_missing_signals_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "매매 신호 누락"):
            self.metrics(None)

    def test_open_position_changes_equity_without_closed_trades(self):
        row = self.metrics([0, -1, 0, 0, 0])
        self.assertEqual(row["trades"], 0)
        self.assertAlmostEqual(row["model_return_pct"], 6.534)
        self.assertAlmostEqual(row["max_drawdown_pct"], -3.366)
        self.assertIsNone(row["win_rate_pct"])

    def test_no_signal_means_cash_only(self):
        row = self.metrics([0] * 5)
        self.assertEqual(row["model_return_pct"], 0)
        self.assertEqual(row["max_drawdown_pct"], 0)
