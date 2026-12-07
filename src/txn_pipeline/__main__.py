"""Run all transaction pipeline steps in order."""

from txn_pipeline.extract import extract
from txn_pipeline.ingest import ingest
from txn_pipeline.transform import transform


def main() -> None:
    """Run the ingest, extract, and transform steps."""
    ingest()
    extract()
    transform()


if __name__ == "__main__":
    main()
