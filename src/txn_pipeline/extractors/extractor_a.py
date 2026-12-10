import re
from datetime import datetime

import pandas as pd

from txn_pipeline.extractors.base import (
    END_OF_ROW,
    END_OF_ROW_TOKEN,
    PageType,
    construct_extract_transactions,
)


def parse_table_a(tabletext: str) -> pd.DataFrame:
    lines = tabletext.splitlines()

    # Skip the header lines but ensure they are the expected ones
    if lines[0:9] != [
        "Reward",
        "Earned",
        "Amount",
        "Category",
        "Description",
        "Posted",
        "Date",
        "Transaction",
        "Date",
    ]:
        raise ValueError("Unexpected header: " + str(lines[0:9]))
    lines = lines[9:]

    # Throw away the last two items which are the Reward Earned and Amount Total
    lines = lines[:-2]

    transactions = []
    initial_state = "reward_earned"

    buffer = {}
    state = initial_state

    # State machine like processing
    while lines:
        match state:
            case "reward_earned":
                buffer["reward_earned"] = lines.pop(0)
                state = "amount"
            case "amount":
                buffer["amount"] = lines.pop(0)
                state = "category"
            case "category":
                if lines[0] == "–":
                    # Either the category is extracted as an en-dash when Uncategorized
                    buffer["category"] = lines.pop(0)
                else:
                    # Or the category is an icon (not in text)
                    # and the next line is already the description
                    buffer["category"] = ""
                state = "description"
            case "description":
                # The description can be multi-line, so check if the line is a date yet
                if re.match(r"\d{2}-\D{3}-\d{4}", lines[0]):
                    state = "posted_date"
                    continue

                if "description" not in buffer:
                    buffer["description"] = lines.pop(0)
                else:
                    buffer["description"] += " " + lines.pop(0)
            case "posted_date":
                buffer["posted_date"] = lines.pop(0)
                state = "transaction_date"
            case "transaction_date":
                buffer["transaction_date"] = lines.pop(0)
                state = END_OF_ROW
                # Need a placeholder token to process the end of the row
                lines.insert(0, END_OF_ROW_TOKEN)
            case _ if state == END_OF_ROW:
                transactions.append(buffer.copy())
                buffer = {}
                state = initial_state
                lines.pop(0)

    # Raise an error if the state is not initial_state
    if state != initial_state:
        raise ValueError(f"Unexpected end of table - state: {state}")

    return pd.DataFrame(transactions)


def process_transactions_a(
    transactions: pd.DataFrame,
    statement_date: datetime,
) -> pd.DataFrame:
    return transactions.rename(
        columns={
            "amount": "amount_raw",
            "transaction_date": "transaction_date_raw",
        }
    ).assign(
        amount=lambda df: df["amount_raw"].str.replace("$", "").str.replace(",", ""),
        transaction_date=lambda df: pd.to_datetime(
            df["transaction_date_raw"], format="%d-%b-%Y"
        ).dt.strftime("%Y-%m-%d"),
    )


extract_transactions_a = construct_extract_transactions(
    page_type_regexes={
        "Here's your latest statement": PageType.SUMMARY,
        "Transaction\nDate\n": PageType.TRANSACTIONS,
    },
    statement_date_regex=".* to (.*)\nStatement period",
    statement_date_format="%b %d, %Y",
    table_regex=r"(Reward\nEarned\n[\s\S]*\n)New Balance – .*\n",
    parse_table=parse_table_a,
    process_transactions=process_transactions_a,
)
