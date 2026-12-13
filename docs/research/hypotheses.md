# Research hypotheses (Jun 2023 - Apr 2024)

A short summary of three Russian-language idea documents, written between Jun 2023 and Apr 2024 while
the features were being designed. The documents themselves are not published. They also list public
learning sources; those are left out. Some notes paraphrase public order-flow material.

## Core idea

The basis of any algorithm should be the *cause* of the next move. Order flow (who is trading
aggressively, and how price responds) can show that cause before price does. One line sums up the
target signal:

> Signal = High Volume + High Delta + Price Change + Structural Break

## Hypotheses and where they went

| Hypothesis | Status in the code |
|---|---|
| **Spot vs perpetual flow.** Compare cumulative delta (CVD) on spot and on perpetual futures. Aggressive perp buying into a key level with no spot follow-through, or the reverse, can mark a reversal. | Implemented: separate spot and perp delta, CVD and normalised delta; rolling correlation of spot CVD with perp CVD (`cor_CVD_CVD_d_*`). |
| **Three market stages.** (1) Delta and price move together. (2) Delta moves strongly but price stands still: a passive limit-order participant is absorbing. (3) Price moves without delta, or against it. | Implemented as the quantile-based "sentiment" (price response to a given delta) and "resistance" (large delta, small price change) scores. |
| **Divergence after a strong move.** A new price low with a delta sum that does not confirm it may mark a reversal. Measure delta over the bars of the swing. | Partly: rolling delta sums over 2/6 h (5m bars) and 12/36 h (30m bars); no swing-based window. |
| **Low correlation as a signal.** If CVD and price are usually correlated at 0.7-1, a drop below 0.5 is worth examining. Study the histogram of the correlation. | Explored in unpublished notebooks. |
| **Trade size.** Use volume per trade (`volume / number_of_trades`) to tell retail flow from large players. | Data collected (`number_of_trades` in every kline file). No final feature. |
| **Rolling volume with rolling delta.** A rising delta sum against the price direction, with rising volume, suggests a counter-participant. Analyse price deviation from its mean, rolling volume, rolling delta sum and the delta-price correlation together, plus derivatives and open interest. | Implemented: log-volume z-scores, delta sums, premium index (perp vs spot price), open interest collected. |
| **Order-book depth.** Use depth as a new source of information. Historical depth is not available, so start collecting it while the robot runs. | Implemented: one-minute depth snapshots in the live loop (Jul 2024). |
| **Volume divergence at a double bottom.** Falling volume on the second bottom means sellers are exhausted; compare spot and perp volume. Breakouts on high volume are more likely real. | Used in manual analysis (see `manual-analysis-method.md`); not coded. |
| **Exits.** Partial exits (for example a quarter at the first target, the rest at break-even), several targets with drawdown measured per target, exit on a change in delta instead of a fixed target, a shorter time-out when no participant appears in your favour. | Not implemented. The robot uses one stop, one target at 2R and a fixed time limit. |
| **Filter in pairs.** Filter volume with volume, funding with funding, open interest with open interest, and test subsets of signals (for example a sharp drop and then a sharp rise). | This became the threshold mining in the research notebook (`find_optimal_boundaries`), applied one feature at a time and in a few pairs. |
| **Data gaps as a signal.** On a quiet market, a gap in futures data was sometimes followed about a day later by a sharp move. | Observation only. |

## What came of it

The features in `system/calc_indicators.py` cover most of the order-flow hypotheses. Whether they
predict anything was tested only with the in-sample backtest and the ML experiments described in
`backtest-and-ml-results.md`. Those tests did not show an edge that holds up out of sample.
