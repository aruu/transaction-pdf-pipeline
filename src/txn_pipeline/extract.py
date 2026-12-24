"""Extract transactions data from each document JSON."""

import json
import logging
import os
import re
from typing import Any

import gspread
import pandas as pd

from txn_pipeline.config import get_config
from txn_pipeline.const import EXTRACT_SCHEMA, INGEST_SCHEMA
from txn_pipeline.extractors import EXTRACTOR_REGISTRY
from txn_pipeline.tbl import TblCsv, TblGoogleSheets

logger = logging.getLogger(__name__)


def extract_transactions(row: pd.Series) -> str:
    """Extract transactions data from a single document JSON.

    Args:
        row (pd.Series): A row from the DataFrame containing the document data.

    Returns:
        str: A CSV string containing the extracted transaction data.
    """

    pages_json = row["pages"]
    pages = json.loads(pages_json)

    if not pages:
        logger.warning(
            f"Returning empty transactions table for blank page data: account: {row['account']}, document: {row['document']}"
        )
        return (
            pd.DataFrame(columns=["transaction_date", "description", "amount"])
            .to_csv(index=False)
            .strip()
        )

    config = get_config()
    account_mapping = config["account_mapping"]

    # Determine the extract function to use based on the account name
    extract_transactions = None
    for mapping in account_mapping:
        # Use the first pattern that matches
        if re.search(mapping["pattern"], row["account"]):
            extractor_id = mapping["extractor"]
            extract_transactions = EXTRACTOR_REGISTRY[extractor_id]
            break
    if extract_transactions is None:
        raise ValueError(f"No extractor found for account {row['account']}")

    try:
        transactions = extract_transactions(list(pages.values()))
    except Exception as exc:
        exc.add_note(
            f"Extraction context: account={row['account']}, "
            f"document={row['document']}, extractor={extractor_id}"
        )
        raise

    # remove the trailing newline
    return transactions.to_csv(index=False).strip()


def extract():
    """Extract transactions data from each document JSON.

    This wrapper function executes the extract pipeline with Google Sheets input and output.
    """
    config = get_config()
    tbl_ingest_config: dict[str, Any] = config["ingest"]
    tbl_extract_config: dict[str, Any] = config["extract"]

    if "google_sheets" in [
        tbl_ingest_config["db_type"],
        tbl_extract_config["db_type"],
    ]:
        gspread_credentials = json.loads(os.environ[config["env_var_gspread_json"]])
        gc = gspread.service_account_from_dict(gspread_credentials)

    match tbl_ingest_config["db_type"]:
        case "csv":
            tbl_ingest = TblCsv(
                tbl_ingest_config,
                schema=INGEST_SCHEMA,
                default_output_dir=config["output_dir"],
                default_output_file="ingest.csv",
            )
        case "google_sheets":
            tbl_ingest = TblGoogleSheets(
                tbl_ingest_config,
                schema=INGEST_SCHEMA,
                gc=gc,  # pyright: ignore[reportPossiblyUnboundVariable]
            )
        case _:
            raise ValueError(
                f"Invalid db_type for 'ingest': {tbl_ingest_config['db_type']}. Must be 'csv' or 'google_sheets'."
            )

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

    df_ingested = tbl_ingest.fetch_df()
    if df_ingested.empty:
        logger.info("No new documents to extract.")
        return

    df_extracted = df_ingested.copy()
    df_extracted["transactions"] = df_extracted.apply(extract_transactions, axis=1)

    df_extracted_sorted = df_extracted.sort_values(
        by=["account", "document"], kind="stable", ignore_index=True
    )
    tbl_extract.replace(df_extracted_sorted)
    logger.info(f"Documents extracted: {len(df_extracted_sorted)}")
