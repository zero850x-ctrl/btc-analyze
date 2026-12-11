# XAU vs BTC 同引擎對照 — 2026-12-11

> 回答「黃金 branch 賺、BTC branch 蝕 — 係咪策略問題？」  
> 工具：`tools/xau_btc_cross_market/`（用 XAU `backtest.run_backtest` + `push_eligible`，唔用 BTC live 層）

## 方法（一句）

同一套 **xauusd-analyze-v3** 回測引擎、`BT_DAILY_MODE=completed`（無日線 look-ahead）、預設 **momentum-hold** 出場；毛利零成本，再分別扣 **黃金 $0.15/邊** vs **BTC taker 0.1%/邊** 換算成 **cost_R**。

## 核心數字（2026-12-11 本機重跑）

| 樣本 | 黃金 gross meanR | BTC gross meanR | 黃金 net | BTC net | 典型 cost_R (中位) |
|---|---|---|---|---|---|
| H1 ~2y (w300) | +0.071 (n=135) | +0.035 (n=183) | **+0.059** | **−0.129** | 0.009 vs **0.139** |
| M30 ~70d | −0.194 (n=18) | +0.258 (n=27) | −0.204 | +0.038 | 0.010 vs 0.181 |

- **H1**：兩邊「零成本毛利」都接近打和（t≈0.7 / 0.4），**BTC 一計 mainnet 手續費就整段轉負**；黃金幾乎唔變。
- **M30 近期窗**：BTC 毛利好睇，但 n 細、且 live 層另有 RR gate / 限價 / 手續費真相（見 `BTC_FEE_TRUTH_FINDINGS.md`）。

## 結論（策略 vs 執行）

1. **唔係「BTC 引擎完全唔識形態、黃金識」咁簡單** — 長樣本 H1 上，兩市 **gross edge 都偏弱**，黃金略好但 statistical noise 範圍內（month-block bootstrap 95% CI 都跨 0）。
2. **BTC 蝕多過賺嘅主因係結構性成本 + live 適配差**，唔係单靠「參數 tune 一下就追上黃金」：
   - **cost_R**：同樣 ~1R 止損、TP1≈1:1，BTC 每筆成本 ≈ **0.14–0.22R**，黃金 ≈ **0.01R**（`RESEARCH_SUMMARY.md` §2.1 同方向）。
   - **live 層**：BTC 用舊 vendor `analyze_v3`、缺 `push_eligible` / post-spike / kline 全套 gate；`btc_engine.py` 另加 RR≥1.2 on **TP1 only** → 實質停擺或負 EV 單（`RR_GATE_STRUCTURAL_FINDINGS.md`）。
   - **手續費會將贏單變蝕單**：testnet 記錄零 fee，mainnet 回放勝率 48%→8%（`BTC_FEE_TRUTH_FINDINGS.md`）。
3. **黃金「賺」亦唔等於呢個 M30/H1 對照全部正**：  
   - 無 look-ahead 嘅 **5y PAXG H1** baseline 仍係正（PF≈1.15，avg_rr≈0.04），但 mentor 合併樣本長期亦曾微負。  
   - `BT_DAILY_MODE=legacy`（當日完整日線 = look-ahead）會 **抬高** gold/btc 回測 gross（見 `decompose.py` 輸出）— 唔可以當 live 真相。

## 同 BTC branch 文檔嘅關係

| 現象 | 更貼近解釋 |
|---|---|
| 主引擎 testnet 蝕 | 費後負 EV + 細贏單 / RR 結構（策略經濟學），唔係單一 bug |
| RR gate 0 單 | Gate 係症狀；改 blended gate 唔創造 edge（`feat/rr-blended-gate` 結論）|
| 馬丁 L3 蝕 | 獨立系統；與形態引擎無關 |
| 60/40 再平衡 | 研究結論裡唯一結構性較穩嘅方向（`RESEARCH_SUMMARY.md` §5）|

## 重跑

```bash
export XAUUSD_ANALYZE_V3=/path/to/xauusd-analyze-v3   # 含 backtest.py
cd btc-analyze
python tools/xau_btc_cross_market/cross_market_bt.py fetch
python tools/xau_btc_cross_market/cross_market_bt.py run gold_h1 --window 300
python tools/xau_btc_cross_market/cross_market_bt.py run btc_h1 --window 300
python tools/xau_btc_cross_market/cross_market_bt.py report
python tools/xau_btc_cross_market/robustness.py gold_h1_w300 btc_h1_w300
```

大型 `data/`、`out/` 已 gitignore，結果 JSON 留本地即可。