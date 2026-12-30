"""CLI entrypoint for running the customer cohort retention pipeline."""

import json
import logging
from pathlib import Path

from retention.clean import clean_data
from retention.cohorts import (
    assign_cohorts,
    compute_baseline_cohorts,
    compute_corrected_cohorts,
    compute_high_low_retention,
)
from retention.load import load_raw_data
from retention.metrics import (
    build_metrics_summary,
    compute_90_day_repeat_rate,
    compute_multi_invoice_share,
)
from retention.plots import create_retention_dashboard


def main() -> None:
    """Run the full retention analysis pipeline and write outputs."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    logger = logging.getLogger(__name__)

    raw_df = load_raw_data()
    cleaned_df, cleaning_report = clean_data(raw_df)

    assigned_df = assign_cohorts(cleaned_df)
    baseline = compute_baseline_cohorts(assigned_df)
    corrected = compute_corrected_cohorts(assigned_df)
    high_low = compute_high_low_retention(corrected)

    multi_invoice_pct = compute_multi_invoice_share(cleaned_df)
    repeat_90d_pct, eligible_90d = compute_90_day_repeat_rate(cleaned_df)

    summary = build_metrics_summary(
        cleaning_report=cleaning_report,
        cleaned_df=cleaned_df,
        baseline=baseline,
        corrected=corrected,
        high_low=high_low,
        multi_invoice_share_pct=multi_invoice_pct,
        repeat_90d_rate_pct=repeat_90d_pct,
        repeat_90d_eligible_customers=eligible_90d,
    )

    outputs_dir = Path("outputs")
    outputs_dir.mkdir(parents=True, exist_ok=True)
    metrics_path = outputs_dir / "metrics.json"
    metrics_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    logger.info("Saved metrics to %s", metrics_path)

    dashboard_path = create_retention_dashboard(
        corrected=corrected,
        high_low=high_low,
        output_path=outputs_dir / "retention_dashboard.png",
    )
    logger.info("Saved dashboard to %s", dashboard_path)


if __name__ == "__main__":
    main()
