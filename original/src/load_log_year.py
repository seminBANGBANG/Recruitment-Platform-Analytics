"""Read one complete hiring-log year from the shared ZIP into a DataFrame.

The caller supplies their own ZIP path. Years remain separate; no concatenation.
Requires pandas and pyarrow in the selected Python environment.
"""

from __future__ import annotations

import argparse
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import pyarrow.parquet as pq


EXPECTED_ROWS = {2022: 10_052_895, 2023: 7_187_383}
COLUMNS = ("user_uuid", "URL", "timestamp", "date", "response_code", "method")


def load_log_year(zip_path: str | Path, year: int) -> pd.DataFrame:
    """Load every row and column of one year; return one pandas DataFrame."""
    if year not in EXPECTED_ROWS:
        raise ValueError("year must be 2022 or 2023")
    zip_path = Path(zip_path).expanduser()
    member_name = f"log_{year}.parquet"
    with ZipFile(zip_path) as archive:
        with archive.open(member_name) as member:
            table = pq.read_table(BytesIO(member.read()))
    if tuple(table.column_names) != COLUMNS or table.num_rows != EXPECTED_ROWS[year]:
        raise ValueError(f"Unexpected schema or row count in {member_name}")
    return table.to_pandas(types_mapper=pd.ArrowDtype)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip_path", type=Path, help="Path to the shared ZIP on this computer")
    parser.add_argument("year", type=int, choices=tuple(EXPECTED_ROWS))
    args = parser.parse_args()
    frame = load_log_year(args.zip_path, args.year)
    print(f"log_{args.year}: {frame.shape[0]:,} rows, {frame.shape[1]} columns")
