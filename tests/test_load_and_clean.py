"""Tests for data loading and cleaning."""

from pathlib import Path

import pandas as pd
import pytest

from retention.clean import clean_data
from retention.load import load_raw_data, resolve_data_path


def _sample_rows() -> list[dict]:
    return [
        {
            "Invoice": "001001",
            "StockCode": "00123",
            "Description": "Item A",
            "Quantity": 2,
            "InvoiceDate": "2010-01-15 10:00:00",
            "Price": 5.0,
            "Customer ID": 1001.0,
            "Country": "United Kingdom",
        },
        {
            "Invoice": "001002",
            "StockCode": "00456",
            "Description": "Item B",
            "Quantity": 1,
            "InvoiceDate": "2010-01-16 11:00:00",
            "Price": 3.0,
            "Customer ID": None,
            "Country": "United Kingdom",
        },
        {
            "Invoice": "C001003",
            "StockCode": "00123",
            "Description": "Item A",
            "Quantity": 1,
            "InvoiceDate": "2010-01-17 12:00:00",
            "Price": 5.0,
            "Customer ID": 1001.0,
            "Country": "United Kingdom",
        },
        {
            "Invoice": "001004",
            "StockCode": "00123",
            "Description": "Item A",
            "Quantity": 0,
            "InvoiceDate": "2010-01-18 12:00:00",
            "Price": 5.0,
            "Customer ID": 1002.0,
            "Country": "United Kingdom",
        },
        {
            "Invoice": "001005",
            "StockCode": "00123",
            "Description": "Item A",
            "Quantity": 2,
            "InvoiceDate": "2010-01-19 12:00:00",
            "Price": 0.0,
            "Customer ID": 1002.0,
            "Country": "United Kingdom",
        },
        {
            "Invoice": "001006",
            "StockCode": "00123",
            "Description": "Item A",
            "Quantity": -3,
            "InvoiceDate": "2010-01-19 13:00:00",
            "Price": 5.0,
            "Customer ID": 1002.0,
            "Country": "United Kingdom",
        },
        {
            "Invoice": "001007",
            "StockCode": "00123",
            "Description": "Item A",
            "Quantity": 2,
            "InvoiceDate": "2010-01-19 14:00:00",
            "Price": -1.5,
            "Customer ID": 1002.0,
            "Country": "United Kingdom",
        },
        {
            "Invoice": "001001",
            "StockCode": "00123",
            "Description": "Item A",
            "Quantity": 2,
            "InvoiceDate": "2010-01-15 10:00:00",
            "Price": 5.0,
            "Customer ID": 1001.0,
            "Country": "United Kingdom",
        },
    ]


def test_clean_data_rules_and_counts() -> None:
    df = pd.DataFrame(_sample_rows())
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])

    cleaned, report = clean_data(df)

    assert report.raw_rows == 8
    assert report.after_customer_id == 7
    assert report.after_cancellations == 6
    assert report.after_quantity_price == 2
    assert report.after_duplicates == 1
    assert len(cleaned) == 1
    assert cleaned.iloc[0]["Invoice"] == "001001"


def test_load_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="Dataset not found"):
        resolve_data_path(tmp_path)

    with pytest.raises(FileNotFoundError, match="Dataset file not found"):
        load_raw_data(tmp_path / "nonexistent.csv")


def test_load_missing_column_raises(tmp_path: Path) -> None:
    csv_path = tmp_path / "online_retail_II.csv"
    df = pd.DataFrame(_sample_rows()[:1]).drop(columns=["Country"])
    df.to_csv(csv_path, index=False)

    with pytest.raises(ValueError, match="Missing required column\\(s\\): Country"):
        load_raw_data(data_dir=tmp_path)


def test_load_prefers_xlsx_over_csv_and_reads_strings(tmp_path: Path) -> None:
    csv_path = tmp_path / "online_retail_II.csv"
    xlsx_path = tmp_path / "online_retail_II.xlsx"

    csv_df = pd.DataFrame(_sample_rows()[:1])
    csv_df["Country"] = "CSV_ONLY"
    csv_df.to_csv(csv_path, index=False)

    sheet1 = pd.DataFrame(_sample_rows()[:1])
    sheet1["Country"] = "XLSX_SHEET1"
    sheet2 = pd.DataFrame(_sample_rows()[:1])
    sheet2["Invoice"] = "009999"
    sheet2["Country"] = "XLSX_SHEET2"
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        sheet1.to_excel(writer, sheet_name="Year 2009-2010", index=False)
        sheet2.to_excel(writer, sheet_name="Year 2010-2011", index=False)

    loaded = load_raw_data(data_dir=tmp_path)

    assert len(loaded) == 2
    assert set(loaded["Country"]) == {"XLSX_SHEET1", "XLSX_SHEET2"}
    assert pd.api.types.is_string_dtype(loaded["Invoice"])
    assert pd.api.types.is_string_dtype(loaded["StockCode"])
    assert loaded.iloc[0]["Invoice"] == "001001"
    assert loaded.iloc[0]["StockCode"] == "00123"
