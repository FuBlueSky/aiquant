from __future__ import annotations

import os
from datetime import datetime, timedelta
from pathlib import Path

import akshare as ak
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
CSV_PATH = BASE_DIR / "兆易创新_603986_近一年日线数据.csv"
HTML_PATH = BASE_DIR / "兆易创新_603986_近一年数据展示.html"


def clear_proxy_env() -> None:
    for key in [
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
    ]:
        os.environ.pop(key, None)


def fetch_data() -> pd.DataFrame:
    clear_proxy_env()
    end_date = datetime.now().strftime("%Y%m%d")
    start_date = (datetime.now() - timedelta(days=370)).strftime("%Y%m%d")

    df = ak.stock_zh_a_hist_tx(
        symbol="sh603986",
        start_date=start_date,
        end_date=end_date,
        adjust="qfq",
    )
    if df.empty:
        raise RuntimeError("未获取到数据，请检查网络或数据源状态。")

    df = df.rename(
        columns={
            "date": "日期",
            "open": "开盘",
            "close": "收盘",
            "high": "最高",
            "low": "最低",
            "amount": "成交量",
        }
    )
    df.insert(1, "股票代码", "603986")
    df["涨跌额"] = df["收盘"].diff().fillna(0).round(2)
    df["涨跌幅"] = (df["收盘"].pct_change().fillna(0) * 100).round(2)
    df = df[["日期", "股票代码", "开盘", "收盘", "最高", "最低", "成交量", "涨跌幅", "涨跌额"]]
    return df


def fmt_num(value: float | int, digits: int = 2) -> str:
    return f"{value:,.{digits}f}"


def build_summary(df: pd.DataFrame) -> dict[str, str]:
    close = df["收盘"].astype(float)
    volume = df["成交量"].astype(float)
    high = df["最高"].astype(float)
    low = df["最低"].astype(float)

    first_close = float(close.iloc[0])
    last_close = float(close.iloc[-1])
    period_change = (last_close / first_close - 1) * 100 if first_close else 0.0

    return {
        "起始日期": str(df["日期"].iloc[0]),
        "结束日期": str(df["日期"].iloc[-1]),
        "区间涨跌幅": f"{period_change:.2f}%",
        "区间最高价": fmt_num(high.max()),
        "区间最低价": fmt_num(low.min()),
        "平均成交量": f"{volume.mean():,.0f}",
    }


def candlestick_svg(df: pd.DataFrame) -> str:
    width = 1240
    height = 700
    pad_left = 72
    pad_right = 30
    pad_top = 28
    pad_bottom = 60

    chart_w = width - pad_left - pad_right
    chart_h = height - pad_top - pad_bottom
    price_h = chart_h * 0.74
    volume_h = chart_h * 0.18
    volume_top = pad_top + chart_h * 0.78

    data = df.copy()
    data["开盘"] = data["开盘"].astype(float)
    data["收盘"] = data["收盘"].astype(float)
    data["最高"] = data["最高"].astype(float)
    data["最低"] = data["最低"].astype(float)
    data["成交量"] = data["成交量"].astype(float)

    highs = data["最高"].tolist()
    lows = data["最低"].tolist()
    volumes = data["成交量"].tolist()
    dates = data["日期"].tolist()

    min_price = min(lows)
    max_price = max(highs)
    max_volume = max(volumes)
    step = chart_w / max(len(data) - 1, 1)
    candle_w = max(2.5, step * 0.58)

    def x(i: int) -> float:
        return pad_left + i * step

    def y_price(v: float) -> float:
        return pad_top + (max_price - v) / (max_price - min_price or 1) * price_h

    grid_lines = []
    for i in range(6):
        y = pad_top + price_h * i / 5
        price = max_price - (max_price - min_price) * i / 5
        grid_lines.append(
            f'<line x1="{pad_left}" y1="{y:.2f}" x2="{width - pad_right}" y2="{y:.2f}" stroke="rgba(148,163,197,0.16)" />'
        )
        grid_lines.append(
            f'<text x="{pad_left - 10}" y="{y + 4:.2f}" fill="#94a3c5" font-size="12" text-anchor="end">{fmt_num(price)}</text>'
        )

    volume_bars = []
    candles = []
    for i, row in data.iterrows():
        open_p = float(row["开盘"])
        close_p = float(row["收盘"])
        high_p = float(row["最高"])
        low_p = float(row["最低"])
        vol = float(row["成交量"])

        xc = x(i)
        y_open = y_price(open_p)
        y_close = y_price(close_p)
        y_high = y_price(high_p)
        y_low = y_price(low_p)

        is_up = close_p >= open_p
        color = "#34d399" if is_up else "#fb7185"
        body_y = min(y_open, y_close)
        body_h = max(abs(y_close - y_open), 1.2)

        candles.append(
            f'<line x1="{xc:.2f}" y1="{y_high:.2f}" x2="{xc:.2f}" y2="{y_low:.2f}" stroke="{color}" stroke-width="1.6" />'
        )
        candles.append(
            f'<rect x="{(xc - candle_w / 2):.2f}" y="{body_y:.2f}" width="{candle_w:.2f}" height="{body_h:.2f}" rx="1.2" fill="{color}" opacity="0.92" />'
        )

        bar_h = volume_h * (vol / (max_volume or 1))
        bar_x = xc - candle_w / 2
        bar_y = volume_top + volume_h - bar_h
        volume_bars.append(
            f'<rect x="{bar_x:.2f}" y="{bar_y:.2f}" width="{candle_w:.2f}" height="{bar_h:.2f}" rx="1.2" fill="rgba(245,158,11,0.58)" />'
        )

    ticks = []
    for i in range(6):
        idx = round((len(data) - 1) * i / 5)
        tx = x(idx)
        ticks.append(
            f'<line x1="{tx:.2f}" y1="{pad_top + chart_h * 0.98:.2f}" x2="{tx:.2f}" y2="{pad_top + chart_h * 1.03:.2f}" stroke="rgba(148,163,197,0.24)" />'
        )
        ticks.append(
            f'<text x="{tx:.2f}" y="{pad_top + chart_h * 1.08:.2f}" fill="#94a3c5" font-size="12" text-anchor="middle">{dates[idx]}</text>'
        )

    return f"""
    <svg viewBox="0 0 {width} {height}" width="100%" height="{height}" preserveAspectRatio="none">
      <rect x="0" y="0" width="{width}" height="{height}" fill="transparent"></rect>
      {"".join(grid_lines)}
      <line x1="{pad_left}" y1="{pad_top + price_h:.2f}" x2="{width - pad_right}" y2="{pad_top + price_h:.2f}" stroke="rgba(148,163,197,0.24)" stroke-dasharray="4 4" />
      {"".join(volume_bars)}
      {"".join(candles)}
      <text x="{width - 170}" y="{pad_top + 14:.2f}" fill="#34d399" font-size="12">阳线 / 上涨</text>
      <text x="{width - 170}" y="{pad_top + 32:.2f}" fill="#fb7185" font-size="12">阴线 / 下跌</text>
      <text x="{width - 170}" y="{volume_top + 14:.2f}" fill="#f59e0b" font-size="12">成交量</text>
      <text x="{pad_left}" y="18" fill="#e8eefc" font-size="13">价格区间</text>
      <text x="{pad_left}" y="{volume_top + 18:.2f}" fill="#e8eefc" font-size="13">成交量区间</text>
      {"".join(ticks)}
    </svg>
    """


def build_html(df: pd.DataFrame) -> str:
    summary = build_summary(df)
    chart_svg = candlestick_svg(df)

    summary_cards = "\n".join(
        f"""
        <div class="stat">
          <div class="label">{k}</div>
          <div class="value">{v}</div>
        </div>
        """
        for k, v in summary.items()
    )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>兆易创新 603986 近一年数据展示</title>
  <style>
    :root {{
      --bg: #0b1020;
      --panel: rgba(14, 20, 40, 0.82);
      --panel-2: rgba(20, 28, 54, 0.92);
      --text: #e8eefc;
      --muted: #94a3c5;
      --accent: #7dd3fc;
      --accent-2: #f59e0b;
      --border: rgba(148, 163, 197, 0.22);
      --good: #34d399;
      --bad: #fb7185;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", sans-serif;
      background:
        radial-gradient(circle at top left, rgba(125, 211, 252, 0.18), transparent 32%),
        radial-gradient(circle at top right, rgba(245, 158, 11, 0.16), transparent 28%),
        linear-gradient(180deg, #0b1020 0%, #0f172a 100%);
      color: var(--text);
    }}
    .wrap {{
      max-width: 1440px;
      margin: 0 auto;
      padding: 28px 18px 40px;
    }}
    .hero {{
      display: grid;
      grid-template-columns: 1.3fr 1fr;
      gap: 18px;
      margin-bottom: 18px;
    }}
    .panel {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 20px;
      box-shadow: 0 16px 44px rgba(0, 0, 0, 0.28);
      backdrop-filter: blur(12px);
    }}
    .title-box {{ padding: 24px; }}
    h1 {{
      margin: 0 0 10px;
      font-size: clamp(28px, 4vw, 46px);
      line-height: 1.08;
    }}
    .subtitle {{
      margin: 0;
      color: var(--muted);
      font-size: 15px;
      line-height: 1.7;
    }}
    .stats {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
      padding: 18px;
    }}
    .stat {{
      background: var(--panel-2);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 16px;
    }}
    .stat .label {{
      color: var(--muted);
      font-size: 12px;
      margin-bottom: 8px;
      letter-spacing: 0.04em;
      text-transform: uppercase;
    }}
    .stat .value {{
      font-size: 22px;
      font-weight: 700;
    }}
    .panel-title {{
      margin: 0 0 14px;
      font-size: 18px;
    }}
    .chart-panel {{
      padding: 18px;
    }}
    .legend {{
      display: flex;
      gap: 16px;
      flex-wrap: wrap;
      color: var(--muted);
      font-size: 13px;
      margin-bottom: 10px;
    }}
    .legend span::before {{
      content: "";
      display: inline-block;
      width: 10px;
      height: 10px;
      border-radius: 999px;
      margin-right: 7px;
      vertical-align: middle;
    }}
    .legend .up::before {{ background: var(--good); }}
    .legend .down::before {{ background: var(--bad); }}
    .legend .volume::before {{ background: var(--accent-2); }}
    .chart {{
      width: 100%;
      overflow: hidden;
      border-radius: 16px;
      border: 1px solid var(--border);
      background: rgba(7, 10, 20, 0.45);
    }}
    .note {{
      color: var(--muted);
      font-size: 12px;
      margin-top: 10px;
      line-height: 1.7;
    }}
    @media (max-width: 1100px) {{
      .hero {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="hero">
      <section class="panel title-box">
        <h1>兆易创新 603986 近一年行情</h1>
      </section>
      <section class="panel stats">
        {summary_cards}
      </section>
    </div>

    <section class="panel chart-panel">
      <h2 class="panel-title">蜡烛图</h2>
      <div class="legend">
        <span class="up">阳线</span>
        <span class="down">阴线</span>
        <span class="volume">成交量</span>
      </div>
      <div class="chart">
        {chart_svg}
      </div>
      <div class="note">
        说明：蜡烛图按前复权日线生成；上方为价格区间，下方为成交量区间。当前页面不再显示日线明细表。
      </div>
    </section>
  </div>
</body>
</html>
"""


def main() -> None:
    df = fetch_data()
    df.to_csv(CSV_PATH, index=False, encoding="utf-8-sig")
    HTML_PATH.write_text(build_html(df), encoding="utf-8")
    print(f"已保存 CSV: {CSV_PATH}")
    print(f"已保存 HTML: {HTML_PATH}")
    print(f"记录数: {len(df)}")
    print(f"日期范围: {df['日期'].iloc[0]} ~ {df['日期'].iloc[-1]}")


if __name__ == "__main__":
    main()
