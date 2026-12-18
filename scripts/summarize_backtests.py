"""Backtesting.py HTML 결과를 포트폴리오용 표와 SVG로 요약한다."""

from __future__ import annotations

import argparse
import base64
import csv
import gzip
import html
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from statistics import fmean, pstdev

import numpy as np


HTML_PATTERN = "test_df_backtest_results_fold_*.html"
CSV_FIELDS = [
    "ticker",
    "fold",
    "test_start",
    "test_end",
    "bars",
    "model_return_pct",
    "buy_hold_return_pct",
    "excess_return_pct",
    "max_drawdown_pct",
    "trades",
    "wins",
    "losses",
    "win_rate_pct",
    "best_trade_pct",
    "worst_trade_pct",
]


def decode_array(value):
    if not isinstance(value, dict) or value.get("type") != "ndarray":
        return value

    array = value.get("array")
    if isinstance(array, list):
        return np.asarray(array)
    if not isinstance(array, dict) or array.get("type") != "bytes":
        raise ValueError("지원하지 않는 Bokeh ndarray 형식입니다.")

    raw = gzip.decompress(base64.b64decode(array["data"]))
    dtype = np.dtype(value["dtype"]).newbyteorder("<")
    return np.frombuffer(raw, dtype=dtype).reshape(value["shape"])


def collect_data_sources(value, output):
    if isinstance(value, dict):
        if value.get("name") == "ColumnDataSource":
            data = value.get("attributes", {}).get("data", {})
            entries = data.get("entries", []) if isinstance(data, dict) else []
            output.append({key: decode_array(item) for key, item in entries})
        for child in value.values():
            collect_data_sources(child, output)
    elif isinstance(value, list):
        for child in value:
            collect_data_sources(child, output)


def parse_document(path: Path):
    source = path.read_text(encoding="utf-8")
    blocks = re.findall(
        r'<script[^>]*type="application/json"[^>]*>(.*?)</script>',
        source,
        re.DOTALL,
    )
    if not blocks:
        raise ValueError(f"Bokeh JSON을 찾을 수 없습니다: {path}")

    document = json.loads(html.unescape(blocks[0]))
    data_sources = []
    collect_data_sources(document, data_sources)
    return data_sources


def percent(value):
    return round(float(value), 4)


def replay_saved_fold(market):
    """Replay archived daily signals using the original strategy and open positions."""
    import pandas as pd
    from backtesting import Backtest
    from CV_ESN import PredictedSignalStrategy

    columns = ["Open", "High", "Low", "Close", "Volume"]
    required = set(columns + ["datetime", "signal_0_0"])
    if not required.issubset(market):
        raise ValueError(f"가격 또는 매매 신호 누락: {sorted(required - market.keys())}")
    index = pd.to_datetime(market["datetime"], unit="ms")
    if index.has_duplicates or not index.is_monotonic_increasing:
        raise ValueError("가격 시점 중복 또는 순서 오류")
    bars = pd.DataFrame({key: market[key] for key in columns}, index=index)
    bars["Predicted_Signals"] = market["signal_0_0"]
    if not bars["Predicted_Signals"].isin([-1, 0, 1]).all():
        raise ValueError("알 수 없는 매매 신호")
    return Backtest(
        bars, PredictedSignalStrategy, cash=10000, commission=0.002,
        exclusive_orders=False, trade_on_close=False, finalize_trades=False,
    ).run()


def extract_fold_metrics(path: Path, ticker: str, *, replay_missing=False):
    data_sources = parse_document(path)
    market = next(
        (
            source
            for source in data_sources
            if {"Close", "datetime"}.issubset(source)
        ),
        None,
    )
    if market is None:
        available = [sorted(source) for source in data_sources if source]
        raise ValueError(f"가격·자산 데이터가 없습니다: {path} / {available}")
    trades = next(
        (source for source in data_sources if "returns" in source),
        None,
    )

    close = np.asarray(market["Close"], dtype=float)
    timestamps = np.asarray(market["datetime"], dtype=np.int64)
    if len(close) == 0:
        raise ValueError(f"가격 데이터가 비어 있습니다: {path}")

    if "equity" in market:
        equity = np.asarray(market["equity"], dtype=float)
        peak = np.maximum.accumulate(equity)
        drawdown = (equity / peak - 1.0) * 100.0
        model_return = (equity[-1] / equity[0] - 1.0) * 100.0
        max_drawdown = drawdown.min()
    else:
        if not replay_missing:
            raise ValueError(f"자산 곡선 누락: {path}. 원본 실행 설정 확인 후 --replay-missing 사용")
        stats = replay_saved_fold(market)
        model_return = stats["Return [%]"]
        max_drawdown = stats["Max. Drawdown [%]"]
        closed = 0 if trades is None else len(trades["returns"])
        if stats["# Trades"] != closed:
            raise ValueError(f"재계산 결과의 청산 건수가 다릅니다: {path}")
    buy_hold_return = (close[-1] / close[0] - 1.0) * 100.0

    trade_returns = (
        np.asarray(trades["returns"], dtype=float) * 100.0
        if trades is not None
        else np.asarray([], dtype=float)
    )
    wins = int((trade_returns > 0).sum())
    losses = int((trade_returns <= 0).sum())

    fold_match = re.search(r"fold_(\d+)", path.stem)
    if not fold_match:
        raise ValueError(f"파일명에서 폴드 번호를 찾을 수 없습니다: {path.name}")

    to_date = lambda timestamp: datetime.fromtimestamp(
        int(timestamp) / 1000, tz=timezone.utc
    ).date().isoformat()

    return {
        "ticker": ticker,
        "fold": int(fold_match.group(1)),
        "test_start": to_date(timestamps[0]),
        "test_end": to_date(timestamps[-1]),
        "bars": len(close),
        "model_return_pct": percent(model_return),
        "buy_hold_return_pct": percent(buy_hold_return),
        "excess_return_pct": percent(model_return - buy_hold_return),
        "max_drawdown_pct": percent(max_drawdown),
        "trades": len(trade_returns),
        "wins": wins,
        "losses": losses,
        "win_rate_pct": percent(wins / len(trade_returns) * 100.0)
        if len(trade_returns)
        else None,
        "best_trade_pct": percent(trade_returns.max()) if len(trade_returns) else None,
        "worst_trade_pct": percent(trade_returns.min()) if len(trade_returns) else None,
    }


def summarize(rows):
    model_returns = [row["model_return_pct"] for row in rows]
    buy_hold_returns = [row["buy_hold_return_pct"] for row in rows]
    drawdowns = [row["max_drawdown_pct"] for row in rows]
    excess_returns = [row["excess_return_pct"] for row in rows]

    return {
        "fold_count": len(rows),
        "mean_model_return_pct": percent(fmean(model_returns)),
        "std_model_return_pct": percent(pstdev(model_returns)),
        "mean_buy_hold_return_pct": percent(fmean(buy_hold_returns)),
        "mean_excess_return_pct": percent(fmean(excess_returns)),
        "mean_max_drawdown_pct": percent(fmean(drawdowns)),
        "positive_model_folds": sum(value > 0 for value in model_returns),
        "outperformed_buy_hold_folds": sum(value > 0 for value in excess_returns),
        "total_trades": sum(row["trades"] for row in rows),
    }


def write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def svg_bar_chart(path: Path, title: str, labels, series, colors, y_label: str):
    width, height = 1000, 520
    left, right, top, bottom = 90, 30, 70, 90
    plot_width = width - left - right
    plot_height = height - top - bottom
    all_values = [value for values in series.values() for value in values] + [0]
    minimum, maximum = min(all_values), max(all_values)
    target = (maximum - minimum) / 6 or 1
    base = 10 ** math.floor(math.log10(target))
    step = next(k * base for k in (1, 2, 2.5, 5, 10) if k * base >= target)
    minimum = math.floor(minimum / step) * step - 0.5 * step
    maximum = math.ceil(maximum / step) * step + 0.5 * step

    def y(value):
        return top + (maximum - value) / (maximum - minimum) * plot_height

    groups = len(labels)
    names = list(series)
    group_width = plot_width / groups
    bar_width = min(48, group_width * 0.7 / len(names))
    zero_y = y(0)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{width/2}" y="34" text-anchor="middle" font-family="Arial, sans-serif" font-size="24" font-weight="700" fill="#172033">{html.escape(title)}</text>',
        f'<line x1="{left}" y1="{zero_y:.2f}" x2="{width-right}" y2="{zero_y:.2f}" stroke="#94a3b8" stroke-width="1"/>',
        f'<text x="22" y="{height/2}" transform="rotate(-90 22 {height/2})" text-anchor="middle" font-family="Arial, sans-serif" font-size="14" fill="#475569">{html.escape(y_label)}</text>',
    ]

    for tick in np.arange(minimum + 0.5 * step, maximum, step):
        if abs(tick) < step * 1e-8:
            tick = 0
        tick_y = y(tick)
        parts.append(
            f'<line x1="{left}" y1="{tick_y:.2f}" x2="{width-right}" y2="{tick_y:.2f}" stroke="#e2e8f0" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{left-12}" y="{tick_y+5:.2f}" text-anchor="end" font-family="Arial, sans-serif" font-size="12" fill="#64748b">{tick:g}</text>'
        )

    for group_index, label in enumerate(labels):
        center = left + group_width * (group_index + 0.5)
        start = center - bar_width * len(names) / 2
        for series_index, name in enumerate(names):
            value = series[name][group_index]
            value_y = y(value)
            rect_y = min(zero_y, value_y)
            rect_height = max(abs(zero_y - value_y), 1)
            x = start + series_index * bar_width
            parts.append(
                f'<rect x="{x:.2f}" y="{rect_y:.2f}" width="{bar_width-4:.2f}" height="{rect_height:.2f}" rx="3" fill="{colors[name]}"/>'
            )
            if bar_width < 34:
                continue
            text_y = value_y - 8 if value >= 0 else value_y + 17
            parts.append(
                f'<text x="{x+(bar_width-4)/2:.2f}" y="{text_y:.2f}" text-anchor="middle" font-family="Arial, sans-serif" font-size="13" fill="#334155">{value:.2f}</text>'
            )
        parts.append(
            f'<text x="{center:.2f}" y="{height-bottom+28}" text-anchor="middle" font-family="Arial, sans-serif" font-size="15" font-weight="600" fill="#334155">{html.escape(label)}</text>'
        )

    legend_x = (width - 155 * (len(names) - 1) - 102) / 2
    for index, name in enumerate(names):
        x = legend_x + index * 155
        parts.append(f'<rect x="{x}" y="{height-34}" width="14" height="14" rx="2" fill="{colors[name]}"/>')
        parts.append(f'<text x="{x+21}" y="{height-22}" font-family="Arial, sans-serif" font-size="15" fill="#334155">{html.escape(name)}</text>')

    parts.append("</svg>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(parts), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results_dir", help="예: runs/run01 (종목별 backtests 폴더의 상위 경로)")
    parser.add_argument(
        "--replay-missing", action="store_true",
        help="자산 곡선이 없는 기존 일봉 HTML에 저장된 신호를 원래 매매 조건으로 재실행",
    )
    args = parser.parse_args()
    results_dir = Path(args.results_dir).resolve()
    published = Path(__file__).resolve().parents[1] / "results"
    if results_dir in (published, published / "capstone"):
        parser.error("공개 자료와 별도로 runs/run01 같은 실험 폴더를 지정하세요.")

    all_rows = []
    ticker_summaries = {}
    for ticker_dir in sorted(path for path in results_dir.iterdir() if path.is_dir()):
        html_files = sorted(
            (ticker_dir / "backtests").glob(HTML_PATTERN),
            key=lambda path: int(re.search(r"fold_(\d+)", path.stem).group(1)),
        )
        if not html_files:
            continue
        rows = [extract_fold_metrics(path, ticker_dir.name, replay_missing=args.replay_missing) for path in html_files]
        write_csv(ticker_dir / "fold_metrics.csv", rows)
        summary = summarize(rows)
        summary["ticker"] = ticker_dir.name
        (ticker_dir / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        all_rows.extend(rows)
        ticker_summaries[ticker_dir.name] = summary

    if not all_rows:
        raise SystemExit("요약할 백테스트 HTML이 없습니다.")

    write_csv(results_dir / "fold_metrics.csv", all_rows)
    (results_dir / "summary.json").write_text(
        json.dumps(ticker_summaries, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    labels = list(ticker_summaries)
    svg_bar_chart(
        results_dir / "figures" / "return_comparison.svg",
        "Mean Return by Ticker",
        labels,
        {
            "GA-TA-ESN": [ticker_summaries[label]["mean_model_return_pct"] for label in labels],
            "Buy & Hold": [ticker_summaries[label]["mean_buy_hold_return_pct"] for label in labels],
        },
        {"GA-TA-ESN": "#16a34a", "Buy & Hold": "#2563eb"},
        "Return (%)",
    )
    svg_bar_chart(
        results_dir / "figures" / "drawdown_comparison.svg",
        "Mean Maximum Drawdown by Ticker",
        labels,
        {"MDD": [ticker_summaries[label]["mean_max_drawdown_pct"] for label in labels]},
        {"MDD": "#dc2626"},
        "Maximum Drawdown (%)",
    )

    print(json.dumps(ticker_summaries, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
