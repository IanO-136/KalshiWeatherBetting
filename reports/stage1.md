# Stage 1 report: feasibility

**Recommendation: stop (NO-GO) for trading related prices at the displayed quotes.** None of the four checks met the pass mark set beforehand.

Data: March 2026, one-minute prices, 1.29 million trades. Daily highs in New York, Philadelphia, Austin, Dallas, Miami and Los Angeles; daily lows in all but Dallas; New York hourly markets. Winning results were not downloaded. Costs assume trading one minute after the decision.

| Check | What happened | Average per contract or set | Month, up to $100 a day at risk |
|---|---|---|---|
| Ranges adding to $1 | A 1c+ gap was showing 0.29% of the time and typically lasted 1 minute. It started at 2.05c on average | -1.85c | -$4.12 |
| One range sticking out | Did not come back by enough to pay the cost | -1.23c | -$42.56 |
| Hourly against daily | 17 contradictions on 6 days, with almost nothing trading | +19.21c | +$0.04 |
| Neighbouring cities | 15 minutes after a jump, the neighbour had not followed (-0.35c). Unrelated cities did no worse | -2.86c | -$34.63 |

Pass mark: at least 1c on average, on at least 10 of 31 days, and about $10 in the month.

- **Best case for the first check:** taking only the sets that turned out still profitable a minute later, the month made $4.81. In over 80% of cases, the 10% volume limit left less than one contract.
- **Generous assumptions:** the second and fourth checks were not charged for getting out. With real exit prices they lose 4.21c and 5.06c.

## What this does not show
- **Hourly against daily is not properly tested.** March had only a tiny New York hourly market, with a different weather source from the daily one. Hourly markets grew later.
- One month and one season. Daily markets then settled on National Weather Service reports; current listings name The Weather Company.
- Not tested: high against low, one day to the next, daily against monthly, resting orders, and forecasts.
- Minute data shows the quote at the end of each minute. It cannot show gaps that open and close in seconds, which would need faster equipment than a laptop.
- Past order books do not exist, so size is estimated from trades. The optional live recording was not done, because no check came near passing.

## The one follow-up that could be justified
Repeat only the hourly check in a month when hourly markets were busier. That means moving April and May 2026 from validation to explore, decided before looking at them. It would leave less data for validation.

Details: `EXPERIMENTS.md` and `reports/stage1_full_output.txt`.
