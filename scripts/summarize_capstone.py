"""Rebuild capstone tables and figures from the archived notebook values."""

import csv
import json
from math import isfinite
from pathlib import Path
from statistics import fmean

from scripts.summarize_backtests import svg_bar_chart

ROOT = Path(__file__).resolve().parents[1] / "results" / "capstone"
TICKERS = "AAPL AMD CAT JNJ JPM KO MU NKE TSLA XOM".split()
MODELS = ("esn", "xgboost", "buy_hold")
LABELS = {"esn": "GA-TA-ESN", "xgboost": "XGBoost", "buy_hold": "Buy & Hold"}
COLORS = {"GA-TA-ESN": "#087f78", "XGBoost": "#5269ad", "Buy & Hold": "#cb7821"}


def read_table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def load_inputs(source):
    folds = read_table(source / "fold_metrics.csv")
    mdd = read_table(source / "archived_mdd.csv")
    expected = [(ticker, i) for ticker in TICKERS for i in range(1, 6)]
    if sorted((r["ticker"], int(r["fold"])) for r in folds) != expected:
        raise ValueError("Expected five unique folds per capstone ticker")
    if sorted(r["ticker"] for r in mdd) != TICKERS:
        raise ValueError("Expected one archived MDD row per capstone ticker")
    for table, columns in [(folds, [m + "_return_pct" for m in MODELS]),
                           (mdd, [m + "_mean_mdd_pct" for m in MODELS[:2]])]:
        for row in table:
            for key in columns:
                value = float(row[key])
                if not isfinite(value) or ("mdd" in key and not -100 <= value <= 0):
                    raise ValueError(f"Invalid {key} for {row['ticker']}")
                row[key] = value
    return folds, {r["ticker"]: r for r in mdd}


def returns(rows):
    return {m + "_mean_return_pct": round(fmean(r[m + "_return_pct"] for r in rows), 4)
            for m in MODELS}


def summarize(rows):
    return {
        "fold_count": len(rows),
        **returns(rows),
        "esn_positive": sum(r["esn_return_pct"] > 0 for r in rows),
        "esn_above_buy_hold": sum(r["esn_return_pct"] > r["buy_hold_return_pct"] for r in rows),
    }


def build(source=ROOT, output=ROOT):
    folds, mdd = load_inputs(source)
    tickers = []
    for ticker in TICKERS:
        rows = [r for r in folds if r["ticker"] == ticker]
        tickers.append({"ticker": ticker, "fold_count": len(rows), **returns(rows), **mdd[ticker]})

    negative = [r for r in folds if r["buy_hold_return_pct"] < 0]
    positive = [r for r in folds if r["buy_hold_return_pct"] > 0]
    if len(negative) + len(positive) != len(folds):
        raise ValueError("Zero returns need a separate group")
    summary = {
        "overall": summarize(folds),
        "buy_hold_negative": summarize(negative),
        "buy_hold_positive": summarize(positive),
        "mean_of_ticker_mdd_pct": {
            m: round(fmean(t[m + "_mean_mdd_pct"] for t in tickers), 6) for m in MODELS[:2]
        },
    }
    output.mkdir(parents=True, exist_ok=True)
    with (output / "ticker_summary.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(tickers[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(tickers)
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    def chart(name, title, labels, data, metric, models, axis):
        series = {LABELS[m]: [row[m + metric] for row in data] for m in models}
        svg_bar_chart(output / "figures" / name, title, labels, series, COLORS, axis)

    chart("return_comparison.svg", "Mean return per test window", TICKERS, tickers,
          "_mean_return_pct", MODELS, "Return (%)")
    chart("drawdown_comparison.svg", "Mean maximum drawdown per test window", TICKERS, tickers,
          "_mean_mdd_pct", MODELS[:2], "Maximum drawdown (%)")
    chart("market_condition.svg", "Mean return by buy-and-hold outcome",
          [f"Buy & Hold < 0  (n = {len(negative)})", f"Buy & Hold > 0  (n = {len(positive)})"],
          [summary["buy_hold_negative"], summary["buy_hold_positive"]],
          "_mean_return_pct", MODELS, "Return (%)")
    return summary


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
