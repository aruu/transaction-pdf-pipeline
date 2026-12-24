import re
from datetime import datetime

import pandas as pd

from txn_pipeline.extractors.base import (
    END_OF_ROW,
    END_OF_ROW_TOKEN,
    PageType,
    construct_extract_transactions,
)


def parse_table_b(tabletext: str) -> pd.DataFrame:
    lines = tabletext.splitlines()

    # Determine whether this is a Payments table or Purchases table
    if lines[0].startswith("Payments received - "):
        mode = "payments"
    elif lines[0] == "Returns and other credits":
        mode = "returns"
    elif lines[0] == "Purchases":
        mode = "purchases"
    else:
        raise ValueError("Unexpected header - unable to determine table type")

    expected_header = [
        "TRANSACTION",
        "DATE",
        "POSTING ",
        "DATE",
        "TRANSACTION DESCRIPTION",
        "AMOUNT ($)",
    ]
    if lines[1:7] != expected_header:
        raise ValueError("Unexpected header: " + str(lines[:7]))

    if (mode == "payments") or (mode == "returns"):
        lines = lines[7:]
    elif mode == "purchases":
        if not re.fullmatch(r"Purchases - Card #\d{4} \d{2}X{2} X{4} \d{4}", lines[7]):
            raise ValueError("Unexpected header: " + str(lines[:8]))
        lines = lines[8:]

    transactions = []
    initial_state = "transaction_date"

    buffer = {}
    state = initial_state

    while lines:
        match state:
            case "transaction_date":
                buffer["transaction_date"] = lines.pop(0)
                state = "posting_date"
            case "posting_date":
                line = lines.pop(0)
                if match := re.fullmatch(r"(\w{3} \d{2}) (.+)", line):
                    lines[:0] = match.groups()
                    continue
                buffer["posting_date"] = line
                state = "description"
            case "description":
                if re.fullmatch(r"-?\d[,\d]*\.\d\d", lines[0]):
                    state = "amount"
                elif "description" in buffer:
                    buffer["description"] += lines.pop(0)
                else:
                    buffer["description"] = lines.pop(0)
            case "amount":
                buffer["amount"] = lines.pop(0)
                state = END_OF_ROW
                lines.insert(0, END_OF_ROW_TOKEN)
            case _ if state == END_OF_ROW:
                transactions.append(buffer.copy())
                buffer = {}
                state = initial_state
                lines.pop(0)

    if state != initial_state:
        raise ValueError(f"Unexpected end of table - state: {state}")

    return pd.DataFrame(transactions)


def process_transactions_b(
    transactions: pd.DataFrame,
    statement_date: datetime,
) -> pd.DataFrame:
    return transactions.rename(
        columns={
            "amount": "amount_raw",
            "transaction_date": "transaction_date_raw",
        }
    ).assign(
        amount=lambda df: df["amount_raw"].str.replace(",", ""),
        transaction_year=lambda df: df["transaction_date_raw"].map(
            lambda x: (
                statement_date.year - 1
                if statement_date.month == 1 and "Dec" in str(x)
                else statement_date.year
            )
        ),
        transaction_date=lambda df: pd.to_datetime(
            df["transaction_date_raw"] + " " + df["transaction_year"].astype(str),
            format="%b %d %Y",
        ),
    )


extract_transactions_b = construct_extract_transactions(
    page_type_regexes={
        "Your account summary": PageType.SUMMARY,
        "Details of your account summary": PageType.TRANSACTIONS,
    },
    statement_date_regex="Statement date: (.*) ",
    statement_date_format="%B %d, %Y",
    table_regex=r"(.*\nTRANSACTION\nDATE\n[\s\S]*?\n-?\d[,\d]*\.\d\d\n) ?Total",
    parse_table=parse_table_b,
    process_transactions=process_transactions_b,
)
