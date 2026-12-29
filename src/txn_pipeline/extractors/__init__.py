from collections.abc import Callable

import pandas as pd

from txn_pipeline.extractors import (
    extractor_a,
    extractor_b,
    extractor_c,
    extractor_d,
    extractor_e,
    extractor_ws,
)

EXTRACTOR_REGISTRY: dict[str, Callable[[list[str]], pd.DataFrame]] = {
    "A": extractor_a.extract_transactions_a,
    "B": extractor_b.extract_transactions_b,
    "C": extractor_c.extract_transactions_c,
    "D": extractor_d.extract_transactions_d,
    "E": extractor_e.extract_transactions_e,
    "ws": extractor_ws.extract_transactions,
}
