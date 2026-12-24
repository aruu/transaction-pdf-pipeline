import inspect

import pytest

from txn_pipeline.extractors.extractor_b import (
    extract_transactions_b,
    parse_table_b,
)


def make_pages(
    statement_date: str,
    payments_body: str,
    returns_body: str,
    purchases_body: str,
) -> list[str]:
    pages = [
        inspect.cleandoc("""
            Statement date: {statement_date} 
            Your account summary
        """).format(statement_date=statement_date)
    ]
    transactions = ["Details of your account summary"]
    if payments_body:
        transactions.append(
            inspect.cleandoc("""
            Payments received - MMM X to MMM X, YYYY
            TRANSACTION
            DATE
            POSTING 
            DATE
            TRANSACTION DESCRIPTION
            AMOUNT ($)
            {payments_body}
            Total payments received
            -$100.00
        """).format(payments_body=payments_body)
        )
    if returns_body:
        transactions.append(
            inspect.cleandoc("""
            Returns and other credits
            TRANSACTION
            DATE
            POSTING 
            DATE
            TRANSACTION DESCRIPTION
            AMOUNT ($)
            {returns_body}
            Total returns and credits
            -$100.00
        """).format(returns_body=returns_body)
        )
    if purchases_body:
        transactions.append(
            inspect.cleandoc("""
            Purchases
            TRANSACTION
            DATE
            POSTING 
            DATE
            TRANSACTION DESCRIPTION
            AMOUNT ($)
            Purchases - Card #0000 00XX XXXX 0000
            {purchases_body}
             Total purchases for 0000 00XX XXXX 0000
            $100.00
             Total purchases
            $100.00
        """).format(purchases_body=purchases_body)
        )
    pages.append("\n".join(transactions))
    return pages


@pytest.mark.parametrize(
    "statement_date, payments_body, returns_body, purchases_body, expected_output",
    [
        pytest.param(
            "January 15, 2024",
            "Jan 02\nJan 03\nCashback\n-100.00",
            "",
            "Jan 01\nJan 02\nExample Merchant Name Description\n1.99",
            (
                "transaction_date,description,amount\n"
                "2024-01-02,Cashback,-100.00\n"
                "2024-01-01,Example Merchant Name Description,1.99\n"
            ),
            id="payments-and-purchases",
        ),
        pytest.param(
            "January 15, 2024",
            "Jan 02\nJan 03\nCashback\n-100.00",
            "Jan 10\nJan 11\nReturned Item\n-25.00",
            "Jan 01\nJan 02\nExample Merchant Name Description\n1.99",
            (
                "transaction_date,description,amount\n"
                "2024-01-02,Cashback,-100.00\n"
                "2024-01-10,Returned Item,-25.00\n"
                "2024-01-01,Example Merchant Name Description,1.99\n"
            ),
            id="payments-returns-and-purchases",
        ),
        pytest.param(
            "January 15, 2024",
            "Jan 02\nJan 03\nCashback\n-100.00",
            "",
            "",
            "transaction_date,description,amount\n2024-01-02,Cashback,-100.00\n",
            id="payments-only",
        ),
        pytest.param(
            "January 15, 2024",
            "",
            "",
            "Jan 01\nJan 02\nExample Merchant Name Description\n1.99",
            (
                "transaction_date,description,amount\n"
                "2024-01-01,Example Merchant Name Description,1.99\n"
            ),
            id="purchases-only",
        ),
        pytest.param(
            "January 15, 2024",
            "",
            "Jan 10\nJan 11\nReturned Item\n-25.00",
            "",
            "transaction_date,description,amount\n2024-01-10,Returned Item,-25.00\n",
            id="returns-only",
        ),
        pytest.param(
            "January 15, 2024",
            "Jan 02\nJan 03\nCashback\n-1,000.00",
            "",
            "Jan 01\nJan 02\nExample Merchant Name Description\n1,000.99",
            (
                "transaction_date,description,amount\n"
                "2024-01-02,Cashback,-1000.00\n"
                "2024-01-01,Example Merchant Name Description,1000.99\n"
            ),
            id="commas-in-amount",
        ),
        pytest.param(
            "January 15, 2024",
            "Jan 02\nJan 03 Cashback\n-1,000.00",
            "",
            "Jan 01\nJan 02 Example Merchant Name Description\n1,000.99",
            (
                "transaction_date,description,amount\n"
                "2024-01-02,Cashback,-1000.00\n"
                "2024-01-01,Example Merchant Name Description,1000.99\n"
            ),
            id="inline-description",
        ),
        pytest.param(
            "January 15, 2024",
            "Jan 02\nJan 03\nCashback\n-1,000.00",
            "",
            "Jan 01\nJan 02\nExample Merchant \nName Description\n1,000.99",
            (
                "transaction_date,description,amount\n"
                "2024-01-02,Cashback,-1000.00\n"
                "2024-01-01,Example Merchant Name Description,1000.99\n"
            ),
            id="multiline-description",
        ),
    ],
)
def test_extract_transactions_b(
    statement_date: str,
    payments_body: str,
    returns_body: str,
    purchases_body: str,
    expected_output: str,
):
    assert (
        extract_transactions_b(
            make_pages(
                statement_date,
                payments_body,
                returns_body,
                purchases_body,
            )
        ).to_csv(index=False)
        == expected_output
    )


@pytest.mark.parametrize(
    "table_text, expected_exception_message",
    [
        pytest.param(
            inspect.cleandoc("""
                Payments received - MMM X to MMM X, YYYY
                TRANSACTION
                DATE
                POSTING 
                EXTRA_LINE
                DATE
                TRANSACTION DESCRIPTION
                AMOUNT ($)
                Jan 02
                Jan 03
                Cashback
                -100.00
            """),
            "Unexpected header",
            id="invalid-header",
        ),
        pytest.param(
            inspect.cleandoc("""
                TRANSACTION
                DATE
                POSTING 
                EXTRA_LINE
                DATE
                TRANSACTION DESCRIPTION
                AMOUNT ($)
                Jan 02
                Jan 03
                Cashback
                -100.00
            """),
            "Unexpected header",
            id="invalid-header-missing-first-line",
        ),
        pytest.param(
            inspect.cleandoc("""
                Purchases
                TRANSACTION
                DATE
                POSTING 
                DATE
                TRANSACTION DESCRIPTION
                AMOUNT ($)
                Jan 02
                Jan 03
                Cashback
                -100.00
            """),
            "Unexpected header",
            id="invalid-header-purchases",
        ),
        pytest.param(
            inspect.cleandoc("""
                Payments received - MMM X to MMM X, YYYY
                TRANSACTION
                DATE
                POSTING 
                DATE
                TRANSACTION DESCRIPTION
                AMOUNT ($)
                Jan 02
                Jan 03
            """),
            "Unexpected end of table",
            id="incomplete-table",
        ),
    ],
)
def test_parse_table_b_exceptions(
    table_text: str,
    expected_exception_message: str,
):
    with pytest.raises(ValueError, match=expected_exception_message):
        parse_table_b(table_text)
