"""Tests for cohort calculations, exclusions, weighted averages, and repeat metrics."""

import numpy as np
import pandas as pd
import pytest

from retention.cohorts import (
    assign_cohorts,
    compute_baseline_cohorts,
    compute_corrected_cohorts,
    compute_high_low_retention,
)
from retention.metrics import (
    _select_best_worst_m1,
    compute_90_day_repeat_rate,
    compute_multi_invoice_share,
)


def _make_tx(rows: list[tuple[str, str, str]]) -> pd.DataFrame:
    """Build minimal cleaned transaction DataFrame from (customer_id, invoice, date_str)."""
    return pd.DataFrame(
        [
            {
                "Customer ID": cid,
                "Invoice": inv,
                "StockCode": "10001",
                "Description": "Test",
                "Quantity": 1,
                "Price": 10.0,
                "InvoiceDate": pd.Timestamp(date_str),
                "Country": "United Kingdom",
            }
            for cid, inv, date_str in rows
        ]
    )


def test_month_index_across_year_boundary() -> None:
    df = _make_tx(
        [
            ("C1", "I1", "2010-11-10"),
            ("C1", "I2", "2011-02-05"),
        ]
    )
    assigned = assign_cohorts(df)
    assert list(assigned["month_index"]) == [0, 3]


def test_zero_vs_nan_and_observation_window() -> None:
    # Cohort 2011-08: C0 active in 2011-08 (M0), so M3 (2011-11) is observed in corrected.
    # Cohort 2011-09: C1 active in 2011-09 (M0), nobody in 2011-10 (M1 -> 0.0),
    # C1 active in 2011-11 (M2 -> 100.0).
    # In corrected (last_observed=2011-11): 2011-09 M3 (2011-12) must be NaN.
    # In baseline (last_observed=2011-12): C2 in 2011-12 makes last_observed=2011-12,
    # so 2011-09 M3 is 0.0.
    df = _make_tx(
        [
            ("C0", "I0", "2011-08-05"),
            ("C1", "I1", "2011-09-05"),
            ("C1", "I2", "2011-11-05"),
            ("C2", "I3", "2011-12-02"),
        ]
    )
    assigned = assign_cohorts(df)

    baseline = compute_baseline_cohorts(assigned)
    assert baseline.last_observed_month == pd.Period("2011-12", freq="M")
    c_2011_09 = pd.Period("2011-09", freq="M")
    assert baseline.retention_pct.loc[c_2011_09, 1] == pytest.approx(0.0)
    assert baseline.retention_pct.loc[c_2011_09, 2] == pytest.approx(100.0)
    assert baseline.retention_pct.loc[c_2011_09, 3] == pytest.approx(0.0)

    corrected = compute_corrected_cohorts(assigned)
    assert corrected.last_observed_month == pd.Period("2011-11", freq="M")
    assert pd.Period("2011-12", freq="M") not in corrected.cohort_sizes.index
    assert corrected.retention_pct.loc[c_2011_09, 1] == pytest.approx(0.0)
    assert corrected.retention_pct.loc[c_2011_09, 2] == pytest.approx(100.0)
    assert np.isnan(corrected.retention_pct.loc[c_2011_09, 3])


def test_exclusion_order_does_not_reassign_dec2009_customers() -> None:
    # C1 first buys in 2009-12 and also in 2010-02.
    # Because cohorts are assigned on full cleaned data first, C1's cohort is 2009-12
    # and C1 must be completely excluded in corrected cohorts (not moved to 2010-02).
    # C2 first buys in 2010-01 and also in 2011-12; C2 stays in 2010-01, 2011-12 removed.
    df = _make_tx(
        [
            ("C1", "I1", "2009-12-05"),
            ("C1", "I2", "2010-02-10"),
            ("C2", "I3", "2010-01-10"),
            ("C2", "I4", "2011-12-02"),
        ]
    )
    assigned = assign_cohorts(df)
    corrected = compute_corrected_cohorts(assigned)

    assert pd.Period("2009-12", freq="M") not in corrected.cohort_sizes.index
    assert pd.Period("2010-02", freq="M") not in corrected.cohort_sizes.index
    assert list(corrected.cohort_sizes.index) == [pd.Period("2010-01", freq="M")]
    assert corrected.cohort_sizes.loc[pd.Period("2010-01", freq="M")] == 1


def test_weighted_average_and_high_low_split() -> None:
    # Build 3 cohorts:
    # 2011-08: 10 customers, 8 active in M1 (80%), 4 active in M2 (40%) -> High
    # 2011-09: 2 customers, 1 active in M1 (50%), 0 active in M2 (0%)  -> High
    # 2011-10: 10 customers, 2 active in M1 (20%)                      -> Low
    # 2011-11: 5 customers, no M1 (outside 2011-11 window -> NaN)      -> Excluded from split
    rows: list[tuple[str, str, str]] = []
    for i in range(10):
        rows.append((f"A{i}", f"IA{i}", "2011-08-05"))
        if i < 8:
            rows.append((f"A{i}", f"IA{i}_1", "2011-09-05"))
        if i < 4:
            rows.append((f"A{i}", f"IA{i}_2", "2011-10-05"))

    for i in range(2):
        rows.append((f"B{i}", f"IB{i}", "2011-09-05"))
        if i < 1:
            rows.append((f"B{i}", f"IB{i}_1", "2011-10-05"))

    for i in range(10):
        rows.append((f"C{i}", f"IC{i}", "2011-10-05"))
        if i < 2:
            rows.append((f"C{i}", f"IC{i}_1", "2011-11-05"))

    for i in range(5):
        rows.append((f"D{i}", f"ID{i}", "2011-11-05"))

    df = _make_tx(rows)
    assigned = assign_cohorts(df)
    corrected = compute_corrected_cohorts(assigned)

    # Weighted M1 across 2011-08, 2011-09, 2011-10: (8 + 1 + 2) / (10 + 2 + 10) = 11 / 22 = 50%
    assert corrected.average_retention[1] == pytest.approx(50.0)
    # Weighted M2 across 2011-08, 2011-09: (4 + 0) / (10 + 2) = 4 / 12 = 33.333...%
    assert corrected.average_retention[2] == pytest.approx(100.0 / 3.0)

    high_low = compute_high_low_retention(corrected)
    # Median of [80, 50, 20] is 50 -> High: {2011-08, 2011-09}, Low: {2011-10}
    assert len(high_low.high_cohorts) == 2
    assert len(high_low.low_cohorts) == 1
    # Weighted High M1 = (8 + 1) / (10 + 2) = 75.0% (simple avg would be (80+50)/2 = 65.0%)
    assert high_low.high_curve[1] == pytest.approx(75.0)
    assert high_low.low_curve[1] == pytest.approx(20.0)


def test_90_day_repeat_window_edges_and_multi_invoice() -> None:
    df = _make_tx(
        [
            # Outside start boundary (2009-12-31) -> ineligible
            ("C_BEFORE", "I1", "2009-12-31"),
            ("C_BEFORE", "I2", "2010-01-15"),
            # Exact start boundary, repeat on day 1 -> eligible, repeat
            ("C_DAY1", "I3", "2010-01-01"),
            ("C_DAY1", "I4", "2010-01-02"),
            # Same-day second invoice (day 0) -> eligible, NOT repeat
            ("C_DAY0", "I5", "2010-02-01 09:00:00"),
            ("C_DAY0", "I6", "2010-02-01 17:00:00"),
            # Exact day 90 -> eligible, repeat
            ("C_DAY90", "I7", "2010-03-01"),
            ("C_DAY90", "I8", "2010-05-30"),  # 2010-03-01 + 90 days = 2010-05-30
            # Day 91 -> eligible, NOT repeat
            ("C_DAY91", "I9", "2010-03-01"),
            ("C_DAY91", "I10", "2010-05-31"),
            # Exact end boundary (2011-09-10), no repeat -> eligible, NOT repeat
            ("C_END", "I11", "2011-09-10"),
            # Outside end boundary (2011-09-11) -> ineligible
            ("C_AFTER", "I12", "2011-09-11"),
            ("C_AFTER", "I13", "2011-09-20"),
        ]
    )

    rate, eligible = compute_90_day_repeat_rate(df)
    assert eligible == 5  # C_DAY1, C_DAY0, C_DAY90, C_DAY91, C_END
    assert rate == pytest.approx((2 / 5) * 100.0)  # C_DAY1 and C_DAY90

    # Multi-invoice share across all 7 customers: 6 of 7 have >1 invoice
    multi_share = compute_multi_invoice_share(df)
    assert multi_share == pytest.approx((6 / 7) * 100.0)


def test_best_worst_m1_cohort_min_size_and_ordering() -> None:
    # 2010-01: 99 customers, 99 active in M1 (100% -> excluded because < 100 customers)
    # 2010-02: 100 customers, 50 active in M1 (50% -> best eligible)
    # 2010-03: 100 customers, 10 active in M1 (10% -> worst eligible)
    # 2010-04: 50 customers, 0 active in M1 (0% -> excluded because < 100 customers)
    rows: list[tuple[str, str, str]] = []
    for i in range(99):
        rows.append((f"A{i}", f"IA{i}", "2010-01-05"))
        rows.append((f"A{i}", f"IA{i}_1", "2010-02-05"))
    for i in range(100):
        rows.append((f"B{i}", f"IB{i}", "2010-02-05"))
        if i < 50:
            rows.append((f"B{i}", f"IB{i}_1", "2010-03-05"))
    for i in range(100):
        rows.append((f"C{i}", f"IC{i}", "2010-03-05"))
        if i < 10:
            rows.append((f"C{i}", f"IC{i}_1", "2010-04-05"))
    for i in range(50):
        rows.append((f"D{i}", f"ID{i}", "2010-04-05"))

    df = _make_tx(rows)
    corrected = compute_corrected_cohorts(assign_cohorts(df))
    best, worst = _select_best_worst_m1(corrected, min_cohort_size=100)

    assert best is not None and worst is not None
    assert best["cohort"] == "2010-02"
    assert best["m1_retention_pct"] == pytest.approx(50.0)
    assert best["cohort_size"] == 100
    assert worst["cohort"] == "2010-03"
    assert worst["m1_retention_pct"] == pytest.approx(10.0)
    assert worst["cohort_size"] == 100
