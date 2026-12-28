import pandas as pd

from txn_pipeline.transform import categorize


def test_categorize_uses_full_pattern_match_and_preserves_mapping_order():
    transactions = pd.DataFrame(
        {
            "description": ["TAX", "TAXES", "PRETAX", "Market", None],
        }
    )
    category_mapping = pd.DataFrame(
        {
            "description_pattern": [r"TAX(?:ES)?", "Market"],
            "category": ["Taxes", "Groceries"],
        }
    )

    categorized = categorize(transactions, category_mapping)

    assert categorized["category"].tolist() == [
        "Taxes",
        "Taxes",
        "Uncategorized",
        "Groceries",
        "Uncategorized",
    ]
