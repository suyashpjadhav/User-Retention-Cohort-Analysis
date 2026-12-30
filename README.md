# Customer Cohort Retention Analysis

## Question
How do customer repeat-purchase rates and monthly retention evolve across acquisition cohorts in the UCI Online Retail II dataset once left-truncation (`2009-12`) and end-of-window truncation (`2011-12`) are accounted for?

## Retention Dashboard

![Customer Cohort Retention Dashboard](outputs/retention_dashboard.png)

## Key Findings
*(All figures below are taken directly from [`outputs/metrics.json`](outputs/metrics.json).)*

- **Dataset & Cleaning**: Starting from `1,067,371` raw transaction rows, sequential cleaning leaves `779,425` valid rows across `5,878` unique customers (`824,364` after dropping missing `Customer ID`; `805,620` after removing cancelled invoices; `805,549` after removing `Quantity <= 0` and `Price <= 0`; `779,425` after removing exact duplicates).
- **Corrected Retention Curve**: Across the `23` corrected cohorts (`4,895` customers, `2010-01` to `2011-11`), weighted average retention is `21.0%` in Month 1, `20.9%` in Month 3, `18.3%` in Month 6, and `13.9%` in Month 11.
- **Baseline vs. Corrected**: Including the `2009-12` cohort and partial `2011-12` activity (`25` cohorts, `5,878` customers, simple average) yields `21.2%` at Month 1, `21.6%` at Month 3, and `17.8%` at Month 6.
- **Cohort Spread (Cohorts with >= 100 Customers)**: Month-1 retention ranges from `15.6%` (`2010-07`, `186` customers) to `32.1%` (`2011-10`, `221` customers).
- **High vs. Low Month-1 Cohorts**: Splitting the `22` cohorts with an observed Month-1 value at the median (`20.5%`, `11` cohorts in each group) shows weighted Month-1 retention of `24.6%` for the high group vs. `17.6%` for the low group (this initial gap exists by construction from splitting at the Month-1 median). The two groups are close in Months 4 to 6 (`19.3%` vs. `19.4%` at Month 4), separate in Months 7 to 10 (`21.2%` vs. `11.0%` at Month 9), and are close again at Month 11 (`13.5%` vs. `14.1%`). Because the high group falls from `11` cohorts at Month 1 to `4` cohorts from Month 8 onward, the later gap should be read with caution.
- **Repeat Purchase Behaviour**: Across all `5,878` cleaned customers, `72.4%` placed more than one distinct invoice. Among the `4,326` customers whose first purchase occurred between `2010-01-01` and `2011-09-10` inclusive, `41.1%` made another purchase within `1` to `90` calendar days.

## Method
1. **Data Loading**: Reads `data/raw/online_retail_II.xlsx` (combining both sheets) if present; otherwise reads `data/raw/online_retail_II.csv`. If both files exist, only the `.xlsx` file is loaded (the two files are never combined). `Invoice` and `StockCode` are read as strings.
2. **Cleaning**:
   - Drop rows with missing `Customer ID`.
   - Drop cancelled invoices (`Invoice` starting with `"C"`).
   - Drop rows with `Quantity <= 0`, then `Price <= 0`.
   - Drop exact duplicate rows.
3. **Cohort Assignment & Exclusions**:
   - Each customer's cohort is assigned as the calendar month of their first purchase across the **full cleaned dataset**.
   - **Baseline**: All `25` cohorts through `2011-12`, averaged with a simple mean across cohorts.
   - **Corrected**: Excludes customers assigned to the `2009-12` cohort and removes `2011-12` activity (setting `2011-11` as the last observed month). Observed zero-activity months are `0.0`; months beyond the observation window are `NaN`. Averages are weighted by observed cohort sizes (`sum(active_k) / sum(observed_cohort_sizes)`).
4. **Additional Metrics**:
   - Multi-invoice share: percentage of cleaned customers with `> 1` distinct `Invoice`.
   - 90-day repeat rate: percentage of customers with first purchase in `[2010-01-01, 2011-09-10]` who have another purchase `1` to `90` calendar days later.

## Limitations
- **Left-Truncation (`2009-12`)**: The dataset begins in December 2009, so the `2009-12` cohort mixes existing repeat buyers with newly acquired customers and is excluded from corrected metrics.
- **Right-Truncation (`2011-12`)**: Transactions end on 9 December 2011, making `2011-12` a partial month; it is excluded from the corrected observation window.
- **Calendar-Month Granularity & Inactivity**: Month-1 inactivity indicates no purchase in the immediately following calendar month rather than permanent customer departure, and customers may return in later months (e.g., Month 2 or 3).
- **Observational Scope**: Results describe observed purchase patterns in the dataset without attributing causal reasons for differences across cohorts.

## How to Run

1. Place the UCI Online Retail II dataset in `data/raw/` as either:
   - `data/raw/online_retail_II.xlsx` (two-sheet Excel workbook; preferred if both files exist), or
   - `data/raw/online_retail_II.csv` (CSV export).
2. Create/activate the virtual environment and install dependencies:
   ```powershell
   .venv\Scripts\python.exe -m pip install -e ".[dev]"
   ```
3. Run the retention pipeline (writes `outputs/metrics.json` and `outputs/retention_dashboard.png`):
   ```powershell
   .venv\Scripts\python.exe -m retention
   ```
4. Run linting and unit tests:
   ```powershell
   .venv\Scripts\ruff.exe check .
   .venv\Scripts\python.exe -m pytest
   ```

## Dataset Citation & Inspiration
- **Dataset**: Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D. Licensed under CC BY 4.0.
- **Inspiration**: Inspired by [github.com/shridjha/User-Retention-cohort-analysis](https://github.com/shridjha/User-Retention-cohort-analysis).
