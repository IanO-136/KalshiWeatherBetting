# EXPERIMENTS.md: everything tried, including failures

Date split (fixed 2026-12-29): explore to 2026-03-31, validate 2026-04-01 to 2026-08-14, locked 2026-08-15 to 2026-12-28.

## Stage 1 definitions (written before any price was analysed)

Common: decide at the end of minute t, trade at the quotes shown at the end of minute t+1, taker fee 0.07 x P x (1-P).
Winning results are not downloaded. All events on one calendar date count as one group; averages get a day-resampled 90% range.

| Check | Main version (judged against the pass mark) | Also reported |
|---|---|---|
| A. Ranges sum to $1 | Buy or sell the whole set when the margin after fees is at least 1c at minute t; result = margin at t+1 | Any margin above 0; how long gaps last |
| B. Range sticking out | Fit a bell curve to the other five ranges every 5 minutes. Trade a range at least 5c (after fee) from it. Value = middle price 60 minutes later | 2c threshold; 15 and 240 minutes; exit at the real bid/ask |
| C. Hourly against daily, New York | Hourly "at least X" priced above what the daily high allows (and the mirror for lows), margin after fees at least 1c | Any margin above 0 |
| D. Neighbouring cities | Implied temperature of one city moves 1 degree or more in 5 minutes and the neighbour moved under a quarter of that. Trade the neighbour's most affected range. Value = middle price 15 minutes later | 0.5 degree; 1, 2, 5, 60 minutes; real exit; unrelated cities as a control |

- Main versions of B and D are **generous**: they pay to enter but not to leave.
- Money: at most 10% of the contracts traded in the 5 minutes after the decision (for sets, in the least-traded leg), and at most $100 at risk a day (50% of $200). This is also generous; the brief's 2% rule would allow $4 per group.
- Pass mark: average at least 1c, on at least 10 of 31 days, and about $10 in the month. All three.

## Data decisions
- Hourly markets in March existed only for New York (2,051 markets, 21,372 contracts in total) and settled on AccuWeather, not the National Weather Service. Later months are not borrowed, because they belong to validation.
- Dallas chosen over Houston: 2.01M against 1.78M contracts in March. Dallas had no low-temperature market then.

## Stage 1 results (2026-12-29, March 2026, 341 daily events, 802,945 event-minutes)

Every version tried is in `reports/stage1_full_output.txt`, including those not in this table.

| Check (main version) | Cases | Days | Average after costs (90% range) | Month, up to $100 a day at risk | Pass? |
|---|---|---|---|---|---|
| A. Sum to $1, 1c margin | 1,039 | 31 | -1.85c (-2.31 to -1.42) | -$4.12 | No |
| B. Range sticking out 5c, 60 min | 12,930 | 31 | -1.23c (-1.38 to -1.08) | -$42.56 | No |
| C. Hourly against daily | 17 | 6 | +19.21c (5.51 to 32.43) | +$0.04 | No: too few days, almost no size |
| D. Neighbour after a 1 degree jump, 15 min | 49 | 23 | -2.86c (-4.70 to -1.13) | -$34.63 | No |

- Side versions that made dollars on paper, not judged: B 5c at 240 min (+$11.72, but -0.39c average); D 0.5 degree at 60 min (+$60.74, but -2.16c average); D 1 degree at 60 min (+$45.28, average -0.74c, range -4.35 to 3.03). The unrelated-city control for the last one also made money (+$14.14), so this looks like luck. All of them assume a free exit; at real exit prices each averages a loss.
- 651 hourly markets had no quotes at all. No daily market was missing data, and downloaded trades equal Kalshi's volume in every market.
- Check A recomputed by separate code for 3 of 11 series: same counts and averages.

## Round 2: does one market predict what another pays? (rules written before any result was opened)

The user asked for more inventive ideas after the Stage 1 NO-GO. Everything here stays inside the explore period.
- **Discovery:** events dated 2026-02-01 to 2026-03-31. Results may be used freely; every idea is logged.
- **Confirmation:** events dated 2025-11-01 to 2026-01-31. Results sit in `data/r2/confirm_OUTCOMES_DO_NOT_OPEN.parquet` until a short list is frozen below. Used once.
- 2026-04-01 onwards is not saved or read.

### Round 2 ideas (written before testing; discovery data only)
Surprise = (centre of winning range) - (price-weighted average centre). Trades are held to the result, so there is no exit cost.

| Id | Idea |
|---|---|
| N1 | Network relay: other cities' price moves in the last 3 and 12 hours predict this city's surprise (nearby, upstream to the west, all) |
| N2 | Own momentum or reversal |
| N3 | Yesterday's surprise, own and nearby, carried into today |
| N4 | Low market predicts same-day high market, and the reverse |
| N5 | Crowd flow: net buying pressure in this city and in the others |
| N6 | Relative value: gap between this city and its neighbours against its recent normal gap |
| N7 | Fear contagion: is a city's curve too wide or narrow compared with other cities' curves |
| N8 | Anchoring: the range holding yesterday's temperature is overpriced |
| N9 | Attention: end ranges, cheap ranges, favourites mispriced by price level and time |
| N10 | Resting orders (no fee), alone and steered by the network signal |
| N11 | Machine learning on all of the above, trained and tested on different weeks |

### Round 2 discovery results (924 events, 59 days, Feb and Mar 2026)

Full tables: `reports/r2/`. Averages are per contract, held to the result, bought one minute later at the asking price plus fee.

| Id | Result |
|---|---|
| N1, N3, N4, N6 | No gain in odds quality over simply sharpening the market's odds |
| N2 | Own 12-hour moves tend to continue (t up to 3.8), but add nothing once odds are sharpened |
| N5 | Crowd flow, own and network: no gain |
| N7 | Calmer than usual against other cities = market most over-cautious (squared surprise / implied variance 0.55, 0.72, 0.82, 0.89 by quarter). Small gain in odds quality |
| N8 | Anchoring to yesterday's temperature: about zero |
| N9 | YES from 5c to 50c lost 1.5c to 4.1c; YES from 50c to 85c gained about 2c (range includes zero) |
| N10 | Resting orders: YES 50-70c +6.1c and NO 85-98c +1.4c per filled order, but both lost dollars at realistic size (largest fills were the worst ones) |
| N11 | Machine learning: worse than the market's own odds |

Variations looked at: 189 single-signal tests, 21 + 30 model/margin pairs, 14 resting-order groups, about 50 favourite cuts. **Some good numbers here are certainly luck.** February was far better than March.

### Frozen for confirmation (2026-12-29, before opening any Nov to Jan result)

Both use the curve-sharpening model with weights learned from all of Feb and Mar, saved in `research/frozen_r2.json`. Checked at 00, 06, 12, 15 and 18 UTC. One bet per event, at the first hour the edge after fee reaches the margin. Total spread at most 60c. No refitting.

- **R1:** one sharpness for all, 5c margin.
- **R2 (cross-city):** sharpness depends on how small yesterday's surprises were in the *other* cities, 2c margin.

**Pass mark, never to be lowered:** a rule passes only if it averages at least +1c per contract after costs AND its one-sided p-value (resampling whole days, Holm-corrected for two rules) is below 0.10. A pass earns a proper validation test on Apr to Aug 2026, not real money.
**Weakness known in advance:** with roughly 400 to 800 bets, a true edge of 3c would pass only about half the time or less.
Also reported, not judged: whether the sharpened odds beat the market's odds.

### Round 2 confirmation, used once (2026-12-29; Nov 2025 to Jan 2026, 903 usable events, 92 days)

| Rule | Bets | Average after costs (90% range) | p, Holm-corrected | Result |
|---|---|---|---|---|
| R1 one sharpness, 5c | 223 | +4.97c (0.94 to 9.25) | 0.048 | **PASS** |
| R2 cross-city calm, 2c | 665 | +0.82c (-1.46 to 3.15) | 0.285 | **FAIL** |

- R1 by month: Nov +1.5c, Dec +12.7c, Jan +1.2c. Highs +7.4c, lows -0.6c.
- R1 recomputed from raw files by separate code: all 223 bets identical.
- Delay of 1, 2, 5, 15, 60 minutes: +5.0c, +4.7c, +3.9c, +3.0c, +1.8c. Paying 2c more: +3.0c.
- Without its best 3, 5, 10 days: +3.6c, +2.8c, +0.7c.
- Size at 10% of the next 5 minutes' volume: median 1.2 contracts; about half the bets could buy at least one.
- Buying every 50-90c favourite in the same months lost 3.3c a bet, so the filter matters.
- 91 of 994 events never had tight enough quotes and were skipped, as the rule says.
- These months are now used. They cannot confirm anything else. "Highs only" was noticed here, so it must not be adopted on this evidence.

## Round 3: Test 1 (validation, 2026-04-01 to 2026-08-14), used once on 2026-12-29

**R1: FAIL.** 956 bets on 136 days, average +0.74c (90% range -1.92 to 3.29), p = 0.32. The mark was +1c and p below 0.10.

- By month: Apr +6.5c, May +2.0c, Jun +0.1c, Jul -5.1c, Aug +1.1c.
- After 5, 15 and 60 minutes: +0.2c, 0.0c, -0.5c. Without the best 3 days: 0.0c.
- The sharpened odds were still slightly better than the market's (gain 7.0, range 0.8 to 12.7), about the same as in confirmation, but too little to pay the costs.
- Separate code matched all 956 bets. A first run crashed before scoring; see PLAN.md, Amendment 1.
- Test 2 (Oct 2024 to Oct 2025) was **not run**, as PLAN.md requires after a fail. Its results are unopened. The locked period was never listed or read.

## Plan B discovery: forecasts (2025-11-01 to 2026-03-31, 1,866 events, 151 days), 2026-12-29

- Fix made on the way: Kalshi's day runs midnight to midnight (standard time); the headline forecast covers daytime highs and overnight lows only. The day's forecast is rebuilt from the 3-hourly curve. Typical miss fell from 3.2 to 2.8 degrees (highs) and 4.2 to 3.3 (lows).
- Prices move only about 0.04 to 0.06 degrees per 1 degree of forecast change in the 3 hours before it is usable, and about 0.05 in the 3 hours after. The market does not lean much on this forecast.
- Forecast alone: much worse than the market's odds at every hour, and loses 1c to 5c a bet.
- Market + forecast: better odds than the raw market, but on average no better than sharpening alone. It differs on large disagreements: 12c edge +11.3c (431 bets) against +7.2c (297 bets).
- 59 model/time/margin combinations were looked at (`reports/wx/models.txt`). Some good numbers are luck.

### Frozen for validation (before scoring any April to August bet with forecasts)
Both use the market+forecast blend trained on all of Nov to Mar (`research/frozen_f.pkl`), checked every 10 minutes from 18:00 UTC the evening before to 23:50 UTC on the day, spreads totalling at most 60c, one bet per event at the first time the edge after fee reaches the margin, bought one minute later, held to the result.
- **F1:** 8c margin. **F2:** 12c margin.
- Pass mark as in PLAN.md Plan B: at least +1c and Holm-corrected one-sided p below 0.10.
- Reported, not judged: the same margins with sharpening only, to see whether forecasts add anything.

### Plan B validation, used once (2026-12-29; 2026-04-01 to 2026-08-14, 2,176 events, 136 days)

| Rule | Bets | Average after costs (90% range) | Holm-corrected p | Result |
|---|---|---|---|---|
| F1, 8c | 1,190 | +2.81c (0.77 to 4.85) | 0.021 | **PASS** |
| F2, 12c | 377 | +3.68c (0.34 to 7.15) | 0.039 | **PASS** |
| 8c, sharpening only (comparison) | 1,226 | +1.91c (-0.25 to 3.99) | not judged | |
| 12c, sharpening only (comparison) | 284 | +3.38c (-1.82 to 8.39) | not judged | |

- Faded by more than half from discovery (out-of-sample +4.9c and +11.3c). Without the best 10 days: +0.7c and +0.3c. At 2c worse prices: +0.8c and +1.7c.
- Forecasts' own contribution is small and unproven: overall odds quality was no better than sharpening alone (9.3 against 10.5).
- Next: fresh test on 2024-10-01 to 2025-10-31, frozen files unchanged (`reports/wx/hashes.txt`).

### Plan B fresh test, used once (2026-12-30; 2024-10-01 to 2025-10-31, 2,572 scored events, 396 days, highs only)

| Rule | Bets | Average after costs (90% range) | Holm-corrected p | Result |
|---|---|---|---|---|
| F1, 8c | 634 | +2.60c (-0.64 to 5.84) | 0.090 | **FAIL** |
| F2, 12c | 129 | +12.87c (6.59 to 18.76) | 0.0013 | **PASS** |
| 8c, sharpening only (comparison) | 560 | -0.65c (-3.69 to 2.51) | not judged | |
| 12c, sharpening only (comparison) | 75 | +3.73c (-4.94 to 11.95) | not judged | |

- F1 is dropped, although it passed validation.
- Forecasts did more here: odds quality 17.4 against 10.3 for sharpening alone, though the ranges overlap. In validation they added nothing overall.
- F2 without the best 10 days: +7.9c. After 5 / 60 minutes' delay: +10.8c / +8.5c. F1 after 5 minutes: +0.8c. Repaired days: 9 bets, +5.1c; the rest +13.5c.
- F2 bets made from noon UTC on the day: 43, averaging about 0c. Seen afterwards, so **not** a new rule.
- F2 validation and fresh test together: 506 bets, +6.0c (2.9 to 9.0).
- **Dollars, F2, at 10% of the next 5 minutes' volume:** +$19 with $4/day at risk, -$5 with $20/day, over 13 months. No trades at all in the next 5 minutes for 41% of bets. Where 10% was at least one whole contract: +7.1c on 61 bets. At 10% of the next hour's volume (not our rule): +$99 / +$412.
- Live order books (one look, 05:48 UTC 30 Dec, 14 events): median 7 to 14 contracts at the best price for ranges costing 30c to 70c, 49 to 132 within 2c.
- Limits: the model was trained on later months than it was tested on; low-temperature markets did not exist in this data; spreads were wider (24c against 10c in total).
- Two data fixes were logged before scoring (PLAN.md, Amendment 2).

### Locked test, used once (2026-12-30; 2026-08-15 to 2026-12-28, 2,174 events, 136 days, all settled by The Weather Company)

| Rule | Bets | Average after costs (90% range) | p | Result |
|---|---|---|---|---|
| F2, 12c | 142 | +3.43c (-4.51 to 11.03) | 0.239 | **FAIL** (needed p below 0.05) |
| 12c, sharpening only (comparison) | 156 | +4.37c (-0.99 to 9.68) | not judged | |

- Highs -2.3c (35 bets), lows +5.3c (107). Without the best 3 / 5 / 10 days: +0.2c / -1.6c / -5.7c.
- Forecasts added nothing here: odds quality 3.2 against 4.3 for sharpening alone, and neither is clearly better than the market.
- Two separate scoring routes agreed on all 142 bets.
- **Stakes** (profit over 4.5 months): no level or way of buying had a 90% range above zero. $4/day: -$2 quick, -$15 patient, +$22 book. $20: +$1, -$79, +$69. $100: +$67, +$13, +$137. $500: +$291, +$335, +$131. $2,000: the same as $500.
- One bet (KXLOWTDEN-26NOV11) made $306. Without it, quick at $500/day is -$15 and patient +$29.
- All three unseen periods together: 648 bets, +5.5c (2.5 to 8.4). Calculated afterwards and mostly carried by the first period, so it does not overturn the fail.

### Comments reworded after the final test (2026-12-30)
The comments and descriptions in the code were rewritten to read more naturally. No code changed: all 53 Python files compare the same once comments and descriptions are ignored, all 44 tests pass, and three repeated scorings gave identical output. The older fingerprint files (`hashes*.txt`, `r3_hashes.txt`, `frozen_hashes.txt`) describe the files as they were when each test ran, so some no longer match. The current ones are in `reports/wx/hashes_after_rewording.txt`.
