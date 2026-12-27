"""Ingest PDFs into JSON and save the data in the specified target."""

import json
import logging
import os
from pathlib import Path
from typing import Any

import gspread
import pandas as pd
import pymupdf

from txn_pipeline.config import get_config
from txn_pipeline.const import INGEST_SCHEMA
from txn_pipeline.tbl import TblCsv, TblGoogleSheets

logger = logging.getLogger(__name__)


def extract_pdf_pages(doc_path: Path) -> str:
    """Extracts text from all pages of a PDF and returns it as a JSON string."""
    with pymupdf.open(doc_path) as doc:
        return json.dumps(
            {index: page.get_text() for index, page in enumerate(doc.pages())}
        )


def ingest() -> None:
    """Ingest new PDFs and append their page text to the specified target.

    Existing documents are not overwritten so manual edits to their page text
    are preserved. This makes ingestion stateful; the other pipeline functions
    are idempotent.
    """

    config = get_config()
    data_dir = config["data_dir"]
    tbl_ingest_config: dict[str, Any] = config["ingest"]

    match tbl_ingest_config["db_type"]:
        case "csv":
            tbl_ingest = TblCsv(
                tbl_ingest_config,
                schema=INGEST_SCHEMA,
                default_output_dir=config["output_dir"],
                default_output_file="ingest.csv",
            )
        case "google_sheets":
            gspread_credentials = json.loads(os.environ[config["env_var_gspread_json"]])
            gc = gspread.service_account_from_dict(gspread_credentials)
            tbl_ingest = TblGoogleSheets(
                tbl_ingest_config,
                schema=INGEST_SCHEMA,
                gc=gc,  # pyright: ignore[reportPossiblyUnboundVariable]
            )
        case _:
            raise ValueError(
                f"Invalid db_type for 'ingest': {tbl_ingest_config['db_type']}. Must be 'csv' or 'google_sheets'."
            )

    # Iterate through all accounts and documents
    # Use .glob() to flatten the nested loops and filter explicitly for PDFs
    pdf_paths = Path(data_dir).glob("*/*.pdf")
    records = [
        {
            "account": path.parent.name,
            "document": path.name,
            "pages": extract_pdf_pages(path),
        }
        for path in pdf_paths
    ]
    df_documents = pd.DataFrame(records)

    df_ingested = tbl_ingest.fetch_df()

    # Don't overwrite existing documents; only ingest new ones
    df_ingested_new = df_documents.merge(
        df_ingested[["account", "document"]].drop_duplicates(),
        on=["account", "document"],
        how="left_anti",
    )

    if df_ingested_new.empty:
        logger.info("No new documents to ingest.")
    else:
        logger.info(
            f"Ingested {len(df_ingested_new)} new documents from `{data_dir}/` into {tbl_ingest_config['db_type']}."
        )
        # Log the document IDs of the ingested documents for traceability
        for _, row in df_ingested_new.iterrows():
            logger.info(
                f"Ingested document: account={row['account']}, document={row['document']}"
            )

    df_final = pd.concat(
        [df_ingested, df_ingested_new],
        ignore_index=True,
    ).sort_values(
        by=["account", "document"],
        kind="stable",
        ignore_index=True,
    )
    tbl_ingest.replace(df_final)
