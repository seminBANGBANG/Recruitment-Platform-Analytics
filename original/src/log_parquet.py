"""Convert and verify the two hiring log CSVs without loading them in full.

All six fields remain strings; the CSV sentinel \\N alone becomes a Parquet null.
The original CSVs are read only. Outputs are written atomically and never replace
an existing Parquet file.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path


COLUMNS = ("user_uuid", "URL", "timestamp", "date", "response_code", "method")
EXPECTED_ROWS = {"log_2022": 10_052_895, "log_2023": 7_187_383}
DEFAULT_BATCH_ROWS = 25_000


def require_arrow():
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError:
        local_deps = Path(__file__).resolve().parents[1] / "work" / "pydeps"
        if not local_deps.is_dir():
            raise RuntimeError("Install pyarrow in this Python environment first") from None
        sys.path.insert(0, str(local_deps))
        try:
            import pyarrow as pa
            import pyarrow.parquet as pq
        except ImportError as exc:
            raise RuntimeError("Local pyarrow is incompatible with this Python; install pyarrow for this interpreter") from exc
    return pa, pq


def row_batches(reader: csv.reader, size: int):
    rows = []
    for row in reader:
        if len(row) != len(COLUMNS):
            raise ValueError(f"CSV row has {len(row)} fields; expected {len(COLUMNS)}")
        rows.append(tuple(None if value == r"\N" else value for value in row))
        if len(rows) == size:
            yield rows
            rows = []
    if rows:
        yield rows


@contextmanager
def csv_reader(path: Path):
    csv.field_size_limit(2**31 - 1)
    handle = path.open("r", encoding="utf-8", newline="")
    try:
        reader = csv.reader(handle)
        if tuple(next(reader, ())) != COLUMNS:
            raise ValueError(f"Unexpected header in {path.name}")
        yield reader
    finally:
        handle.close()


def convert_one(csv_path: Path, parquet_path: Path, expected: int | None, batch_rows: int) -> dict:
    pa, pq = require_arrow()
    if parquet_path.exists():
        raise FileExistsError(parquet_path)
    if not pa.Codec.is_available("zstd"):
        raise RuntimeError("This PyArrow build has no Zstandard codec")
    source_before = csv_path.stat()
    schema = pa.schema([(name, pa.string()) for name in COLUMNS])
    temp = parquet_path.with_name(parquet_path.name + ".part")
    if temp.exists():
        raise FileExistsError(temp)
    total = 0
    nulls = [0] * len(COLUMNS)
    writer = None
    try:
        with csv_reader(csv_path) as reader:
            writer = pq.ParquetWriter(
                temp, schema, compression="zstd", compression_level=3,
                use_dictionary=["user_uuid", "response_code", "method"],
                write_statistics=True,
            )
            for rows in row_batches(reader, batch_rows):
                columns = list(zip(*rows))
                for i, column in enumerate(columns):
                    nulls[i] += column.count(None)
                batch = pa.record_batch(
                    [pa.array(column, type=pa.string()) for column in columns],
                    schema=schema,
                )
                writer.write_batch(batch, row_group_size=batch_rows)
                total += len(rows)
        writer.close()
        writer = None
        if expected is not None and total != expected:
            raise ValueError(f"{csv_path.name}: {total} rows, expected {expected}")
        source_after = csv_path.stat()
        if (source_before.st_size, source_before.st_mtime_ns) != (source_after.st_size, source_after.st_mtime_ns):
            raise RuntimeError(f"Source CSV changed during conversion: {csv_path.name}")
        metadata = pq.read_metadata(temp)
        if metadata.num_rows != total or metadata.num_columns != len(COLUMNS):
            raise RuntimeError(f"Parquet metadata mismatch: {parquet_path.name}")
        os.replace(temp, parquet_path)
    finally:
        if writer is not None:
            writer.close()
        if temp.exists():
            temp.unlink()
    return {
        "rows": total,
        "csv_bytes": source_before.st_size,
        "parquet_bytes": parquet_path.stat().st_size,
        "nulls": dict(zip(COLUMNS, nulls)),
        "row_groups": metadata.num_row_groups,
    }


def verify_one(csv_path: Path, parquet_path: Path, expected: int | None, batch_rows: int) -> dict:
    _, pq = require_arrow()
    csv_before = csv_path.stat()
    parquet_before = parquet_path.stat()
    parquet = pq.ParquetFile(parquet_path)
    if tuple(parquet.schema_arrow.names) != COLUMNS:
        raise ValueError(f"Unexpected Parquet schema: {parquet_path.name}")
    if expected is not None and parquet.metadata.num_rows != expected:
        raise ValueError(f"Unexpected Parquet row count: {parquet_path.name}")
    total = 0
    nulls = [0] * len(COLUMNS)
    with csv_reader(csv_path) as reader:
        for batch in parquet.iter_batches(batch_size=batch_rows, columns=COLUMNS):
            columns = [column.to_pylist() for column in batch.columns]
            for values in zip(*columns):
                actual = next(reader, None)
                total += 1
                if actual is None or len(actual) != len(COLUMNS):
                    raise ValueError(f"CSV ended early or has wrong width near row {total}")
                for i, (csv_value, parquet_value) in enumerate(zip(actual, values)):
                    expected_value = None if csv_value == r"\N" else csv_value
                    if expected_value != parquet_value:
                        raise ValueError(f"Value differs at row {total}, column {COLUMNS[i]}")
                    nulls[i] += parquet_value is None
        if next(reader, None) is not None:
            raise ValueError("CSV has more rows than Parquet")
    csv_after = csv_path.stat()
    parquet_after = parquet_path.stat()
    for label, before, after in (
        ("CSV", csv_before, csv_after), ("Parquet", parquet_before, parquet_after)
    ):
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise RuntimeError(f"{label} changed during verification")
    if expected is not None and total != expected:
        raise ValueError(f"Compared {total} rows, expected {expected}")
    return {"compared_rows": total, "compared_fields": total * len(COLUMNS), "mismatches": 0,
            "nulls": dict(zip(COLUMNS, nulls))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("convert", "verify"))
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--batch-rows", type=int, default=DEFAULT_BATCH_ROWS)
    parser.add_argument("--tables", nargs="+", choices=tuple(EXPECTED_ROWS), default=list(EXPECTED_ROWS))
    args = parser.parse_args()
    if not 1 <= args.batch_rows <= 100_000:
        parser.error("--batch-rows must be from 1 to 100000")
    processed = args.root / "data" / "processed"
    result = {}
    for name in args.tables:
        csv_path = processed / f"{name}.csv"
        parquet_path = processed / f"{name}.parquet"
        action = convert_one if args.mode == "convert" else verify_one
        result[name] = action(csv_path, parquet_path, EXPECTED_ROWS[name], args.batch_rows)
        print(json.dumps({name: result[name]}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
