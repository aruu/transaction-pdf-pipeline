import re
from datetime import datetime

import pandas as pd

from txn_pipeline.extractors.base import (
    END_OF_ROW,
    END_OF_ROW_TOKEN,
    PageType,
    construct_extract_transactions,
)


def parse_table(tabletext: str) -> pd.DataFrame:
    lines = tabletext.splitlines()

    expected_header = [
        "TRANS. DATE",
        "POSTED DATE",
        "TYPE",
        "DETAILS",
        "AMOUNT ($CAD)",
    ]
    if lines[0:5] != expected_header:
        raise ValueError("Unexpected header: " + str(lines[0:5]))
    lines = lines[5:]

    transactions = []
    initial_state = "transaction_date"
    buffer = {}
    state = initial_state

    while lines:
        match state:
            case "transaction_date":
                if lines[0] == "Charges":
                    state = "footer"
                else:
                    buffer["transaction_date"] = lines.pop(0)
                    state = "posted_date"
            case "posted_date":
                buffer["posted_date"] = lines.pop(0)
                state = "type"
            case "type":
                buffer["type"] = lines.pop(0)
                state = "description"
            case "description":
                if re.fullmatch(r"–?\$[\d,]+\.\d{2} ", lines[0]):
                    state = "amount"
                elif "description" not in buffer:
                    buffer["description"] = lines.pop(0)
                else:
                    buffer["description"] += " " + lines.pop(0)
            case "amount":
                buffer["amount"] = lines.pop(0)
                state = END_OF_ROW
                lines.insert(0, END_OF_ROW_TOKEN)
            case _ if state == END_OF_ROW:
                transactions.append(buffer.copy())
                buffer = {}
                state = initial_state
                lines.pop(0)
            case "footer":
                if len(lines) < 6:
                    raise ValueError("Unexpected end of table")
                if (
                    lines[0] != "Charges"
                    or not re.fullmatch(r"–?\$[\d,]+\.\d{2}", lines[1])
                    or lines[2] != "Payments/Credits"
                    or not re.fullmatch(r"–?\$[\d,]+\.\d{2}", lines[3])
                    or lines[4] != "Subtotal"
                    or not re.fullmatch(r"–?\$[\d,]+\.\d{2}", lines[5])
                ):
                    raise ValueError("Unexpected end of table")
                lines = lines[6:]
                if lines:
                    raise ValueError("Unexpected end of table")
                state = initial_state

    if state != initial_state:
        raise ValueError("Unexpected end of table")

    return pd.DataFrame(transactions)


def process_transactions(
    transactions: pd.DataFrame,
    statement_date: datetime,
) -> pd.DataFrame:
    return transactions.rename(
        columns={
            "amount": "amount_raw",
            "transaction_date": "transaction_date_raw",
        }
    ).assign(
        amount=lambda df: (
            df["amount_raw"]
            .str.replace("$", "")
            .str.replace(",", "")
            .str.replace("–", "-")
            .str.strip()
        ),
        transaction_year=lambda df: df["transaction_date_raw"].map(
            lambda value: (
                statement_date.year - 1
                if statement_date.month == 1 and value.startswith("Dec")
                else statement_date.year
            )
        ),
        transaction_date=lambda df: pd.to_datetime(
            df["transaction_date_raw"] + " " + df["transaction_year"].astype(str),
            format="%b %d %Y",
        ),
    )


extract_transactions = construct_extract_transactions(
    page_type_regexes={
        r"Account summary": PageType.SUMMARY,
        r"TRANS\. DATE\nPOSTED DATE\n": PageType.TRANSACTIONS,
    },
    statement_date_regex=r"Statement date\n(.*)",
    statement_date_format="%B %d, %Y",
    table_regex=r"(TRANS\. DATE\nPOSTED DATE\n[\s\S]*?)\nWealthsimple Payments Inc\.",
    parse_table=parse_table,
    process_transactions=process_transactions,
)
