# Round 2 report: do some markets predict what others pay?

**Update: the rule later failed validation; see REPORT.md.** Result at the time: NEED MORE DATA. One simple rule passed its one-time test on unseen months. The cross-city rule failed.

- **Across cities:** other cities' moves, yesterday's surprises, high against low, crowd flow and machine learning did not improve on the market's own odds. Using other cities' calmness to judge certainty looked promising but failed confirmation (+0.8c, could be luck).
- **Within one city's six ranges:** prices are too spread out. Turning the six prices into sharper odds, then buying when a range is at least 5c too cheap, made +5.0c a contract on 223 bets (90% range 0.9c to 9.3c). 206 of the 223 bets were buying YES.

## Reasons for caution
- December made most of the profit (+12.7c a bet). November and January made 1.5c and 1.2c.
- Without the best 10 of 87 betting days the average is +0.7c.
- It trades small: about 1 contract typically available within 5 minutes under the 10% rule. With $4 a day at risk that is roughly $31 over three months.
- Over 200 variations were looked at before choosing. The correction covers only the two frozen rules.
- The settlement source has since changed from the National Weather Service to The Weather Company.

## Proposed next step
Test R1, unchanged, on the validation period (2026-04-01 to 2026-08-14), with the pass mark written in PLAN.md first. The locked period stays closed.

Details: `EXPERIMENTS.md`, `reports/r2/`.
