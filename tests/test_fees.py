"""Checks our fee calculator against the numbers Kalshi publishes."""
from decimal import Decimal as D

import pytest

from weather.fees import fill_fee, legacy_cent_fee, model_fee, rule_for_date

# (price, fee for 1 contract, fee for 100 contracts), copied from the
# "General Trading Fees Table" in the Feb 5, 2026 Kalshi fee schedule PDF.
PDF_TABLE = [
    ("0.01", "0.01", "0.07"), ("0.05", "0.01", "0.34"), ("0.10", "0.01", "0.63"),
    ("0.15", "0.01", "0.90"), ("0.20", "0.02", "1.12"), ("0.25", "0.02", "1.32"),
    ("0.30", "0.02", "1.47"), ("0.35", "0.02", "1.60"), ("0.40", "0.02", "1.68"),
    ("0.45", "0.02", "1.74"), ("0.50", "0.02", "1.75"), ("0.55", "0.02", "1.74"),
    ("0.60", "0.02", "1.68"), ("0.65", "0.02", "1.60"), ("0.70", "0.02", "1.47"),
    ("0.75", "0.02", "1.32"), ("0.80", "0.02", "1.12"), ("0.85", "0.01", "0.90"),
    ("0.90", "0.01", "0.63"), ("0.95", "0.01", "0.34"), ("0.99", "0.01", "0.07"),
]


@pytest.mark.parametrize("price,fee1,fee100", PDF_TABLE)
def test_matches_published_fee_table(price, fee1, fee100):
    assert legacy_cent_fee(1, price) == D(fee1)
    assert legacy_cent_fee(100, price) == D(fee100)
    # With whole cents and whole contracts, the "cent" rule should match the PDF.
    assert fill_fee(1, price, rule="cent") == D(fee1)
    assert fill_fee(100, price, rule="cent") == D(fee100)


def test_docs_worked_example_fcm_fill():
    # docs.kalshi.com/getting_started/fee_rounding has this example (non-direct, whole cents):
    # we pay $0.055 plus a fee of $0.00363825, and the balance drops by $0.06,
    # so the fee and the rounding come to exactly $0.005.
    from weather.fees import SIX_DP, ROUND_CEILING, ROUND_FLOOR
    trade_fee = D("0.00363825").quantize(SIX_DP, rounding=ROUND_CEILING)
    assert trade_fee == D("0.003639")
    aligned = (D("-0.055") - trade_fee).quantize(D("0.01"), rounding=ROUND_FLOOR)
    assert aligned == D("-0.06")
    assert (D("-0.055") - trade_fee) - aligned + trade_fee == D("0.005")


def test_one_contract_centicent_vs_cent():
    # Rounding matters most when you only buy one contract.
    assert fill_fee(1, "0.50", rule="centicent") == D("0.0175")
    assert fill_fee(1, "0.50", rule="cent") == D("0.02")
    assert fill_fee(1, "0.05", rule="centicent") == D("0.0034")   # 0.003325, rounded up
    assert fill_fee(1, "0.99", rule="centicent") == D("0.0007")   # 0.000693 -> 0.0007
    assert fill_fee(1, "0.99", rule="cent") == D("0.01")


def test_maker_is_free_on_quadratic():
    assert fill_fee(10, "0.50", taker=False, rule="centicent") == D(0)
    assert fill_fee(10, "0.50", taker=False, rule="cent") == D(0)


def test_sell_side_rounding():
    # Sell 1 at 50.5c: we get 0.505, and the fee is 0.0174965, rounded up to 0.017497
    # that leaves 0.487503, cut to 0.4875, so the fee is really 0.0175
    assert fill_fee(1, "0.505", side="sell", rule="centicent") == D("0.0175")


def test_multiplier_scales_fee():
    assert model_fee(100, "0.5", multiplier=2) == D("3.5")


def test_rule_for_date():
    assert rule_for_date("2026-05-27") == "cent"
    assert rule_for_date("2026-05-28T00:00:00Z") == "centicent"
    assert rule_for_date("2026-12-01", direct_member=False) == "cent"


def test_bad_price_rejected():
    with pytest.raises(ValueError):
        model_fee(1, "1.5")


def test_maker_fee_series_charges_quarter_of_taker():
    # 0.0175 * 100 * 0.5 * 0.5 = 0.4375
    assert fill_fee(100, "0.50", taker=False, fee_type="quadratic_with_maker_fees") == D("0.4375")


def test_unknown_fee_type_is_an_error():
    with pytest.raises(KeyError):
        fill_fee(1, "0.50", taker=False, fee_type="something_new")
