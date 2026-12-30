"""
Works out Kalshi's trading fees. Borrowed from the earlier crypto project.

The basics
----------
* If your order trades right away against one that's already waiting, you're a
  "taker" and you pay a fee.
* If your order sits there until someone else trades with it, you're a "maker".
  On these series (fee_type == "quadratic") makers pay nothing.
* The fee is  0.07 * contracts * price * (1 - price) * fee_multiplier.
  It's biggest at 50 cents and shrinks as the price gets close to 0 or 1.
* Yes/no markets don't charge anything when they settle.

Rounding
--------
There have been two rules:

1. "cent": each order's fee is rounded UP to the next whole cent. That's what the
   Feb 5, 2026 fee schedule PDF says, and it still applies if you opened your
   account through a broker (a "non-direct" member).
2. "centicent": for direct members since 2026-05-28. The fee is rounded up to
   $0.000001, then the change in your balance is rounded to $0.0001 (0.01 cent),
   never in your favour. If you signed up on kalshi.com, this is you.

It matters more than you'd think. One contract at 50c costs 1.75c under
"centicent" and 2c under "cent". At 99c it's about 0.07c against 1c, more than ten
times as much, which is a big deal if you're buying favourites.

Everything here uses Decimal, so there are no floating-point rounding surprises.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from typing import Literal

D = Decimal
TAKER_COEF = D("0.07")
# What makers pay, looked up by the series' `fee_type`
MAKER_COEF = {"quadratic": D("0"), "quadratic_with_maker_fees": D("0.0175")}
SIX_DP = D("0.000001")
PRECISION = {"cent": D("0.01"), "centicent": D("0.0001")}

# The day the finer rounding started for direct members, according to the docs changelog.
CENTICENT_START = "2026-05-28"

RoundingRule = Literal["cent", "centicent"]


def _d(x) -> Decimal:
    """Turn a number into a Decimal. Goes through str() so 0.1 stays exactly 0.1."""
    return x if isinstance(x, Decimal) else D(str(x))


def model_fee(contracts, price, multiplier=1, coef=TAKER_COEF) -> Decimal:
    """The fee before any rounding: coef * C * P * (1 - P) * multiplier."""
    c, p, m = _d(contracts), _d(price), _d(multiplier)
    if not (D(0) <= p <= D(1)):
        raise ValueError(f"price must be in [0, 1] dollars, got {p}")
    if c < 0:
        raise ValueError("contracts must be non-negative")
    return coef * c * p * (D(1) - p) * m


def fill_fee(contracts, price, *, side: Literal["buy", "sell"] = "buy",
             taker: bool = True, multiplier=1, fee_type: str = "quadratic",
             rule: RoundingRule = "centicent") -> Decimal:
    """
    What you'd really be charged, in dollars, for ONE order filled at one price.

    We pretend the whole order fills at once. Kalshi keeps a running fee total
    per order, so filling it in pieces ends up costing about the same.

    side  : "buy" means you pay contracts*price, "sell" means you receive it.
    taker : False means a maker fill, which is free when fee_type is "quadratic".
    """
    coef = TAKER_COEF if taker else MAKER_COEF[fee_type]   # a fee_type we don't know should blow up here
    trade_fee = model_fee(contracts, price, multiplier, coef).quantize(SIX_DP, rounding=ROUND_CEILING)

    notional = _d(contracts) * _d(price)
    revenue = -notional if side == "buy" else notional      # money in (+) or out (-) before fees
    raw_change = revenue - trade_fee
    # Rounded down to the account's smallest unit, so it never goes in our favour.
    aligned = raw_change.quantize(PRECISION[rule], rounding=ROUND_FLOOR)
    rounding_fee = raw_change - aligned
    return trade_fee + rounding_fee


def legacy_cent_fee(contracts, price, multiplier=1) -> Decimal:
    """The formula straight from the fee schedule PDF: round_up_to_cent(0.07*C*P*(1-P))."""
    return model_fee(contracts, price, multiplier).quantize(D("0.01"), rounding=ROUND_CEILING)


def rule_for_date(date_iso: str, direct_member: bool = True) -> RoundingRule:
    """Which rounding rule was in force on this UTC date (YYYY-MM-DD...)."""
    if direct_member and date_iso[:10] >= CENTICENT_START:
        return "centicent"
    return "cent"
