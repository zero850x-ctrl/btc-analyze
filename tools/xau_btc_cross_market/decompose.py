#!/usr/bin/env python3
"""Daily-mode (look-ahead) x exit-model grid summary for the H1 runs."""
import json
import os

import numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
TAGS = ["gold_h1_w300", "gold_h1_w300_completed_fixed-tp2", "gold_h1_w300_legacy_momentum-hold",
        "gold_h1_w300_legacy_fixed-tp2", "btc_h1_w300", "btc_h1_w300_legacy_momentum-hold",
        "btc_h1_w300_legacy_fixed-tp2"]


def s(v):
    v = np.asarray(v, float)
    sd = v.std(ddof=1)
    return f"n={len(v):4d} win {np.mean(v > 0) * 100:5.1f}%  meanR {v.mean():+.3f}  t {v.mean() / (sd / np.sqrt(len(v))):+5.2f}"


for tag in TAGS:
    p = os.path.join(OUT, tag + ".json")
    if not os.path.exists(p):
        print(tag, "missing")
        continue
    d = json.load(open(p))
    tr, m = d["trades"], d["meta"]
    g = [t["gross_r"] for t in tr]
    n = [t["gross_r"] - t["cost_r"] for t in tr]
    print(f"{tag:36} daily={m['daily_mode']:9} exit={m['exit_model']:13} gross {s(g)} | net meanR {np.mean(n):+.3f}")