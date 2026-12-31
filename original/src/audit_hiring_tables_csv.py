"""Compare seven hiring CSVs field-by-field to the original MySQL dump.

Uses quote-aware scanning rather than the exporter's row regular expression.
No raw record values are printed or saved.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path


COLUMNS = {
    "Application": ("cdate", "company_uuid", "job_uuid", "user_uuid", "application_uuid"),
    "Company": ("cdate", "mdate", "found_date", "employee_count", "view_count", "follow_count", "reference_count", "company_uuid"),
    "CompanyAddress": ("name", "company_uuid", "address"),
    "CompanyFund": ("fund_date", "round_type", "raised", "currency", "company_uuid"),
    "Job": ("cdate", "mdate", "job_field", "career_type_string", "start_date", "end_date", "allow_remote", "can_show_salary", "job_uuid", "company_uuid"),
    "JobAddress": ("name", "job_uuid", "address"),
    "JobBookmark": ("cdate", "job_uuid", "user_uuid"),
}
LIMIT = 16 * 1024 * 1024
INSERT = re.compile(rb"^INSERT INTO `([^`]+)` VALUES ")
ESCAPES = {ord("0"): b"\0", ord("b"): b"\b", ord("n"): b"\n", ord("r"): b"\r", ord("t"): b"\t", ord("Z"): b"\x1a"}


def split_unquoted(raw: bytes, separator: bytes) -> list[bytes]:
    pieces = []
    start = 0
    quoted = False
    escaped = False
    i = 0
    n = len(separator)
    while i < len(raw):
        byte = raw[i]
        if escaped:
            escaped = False
        elif quoted and byte == 92:
            escaped = True
        elif byte == 39:
            quoted = not quoted
        elif not quoted and raw[i:i + n] == separator:
            pieces.append(raw[start:i])
            start = i + n
            i += n - 1
        i += 1
    if quoted or escaped:
        raise ValueError("Unclosed SQL string or escape")
    pieces.append(raw[start:])
    return pieces


def sql_value(token: bytes) -> tuple[str, bool, bool]:
    if token == b"NULL":
        return r"\N", True, False
    if token[:1] == b"'" and token[-1:] == b"'" and len(token) >= 2:
        raw = token[1:-1]
        had_escape = b"\\" in raw
        if had_escape:
            out = bytearray()
            i = 0
            while i < len(raw):
                if raw[i] == 92:
                    if i + 1 == len(raw):
                        raise ValueError("Trailing SQL escape")
                    next_byte = raw[i + 1]
                    out.extend(ESCAPES.get(next_byte, bytes((next_byte,))))
                    i += 2
                else:
                    out.append(raw[i])
                    i += 1
            raw = bytes(out)
        decoded = raw.decode("utf-8", "strict")
        if decoded == r"\N":
            raise ValueError("Literal SQL string collides with NULL sentinel")
        return decoded, False, had_escape
    if re.fullmatch(rb"-?\d+", token):
        return token.decode("ascii"), False, False
    raise ValueError("Unexpected SQL literal")


def verify(source: Path, csv_dir: Path) -> dict:
    csv.field_size_limit(2**31 - 1)
    source_before = source.stat()
    csv_before = {name: (csv_dir / f"{name}.csv").stat() for name in COLUMNS}
    handles = {}
    try:
        for name in COLUMNS:
            handles[name] = (csv_dir / f"{name}.csv").open("r", encoding="utf-8", newline="")
        readers = {name: csv.reader(handles[name]) for name in COLUMNS}
        for name in COLUMNS:
            if tuple(next(readers[name], ())) != COLUMNS[name]:
                raise ValueError(f"{name}: wrong CSV header")
        counts = {name: 0 for name in COLUMNS}
        inserts = {name: 0 for name in COLUMNS}
        nulls = {name: [0] * len(columns) for name, columns in COLUMNS.items()}
        empty_strings = {name: [0] * len(columns) for name, columns in COLUMNS.items()}
        escaped_strings = {name: 0 for name in COLUMNS}
        with source.open("rb", buffering=4 * 1024 * 1024) as stream:
            while True:
                line = stream.readline(LIMIT)
                if not line:
                    break
                if not line.startswith(b"INSERT INTO `"):
                    while line and not line.endswith(b"\n"):
                        line = stream.readline(LIMIT)
                    continue
                match = INSERT.match(line)
                if not match:
                    raise ValueError("Malformed INSERT prefix")
                name = match.group(1).decode("utf-8", "strict")
                if name not in COLUMNS:
                    while line and not line.endswith(b"\n"):
                        line = stream.readline(LIMIT)
                    continue
                if not line.endswith(b"\n"):
                    raise ValueError(f"{name}: INSERT exceeds bounded line limit")
                inserts[name] += 1
                payload = line[match.end():].rstrip(b"\r\n")
                if not (payload.startswith(b"(") and payload.endswith(b");")):
                    raise ValueError(f"{name}: invalid INSERT shape")
                chunks = split_unquoted(payload[1:-2], b"),(")
                for chunk in chunks:
                    tokens = split_unquoted(chunk, b",")
                    if len(tokens) != len(COLUMNS[name]):
                        raise ValueError(f"{name}: wrong SQL column count at row {counts[name] + 1}")
                    expected = []
                    for i, token in enumerate(tokens):
                        val, is_null, is_escaped = sql_value(token)
                        expected.append(val)
                        nulls[name][i] += is_null
                        empty_strings[name][i] += val == "" and not is_null
                        escaped_strings[name] += is_escaped
                    actual = next(readers[name], None)
                    counts[name] += 1
                    if actual is None:
                        raise ValueError(f"{name}: CSV ends at SQL row {counts[name]}")
                    if len(actual) != len(expected):
                        raise ValueError(f"{name}: wrong CSV column count at row {counts[name]}")
                    if actual != expected:
                        bad = [COLUMNS[name][i] for i in range(len(expected)) if actual[i] != expected[i]]
                        raise ValueError(f"{name}: value mismatch at row {counts[name]}, columns {bad}")
        for name in COLUMNS:
            if next(readers[name], None) is not None:
                raise ValueError(f"{name}: CSV has extra rows")
        source_after = source.stat()
        if (source_before.st_size, source_before.st_mtime_ns) != (source_after.st_size, source_after.st_mtime_ns):
            raise RuntimeError("Source changed during verification")
        for name in COLUMNS:
            after = (csv_dir / f"{name}.csv").stat()
            before = csv_before[name]
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise RuntimeError(f"{name}: CSV changed during verification")
    finally:
        for handle in handles.values():
            handle.close()
    return {"result": "all_fields_match", "source_bytes": source_before.st_size,
            "tables": {name: {"rows_compared": counts[name], "insert_statements": inserts[name],
                              "csv_bytes": csv_before[name].st_size,
                              "nulls_by_column": dict(zip(COLUMNS[name], nulls[name])),
                              "empty_strings_by_column": dict(zip(COLUMNS[name], empty_strings[name])),
                              "escaped_strings": escaped_strings[name]}
                       for name in COLUMNS}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("csv_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.source, args.csv_dir), ensure_ascii=False, indent=2), flush=True)
