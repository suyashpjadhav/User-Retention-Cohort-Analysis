"""Generate the 2x2 cohort retention dashboard figure."""

from pathlib import Path

import matplotlib.pyplot as plt
import seaborn as sns

from retention.cohorts import CohortAnalysisResult, HighLowCohortResult


def create_retention_dashboard(
    corrected: CohortAnalysisResult,
    high_low: HighLowCohortResult,
    output_path: Path | str = Path("outputs/retention_dashboard.png"),
) -> Path:
    """Create and save the 2x2 colour-blind-safe retention dashboard."""
    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    sns.set_theme(style="whitegrid", context="notebook")
    fig, axes = plt.subplots(2, 2, figsize=(18, 13), constrained_layout=True)

    # Panel 1: Cohort retention heatmap (months 0-11, percentages)
    ax_heat = axes[0, 0]
    heat_cols = [c for c in range(0, 12) if c in corrected.retention_pct.columns]
    heat_data = corrected.retention_pct[heat_cols].copy()
    heat_data.index = heat_data.index.astype(str)

    sns.heatmap(
        heat_data,
        ax=ax_heat,
        annot=True,
        fmt=".1f",
        cmap="cividis",
        vmin=0,
        vmax=40,
        linewidths=0.4,
        linecolor="#eeeeee",
        cbar_kws={"label": "Retention (%), month 0 = 100", "extend": "max"},
        annot_kws={"size": 7.5},
    )
    ax_heat.grid(False)
    ax_heat.set_title("1. Cohort Retention Heatmap (Months 0–11)", fontweight="bold")
    ax_heat.set_xlabel("Months Since First Purchase")
    ax_heat.set_ylabel("Cohort Month")

    # Panel 2: Weighted average retention curve (months 1-11, y-axis from 0)
    ax_curve = axes[0, 1]
    months_1_11 = [m for m in range(1, 12) if m in corrected.average_retention.index]
    avg_vals = corrected.average_retention.loc[months_1_11]
    ax_curve.plot(
        months_1_11,
        avg_vals,
        marker="o",
        linewidth=2.5,
        color="#0072B2",
        label="Weighted Average",
    )
    for m, val in zip(months_1_11, avg_vals, strict=True):
        ax_curve.annotate(
            f"{val:.1f}%",
            (m, val),
            textcoords="offset points",
            xytext=(0, 8),
            ha="center",
            fontsize=8.5,
        )
    ax_curve.set_title("2. Weighted Average Retention Curve (Months 1–11)", fontweight="bold")
    ax_curve.set_xlabel("Months Since First Purchase")
    ax_curve.set_ylabel("Retention (%)")
    ax_curve.set_xticks(months_1_11)
    ax_curve.set_ylim(0, max(float(avg_vals.max()) * 1.25, 30))

    # Panel 3: High vs Low M1 cohorts (months 1-11, weighted average)
    ax_hl = axes[1, 0]
    high_vals = high_low.high_curve.reindex(months_1_11)
    low_vals = high_low.low_curve.reindex(months_1_11)
    ax_hl.plot(
        months_1_11,
        high_vals,
        marker="o",
        linewidth=2.5,
        color="#009E73",
        label=f"High M1 (n={len(high_low.high_cohorts)} cohorts)",
    )
    ax_hl.plot(
        months_1_11,
        low_vals,
        marker="s",
        linewidth=2.5,
        linestyle="--",
        color="#D55E00",
        label=f"Low M1 (n={len(high_low.low_cohorts)} cohorts)",
    )
    ax_hl.set_title("3. High vs. Low Month-1 Retention Cohorts (Months 1–11)", fontweight="bold")
    ax_hl.set_xlabel("Months Since First Purchase")
    ax_hl.set_ylabel("Weighted Retention (%)")
    ax_hl.set_xticks(months_1_11)
    max_hl = max(float(high_vals.max()), float(low_vals.max()))
    ax_hl.set_ylim(0, max(max_hl * 1.25, 35))
    ax_hl.legend(loc="upper right")
    ax_hl.text(
        0.02,
        0.04,
        f"Note: M1 gap reflects splitting cohorts at median M1 ({high_low.median_m1:.1f}%).",
        transform=ax_hl.transAxes,
        fontsize=8.5,
        bbox={"boxstyle": "round,pad=0.3", "facecolor": "#f8f9fa", "edgecolor": "#cccccc"},
    )

    # Panel 4: New customers per cohort month
    ax_bar = axes[1, 1]
    cohort_labels = [str(c) for c in corrected.cohort_sizes.index]
    cohort_counts = corrected.cohort_sizes.to_numpy()
    ax_bar.bar(cohort_labels, cohort_counts, color="#56B4E9", edgecolor="#0072B2", linewidth=0.7)
    ax_bar.set_title("4. New Customers Acquired per Cohort Month", fontweight="bold")
    ax_bar.set_xlabel("Cohort Month")
    ax_bar.set_ylabel("New Customers")
    ax_bar.tick_params(axis="x", rotation=45)
    for label in ax_bar.get_xticklabels():
        label.set_ha("right")

    fig.suptitle(
        "UCI Online Retail II — Customer Cohort Retention Analysis (Corrected: 2010-01 to 2011-11)",
        fontsize=15,
        fontweight="bold",
    )
    fig.savefig(out_file, dpi=200)
    plt.close(fig)
    return out_file
