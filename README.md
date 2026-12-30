# Can you make money on Kalshi's weather markets?

Kalshi lets you bet on things like "will the high in New York today be 41 to 42 degrees?" I wanted to know if a small program could find bets there that were priced wrong, and make money from them after fees. So I collected about two years of past prices, came up with a bunch of ideas, and tested them as honestly as I could.

**Short answer: no, not reliably.** A few ideas looked great at first. One of them survived two tests on data it had never seen, then failed the last one. I never bet any real money, and the whole thing used free data.

This is what I learned and how I learned it.

## What I used

- **Python**, with pandas and NumPy for the number crunching and pytest to check the code
- **Kalshi's public API** for past prices, trades and results (no account or key needed)
- **The National Blend of Models**, the US government's free weather forecast, from Iowa State University's archive
- **NOAA's public archives**, for when each forecast came out and for some of the airport temperature readings
- My Windows laptop

## How I kept myself honest

It's really easy to fool yourself with this stuff. If you try enough ideas on old data, something will look amazing by luck. So I set some rules early on:

- I split the data by date. Ideas were built on one stretch, then tested on months they hadn't seen.
- I wrote down what counted as a pass *before* looking at the results, and never lowered it.
- I pretended to buy a minute after each signal, at the asking price, with fees included.
- I counted all the bets from one day as a single group, because one weather system can hit several cities at once.
- I saved the last few months for one final test.

## What I learned

### 1. Prices do contradict each other, but you can't really cash in

Each day has six temperature ranges and exactly one wins, so the prices should add up to about $1. Sometimes they don't.

**How I learned it:** I went through every minute of March 2026 for 11 sets of daily markets. A gap worth at least 1c after fees showed up only 0.29% of the time and usually lasted about a minute. By the time I could have bought, it was a 1.85c loss on average.

### 2. One city's market doesn't tell you much about another's

I really thought this one would work. If Philadelphia's price jumps, shouldn't New York's follow?

**How I learned it:** I tried nearby cities, yesterday's surprises, highs against lows, which way people were betting, and machine learning. Nothing reliably beat the odds the market already had. The best cross-city idea made only 0.8c a bet on new data, which could easily be luck.

### 3. The market seems a little too unsure of itself

Prices are spread across the six ranges a bit more than they should be. The likely ranges tend to be slightly too cheap.

**How I learned it:** I "sharpened" the market's odds, meaning I pushed them towards the favourites, and bought when a range looked at least 5c too cheap. It made 5.0c a bet on 223 bets, then only 0.7c on the next 956. The pattern might be real, but it's about the same size as the cost of trading.

### 4. The free forecast can't beat the market by itself

**How I learned it:** I bet using only the forecast and lost about 1c to 5c a bet. Mixing the forecast with the market's odds did better, mainly when the two strongly disagreed. Even then, I couldn't show that the forecast was what helped. In the final test, the version without it did about as well.

### 5. The small print matters

Kalshi's weather day runs from midnight to midnight in *standard* time, even in summer. The headline forecast only covers the daytime high and the overnight low, so they aren't measuring the same thing.

**How I learned it:** My forecast errors looked too big, and I assumed I had a bug. I didn't. I rebuilt the forecast to match Kalshi's day, and the typical miss dropped from 3.2 to 2.8 degrees for highs and from 4.2 to 3.3 for lows.

### 6. Good results shrink

**How I learned it:** I kept testing on new months. This is my best rule, which only bet when the edge looked like 12c or more:

| Test | Bets | Average per contract, after costs | Passed? |
|---|---|---|---|
| Months I built it on (Nov 2025 to Mar 2026) | 431 | +11.3c | – |
| April to August 2026 | 377 | +3.7c | Yes |
| October 2024 to October 2025 | 129 | +12.9c | Yes |
| **Final test, August to December 2026** | 142 | +3.4c | **No** |

The last one was still above zero, but there was about a 24% chance of doing that well by pure luck, and I'd said it had to be under 5%. Take away the best five days and it lost money.

### 7. Being slow costs you

**How I learned it:** I replayed the same bets with longer and longer delays. From April to August, the 12c rule made 3.7c if I bought after one minute, 2.1c after five, and lost money after an hour. It held up better in the older data, so this isn't the same every year.

### 8. Betting more doesn't mean making more

There's only so much for sale at a good price when a signal shows up.

**How I learned it:** I replayed the bets with limits from $4 to $2,000 a day. Past about $500 a day nothing changed, because there was nothing left to buy. In the final test, one lucky bet on Denver's low made $306. Without it, the $500-a-day totals were between about -$15 and +$29 when I based them on what actually traded.

### 9. Running costs aren't the problem

**How I learned it:** I compared the profits with a rough guess of $5 to $10 a month for a small server. My most optimistic estimates came to about $100 a month, which would cover it easily. The cautious ones came to about $2 a month, which wouldn't. What matters is how much you can really buy, and old data can't tell me that.

### 10. Check the data before you trust it

**How I learned it:** The hard way, a few times:

- 175 older markets were missing their temperature range. I worked it out from their ticker codes, after checking that the method got all 15,281 labelled ones right.
- The weather server stopped answering partway through, so I switched to NOAA's copy of the same airport reports. I compared the two first, and they matched almost perfectly.
- One of my stake calculations was accidentally peeking at the future by picking the cheapest minutes of the hour. I caught it before the final test.

## Would I bet real money on this?

No. There might be a small edge in there, since my best rule was above zero in every test, but I can't tell it apart from luck. Even if it's real, it's probably worth tens of dollars a month, with some losing stretches of a few hundred at higher stakes.

I've now used up all the past data, so changing the rule and testing it on the same months wouldn't prove anything. The only fair test left is paper trading: writing down pretend bets on new days and seeing how they do.

## What I didn't test

- Reacting within seconds of news
- The hourly markets, now that they're busier
- Snowfall and monthly markets
- Anything outside weather, like the economic markets. I'd guess those are harder, since there are fewer events and more professionals, but that's only a guess.

## Where everything is

| | |
|---|---|
| `REPORT.md` | The short official verdict |
| `EXPERIMENTS.md` | Every idea I tried, including the ones that failed |
| `PLAN.md` | The rules and pass marks, written before each test |
| `reports/` | Detailed results |
| `src/weather/` | The main code: downloading, fees, odds and scoring |
| `research/` | The scripts for each experiment |
| `tests/` | Checks that the code does what it should |

The downloaded data isn't meant to be shared with the code because it's too big, but all of it is free to download again.

*This was a research project, not financial advice. Nothing in here can place a real bet.*
