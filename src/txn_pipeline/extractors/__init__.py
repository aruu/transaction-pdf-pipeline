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
    "a": extractor_a.extract_transactions,
    "b": extractor_b.extract_transactions,
    "c": extractor_c.extract_transactions,
    "d": extractor_d.extract_transactions,
    "e": extractor_e.extract_transactions,
    "ws": extractor_ws.extract_transactions,
}
