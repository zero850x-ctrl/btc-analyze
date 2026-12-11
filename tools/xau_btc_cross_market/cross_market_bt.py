#!/usr/bin/env python3
"""Same engine, same rules, two markets.

Runs XAU HEAD `backtest.run_backtest` (push_eligible gate, breakout-only market
entries, momentum-hold exit, single position, cooldown 6) on gold and on BTC
with zero slippage, then applies each market's real cost per trade in R:

    cost_R = 2 * per_side_cost / |entry - stop|
      gold: per_side_cost = $0.15 (XAU backtest SLIPPAGE_TICKS)
      BTC : per_side_cost = 0.1% * entry (Binance spot taker, mainnet)

Requires a checkout of xauusd-analyze-v3 (needs its analyze_v3.py + backtest.py).
Looked up in order: env `XAUUSD_ANALYZE_V3`, sibling `../xauusd-analyze-v3`,
`~/.hermes/skills/trading/xauusd-technical-analysis` (XAU cron workdir).

Usage:
  python tools/xau_btc_cross_market/cross_market_bt.py fetch
  python tools/xau_btc_cross_market/cross_market_bt.py run gold_h1 --window 300
  python tools/xau_btc_cross_market/cross_market_bt.py report
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd
import requests
import yfinance as yf

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
OUT = os.path.join(HERE, "out")
os.makedirs(DATA, exist_ok=True)
os.makedirs(OUT, exist_ok=True)

GOLD_SIDE_COST_USD = 0.15
BTC_SIDE_FEE = 0.001


def _xau_repo():
    env = os.environ.get("XAUUSD_ANALYZE_V3")
    if env:
        if os.path.isfile(os.path.join(env, "backtest.py")):
            return env
        sys.exit(f"XAUUSD_ANALYZE_V3={env} has no backtest.py")
    btc_root = os.path.dirname(os.path.dirname(HERE))
    for cand in (
        os.path.join(os.path.dirname(btc_root), "xauusd-analyze-v3"),
        os.path.expanduser("~/.hermes/skills/trading/xauusd-technical-analysis"),
    ):
        if os.path.isfile(os.path.join(cand, "backtest.py")):
            return cand
    sys.exit("Need a xauusd-analyze-v3 checkout with backtest.py — set XAUUSD_ANALYZE_V3")


XAU_REPO = _xau_repo()
os.environ.setdefault("BT_DAILY_MODE", "completed")
sys.path.insert(0, XAU_REPO)
import analyze_v3 as av3  # noqa: E402
import backtest as bt  # noqa: E402

bt.SLIPPAGE_TICKS = 0.0


def binance_klines(symbol, interval, start, end):
    url = "https://api.binance.com/api/v3/klines"
    start_ms = int(pd.Timestamp(start).timestamp() * 1000)
    end_ms = int(pd.Timestamp(end).timestamp() * 1000)
    rows = []
    cur = start_ms
    while cur < end_ms:
        r = requests.get(url, params=dict(symbol=symbol, interval=interval, startTime=cur,
                                          endTime=end_ms, limit=1000), timeout=30)
        r.raise_for_status()
        chunk = r.json()
        if not chunk:
            break
        rows += chunk
        cur = chunk[-1][0] + 1
        if len(chunk) < 1000:
            break
        time.sleep(0.15)
    df = pd.DataFrame(rows, columns=["t", "Open", "High", "Low", "Close", "Volume",
                                     "ct", "qv", "n", "tb", "tq", "x"])
    df.index = pd.to_datetime(df["t"], unit="ms", utc=True)
    df = df[["Open", "High", "Low", "Close", "Volume"]].astype(float)
    return df[~df.index.duplicated()].sort_index()


def yf_bars(ticker, period, interval):
    df = yf.download(ticker, period=period, interval=interval, progress=False, auto_adjust=False)
    df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
    df = df.dropna(subset=["Close"])
    return df[["Open", "High", "Low", "Close", "Volume"]].astype(float)


def save(df, name):
    p = os.path.join(DATA, name + ".csv")
    df.to_csv(p, index_label="dt")
    print(f"  {name}: {len(df)} rows {df.index[0]} -> {df.index[-1]}")


def load(name):
    df = pd.read_csv(os.path.join(DATA, name + ".csv"))
    idx = pd.to_datetime(df["dt"], utc=True)
    df = df.drop(columns=["dt"])
    df.index = idx
    return df


def cmd_fetch():
    now = pd.Timestamp.now(tz="UTC").floor("30min")
    print(f"[xau repo] {XAU_REPO}")
    print("[gold] GC=F (XAU backtest's own source)")
    g30 = yf_bars("GC=F", "60d", "30m")
    g1h = yf_bars("GC=F", "730d", "60m")
    gd = yf_bars("GC=F", "1100d", "1d")
    save(g30, "gold_m30")
    save(g1h, "gold_h1")
    save(gd, "gold_d1")
    print("[btc] Binance BTCUSDT")
    s30 = g30.index[0].tz_convert("UTC").floor("30min")
    s1h = g1h.index[0].tz_convert("UTC").floor("1h")
    b30 = binance_klines("BTCUSDT", "30m", s30, now)
    b1h = binance_klines("BTCUSDT", "1h", s1h, now)
    bd = binance_klines("BTCUSDT", "1d", s1h - pd.Timedelta(days=400), now)
    save(b30, "btc_m30")
    save(b1h, "btc_h1")
    save(bd, "btc_d1")


DATASETS = {
    "gold_m30": ("gold_m30", "gold_d1", "gold"),
    "gold_h1": ("gold_h1", "gold_d1", "gold"),
    "btc_m30": ("btc_m30", "btc_d1", "btc"),
    "btc_h1": ("btc_h1", "btc_d1", "btc"),
}


def run_backtest_window(df_bars, df_day, window):
    """XAU run_backtest with a trailing window instead of the expanding one."""
    if not window:
        return bt.run_backtest(df_bars, df_day)
    import inspect
    src = inspect.getsource(bt.run_backtest)
    old = "window = df_bars.iloc[:i+1]"
    assert src.count(old) == 1, "XAU run_backtest window line changed"
    src = src.replace(old, "window = df_bars.iloc[max(0, i + 1 - _WINDOW):i+1]")
    ns = dict(bt.__dict__)
    ns["_WINDOW"] = window
    exec(compile(src, "run_backtest_windowed", "exec"), ns)
    return ns["run_backtest"](df_bars, df_day)


def cmd_run(name, window):
    bars_name, day_name, market = DATASETS[name]
    df_bars = av3.add_indicators(load(bars_name))
    df_day = av3.add_indicators(load(day_name))
    t0 = time.time()
    trades = run_backtest_window(df_bars, df_day, window)
    dt = time.time() - t0
    rows = []
    for t in trades:
        risk = abs(t.entry_price - t.stop_price)
        if risk <= 0:
            continue
        side_cost = GOLD_SIDE_COST_USD if market == "gold" else BTC_SIDE_FEE * t.entry_price
        rows.append({
            "entry_date": str(t.entry_date), "exit_date": str(t.exit_date),
            "side": t.side, "pattern": t.pattern_type, "entry_mode": t.entry_mode,
            "entry": t.entry_price, "stop": t.stop_price, "tp1": t.tp1_price,
            "tp2": t.tp2_price, "atr": t.atr, "risk": risk,
            "risk_pct": risk / t.entry_price * 100, "risk_atr": risk / t.atr if t.atr else None,
            "atr_pct": t.atr / t.entry_price * 100,
            "rr_tp1_plan": abs(t.tp1_price - t.entry_price) / risk,
            "gross_r": t.rr_achieved, "cost_r": 2 * side_cost / risk,
            "exit_reason": t.exit_reason, "tp1_hit": t.tp1_hit, "tp2_hit": t.tp2_hit,
            "bars_held": t.bars_held, "aligned": t.daily_aligned,
        })
    meta = {"dataset": name, "market": market, "window": window, "bars": len(df_bars),
            "xau_repo": XAU_REPO, "first": str(df_bars.index[0]), "last": str(df_bars.index[-1]),
            "seconds": round(dt, 1), "n_trades": len(rows),
            "daily_mode": bt.daily_mode(),
            "exit_model": av3.exit_model_name(av3.MOMENTUM_HOLD_EXIT, av3.HYBRID_EXIT)}
    tag = f"{name}_w{window or 'exp'}"
    if meta["daily_mode"] != "completed" or meta["exit_model"] != "momentum-hold":
        tag += f"_{meta['daily_mode']}_{meta['exit_model']}"
    with open(os.path.join(OUT, tag + ".json"), "w") as f:
        json.dump({"meta": meta, "trades": rows}, f, indent=1, default=str)
    print(json.dumps(meta))


def stats(rs):
    rs = np.asarray(rs, dtype=float)
    n = len(rs)
    if n == 0:
        return None
    mean = rs.mean()
    sd = rs.std(ddof=1) if n > 1 else 0.0
    t = mean / (sd / np.sqrt(n)) if sd > 0 else 0.0
    wins, losses = rs[rs > 0], rs[rs <= 0]
    pf = wins.sum() / abs(losses.sum()) if losses.sum() != 0 else float("inf")
    return {"n": n, "wr": (rs > 0).mean() * 100, "mean": mean, "t": t, "pf": pf,
            "sum": rs.sum(), "avg_win": wins.mean() if len(wins) else 0.0,
            "avg_loss": losses.mean() if len(losses) else 0.0}


def fmt(label, s):
    if not s:
        return f"  {label:34} (no trades)"
    return (f"  {label:34} n={s['n']:4d}  win {s['wr']:5.1f}%  meanR {s['mean']:+.3f}  "
            f"t {s['t']:+5.2f}  PF {s['pf']:5.2f}  sumR {s['sum']:+7.2f}  "
            f"avgW {s['avg_win']:+.2f} avgL {s['avg_loss']:+.2f}")


def cmd_report():
    for fn in sorted(os.listdir(OUT)):
        if not fn.endswith(".json"):
            continue
        d = json.load(open(os.path.join(OUT, fn)))
        m, tr = d["meta"], d["trades"]
        print(f"\n=== {fn}  bars={m['bars']} {m['first'][:10]}..{m['last'][:10]}  "
              f"{m['seconds']}s  daily={m['daily_mode']} exit={m['exit_model']}")
        if not tr:
            print("  (no trades)")
            continue
        df = pd.DataFrame(tr)
        print(f"  median ATR%={df.atr_pct.median():.3f}  risk%={df.risk_pct.median():.3f}  "
              f"risk/ATR={df.risk_atr.median():.2f}  planned TP1 RR={df.rr_tp1_plan.median():.2f}  "
              f"cost_R median={df.cost_r.median():.3f} mean={df.cost_r.mean():.3f}")
        print(fmt("gross (zero cost)", stats(df.gross_r)))
        print(fmt("net (market cost)", stats(df.gross_r - df.cost_r)))
        for side in ("BUY", "SELL"):
            sub = df[df.side == side]
            print(fmt(f"gross {side}", stats(sub.gross_r)))
        print("  exits:", df.exit_reason.value_counts().to_dict(),
              f" TP1 hit {df.tp1_hit.mean() * 100:.0f}%")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fetch", "run", "report"])
    ap.add_argument("dataset", nargs="?")
    ap.add_argument("--window", type=int, default=0)
    a = ap.parse_args()
    if a.cmd == "fetch":
        cmd_fetch()
    elif a.cmd == "run":
        cmd_run(a.dataset, a.window)
    else:
        cmd_report()


if __name__ == "__main__":
    main()