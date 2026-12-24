from datetime import datetime

import pandas as pd

from txn_pipeline.extractors.base import extract_transactions_dummy

# from txn_pipeline.extractors.base import (
#     PageType,
#     construct_extract_transactions,
# )


def parse_table_b(tabletext: str) -> pd.DataFrame:
    return pd.DataFrame()


def process_transactions_b(
    transactions: pd.DataFrame,
    statement_date: datetime,
) -> pd.DataFrame:
    return pd.DataFrame(columns=["transaction_date", "description", "amount"])


# extract_transactions_b = construct_extract_transactions(
#     page_type_regexes={
#         "": PageType.SUMMARY,
#         " ": PageType.TRANSACTIONS,
#     },
#     statement_date_regex="",
#     statement_date_format="",
#     table_regex=r"",
#     parse_table=parse_table_b,
#     process_transactions=process_transactions_b,
# )


extract_transactions_b = extract_transactions_dummy
