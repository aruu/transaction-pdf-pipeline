"""Run all transaction pipeline steps in order."""

import logging

from txn_pipeline.extract import extract
from txn_pipeline.ingest import ingest
from txn_pipeline.transform import transform


def main() -> None:
    """Run the ingest, extract, and transform steps."""
    logging.basicConfig(level=logging.INFO)
    ingest()
    extract()
    transform()


if __name__ == "__main__":
    main()
