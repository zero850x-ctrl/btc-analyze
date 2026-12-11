#!/usr/bin/env python3
"""Robustness for the cross-market H1 runs: halves, block bootstrap, breakeven fee, families."""
import json
import os
import sys

import numpy as np
import pandas as pd

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
rng = np.random.default_rng(20261211)


def load(tag):
    d = json.load(open(os.path.join(OUT, tag + ".json")))
    df = pd.DataFrame(d["trades"])
    df["t"] = pd.to_datetime(df.entry_date, utc=True)
    df["month"] = df.t.dt.strftime("%Y-%m")
    df["net_r"] = df.gross_r - df.cost_r
    return df


def block_boot_mean(df, col, n=5000):
    months = df.month.unique()
    groups = {m: df.loc[df.month == m, col].to_numpy() for m in months}
    means = np.empty(n)
    for k in range(n):
        pick = rng.choice(months, size=len(months), replace=True)
        v = np.concatenate([groups[m] for m in pick])
        means[k] = v.mean() if len(v) else np.nan
    return np.nanpercentile(means, [2.5, 97.5])


def block_boot_diff(a, b, col_a, col_b, n=5000):
    ga = {m: a.loc[a.month == m, col_a].to_numpy() for m in a.month.unique()}
    gb = {m: b.loc[b.month == m, col_b].to_numpy() for m in b.month.unique()}
    ma, mb = list(ga), list(gb)
    out = np.empty(n)
    for k in range(n):
        va = np.concatenate([ga[m] for m in rng.choice(ma, size=len(ma))])
        vb = np.concatenate([gb[m] for m in rng.choice(mb, size=len(mb))])
        out[k] = va.mean() - vb.mean()
    return np.percentile(out, [2.5, 97.5])


def family(p):
    p = str(p)
    for k, f in (("Flag", "Flag"), ("Double", "Double"), ("Wedge", "Wedge"),
                 ("Triangle", "Triangle"), ("Channel", "Channel")):
        if k in p:
            return f
    return "other"


def line(label, v):
    v = np.asarray(v, dtype=float)
    if len(v) == 0:
        return f"  {label:26} n=   0"
    sd = v.std(ddof=1) if len(v) > 1 else 0
    t = v.mean() / (sd / np.sqrt(len(v))) if sd else 0
    return f"  {label:26} n={len(v):4d} win {np.mean(v > 0) * 100:5.1f}%  meanR {v.mean():+.3f}  t {t:+5.2f}"


def main():
    tags = sys.argv[1:] or ["gold_h1_w300", "btc_h1_w300"]
    dfs = {t: load(t) for t in tags}
    for tag, df in dfs.items():
        print(f"\n=== {tag}  ({df.t.min():%Y-%m-%d} .. {df.t.max():%Y-%m-%d}, {df.month.nunique()} months)")
        mid = df.t.min() + (df.t.max() - df.t.min()) / 2
        for name, sub in (("1st half", df[df.t < mid]), ("2nd half", df[df.t >= mid])):
            print(line(f"{name} gross", sub.gross_r) + "   |" + line("net", sub.net_r)[2:])
        lo, hi = block_boot_mean(df, "gross_r")
        nlo, nhi = block_boot_mean(df, "net_r")
        print(f"  month-block 95% CI  gross [{lo:+.3f}, {hi:+.3f}]   net [{nlo:+.3f}, {nhi:+.3f}]")
        k = (df.entry / df.risk).mean()
        be_fee = df.gross_r.mean() / (2 * k)
        print(f"  mean entry/risk = {k:.1f}  -> breakeven per-side cost = {be_fee * 100:.4f}% of price")
        df["fam"] = df.pattern.map(family)
        for fam, sub in df.groupby("fam"):
            print(line(f"{fam} gross", sub.gross_r) + "   |" + line("net", sub.net_r)[2:])
    if len(tags) >= 2:
        a, b = dfs[tags[0]], dfs[tags[1]]
        lo, hi = block_boot_diff(a, b, "gross_r", "gross_r")
        print(f"\n{tags[0]} - {tags[1]} gross meanR diff = {a.gross_r.mean() - b.gross_r.mean():+.3f}  "
              f"95% CI [{lo:+.3f}, {hi:+.3f}]")
        lo, hi = block_boot_diff(a, b, "net_r", "net_r")
        print(f"{tags[0]} - {tags[1]} net   meanR diff = {a.net_r.mean() - b.net_r.mean():+.3f}  "
              f"95% CI [{lo:+.3f}, {hi:+.3f}]")
        print(f"cost gap (mean cost_R) = {b.cost_r.mean() - a.cost_r.mean():+.3f}R per trade")


if __name__ == "__main__":
    main()