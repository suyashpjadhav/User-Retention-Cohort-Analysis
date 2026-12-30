"""Customer cohort retention analysis package."""

from retention.clean import CleaningReport, clean_data
from retention.cohorts import (
    CohortAnalysisResult,
    assign_cohorts,
    compute_baseline_cohorts,
    compute_corrected_cohorts,
    compute_high_low_retention,
)
from retention.load import load_raw_data, resolve_data_path
from retention.metrics import (
    build_metrics_summary,
    compute_90_day_repeat_rate,
    compute_multi_invoice_share,
)
from retention.plots import create_retention_dashboard

__all__ = [
    "CleaningReport",
    "CohortAnalysisResult",
    "assign_cohorts",
    "build_metrics_summary",
    "clean_data",
    "compute_90_day_repeat_rate",
    "compute_baseline_cohorts",
    "compute_corrected_cohorts",
    "compute_high_low_retention",
    "compute_multi_invoice_share",
    "create_retention_dashboard",
    "load_raw_data",
    "resolve_data_path",
]
