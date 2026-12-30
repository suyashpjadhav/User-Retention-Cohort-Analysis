"""Load UCI Online Retail II transaction data."""

from pathlib import Path

import pandas as pd

REQUIRED_COLUMNS: tuple[str, ...] = (
    "Invoice",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "Price",
    "Customer ID",
    "Country",
)

DEFAULT_DATA_DIR = Path("data/raw")
XLSX_FILENAME = "online_retail_II.xlsx"
CSV_FILENAME = "online_retail_II.csv"


def resolve_data_path(data_dir: Path | str = DEFAULT_DATA_DIR) -> Path:
    """Resolve the raw dataset path, preferring .xlsx over .csv if both exist."""
    base_dir = Path(data_dir)
    xlsx_path = base_dir / XLSX_FILENAME
    if xlsx_path.exists():
        return xlsx_path

    csv_path = base_dir / CSV_FILENAME
    if csv_path.exists():
        return csv_path

    raise FileNotFoundError(
        f"Dataset not found in '{base_dir}'. Expected '{XLSX_FILENAME}' or '{CSV_FILENAME}'."
    )


def load_raw_data(
    path: Path | str | None = None,
    data_dir: Path | str = DEFAULT_DATA_DIR,
) -> pd.DataFrame:
    """Load raw transactions from .xlsx (combining sheets) or .csv, validating columns."""
    if path is not None:
        target_path = Path(path)
        if not target_path.exists():
            raise FileNotFoundError(f"Dataset file not found: '{target_path}'.")
    else:
        target_path = resolve_data_path(data_dir)

    dtype_map = {"Invoice": str, "StockCode": str}
    suffix = target_path.suffix.lower()

    if suffix == ".xlsx":
        sheets = pd.read_excel(target_path, sheet_name=None, dtype=dtype_map)
        df = pd.concat(sheets.values(), ignore_index=True)
    elif suffix == ".csv":
        df = pd.read_csv(target_path, dtype=dtype_map)
    else:
        raise ValueError(
            f"Unsupported dataset format '{target_path.suffix}'. Expected '.xlsx' or '.csv'."
        )

    missing_columns = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required column(s): {', '.join(missing_columns)}")

    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
    return df
