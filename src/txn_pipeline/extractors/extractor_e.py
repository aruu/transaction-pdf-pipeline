import re
from datetime import datetime

import pandas as pd

from txn_pipeline.extractors.base import (
    END_OF_ROW,
    END_OF_ROW_TOKEN,
    PageType,
    construct_extract_transactions,
)


def parse_table_e(tabletext: str) -> pd.DataFrame:
    lines = tabletext.splitlines()

    # Skip the header lines but ensure they are the expected ones
    if not (
        lines[0:9]
        == [
            "Reward",
            "Earned",
            "Amount",
            "Category",
            "Description",
            "Posted",
            "Date",
            "Transaction",
            "Date",
        ]
        or lines[0:9]
        == [
            "Reward ",
            "Earned",
            "Amount",
            "Category",
            "Description",
            "Posted ",
            "Date",
            "Transaction ",
            "Date",
        ]
    ):
        raise ValueError("Unexpected header: " + str(lines[0:9]))
    lines = lines[9:]

    transactions = []
    initial_state = "reward_earned"

    buffer = {}
    state = initial_state

    # State machine like processing
    while lines:
        match state:
            case "reward_earned":
                # Sometimes there are PDF artifacts that we need to skip
                # These may appear at the start of each row
                if not (
                    re.match(r"^-?\$\d+\.\d\d ?$", lines[0])
                    or lines[0] == "–"
                    or lines[0] == "None"
                ):
                    lines.pop(0)
                    continue

                # Here the first line passed
                #
                # If no second line exists, we are in an indeterminate state
                # - let the amount be consumed and the next line will raise an error
                #
                # Otherwise, if a second line exists and it is not a valid amount,
                # then we can conclude these are still PDF artifacts and we should skip them
                #
                # This allows us to still flag potentially valid but incomplete data
                if len(lines) >= 2 and not (
                    re.match(r"^-?\$\d+\.\d\d ?$", lines[1])
                    or lines[1] == "–"
                    or lines[1] == "None"
                ):
                    lines.pop(0)
                    continue

                buffer["reward_earned"] = lines.pop(0)
                state = "amount"
            case "amount":
                buffer["amount"] = lines.pop(0)
                state = "category"
            case "category":
                if lines[0] == "–" or lines[0] == "None":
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
                    buffer["description"] = lines.pop(0).rstrip()
                else:
                    buffer["description"] += " " + lines.pop(0).rstrip()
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


def process_transactions_e(
    transactions: pd.DataFrame,
    statement_date: datetime,
) -> pd.DataFrame:
    return transactions.rename(
        columns={
            "amount": "amount_raw",
            "transaction_date": "transaction_date_raw",
        }
    ).assign(
        amount=lambda df: df["amount_raw"].str.replace("$", "").str.rstrip(),
        transaction_date=lambda df: pd.to_datetime(
            df["transaction_date_raw"].str.rstrip(), format="%d-%b-%Y"
        ).dt.strftime("%Y-%m-%d"),
    )


extract_transactions_e = construct_extract_transactions(
    page_type_regexes={
        "Your statement summary": PageType.SUMMARY,
        "Here's how you used your Credit Card": PageType.TRANSACTIONS,
    },
    statement_date_regex="Statement period \n.* to (.*\\d) ?\n",
    statement_date_format="%b %d, %Y",
    table_regex=r"(Reward ?\nEarned\n[\s\S]*\n)New Balance – .*\n",
    parse_table=parse_table_e,
    process_transactions=process_transactions_e,
)
