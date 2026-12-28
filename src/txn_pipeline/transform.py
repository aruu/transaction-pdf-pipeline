"""Consolidate and categorize extracted transaction data."""

import json
import logging
import os
from io import StringIO
from typing import Any

import gspread
import pandas as pd

from txn_pipeline.config import get_config
from txn_pipeline.const import EXTRACT_SCHEMA, MAPPING_SCHEMA, TRANSFORM_SCHEMA
from txn_pipeline.tbl import TblCsv, TblGoogleSheets

logger = logging.getLogger(__name__)


def consolidate(df_transaction_csvtexts: pd.DataFrame) -> pd.DataFrame:
    """Consolidate transaction CSV text from each row into a single dataset."""
    list_transaction_dfs = []
    transaction_columns = TRANSFORM_SCHEMA[:-1]

    for _, row in df_transaction_csvtexts.iterrows():
        # The columns will be ["transaction_date", "description", "amount"]
        # Match the dtype what was used in the extract pipeline to avoid dtype mismatch issues
        df_transactions = pd.read_csv(
            StringIO(row["transactions"]),
            dtype={
                "transaction_date": str,
                "description": str,
                "amount": "float64",
            },
        )
        df_transactions["account"] = row["account"]
        df_transactions["document"] = row["document"]
        list_transaction_dfs.append(df_transactions[transaction_columns])

    df_transactions_consolidated = pd.concat(list_transaction_dfs, ignore_index=True)
    logger.info(
        f"Number of documents: {len(df_transaction_csvtexts)}, number of consolidated transactions: {len(df_transactions_consolidated)}"
    )

    return df_transactions_consolidated


def categorize(
    df_transactions: pd.DataFrame,
    df_mapping: pd.DataFrame,
) -> pd.DataFrame:
    """Categorize consolidated transactions."""
    df_categorized = df_transactions.copy()
    df_categorized["category"] = None

    # Apply patterns in table order; the first matching pattern wins.
    for description_pattern, category in df_mapping.itertuples(index=False, name=None):
        df_categorized.loc[
            df_categorized["category"].isna()
            & df_categorized["description"].str.fullmatch(description_pattern),
            "category",
        ] = category

    # If still uncategorized, assign "Uncategorized"
    df_categorized.loc[
        df_categorized["category"].isna(),
        "category",
    ] = "Uncategorized"

    count_uncategorized = len(
        df_categorized[df_categorized["category"] == "Uncategorized"]
    )
    count_total = len(df_categorized)
    percent_uncategorized = count_uncategorized / count_total * 100

    logger.info(f"Uncategorized transactions: {count_uncategorized}")
    logger.info(f"Uncategorized percentage: {percent_uncategorized:.2f}%")
    return df_categorized


def transform() -> None:
    """Run the transaction transform pipeline."""
    config = get_config()
    tbl_extract_config: dict[str, Any] = config["extract"]
    tbl_mapping_config: dict[str, Any] = config["mapping"]
    tbl_transform_config: dict[str, Any] = config["transform"]

    if "google_sheets" in [
        tbl_extract_config["db_type"],
        tbl_mapping_config["db_type"],
        tbl_transform_config["db_type"],
    ]:
        gspread_credentials = json.loads(os.environ[config["env_var_gspread_json"]])
        gc = gspread.service_account_from_dict(gspread_credentials)

    match tbl_extract_config["db_type"]:
        case "csv":
            tbl_extract = TblCsv(
                tbl_extract_config,
                schema=EXTRACT_SCHEMA,
                default_output_dir=config["output_dir"],
                default_output_file="extract.csv",
            )
        case "google_sheets":
            tbl_extract = TblGoogleSheets(
                tbl_extract_config,
                schema=EXTRACT_SCHEMA,
                gc=gc,  # pyright: ignore[reportPossiblyUnboundVariable]
            )
        case _:
            raise ValueError(
                f"Invalid db_type for 'extract': {tbl_extract_config['db_type']}. Must be 'csv' or 'google_sheets'."
            )

    match tbl_mapping_config["db_type"]:
        case "csv":
            tbl_mapping = TblCsv(
                tbl_mapping_config,
                schema=MAPPING_SCHEMA,
                default_output_dir=".",
                default_output_file="mapping.csv",
            )
        case "google_sheets":
            tbl_mapping = TblGoogleSheets(
                tbl_mapping_config,
                schema=MAPPING_SCHEMA,
                gc=gc,  # pyright: ignore[reportPossiblyUnboundVariable]
            )
        case _:
            raise ValueError(
                "Invalid db_type for 'mapping': "
                f"{tbl_mapping_config['db_type']}. "
                "Must be 'csv' or 'google_sheets'."
            )

    match tbl_transform_config["db_type"]:
        case "csv":
            tbl_transform = TblCsv(
                tbl_transform_config,
                schema=TRANSFORM_SCHEMA,
                default_output_dir=config["output_dir"],
                default_output_file="transform.csv",
            )
        case "google_sheets":
            tbl_transform = TblGoogleSheets(
                tbl_transform_config,
                schema=TRANSFORM_SCHEMA,
                gc=gc,  # pyright: ignore[reportPossiblyUnboundVariable]
            )
        case _:
            raise ValueError(
                f"Invalid db_type for 'transform': {tbl_transform_config['db_type']}. Must be 'csv' or 'google_sheets'."
            )

    df_extracted = tbl_extract.fetch_df()
    if df_extracted.empty:
        logger.info("No documents to transform.")
        return

    df_transactions_consolidated = consolidate(df_extracted)
    df_transactions_categorized = categorize(
        df_transactions_consolidated, tbl_mapping.fetch_df()
    )
    df_transactions_sorted = df_transactions_categorized.sort_values(
        by="transaction_date", kind="stable", ignore_index=True
    )
    tbl_transform.replace(df_transactions_sorted[TRANSFORM_SCHEMA])
    logger.info(f"Transactions processed: {len(df_transactions_sorted)}")
