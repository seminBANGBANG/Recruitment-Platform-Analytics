"""Stream the two hiring log tables from a trusted-path MySQL dump into CSV.

The SQL text is parsed as data and is never executed. Only the known mysqldump
INSERT form is accepted. Outputs are created atomically in data/processed/.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path


TABLES = ("log_2022", "log_2023")
COLUMNS = ("user_uuid", "URL", "timestamp", "date", "response_code", "method")
EXPECTED_ROWS = {"log_2022": 10_052_895, "log_2023": 7_187_383}
INSERT_RE = re.compile(rb"^INSERT INTO `([^`]+)` VALUES ")
ESCAPE_RE = re.compile(rb"\\(.)", re.DOTALL)
ESCAPES = {ord("0"): b"\0", ord("b"): b"\b", ord("n"): b"\n", ord("r"): b"\r", ord("t"): b"\t", ord("Z"): b"\x1a"}
MAX_LINE_BYTES = 16 * 1024 * 1024


def unescape_mysql(raw: bytes) -> bytes:
    return ESCAPE_RE.sub(lambda m: ESCAPES.get(m.group(1)[0], m.group(1)), raw)


def split_quoted(raw: bytes, separator: bytes) -> list[bytes]:
    """Split on a separator outside MySQL single-quoted string literals."""
    output = []
    start = 0
    quoted = False
    escaped = False
    i = 0
    size = len(separator)
    while i < len(raw):
        byte = raw[i]
        if escaped:
            escaped = False
        elif quoted and byte == 92:
            escaped = True
        elif byte == 39:
            quoted = not quoted
        elif not quoted and raw[i:i + size] == separator:
            output.append(raw[start:i])
            start = i + size
            i += size - 1
        i += 1
    if quoted:
        raise ValueError("Unclosed SQL string literal")
    output.append(raw[start:])
    return output


def validate_fields(parts: list[bytes]) -> bool:
    if len(parts) != len(COLUMNS):
        return False
    return all(p == b"NULL" or (len(p) >= 2 and p[0] == p[-1] == 39) for p in parts)


def parse_rows(payload: bytes):
    if not (payload.startswith(b"(") and payload.endswith(b");")):
        raise ValueError("Unexpected INSERT shape")
    body = payload[1:-2]
    chunks = body.split(b"),(")
    parsed = [chunk.split(b",") for chunk in chunks]
    if not all(validate_fields(parts) for parts in parsed):
        chunks = split_quoted(body, b"),(")
        parsed = [split_quoted(chunk, b",") for chunk in chunks]
        if not all(validate_fields(parts) for parts in parsed):
            raise ValueError("Cannot parse six log fields in INSERT")
    for parts in parsed:
        row = []
        nulls = []
        for part in parts:
            if part == b"NULL":
                row.append(r"\N")
                nulls.append(True)
            else:
                decoded = unescape_mysql(part[1:-1]).decode("utf-8", "strict")
                if decoded == r"\N":
                    raise ValueError("Literal \\N collides with NULL sentinel")
                row.append(decoded)
                nulls.append(False)
        yield row, nulls


def export(source: Path, destination: Path) -> dict:
    if not source.is_file():
        raise FileNotFoundError(source)
    before = source.stat()
    destination.mkdir(parents=True, exist_ok=True)
    paths = {name: destination / f"{name}.csv" for name in TABLES}
    parts = {name: destination / f"{name}.csv.part" for name in TABLES}
    for path in (*paths.values(), *parts.values()):
        if path.exists():
            raise FileExistsError(path)
    counts = {name: 0 for name in TABLES}
    null_counts = {name: [0] * len(COLUMNS) for name in TABLES}
    handles = {}
    try:
        for name in TABLES:
            handle = parts[name].open("w", encoding="utf-8", newline="", buffering=4 * 1024 * 1024)
            handles[name] = handle
            csv.writer(handle, lineterminator="\n").writerow(COLUMNS)
        writers = {name: csv.writer(handles[name], lineterminator="\n") for name in TABLES}
        with source.open("rb", buffering=4 * 1024 * 1024) as stream:
            while True:
                line = stream.readline(MAX_LINE_BYTES)
                if not line:
                    break
                if not line.startswith(b"INSERT INTO `log_20"):
                    # Other tables may also have extended INSERTs. Skip them
                    # without retaining an unbounded line in memory.
                    while line and not line.endswith(b"\n"):
                        line = stream.readline(MAX_LINE_BYTES)
                    continue
                if not line.endswith(b"\n"):
                    raise ValueError("Log INSERT exceeds the bounded 16 MiB line limit")
                match = INSERT_RE.match(line)
                if not match:
                    raise ValueError("Malformed log INSERT prefix")
                name = match.group(1).decode("ascii")
                if name not in TABLES:
                    continue
                payload = line[match.end():].rstrip(b"\r\n")
                for row, is_null in parse_rows(payload):
                    writers[name].writerow(row)
                    counts[name] += 1
                    for i, flag in enumerate(is_null):
                        null_counts[name][i] += flag
        after = source.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise RuntimeError("Source changed during export")
        for name in TABLES:
            if counts[name] != EXPECTED_ROWS[name]:
                raise RuntimeError(f"{name}: expected {EXPECTED_ROWS[name]} rows, got {counts[name]}")
        for handle in handles.values():
            handle.close()
        handles.clear()
        for name in TABLES:
            parts[name].rename(paths[name])
    except BaseException:
        for handle in handles.values():
            handle.close()
        for path in parts.values():
            path.unlink(missing_ok=True)
        raise
    result = {
        "source_bytes": before.st_size,
        "source_mtime_ns": before.st_mtime_ns,
        "encoding": "UTF-8",
        "sql_null": r"\N",
        "columns": COLUMNS,
        "tables": {name: {"rows": counts[name], "csv_bytes": paths[name].stat().st_size,
                          "sql_null_counts": dict(zip(COLUMNS, null_counts[name]))} for name in TABLES},
    }
    (destination / "log_csv_manifest.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(json.dumps(export(args.source, args.destination), ensure_ascii=False, indent=2), flush=True)
