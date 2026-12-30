"""Customer-level repeat metrics and JSON summary builder."""

from typing import Any

import pandas as pd

from retention.clean import CleaningReport
from retention.cohorts import CohortAnalysisResult, HighLowCohortResult


def compute_multi_invoice_share(df: pd.DataFrame) -> float:
    """Return percentage of customers with more than one distinct invoice."""
    invoices_per_customer = df.groupby("Customer ID")["Invoice"].nunique()
    if len(invoices_per_customer) == 0:
        return 0.0
    return float((invoices_per_customer > 1).mean() * 100.0)


def compute_90_day_repeat_rate(
    df: pd.DataFrame,
    start_date: str = "2010-01-01",
    end_date: str = "2011-09-10",
) -> tuple[float, int]:
    """Return (repeat_rate_pct, eligible_customers) for 1 to 90 calendar days after first buy."""
    tx_dates = df["InvoiceDate"].dt.normalize()
    first_dates = tx_dates.groupby(df["Customer ID"]).transform("min")

    start_ts = pd.Timestamp(start_date)
    end_ts = pd.Timestamp(end_date)
    eligible_mask = (first_dates >= start_ts) & (first_dates <= end_ts)
    eligible = df.loc[eligible_mask, ["Customer ID"]].copy()
    eligible["days_since_first"] = (tx_dates[eligible_mask] - first_dates[eligible_mask]).dt.days

    eligible_customers = int(eligible["Customer ID"].nunique())
    if eligible_customers == 0:
        return 0.0, 0

    repeat_customers = int(
        eligible.loc[
            (eligible["days_since_first"] >= 1) & (eligible["days_since_first"] <= 90),
            "Customer ID",
        ].nunique()
    )
    rate_pct = (repeat_customers / eligible_customers) * 100.0
    return float(rate_pct), eligible_customers


def _select_best_worst_m1(
    corrected: CohortAnalysisResult,
    min_cohort_size: int = 100,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Find best and worst M1 cohorts among cohorts with at least min_cohort_size customers."""
    if 1 not in corrected.retention_pct.columns:
        return None, None

    m1 = corrected.retention_pct[1].dropna()
    eligible = m1.loc[corrected.cohort_sizes.loc[m1.index] >= min_cohort_size]
    if eligible.empty:
        return None, None

    best_idx = eligible.idxmax()
    worst_idx = eligible.idxmin()
    best = {
        "cohort": str(best_idx),
        "m1_retention_pct": round(float(eligible.loc[best_idx]), 2),
        "cohort_size": int(corrected.cohort_sizes.loc[best_idx]),
    }
    worst = {
        "cohort": str(worst_idx),
        "m1_retention_pct": round(float(eligible.loc[worst_idx]), 2),
        "cohort_size": int(corrected.cohort_sizes.loc[worst_idx]),
    }
    return best, worst


def build_metrics_summary(
    cleaning_report: CleaningReport,
    cleaned_df: pd.DataFrame,
    baseline: CohortAnalysisResult,
    corrected: CohortAnalysisResult,
    high_low: HighLowCohortResult,
    multi_invoice_share_pct: float,
    repeat_90d_rate_pct: float,
    repeat_90d_eligible_customers: int,
) -> dict[str, Any]:
    """Assemble all pipeline metrics into a JSON-serialisable dictionary."""
    best_cohort, worst_cohort = _select_best_worst_m1(corrected, min_cohort_size=100)

    def _curve_dict(series: pd.Series, max_month: int = 11) -> dict[str, float]:
        return {
            f"M{int(k)}": round(float(v), 2)
            for k, v in series.items()
            if 0 <= int(k) <= max_month and pd.notna(v)
        }

    return {
        "cleaning": cleaning_report.to_dict(),
        "total_cleaned_customers": int(cleaned_df["Customer ID"].nunique()),
        "baseline": {
            "cohort_count": int(len(baseline.cohort_sizes)),
            "customer_count": int(baseline.cohort_sizes.sum()),
            "last_observed_month": str(baseline.last_observed_month),
            "average_retention_pct": _curve_dict(baseline.average_retention),
        },
        "corrected": {
            "cohort_count": int(len(corrected.cohort_sizes)),
            "customer_count": int(corrected.cohort_sizes.sum()),
            "last_observed_month": str(corrected.last_observed_month),
            "average_retention_pct": _curve_dict(corrected.average_retention),
            "best_m1_cohort": best_cohort,
            "worst_m1_cohort": worst_cohort,
            "cohort_sizes": {
                str(k): int(v) for k, v in corrected.cohort_sizes.items()
            },
        },
        "high_vs_low_m1": {
            "median_m1_pct": round(high_low.median_m1, 2),
            "high_cohort_count": int(len(high_low.high_cohorts)),
            "low_cohort_count": int(len(high_low.low_cohorts)),
            "high_retention_pct": _curve_dict(high_low.high_curve),
            "low_retention_pct": _curve_dict(high_low.low_curve),
        },
        "other_metrics": {
            "multi_invoice_share_pct": round(multi_invoice_share_pct, 2),
            "repeat_90d_rate_pct": round(repeat_90d_rate_pct, 2),
            "repeat_90d_eligible_customers": repeat_90d_eligible_customers,
        },
    }
