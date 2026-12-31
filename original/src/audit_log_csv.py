"""Independently compare every exported log CSV field with the MySQL dump.

This parser uses a full-row regular expression and checks all intervening SQL
delimiters. It does not import or execute the CSV exporter or SQL statements.
No source values are printed or persisted.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path


NAMES = ("log_2022", "log_2023")
HEADER = ["user_uuid", "URL", "timestamp", "date", "response_code", "method"]
ATOM = rb"(?:NULL|'(?:\\.|[^'\\])*')"
ROW = re.compile(rb"\(" + b",".join([b"(" + ATOM + b")"] * 6) + rb"\)")
INSERT = re.compile(rb"^INSERT INTO `([^`]+)` VALUES ")
ESCAPE_MAP = {ord("0"): b"\0", ord("b"): b"\b", ord("n"): b"\n", ord("r"): b"\r", ord("t"): b"\t", ord("Z"): b"\x1a"}
LIMIT = 16 * 1024 * 1024


def decode_sql(token: bytes) -> tuple[str, bool, bool]:
    if token == b"NULL":
        return r"\N", True, False
    if len(token) < 2 or token[:1] != b"'" or token[-1:] != b"'":
        raise ValueError("Unexpected SQL atom")
    data = token[1:-1]
    escaped = b"\\" in data
    if escaped:
        pieces = []
        start = 0
        while (position := data.find(b"\\", start)) >= 0:
            pieces.append(data[start:position])
            if position + 1 >= len(data):
                raise ValueError("Trailing SQL escape")
            next_byte = data[position + 1]
            pieces.append(ESCAPE_MAP.get(next_byte, bytes((next_byte,))))
            start = position + 2
        pieces.append(data[start:])
        data = b"".join(pieces)
    result = data.decode("utf-8", "strict")
    if result == r"\N":
        raise ValueError("Literal value collides with SQL NULL sentinel")
    return result, False, escaped


def inspect(source: Path, csv_dir: Path) -> dict:
    csv.field_size_limit(2**31 - 1)
    source_before = source.stat()
    csv_before = {name: (csv_dir / f"{name}.csv").stat() for name in NAMES}
    handles = {}
    try:
        for name in NAMES:
            handle = (csv_dir / f"{name}.csv").open("r", encoding="utf-8", newline="")
            handles[name] = handle
        readers = {name: csv.reader(handles[name]) for name in NAMES}
        for name in NAMES:
            if next(readers[name], None) != HEADER:
                raise ValueError(f"{name}: CSV header mismatch")
        counts = {name: 0 for name in NAMES}
        nulls = {name: [0] * 6 for name in NAMES}
        empty_strings = {name: [0] * 6 for name in NAMES}
        escaped_strings = {name: 0 for name in NAMES}
        insert_counts = {name: 0 for name in NAMES}
        with source.open("rb", buffering=4 * 1024 * 1024) as stream:
            while True:
                line = stream.readline(LIMIT)
                if not line:
                    break
                if not line.startswith(b"INSERT INTO `log_20"):
                    while line and not line.endswith(b"\n"):
                        line = stream.readline(LIMIT)
                    continue
                if not line.endswith(b"\n"):
                    raise ValueError("Log INSERT exceeds 16 MiB")
                match = INSERT.match(line)
                if not match:
                    raise ValueError("Malformed log INSERT")
                name = match.group(1).decode("ascii")
                if name not in NAMES:
                    continue
                insert_counts[name] += 1
                body = line[match.end():].rstrip(b"\r\n")
                offset = 0
                rows_in_insert = 0
                for row_match in ROW.finditer(body):
                    gap = body[offset:row_match.start()]
                    if gap != (b"" if rows_in_insert == 0 else b","):
                        raise ValueError(f"{name}: invalid SQL delimiter near data row {counts[name] + 1}")
                    offset = row_match.end()
                    rows_in_insert += 1
                    expected = []
                    for column in range(6):
                        value, is_null, is_escaped = decode_sql(row_match.group(column + 1))
                        expected.append(value)
                        nulls[name][column] += is_null
                        empty_strings[name][column] += value == "" and not is_null
                        escaped_strings[name] += is_escaped
                    actual = next(readers[name], None)
                    counts[name] += 1
                    if actual is None:
                        raise ValueError(f"{name}: CSV ends before source row {counts[name]}")
                    if len(actual) != 6:
                        raise ValueError(f"{name}: CSV row {counts[name]} has {len(actual)} columns")
                    if actual != expected:
                        columns = [HEADER[i] for i in range(6) if actual[i] != expected[i]]
                        raise ValueError(f"{name}: value mismatch at row {counts[name]}, columns {columns}")
                if rows_in_insert == 0 or body[offset:] != b";":
                    raise ValueError(f"{name}: incomplete SQL INSERT near data row {counts[name]}")
        for name in NAMES:
            if next(readers[name], None) is not None:
                raise ValueError(f"{name}: CSV contains rows beyond SQL source")
        source_after = source.stat()
        if (source_before.st_size, source_before.st_mtime_ns) != (source_after.st_size, source_after.st_mtime_ns):
            raise RuntimeError("Source changed during verification")
        for name in NAMES:
            after = (csv_dir / f"{name}.csv").stat()
            before = csv_before[name]
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise RuntimeError(f"{name}: CSV changed during verification")
    finally:
        for handle in handles.values():
            handle.close()
    return {"result": "all_fields_match", "source_bytes": source_before.st_size,
            "tables": {name: {"rows_compared": counts[name], "insert_statements": insert_counts[name],
                              "nulls_by_column": dict(zip(HEADER, nulls[name])),
                              "empty_strings_by_column": dict(zip(HEADER, empty_strings[name])),
                              "escaped_strings": escaped_strings[name],
                              "csv_bytes": csv_before[name].st_size}
                       for name in NAMES}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("csv_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.source, args.csv_dir), ensure_ascii=False, indent=2), flush=True)
