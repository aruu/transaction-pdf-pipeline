from collections.abc import Callable

import pandas as pd

from txn_pipeline.extractors.extractor_a import extract_transactions_a
from txn_pipeline.extractors.extractor_b import extract_transactions_b
from txn_pipeline.extractors.extractor_c import extract_transactions_c
from txn_pipeline.extractors.extractor_d import extract_transactions_d
from txn_pipeline.extractors.extractor_e import extract_transactions_e

EXTRACTOR_REGISTRY: dict[str, Callable[[list[str]], pd.DataFrame]] = {
    "A": extract_transactions_a,
    "B": extract_transactions_b,
    "C": extract_transactions_c,
    "D": extract_transactions_d,
    "E": extract_transactions_e,
}
