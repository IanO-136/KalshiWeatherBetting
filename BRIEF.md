# BRIEF: does trading related Kalshi weather markets make money?

Written 2026-12-29, at the end of the earlier project. "Checked" means looked up that day through Kalshi's public API. Verify anything else before relying on it.

## Goal
Work out what each weather market's price **should** be from the prices of all the markets related to it. Trade only when one is out of line by more than the costs. Find out honestly whether this works.

## How weather markets are related (ideas to test)
1. **Temperature ranges in one city and day.** Exactly one range wins, so the prices should add up to about $1 and form a sensible smooth shape. A range that sticks out may be mispriced.
2. **Hourly and daily markets for the same city.** A temperature already reached puts a floor under the day's high. Hourly temperature markets (KXTEMP...) and daily highs (KXHIGH...) should agree.
3. **Nearby cities.** New York, Philadelphia, Boston and Washington share weather systems. So do Dallas, Austin, Houston, San Antonio and Oklahoma City. If one city's market shifts, do its neighbours follow late?
4. **High and low of the same day, and one day to the next.**
5. **Daily and monthly markets:** snowfall so far against the monthly total, daily highs against "hottest month".

Watch out: linked cities can have different settlement sources or stations, and that alone can explain a price gap.

## Facts checked on 2026-12-29
- Category name in the API: `Climate and Weather`. 728 series, 450 with any trading, about 1.48 billion contracts ever. All have `fee_type` "quadratic": **takers pay 0.07 x P x (1-P) per contract, makers pay nothing**.
- Biggest: KXHIGHLAX 193M contracts, KXHIGHNY 162M, KXRAIN 130M, KXHIGHCHI 118M, KXHIGHMIA 111M, KXHIGHAUS 83M, KXHIGHDEN 55M, KXHIGHPHIL 46M. Hourly: KXTEMPMIAH 45M, KXTEMPNYCHS 34M. Lows: KXLOWTNYC 16M.
- Example: KXHIGHLAX-26DEC29 has 6 markets (four 2-degree ranges plus an "or below" and an "or above" end), `mutually_exclusive: true`, opened 15:00 UTC the day before, closes 07:59 UTC the day after.
- Its rules name The Weather Company as the source. Others use Synoptic Data or NWS reports. **Sources may have changed over time: check the rules text of old markets.** If data is missing, a market can settle at a "last fair price".
- I read the current prices of that one event. No weather outcomes, history or profits have been looked at.

## What the earlier project learned (Entertainment and Mentions)
- **YES was overpriced**, but resting orders got filled mostly when they were wrong (adverse selection). Eventual losers filled 60% of the time, winners 39%.
- About 430 variations were tried. The best two made 14% on the data they were picked from, 7% to 8% on the next four months, then failed a locked test. **Expect the same fade here.**
- Contradictory prices inside one event were real but worth about 1.5c and gone within an hour.
- A related market that had not moved within the hour of a 10c jump later followed by only 0c to 0.3c, against 2.4c to 3c to enter. **Hourly data cannot show faster reactions, so use 1-minute data here.**
- A small edge needs a lot of data: with a typical swing of 50% to 70% per bet, proving a 3% edge takes about 2,000 to 4,500 independent bets.

## Rules for a fair test
1. **Split by date before looking at any price against outcome:** explore, then validate, then a locked final period (the most recent 25% or so). Write the dates in PLAN.md.
2. Explore freely, but log every idea in EXPERIMENTS.md, including failures. Freeze a short list before validating. Correct for the number of ideas validated.
3. Use the locked period once, for one or two frozen rules, with the user's approval. **Fix the pass mark beforehand and never lower it afterwards.** A sensible design is an easier bar to start paper trading and a strict one for real money.
4. **Cities on the same day are not independent.** Treat all weather markets on one day as one group, or at least one group per region. Resample whole groups.
5. Decide with what was known at that minute only. Never use actual close times, final temperatures or later data revisions.
6. **Pessimistic fills:** resting orders fill only when a later trade goes at least 1c past the price, and take at most 10% of that volume. Orders that trade at once pay the displayed price plus the fee, at least one minute after the decision. Trades with several legs must assume the other leg can be missed.
7. Money rules: $200 bankroll ($1,000 as a side case), 2% per group, 50% total.

## Weather forecasts
Most professionals here probably trade on forecasts, so a "mispriced" market may just mean the forecast changed. Test related prices first, as the user asked. Then propose adding free forecast data as a comparison. Check that a source is free, allows this use, and keeps old forecasts **as they were issued**, otherwise the backtest would cheat.

## Stages (stop for approval after each)
1. **Feasibility.** Download about a month of minute quotes for 5 or 6 cities. How often are related prices out of line by more than all costs, for how long, and with how much size? If gaps are rare or gone within minutes, recommend stopping. That month belongs to the explore period.
2. **Plan and data.** Write PLAN.md and the date split. Estimate time and disk first, then download. Report gaps and mismatches.
3. **Backtest.** Explore, validate, then ask about the locked test. Compare against simple baselines.
4. **Paper trading**, only if Stage 3 passes and the user approves. Finish with REPORT.md: GO, NO-GO or NEED MORE DATA.

## Code worth copying from the old project folder
| File | What it does |
|---|---|
| `src/longshot/api.py` | Read-only Kalshi client with the right speed limits, retries and outage handling |
| `src/longshot/collect.py`, `store.py` | Resumable download of markets, trades and candles. Categories and groups need changing in `config.py` |
| `src/longshot/recorder.py`, `scripts/` | Live order-book recorder. It only watches the old categories until changed |
| `src/longshot/fees.py`, `sim.py`, `stats.py` | Fees, fills, profit, resampling, Holm correction |
| `src/longshot/gate.py`, `research/blind_test.py` | One-time lock and blind pass/fail test |
| `tests/` | 70 tests |
| `FACTS.md` | API notes: speed limits, which side the maker holds, history cutoff |

API notes that cost time to learn:
- 200 tokens a second per IP. Costs: `/historical/trades` 10, `/markets/trades` 50, candlesticks 50, `/markets`, `/historical/markets` and `/events` 100.
- Settled markets are split between `/historical/...` and live endpoints at a moving cutoff. Read both and remove duplicates.
- Candles skip minutes in which nothing changed, so carry the last quote forward.
- A few markets return 404 for trades. Record them and carry on.
- `taker_outcome_side` is the taker's side. The maker holds the opposite.

## The user's setup
Windows 11, 16 GB of RAM (it ran low once during a big download), about 120 GB free disk, laptop on only part of the day, no Kalshi account yet but willing to open one. No account is needed for public data.
