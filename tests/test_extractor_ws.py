import inspect

import pytest

from txn_pipeline.extractors.extractor_ws import extract_transactions, parse_table


def make_pages(transactions_body: str) -> list[str]:
    return [
        inspect.cleandoc("""
            Statement date
            January 01, 2024
            Account summary
        """),
        inspect.cleandoc("""
            Activity
            TRANS. DATE
            POSTED DATE
            TYPE
            DETAILS
            AMOUNT ($CAD)
            {transactions_body}
            Wealthsimple Payments Inc.
        """).format(transactions_body=transactions_body),
    ]


@pytest.mark.parametrize(
    "transactions_body, expected_output_body",
    [
        pytest.param(
            ("Jan 01\nJan 02\nPurchase\nExample Merchant Name Description\n$1.99"),
            (
                "transaction_date,description,amount\n"
                "2024-01-01,Example Merchant Name Description,1.99\n"
            ),
            id="single-transaction",
        ),
        pytest.param(
            (
                "Jan 01\n"
                "Jan 02\n"
                "Purchase\n"
                "Example Merchant Name Description\n"
                "$1.99\n"
                "Jan 02\n"
                "Jan 04\n"
                "Payment\n"
                "Cashback\n"
                "\u2013$100.00"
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
                "Jan 01\n"
                "Jan 02\n"
                "Purchase\n"
                "Example Merchant Name Description\n"
                "$1.99\n"
                "Jan 02\n"
                "Jan 04\n"
                "Payment\n"
                "Cashback\n"
                "–$100.00"
            ),
            (
                "transaction_date,description,amount\n"
                "2024-01-01,Example Merchant Name Description,1.99\n"
                "2024-01-02,Cashback,-100.00\n"
            ),
            id="unicode-negative-symbol",
        ),
    ],
)
def test_extract_transactions(
    transactions_body: str,
    expected_output_body: str,
):
    assert (
        extract_transactions(make_pages(transactions_body)).to_csv(index=False)
        == expected_output_body
    )


@pytest.mark.parametrize(
    "table_text, expected_exception_message",
    [
        pytest.param(
            inspect.cleandoc("""
                Activity
                TRANS. DATE
                POSTED DATE
                TYPE
                EXTRA_LINE
                DETAILS
                AMOUNT ($CAD)
                Jan 01
                Jan 02
                Purchase
                Example Merchant Name Description
                $1.99
                Wealthsimple Payments Inc.
            """),
            "Unexpected header",
            id="invalid-header",
        ),
        pytest.param(
            inspect.cleandoc("""
                Activity
                TRANS. DATE
                POSTED DATE
                TYPE
                DETAILS
                AMOUNT ($CAD)
                Jan 01
                Jan 02
                Purchase
                Wealthsimple Payments Inc.
            """),
            "Unexpected end of table",
            id="incomplete-table",
        ),
    ],
)
def test_parse_table_exceptions(
    table_text: str,
    expected_exception_message: str,
):
    with pytest.raises(ValueError, match=expected_exception_message):
        parse_table(table_text)
