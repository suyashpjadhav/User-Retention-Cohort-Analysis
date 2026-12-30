"""Cohort assignment and retention matrix calculations."""

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class CohortAnalysisResult:
    """Container for cohort sizes, active counts, retention matrix, and average curve."""

    cohort_sizes: pd.Series
    active_counts: pd.DataFrame
    retention_pct: pd.DataFrame
    average_retention: pd.Series
    last_observed_month: pd.Period


@dataclass(frozen=True)
class HighLowCohortResult:
    """Weighted retention curves for cohorts split at median month-1 retention."""

    median_m1: float
    high_cohorts: pd.PeriodIndex
    low_cohorts: pd.PeriodIndex
    high_curve: pd.Series
    low_curve: pd.Series


def assign_cohorts(df: pd.DataFrame) -> pd.DataFrame:
    """Assign each customer's first-purchase cohort month and vectorised month index."""
    assigned = df.copy()
    assigned["invoice_month"] = assigned["InvoiceDate"].dt.to_period("M")
    assigned["cohort_month"] = assigned.groupby("Customer ID")["invoice_month"].transform("min")

    inv_m = assigned["invoice_month"]
    coh_m = assigned["cohort_month"]
    assigned["month_index"] = (inv_m.dt.year - coh_m.dt.year) * 12 + (
        inv_m.dt.month - coh_m.dt.month
    )
    return assigned


def _build_retention_tables(
    assigned: pd.DataFrame,
    last_observed_month: pd.Period,
) -> tuple[pd.Series, pd.DataFrame, pd.DataFrame]:
    """Build cohort sizes, active counts (with NaN outside window), and retention %."""
    cohort_sizes = (
        assigned.groupby("cohort_month")["Customer ID"].nunique().sort_index()
    )
    active_counts = (
        assigned.groupby(["cohort_month", "month_index"])["Customer ID"]
        .nunique()
        .unstack(fill_value=0)
        .sort_index()
    )

    max_obs_k = int(active_counts.columns.max()) if len(active_counts.columns) > 0 else 0
    if len(active_counts.index) > 0:
        earliest = active_counts.index.min()
        max_window_k = (last_observed_month.year - earliest.year) * 12 + (
            last_observed_month.month - earliest.month
        )
        max_k = max(max_obs_k, max_window_k, 0)
    else:
        max_k = max_obs_k
    full_cols = list(range(0, max_k + 1))
    active_counts = active_counts.reindex(columns=full_cols, fill_value=0).astype(float)

    cohort_ord = active_counts.index.year.to_numpy()[:, None] * 12 + (
        active_counts.index.month.to_numpy()[:, None] - 1
    )
    col_k = active_counts.columns.to_numpy()[None, :]
    last_ord = last_observed_month.year * 12 + (last_observed_month.month - 1)
    outside_window = (cohort_ord + col_k) > last_ord

    active_counts = active_counts.mask(outside_window)
    retention_pct = active_counts.div(cohort_sizes, axis=0) * 100.0
    return cohort_sizes, active_counts, retention_pct


def _weighted_average_curve(
    active_counts: pd.DataFrame,
    cohort_sizes: pd.Series,
) -> pd.Series:
    """Compute weighted average retention: sum(active_k) / sum(observed cohort sizes)."""
    values: dict[int, float] = {}
    for k in active_counts.columns:
        observed = active_counts[k].notna()
        denom = float(cohort_sizes.loc[observed].sum())
        if denom > 0:
            numer = float(active_counts.loc[observed, k].sum())
            values[int(k)] = (numer / denom) * 100.0
        else:
            values[int(k)] = np.nan
    return pd.Series(values, dtype=float)


def compute_baseline_cohorts(assigned: pd.DataFrame) -> CohortAnalysisResult:
    """Compute baseline retention across all cohorts using simple average."""
    last_observed = assigned["invoice_month"].max()
    cohort_sizes, active_counts, retention_pct = _build_retention_tables(
        assigned, last_observed_month=last_observed
    )
    average_retention = retention_pct.mean(axis=0, skipna=True)
    return CohortAnalysisResult(
        cohort_sizes=cohort_sizes,
        active_counts=active_counts,
        retention_pct=retention_pct,
        average_retention=average_retention,
        last_observed_month=last_observed,
    )


def compute_corrected_cohorts(
    assigned: pd.DataFrame,
    excluded_cohort: str = "2009-12",
    excluded_activity_month: str = "2011-12",
    last_observed_month: str = "2011-11",
) -> CohortAnalysisResult:
    """Compute corrected retention after excluding 2009-12 cohort and 2011-12 activity."""
    excl_cohort_period = pd.Period(excluded_cohort, freq="M")
    excl_activity_period = pd.Period(excluded_activity_month, freq="M")
    last_obs_period = pd.Period(last_observed_month, freq="M")

    # Exclusion order: cohort_month was already assigned from full cleaned data.
    filtered = assigned[assigned["cohort_month"] != excl_cohort_period]
    filtered = filtered[filtered["invoice_month"] != excl_activity_period].copy()

    cohort_sizes, active_counts, retention_pct = _build_retention_tables(
        filtered, last_observed_month=last_obs_period
    )
    average_retention = _weighted_average_curve(active_counts, cohort_sizes)
    return CohortAnalysisResult(
        cohort_sizes=cohort_sizes,
        active_counts=active_counts,
        retention_pct=retention_pct,
        average_retention=average_retention,
        last_observed_month=last_obs_period,
    )


def compute_high_low_retention(result: CohortAnalysisResult) -> HighLowCohortResult:
    """Split cohorts with observed M1 at median M1 and compute weighted curves."""
    if 1 not in result.retention_pct.columns:
        raise ValueError("Retention matrix does not contain month 1.")

    m1 = result.retention_pct[1].dropna()
    median_m1 = float(m1.median())

    high_cohorts = pd.PeriodIndex(m1.index[m1 >= median_m1], freq="M")
    low_cohorts = pd.PeriodIndex(m1.index[m1 < median_m1], freq="M")

    high_curve = _weighted_average_curve(
        result.active_counts.loc[high_cohorts],
        result.cohort_sizes.loc[high_cohorts],
    )
    low_curve = _weighted_average_curve(
        result.active_counts.loc[low_cohorts],
        result.cohort_sizes.loc[low_cohorts],
    )
    return HighLowCohortResult(
        median_m1=median_m1,
        high_cohorts=high_cohorts,
        low_cohorts=low_cohorts,
        high_curve=high_curve,
        low_curve=low_curve,
    )
