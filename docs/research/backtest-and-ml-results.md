# Backtest and ML results

Source: `research/algo_trading_dev_2.0.ipynb` (last saved 10 Mar 2025; its 5-minute data ends on
11 Sep 2024). All numbers below are read from the saved outputs of that notebook. The confusion
matrices were image outputs, and those images were removed from the published notebook. Their cell
values were read from the figures' text before removal. For the decision tree and XGBoost, the
printed metrics agree with those values. The random-forest cell prints no metrics, so its figures
below are computed from its confusion matrix.

**Unit.** The notebook simulates each trade with `USD_PER_TRADE = 100`, the amount risked per trade.
So 100 in the notebook equals **1R**. R is a simulation unit and says nothing about any real account.

## How the backtest works

- Data: BTCUSDT 5m spot + perp bars with all features, 1 Sep 2021 - 11 Sep 2024 (318,552 bars),
  plus the latest 30m features joined on each 5m bar.
- Signals: `trigger_long_calc` / `trigger_short_calc` imported from `system/calc_indicators.py`
  (notebook cell 12), the module the live loop uses, run over the whole history in batch mode.
  `system/calc_indicators_new.py` holds identical trigger code. One later ML cell imports it, but
  that cell does not call it.
- Entry at the perpetual close of the signal bar. Every signal becomes a trade, so trades can
  overlap.
- Stop, target and time limit from `system/trade_features_func.py`. Stop = ATR x 4.5 (long) / 5.5
  (short), clamped to 0.4-1.8 % of price. Target = 2 x stop. Time limit 25 h (long) / 30 h (short).
- Exits are checked on perp highs and lows from the next bar on. If one bar touches both the stop
  and the target, the **stop is assumed first** (the cautious choice). Stops and targets fill at
  their exact price (no slippage). A trade with no exit closes at the close of the last bar within
  its time limit.
- Taker fee 0.05 % on entry and exit. The position size is reduced so that the loss at the stop plus
  fees stays within 1R.

## Headline result (in-sample)

| Exit reason | Trades | Share | Sum (1R = 100) | Mean per trade | Mean duration |
|---|---:|---:|---:|---:|---:|
| Time limit | 500 | 17 % | 22,935 | +0.46R | 27 h |
| Stop-loss | 1,359 | 47 % | -135,104 | -0.99R | 6 h |
| Take-profit | 1,011 | 35 % | 176,799 | +1.75R | 10 h |
| **All** | **2,870** | 100 % | **64,631** | **+0.23R** (22.5) | 11 h |

1,857 long and 1,013 short signals. Notebook cells 12-13 (cells counted from 0).

**Why this is in-sample and says little about the future.** The many threshold conditions in the
trigger functions (58 for long, 74 for short) were found by `find_optimal_boundaries` (notebook
cell 18). That function searches each feature for a cut-off that removes as many losing trades as
possible, and the cut-offs were copied into the trigger code. The search ran on trades from the same
period that the backtest then scores. A date-based train/test split (test from 1 Mar 2024) is in the
notebook but commented out. A filter chosen this way fits the noise of the period it was chosen on.
So the +0.23R is an upper bound, not an estimate of future results.

The trigger code was last saved on 14 Jul 2024, so the thresholds were fixed by mid-Jul 2024. About
9 weeks of the backtest (mid-Jul to 11 Sep 2024) therefore come after the thresholds were set. The
saved outputs give no separate result for those weeks. A monthly table from another kernel state
(see below) shows Jul 2024 as the only losing month, at about -3.2R. Because it comes from a
different state, it is not used as a result.

Some other outputs in the notebook come from different kernel states, because the cells were run out
of order. A monthly table covers Sep 2021 - Jul 2024 with 2,691 trades. A six-month table counts
1,738 trades. Neither matches the 2,870-trade run, so neither is used here.

## ML trade filters

Goal: predict, at the signal bar, whether a trade will end at the stop-loss, and skip those trades.

- Label: `y = 0` if the trade ended at the stop-loss, `y = 1` otherwise.
- Features: 92 values at the signal bar (58 from 5m bars, 34 from 30m bars).
- Split: chronological, first 70 % of trades for training, last 30 % for testing
  (`train_test_split(..., shuffle=False)`).
- Hyperparameter search: `GridSearchCV` on the training part only, set up differently per model:
  - decision tree: `KFold(3, shuffle=False)`, `class_weight='balanced'`, scored by F1 of class 1;
  - random forest: shuffled `StratifiedKFold(3)`, scored by accuracy (balanced class weight chosen
    by the grid);
  - XGBoost: shuffled `StratifiedKFold(3)`, scored by F1 of class 1.

  Shuffled folds mix earlier and later trades, which flatters cross-validation scores on time series.
  The test scores below are not affected.
- The ML cells ran on other versions of the trade table, not on the 2,870-trade run above, because
  the notebook was run out of order. The decision tree and random forest test sets have 713 trades
  (from a table of about 2,375 trades). The XGBoost test set has 792 trades (from 2,639 trades).

**Two baselines.**
- *Accuracy baseline.* A model that always predicts "stop-loss" is right as often as stop-losses
  occur in the test set.
- *Base rate for the filter.* What matters for a filter is the share of non-stop trades among the
  trades it lets through (precision for class 1). The filter is useful only if that share is
  clearly higher than the share of non-stop trades in the whole test set.

| Model | Test trades | Confusion matrix [[TN, FP], [FN, TP]] (rows = true 0 / 1) | Accuracy | Always-"stop-loss" accuracy | Precision "not stop-loss" (trades let through) | Test share of non-stop | Best parameters |
|---|---:|---|---:|---:|---:|---:|---|
| Decision tree | 713 | [[239, 189], [165, 120]] | 0.50 | 428 / 713 = 0.60 | 0.39 (120 / 309) | 0.40 (285 / 713) | gini, max_depth 5, min_samples_leaf 2, min_samples_split 2 |
| Random forest | 713 | [[315, 113], [207, 78]] | 0.55 | 0.60 | 0.41 (78 / 191) | 0.40 (285 / 713) | balanced class weight, max_depth 30, max_features log2, 300 trees, min_samples_split 5 |
| XGBoost | 792 | [[306, 132], [222, 132]] | 0.55 | 438 / 792 = 0.55 | 0.50 (132 / 264) | 0.45 (354 / 792) | learning rate 0.1, max_depth 10, 300 trees, subsample 1.0, scale_pos_weight 1.405 |

In the confusion matrices, "positive" is class 1 (not stop-loss). For example, the decision tree
let 309 trades through (189 + 120), and 189 of them still hit the stop.

**Result.**
- *Decision tree and random forest:* no lift. The share of non-stop trades among the trades they
  let through (0.39 and 0.41) is the same as in the test set as a whole (0.40). Their accuracy is
  below the always-"stop-loss" baseline.
- *XGBoost:* a small lift. Among the 264 trades it let through, 50 % were non-stop, against 45 % in
  the test set. With 264 trades the standard error of that share is about 0.03, so the difference is
  about 1.7 standard errors: within the range that noise can produce. It was not evaluated in R
  (whether the trades it keeps would make money after costs) and not tested on fresh data.
- *Overall:* no demonstrated edge.

In the XGBoost training data, 1,079 of 1,847 trades (58 %) were stop-losses (`scale_pos_weight` =
1,079 / 768 = 1.405).

A random forest fitted on all trades (no split) gave flat feature importances. The ten highest were
between 0.013 and 0.016, while 92 equally useful features would each get about 0.011. No single
feature stood out.

## What this means

The backtest used the same feature module and trigger code as the live loop; the live loop updates
only the newest row with separate `*_last_row` functions. But the signal-plus-filter system was tuned
and scored on the same history, and the ML filters did not reliably separate losing trades from the
rest on later data. The research did not show an edge that holds up out of sample. Live trading
did not make money (owner's statement; see `docs/live-operation-evidence.md`).
