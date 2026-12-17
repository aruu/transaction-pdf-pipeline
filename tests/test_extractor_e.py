import inspect

import pytest

from txn_pipeline.extractors.extractor_e import extract_transactions_e, parse_table_e


def make_pages(transactions_body: str) -> list[str]:
    return [
        inspect.cleandoc("""
            Statement period 
            Dec 01, 2023 to Jan 01, 2024
            Your statement summary
        """),
        inspect.cleandoc("""
            Here's how you used your Credit Card
            Reward
            Earned
            Amount
            Category
            Description
            Posted
            Date
            Transaction
            Date
            {transactions_body}
            New Balance – X
            Footer
        """).format(transactions_body=transactions_body),
    ]


@pytest.mark.parametrize(
    "transactions_body, expected_output_body",
    [
        pytest.param(
            (
                "$0.00\n"
                "$1.99\n"
                "Example Merchant Name Description\n"
                "02-Jan-2024\n"
                "01-Jan-2024"
            ),
            (
                "transaction_date,description,amount\n"
                "2024-01-01,Example Merchant Name Description,1.99\n"
            ),
            id="single-transaction",
        ),
        pytest.param(
            (
                "$0.00\n"
                "$1.99\n"
                "Example Merchant Name Description\n"
                "02-Jan-2024\n"
                "01-Jan-2024\n"
                "\u2013\n"
                "-$100.00\n"
                "Cashback\n"
                "04-Jan-2024\n"
                "02-Jan-2024"
            ),
            (
                "transaction_date,description,amount\n"
                "2024-01-01,Example Merchant Name Description,1.99\n"
                "2024-01-02,Cashback,-100.00\n"
            ),
            id="credit-transaction",
        ),
        pytest.param(
            (
                "$0.00 \n"
                "$1.99 \n"
                "Example Merchant Name Description\n"
                "02-Jan-2024 \n"
                "01-Jan-2024 "
            ),
            (
                "transaction_date,description,amount\n"
                "2024-01-01,Example Merchant Name Description,1.99\n"
            ),
            id="trailing-space-in-amounts-and-dates",
        ),
        pytest.param(
            (
                "$0.00\n"
                "$1.99\n"
                "\u2013\n"
                "Example Merchant Name Description\n"
                "02-Jan-2024\n"
                "01-Jan-2024\n"
                "\u2013\n"
                "-$100.00\n"
                "\u2013\n"
                "Cashback\n"
                "04-Jan-2024\n"
                "02-Jan-2024"
            ),
            (
                "transaction_date,description,amount\n"
                "2024-01-01,Example Merchant Name Description,1.99\n"
                "2024-01-02,Cashback,-100.00\n"
            ),
            id="en-dash-category",
        ),
        pytest.param(
            (
                "$0.00\n"
                "$1.99\n"
                "Example Merchant Name Description\n"
                "02-Jan-2024\n"
                "01-Jan-2024\n"
                "None\n"
                "-$100.00\n"
                "None\n"
                "Cashback\n"
                "04-Jan-2024\n"
                "02-Jan-2024"
            ),
            (
                "transaction_date,description,amount\n"
                "2024-01-01,Example Merchant Name Description,1.99\n"
                "2024-01-02,Cashback,-100.00\n"
            ),
            id="none-rewards-and-category",
        ),
        pytest.param(
            (
                "$0.00\n"
                "$1.99\n"
                "Example Merchant Name Description\n"
                "02-Jan-2024\n"
                "31-Dec-1999"
            ),
            (
                "transaction_date,description,amount\n"
                "1999-12-31,Example Merchant Name Description,1.99\n"
            ),
            id="arbitrary-date-transaction",
        ),
        pytest.param(
            (
                "$0.00\n"
                "$1.99\n"
                "Example\n"
                "Merchant Name \n"
                "Description\n"
                "02-Jan-2024\n"
                "01-Jan-2024"
            ),
            (
                "transaction_date,description,amount\n"
                "2024-01-01,Example Merchant Name Description,1.99\n"
            ),
            id="irregular-spacing-multiline-description",
        ),
        pytest.param(
            (
                "Interest rates \n"
                "$0.00 \n"
                "$1.99 \n"
                "Example\n"
                "Merchant Name\n"
                "Description\n"
                "02-Jan-2024\n"
                "01-Jan-2024\n"
                "Interest charges* \n"
                "Annual interest rates \n"
                "Transaction Type \n"
                "None\n"
                "-$100.00\n"
                "None\n"
                "Cashback\n"
                "04-Jan-2024\n"
                "02-Jan-2024\n"
                "$0.00\n"
                "B\n"
                "C\n"
            ),
            (
                "transaction_date,description,amount\n"
                "2024-01-01,Example Merchant Name Description,1.99\n"
                "2024-01-02,Cashback,-100.00\n"
            ),
            id="extra-lines-among-rows",
        ),
    ],
)
def test_extract_transactions_e(
    transactions_body: str,
    expected_output_body: str,
):
    assert (
        extract_transactions_e(make_pages(transactions_body)).to_csv(index=False)
        == expected_output_body
    )


@pytest.mark.parametrize(
    "pages, expected_output_body",
    [
        pytest.param(
            [
                inspect.cleandoc("""
                    Statement period 
                    Dec 01, 2023 to Jan 01, 2024
                    Your statement summary
                """),
                inspect.cleandoc("""
                    Here's how you used your Credit Card
                    Reward 
                    Earned
                    Amount
                    Category
                    Description
                    Posted 
                    Date
                    Transaction 
                    Date
                    $0.00
                    $1.99
                    Example Merchant Name Description
                    02-Jan-2024
                    01-Jan-2024
                    New Balance – X
                    Footer
                """),
            ],
            (
                "transaction_date,description,amount\n"
                "2024-01-01,Example Merchant Name Description,1.99\n"
            ),
            id="linebreak-spaces-in-header",
        ),
        pytest.param(
            [
                inspect.cleandoc("""
                    Statement period 
                    Dec 01, 2023 to Jan 01, 2024
                    Your statement summary
                """),
                inspect.cleandoc("""
                    Here's how you used your Credit Card
                    Reward
                    Earned
                    Amount
                    Category
                    Description
                    Posted
                    Date
                    Transaction
                    Date
                    $0.00
                    $1.99
                    Example Merchant Name Description
                    02-Jan-2024
                    01-Jan-2024
                    New Balance \u2013 X
                    Footer
                """),
            ],
            (
                "transaction_date,description,amount\n"
                "2024-01-01,Example Merchant Name Description,1.99\n"
            ),
            id="en-dash-matching-regex",
        ),
        pytest.param(
            [
                inspect.cleandoc("""
                    Statement period 
                    Dec 01, 2023 to Jan 01, 2024 
                    Your statement summary
                """),
                inspect.cleandoc("""
                    Here's how you used your Credit Card
                    Reward
                    Earned
                    Amount
                    Category
                    Description
                    Posted
                    Date
                    Transaction
                    Date
                    $0.00
                    $1.99
                    Example Merchant Name Description
                    02-Jan-2024
                    01-Jan-2024
                    New Balance – X
                    Footer
                """),
            ],
            (
                "transaction_date,description,amount\n"
                "2024-01-01,Example Merchant Name Description,1.99\n"
            ),
            id="space-in-statement-date",
        ),
    ],
)
def test_extract_pages_e(
    pages: list[str],
    expected_output_body: str,
):
    assert extract_transactions_e(pages).to_csv(index=False) == expected_output_body


@pytest.mark.parametrize(
    "table_text, expected_exception_message",
    [
        pytest.param(
            inspect.cleandoc("""
                Reward
                Earned
                EXTRA_LINE
                Amount
                Category
                Description
                Posted
                Date
                Transaction
                Date
                $0.00
                $1.99
                Example Merchant Name Description
                02-Jan-2024
                01-Jan-2024
                \u2013
                $0.00
            """),
            "Unexpected header",
            id="invalid-header",
        ),
        pytest.param(
            inspect.cleandoc("""
                Reward
                Earned
                Amount
                Category
                Description
                Posted
                Date
                Transaction
                Date
                $0.00
                $1.99
                Example Merchant Name Description
                02-Jan-2024
                01-Jan-2024
                $0.00
                $0.00
            """),
            "Unexpected end of table",
            id="incomplete-table",
        ),
    ],
)
def test_parse_table_e_exceptions(
    table_text: str,
    expected_exception_message: str,
):
    with pytest.raises(ValueError, match=expected_exception_message):
        parse_table_e(table_text)
