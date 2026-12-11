# XAU vs BTC 同引擎對照 — 2026-12-11（12-12 修訂）

> 問題：「黃金 branch 賺、BTC branch 蝕 — 係咪策略問題？」
>
> 答案：**係策略問題，但唔係 BTC 獨有。** 同一個引擎、同一套黃金推送規則，兩個市場嘅零成本毛利都 ≈ 0，
> 統計上分唔開。BTC 蝕主要因為每單成本以 R 計貴 ~15 倍，加上 BTC live 版揀咗比黃金規則更差嘅組合。
> 黃金回測睇落有 edge，大部分嚟自日線 look-ahead。
>
> 工具：`tools/xau_btc_cross_market/`（直接用 xauusd-analyze-v3 嘅 `push_eligible` + `backtest.run_backtest`，
> 唔經 BTC live 層）。冇改任何 production code、冇部署。
>
> 文中 `RESEARCH_SUMMARY.md` 喺 `research/design-overhaul` branch；黃金檔案路徑以 xauusd-analyze-v3 repo 為準。

## 結論先行

1. **毛利兩邊都 ≈ 0。** H1 約 2.4 年：黃金 +0.071R/單（t 0.71，n=135），BTC +0.035R/單（t 0.44，n=183）。
   差距 +0.036R，month-block 95% CI [−0.19, +0.25]，分唔開。
2. **BTC 蝕嘅主因係成本。** 同一套規則下每單成本中位數：黃金 0.009R，BTC 0.139R（約 15 倍）。
   淨利差距 +0.188R 入面有 +0.152R（約 81%）係成本。BTC 要打和，每邊成本要 ≤ 0.0215%；Binance 現貨 taker 係 0.1%。
3. **BTC live 版偏離咗黃金規則，而且偏向更差嘅方向。** 只做 Flag（兩個市場都係最差家族，而且止損最窄、成本最重）；
   冇用黃金嘅推送閘（kline 確認 / ALIGNED / post-spike / priority）；止損下限 0.8×ATR（實測成本約 0.35R/單）；
   預設限價回踩入場（黃金自己 5 年研究：回踩入場 PF 0.95）。
4. **黃金回測嘅「edge」大部分係 look-ahead。** 黃金 `backtest.py` 預設 `BT_DAILY_MODE=legacy`：日線趨勢用咗
   **當日完整 K 線**（凌晨 01:00 已經知當日收市）。同一批數據：黃金 +0.07R → +0.16–0.18R；
   BTC +0.035R → +0.31–0.32R（t 2.8–3.4，扣費後仲有 +0.15R）。喺 look-ahead 下 BTC 甚至「好過」黃金 ——
   差距係回測方法造成，唔係市場本身。
5. **手頭實盤證據唔支持「黃金穩定賺」。** 黃金馬丁 live 53 單 26 勝 27 負、equity −$78.28（`RESEARCH_SUMMARY.md` §3.1）；
   黃金主帳 ledger 喺 Mac `~/.hermes`，呢個 repo 睇唔到，未能核實。BTC 主引擎 25 單用 mainnet 費率回放：
   勝率 48% → 8%，meanR −0.317R → −0.855R（`BTC_FEE_TRUTH_FINDINGS.md`）。

## 方法

- **引擎**：xauusd-analyze-v3 main `a0a49fa`（2026-11-10）。`analyze_v3.py` 出 setup → `push_eligible` 過濾 →
  `backtest.run_backtest` 模擬（只做 breakout、收市價市價入場、單倉、6 bar 冷卻）。BTC 用**完全一樣**嘅黃金規則
  （包括黃金嘅 danger hour）。
- **日線**：預設 `BT_DAILY_MODE=completed`（只用已收市日線，冇 look-ahead）；`decompose.py` 另跑 legacy 對照。
- **出場**：預設 momentum-hold（TP1 平 1/3 → 剩餘推保本 + 1.5×ATR trail，同黃金 `paper_trade.py` 一致）；另跑 fixed-TP2 對照。
- **成本**：模擬時 slippage = 0（gross），之後每單扣 `cost_R = 2 × 每邊成本 ÷ |entry − stop|`。
  黃金 $0.15/邊（同黃金 backtest 嘅 `SLIPPAGE_TICKS`）；BTC 0.1%/邊（Binance 現貨 taker）。
- **窗口**：每根 bar 只餵最近 300 根（同 live TradingView `n_bars=300` 一致）；M30 樣本驗證過同 expanding window 結果完全一樣。
- **數據**：黃金 GC=F（yfinance）H1 / M30 / D1；BTC Binance BTCUSDT H1 / M30 / D1。

## 1. 同規則、同引擎：毛利都 ≈ 0，差距喺成本

| 樣本 | 市場 | n | 勝率 | gross meanR (t) | net meanR (t) | cost_R 中位 |
|---|---|---|---|---|---|---|
| H1 2024-07 → 2026-12 | 黃金 | 135 | 53.3% | +0.071 (0.71) | **+0.059** (0.59) | 0.009 |
| H1 2024-07 → 2026-12 | BTC | 183 | 53.6% | +0.035 (0.44) | **−0.129** (−1.59) | 0.139 |
| M30 近 70 日 | 黃金 | 18 | 38.9% | −0.194 | −0.204 | 0.009 |
| M30 近 70 日 | BTC | 27 | 66.7% | +0.258 | +0.038 | 0.181 |

H1 穩健性（`robustness.py`，month-block bootstrap，5000 次）：

| | 黃金 | BTC |
|---|---|---|
| gross 95% CI | [−0.078, +0.216] | [−0.123, +0.197] |
| net 95% CI | [−0.091, +0.205] | [−0.300, +0.044] |
| 前半 / 後半 net | +0.007 / +0.118 | −0.074 / −0.187 |
| 打和每邊成本 | 0.0268%（實際約 0.0035%） | 0.0215%（實際 0.1%） |

- 黃金 − BTC：gross 差 +0.036R，CI [−0.192, +0.250]；net 差 +0.188R，CI [−0.037, +0.412]；成本差 +0.152R/單。
- 打和成本係用 gross meanR 推算；gross 本身 t < 1，所以呢個打和價係**樂觀上限**。
- M30 只有 70 日、18 / 27 單，噪音級，唔用嚟下結論。

## 2. 形態家族：Flag 喺兩個市場都冇 edge，而 BTC live 只做 Flag

黃金規則、H1、completed 日線：

| 家族 | 黃金 n | 黃金 gross | BTC n | BTC gross | BTC net | 止損 / ATR 中位 | BTC cost_R 中位 |
|---|---|---|---|---|---|---|---|
| Flag | 75 | −0.029 | 108 | −0.033 | **−0.231** (t −2.06) | 2.0 | 0.173 |
| Double | 33 | +0.261 | 25 | +0.087 | −0.046 | 3.0 | 0.122 |
| Triangle | 25 | +0.131 | 49 | +0.152 | +0.047 | 3.0 | 0.099 |

- 穩陣嘅結論只有一個：**Flag 喺兩個市場毛利都 ≈ 0**。Double / Triangle 樣本細、t < 1.7，未證實有 edge。
- Flag 止損最窄（約 2 ATR vs 3 ATR），所以成本佔 R 最重；BTC M30 Flag 每單成本中位 0.244R。
- BTC 只做 Flag 嘅依據係 `README.md` 08-29 嗰個回測：60 日 M30、68 樣本、全部喺熊市 regime。
  之前 4 年 pool 研究亦得出 Flag −0.427R（t −14.71，`RESEARCH_SUMMARY.md` §2.2）。

## 3. Look-ahead：黃金回測嘅「edge」大部分嚟自偷睇當日日線

| 市場 | 日線模式 | 出場 | n | 勝率 | gross meanR (t) | net meanR |
|---|---|---|---|---|---|---|
| 黃金 | completed | momentum-hold | 135 | 53.3% | +0.071 (0.71) | +0.059 |
| 黃金 | completed | fixed-TP2 | 133 | 51.9% | +0.075 (0.77) | +0.063 |
| 黃金 | legacy | momentum-hold | 153 | 58.8% | +0.157 (1.72) | +0.145 |
| 黃金 | legacy | fixed-TP2 | 148 | 56.8% | +0.183 (2.00) | +0.171 |
| BTC | completed | momentum-hold | 183 | 53.6% | +0.035 (0.44) | −0.129 |
| BTC | legacy | momentum-hold | 215 | 61.9% | +0.324 (2.84) | +0.165 |
| BTC | legacy | fixed-TP2 | 210 | 58.6% | +0.307 (3.37) | +0.150 |

- **出場模型唔係原因**（差 < 0.03R）；**日線 look-ahead 先係**（黃金 +0.09–0.11R，BTC +0.29R）。
  Look-ahead 令 ALIGNED 閘「預知」當日方向，所以單數同勝率一齊升。
- 黃金 `references/walkforward-review-2026-09-08.md` 嘅「breakout = 真實 edge（PF 1.87 / 1.94）」係喺 09-12 發現
  look-ahead **之前**做嘅，用緊 legacy。同一模式重跑得 148 單 +0.18R，同報告 144 單 +0.24R 同一量級；
  一關 look-ahead 就跌到 +0.075R（t 0.77）。
- 黃金自己嘅 PAXG 5 年 H1 研究（2021-09 → 2026-09，`verify_ab2_*.json`）：completed PF 1.15、avg_rr +0.04（288 單）；
  **live 等效嘅 partial** PF 1.09、avg_rr **−0.01**（349 單）；回踩限價入場 PF 0.95（206 單）。
- BTC 自己嘅回測（`backtest_btc.py`）一直用 partial（冇 look-ahead），所以「黃金回測賺、BTC 回測蝕」本身就係唔對等比較。
- 黃金 `backtest.py` 09-12 已寫明「重跑 walk-forward 後就轉預設」，但 `a0a49fa` 預設仍然係 legacy。

## 4. BTC live 同黃金規則嘅差異

| 項目 | 黃金 live（`push_eligible` + `paper_trade.py`） | BTC live（`btc_engine.py` + `binance_testnet_paper.py`） |
|---|---|---|
| 形態家族 | 全部家族 | 只准 Flag（`ALLOWED_PATTERN_FAMILIES`） |
| 推送閘 | kline 確認、quality OK/GOOD（TP1 RR ≥ 1.0）、ALIGNED、非 danger hour、非 post-spike、priority | 冇 call `push_eligible`；ALIGNED 只用嚟排序；另加 TP1 RR ≥ 1.2 + MA50 偏離 ≤ 2% |
| 入場 | 突破後收市價入場 | 預設限價等回踩（`BTC_ENTRY_MODE=limit`）；09-14 前 planned RR 用 zone 最樂觀價計（1.23–1.74），實際成交 RR 只有 0.44–0.90 |
| 止損 | 結構止損（本次回測中位 2–3 ATR） | 同引擎 + 0.8×ATR 下限；實測成本約 0.35R/單（`RESEARCH_SUMMARY.md` §2.1） |
| 出場 | TP1 平 1/3 → 剩餘 2/3 推保本 + 1.5×ATR trail | TP1 平 1/3；第 2 份保留**原止損**等 TP2；尾倉保本後每行 1 ATR 推 1 ATR |
| 成本 | 點差 $0.15/邊（約 0.0035%） | testnet 0；mainnet taker 0.1%/邊 |

- 引擎 vendor（XAU `70c3620`，2026-10-11，見 `ENGINE_XAU_PIN.md`）其實**有齊** `push_eligible`、post-spike、kline 確認；
  係 `btc_engine.py` 冇用，唔係 vendor 舊。
- TP1 RR ≥ 1.2 閘：TP1 RR 中位 0.75，只有 6.1% setup 過到（`RR_GATE_STRUCTURAL_FINDINGS.md`），實際等於停擺。

## 5. 建議（未執行，等決定）

1. **唔好再喺 M30 形態上加閘 / 調參數。** 兩個市場毛利都 ≈ 0，加閘只係喺噪音入面揀樣本。
2. 如果仲想保留 BTC 形態研究，最少要：照抄黃金規則（用 `push_eligible`、唔好只做 Flag）、
   每邊成本降到 ≤ 0.02%（現貨 taker 做唔到），而且即使做到，毛利 t 仍然 < 1。
3. 黃金 `backtest.py` 預設應該由 legacy 轉 partial / completed，並用無 look-ahead 模式重跑 walk-forward 先再引用 PF。
4. 之前研究入面唯一較穩陣嘅結構性方向仍然係 60/40 再平衡（`RESEARCH_SUMMARY.md` §5）。

## 限制

- 黃金用 GC=F 期貨，live 用 OANDA 現貨；BTC 用 Binance BTCUSDT，live 主源係 Bitstamp。
- 黃金 danger hour（broker 時間）照搬落 BTC；BTC 24/7，呢個閘對 BTC 冇特別意義。
- 主樣本用 H1（live 係 M30）；M30 只有 70 日。家族拆分樣本細，有多重比較問題。
- 無 look-ahead 模式用 completed（剔走當日）；live 等效嘅 partial 喺黃金 PAXG 研究入面只會更差（PF 1.09 vs 1.15）。
- 只係單倉、單一時期；黃金主帳實盤 ledger 未睇到。

## 重跑

```bash
export XAUUSD_ANALYZE_V3=/path/to/xauusd-analyze-v3   # 要有 analyze_v3.py + backtest.py
cd btc-analyze
python tools/xau_btc_cross_market/cross_market_bt.py fetch
python tools/xau_btc_cross_market/cross_market_bt.py run gold_h1 --window 300
python tools/xau_btc_cross_market/cross_market_bt.py run btc_h1 --window 300
python tools/xau_btc_cross_market/cross_market_bt.py report
python tools/xau_btc_cross_market/robustness.py gold_h1_w300 btc_h1_w300

# look-ahead × 出場模型（每個組合約 4–6 分鐘）
BT_DAILY_MODE=completed EXIT_MODEL=fixed-tp2 python tools/xau_btc_cross_market/cross_market_bt.py run gold_h1 --window 300
for ex in momentum-hold fixed-tp2; do
  for ds in gold_h1 btc_h1; do
    BT_DAILY_MODE=legacy EXIT_MODEL=$ex python tools/xau_btc_cross_market/cross_market_bt.py run $ds --window 300
  done
done
python tools/xau_btc_cross_market/decompose.py
```

`XAUUSD_ANALYZE_V3` 冇設嘅話，會順序搵 `../xauusd-analyze-v3` 同 `~/.hermes/skills/trading/xauusd-technical-analysis`。
`data/`、`out/` 已 gitignore。
