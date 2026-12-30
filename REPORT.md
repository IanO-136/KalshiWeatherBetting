# Final report: does trading related Kalshi weather markets make money?

**Final verdict: NO-GO.** The last surviving rule (F2) failed the locked test: +3.4c a contract on 142 bets, too uncertain to tell from luck (p 0.24; it needed to be below 0.05). Betting more did not fix it.

| Step | Data | Result |
|---|---|---|
| Stage 1: prices that contradict each other | March 2026 | Gaps real but tiny, typically gone in a minute. None of four checks passed |
| Round 2: does one market predict another's payout? | Feb to Mar 2026 | Other cities, yesterday, high against low, crowd flow and machine learning: nothing that beat the market's own odds reliably |
| Confirmation | Nov 2025 to Jan 2026 | R1 (sharpened odds within a city) +5.0c on 223 bets: passed. R2 (cross-city) +0.8c: failed |
| Validation of R1 | Apr to Aug 2026 | +0.74c on 956 bets, 90% range -1.9c to +3.3c: **failed** |
| Plan B: forecasts added, validation | Apr to Aug 2026 | F1 (8c edge) +2.8c on 1,190 bets, F2 (12c edge) +3.7c on 377: both passed |
| Plan B: fresh test | Oct 2024 to Oct 2025 | F1 +2.6c on 634 bets: **failed**. F2 +12.9c on 129 bets (90% range +6.6c to +18.8c): **passed** |
| Locked test of F2 | Aug 15 to Dec 28 2026 | +3.4c on 142 bets (90% range -4.5c to +11.0c): **failed** |

## What is probably true
- Traders do seem slightly too unsure of the likely range. The sharpened odds were better than the market's in all three periods.
- The advantage is about the size of the trading cost, so little or nothing is left. R1's result shrank from +5.0c to +0.7c on over four times as many bets, the fade the brief warned about.

- Forecasts alone lose to the market. Mixed with market odds, they help when the two disagree strongly.
- F2 made about $20 over 13 months with $4 a day at risk under our fill limit, and lost about $5 with $20 a day. Few contracts trade when the signal appears.

- Larger stakes hit a ceiling at roughly $100 to $500 a day, because few contracts trade at the moment of the signal. In the locked test no stake level was reliably profitable, and one bet made $306 of the largest totals.
- There may still be a small edge (every unseen period averaged above zero), but it is unproven, and small in dollars.

## Not tested
Reactions within seconds; resting orders tuned for this pattern; hourly against daily markets after they grew; snowfall and monthly markets. All historical data has now been used, so any new idea needs fresh days to be tested on.

Details: `PLAN.md`, `EXPERIMENTS.md`, `reports/`.
