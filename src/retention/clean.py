"""Clean raw transaction data for cohort retention analysis."""

import logging
from dataclasses import asdict, dataclass

import pandas as pd

from retention.load import REQUIRED_COLUMNS

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CleaningReport:
    """Row counts at each stage of the cleaning pipeline."""

    raw_rows: int
    after_customer_id: int
    after_cancellations: int
    after_quantity_price: int
    after_duplicates: int

    def to_dict(self) -> dict[str, int]:
        """Return report counts as a plain dictionary."""
        return asdict(self)


def clean_data(df: pd.DataFrame) -> tuple[pd.DataFrame, CleaningReport]:
    """Apply cleaning rules sequentially and log row counts after each step."""
    missing_columns = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required column(s): {', '.join(missing_columns)}")

    raw_rows = len(df)
    logger.info("Raw rows: %d", raw_rows)

    # 1. Drop rows with no Customer ID
    cleaned = df.dropna(subset=["Customer ID"]).copy()
    after_customer_id = len(cleaned)
    logger.info("After dropping missing Customer ID: %d", after_customer_id)

    # 2. Drop cancelled invoices (Invoice starts with "C")
    cleaned = cleaned[~cleaned["Invoice"].astype(str).str.startswith("C")].copy()
    after_cancellations = len(cleaned)
    logger.info("After dropping cancelled invoices: %d", after_cancellations)

    # 3. Drop Quantity <= 0, then Price <= 0
    cleaned = cleaned[cleaned["Quantity"] > 0]
    cleaned = cleaned[cleaned["Price"] > 0].copy()
    after_quantity_price = len(cleaned)
    logger.info("After dropping Quantity <= 0 and Price <= 0: %d", after_quantity_price)

    # 4. Drop exact duplicate rows
    cleaned = cleaned.drop_duplicates().copy()
    after_duplicates = len(cleaned)
    logger.info("After dropping exact duplicate rows: %d", after_duplicates)

    report = CleaningReport(
        raw_rows=raw_rows,
        after_customer_id=after_customer_id,
        after_cancellations=after_cancellations,
        after_quantity_price=after_quantity_price,
        after_duplicates=after_duplicates,
    )
    return cleaned, report
