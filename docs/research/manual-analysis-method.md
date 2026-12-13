# Manual analysis method (Apr-May 2024)

How the system's features were read when charts were analysed by hand, mainly BTCUSDT and a few
altcoins. This is a summary of a Russian-language working document (created 13 Apr 2024,
last edited 13 May 2024). The document itself is not published.

Terms:
- "Delta" is taker buy volume minus taker sell volume.
- "30m/12h delta" is the 12-hour rolling sum of delta on 30-minute bars (`delta_*_sum_12h`).
- `sentiment` and the `_discr` categories are features from `system/calc_indicators.py`.
- Charts were drawn with `system/graphs_func.py` (see `research/graphs_30m_norm.ipynb`).

## Direction

- Direction comes from the daily and 4-hour charts, together with the nearest strong daily levels.
- With-trend entries are taken only on the first, at most the second, pullback of a 4-hour trend,
  and only while the nearest strong daily level is still far away.
- Near such a level, the trend is treated as likely to end or to consolidate. The method waits for a
  deeper pullback, at least 0.618 of the whole impulse, or does not trade in that direction.
- News is not used as a reason to enter.

## Entry

- **Pullbacks, not impulses.** Entries are on pullbacks to the 0.5-0.618 Fibonacci levels of the
  4-hour move.
- **Delta confirmation on the pullback.** The 30m/12h delta should confirm the direction. During
  the pullback itself the signal is a slowdown of counter-trend delta, or a divergence on the
  2-hour delta after the price consolidates. A clean delta signal in the trade's direction is not
  expected there.
- **Counter-trend entries** need a clearly visible aggressive participant in the 30-minute delta of
  both spot and perpetual. A slowdown of selling or buying alone is not enough.
- **Spot versus perpetual.**
  - A strong move should be confirmed by aggressive flow in the perpetual market.
  - Flow seen only in spot is treated as weaker.
  - A change in perpetual flow while spot is still pushing can be the first sign that a trend is
    ending.
- **Sentiment versus `_discr`.**
  - When they disagree, delta and the `_discr` categories take priority. Sentiment on its own shows
    that price is being held, not that buyers are strong.
  - After a large rise with long-lasting negative delta and no buying in `discr_pos`, sentiment is
    read as distribution. The 36-hour sentiment divergence is checked as well.
  - After a sharp fall, a sharp rise in sentiment is read as passive accumulation.
- **Altcoins.**
  - Entries need a double bottom or a long base, confirmed by RSI and Stochastic.
  - The second bottom should show stronger delta than the first.
  - An altcoin with no buying activity is not traded while BTC is strong.
- Very short-term trades are avoided.

## Exit

- Profit is taken in parts. The first part, at least half the position, is taken before a strong
  daily level. More is taken on each following impulse or before resistance levels.
- An anomalous volume spike at a local high or low is treated as a possible climax. Above all at a
  strong daily level, the whole position is closed at the end of that bar.
- Delta-based reading cannot anticipate sudden reversals. Exits therefore follow these rules, not
  an expected target.

## Risk

- Before every entry, the risk per trade is fixed together with the stop and the target.
- When several positions are opened together, the total risk is set first and then split equally
  between them.
