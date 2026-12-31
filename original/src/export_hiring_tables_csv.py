"""Export the seven non-log hiring tables from a MySQL dump to separate CSVs.

The SQL is parsed as data, never executed. Existing files are never overwritten.
Only bounded INSERT lines are held in memory; completed files are published
after all source rows, schema, and expected counts pass validation.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path


SCHEMA = {
    "Application": ("cdate", "company_uuid", "job_uuid", "user_uuid", "application_uuid"),
    "Company": ("cdate", "mdate", "found_date", "employee_count", "view_count", "follow_count", "reference_count", "company_uuid"),
    "CompanyAddress": ("name", "company_uuid", "address"),
    "CompanyFund": ("fund_date", "round_type", "raised", "currency", "company_uuid"),
    "Job": ("cdate", "mdate", "job_field", "career_type_string", "start_date", "end_date", "allow_remote", "can_show_salary", "job_uuid", "company_uuid"),
    "JobAddress": ("name", "job_uuid", "address"),
    "JobBookmark": ("cdate", "job_uuid", "user_uuid"),
}
EXPECTED = {"Application": 340_730, "Company": 41_659, "CompanyAddress": 17_301,
            "CompanyFund": 9_182, "Job": 144_247, "JobAddress": 4_997,
            "JobBookmark": 413_866}
LIMIT = 16 * 1024 * 1024
ATOM = rb"(?:NULL|'(?:\\.|[^'\\])*'|-?\d+)"
ROWS = {name: re.compile(rb"\(" + b",".join([b"(" + ATOM + b")"] * len(columns)) + rb"\)")
        for name, columns in SCHEMA.items()}
CREATE = re.compile(rb"^CREATE TABLE `([^`]+)` \(")
COLUMN = re.compile(rb"^  `([^`]+)` ")
INSERT = re.compile(rb"^INSERT INTO `([^`]+)` VALUES ")
ESCAPE = re.compile(rb"\\(.)", re.DOTALL)
ESCAPE_MAP = {ord("0"): b"\0", ord("b"): b"\b", ord("n"): b"\n",
              ord("r"): b"\r", ord("t"): b"\t", ord("Z"): b"\x1a"}


def value(token: bytes) -> tuple[str, bool]:
    if token == b"NULL":
        return r"\N", True
    if token.startswith(b"'") and token.endswith(b"'"):
        raw = ESCAPE.sub(lambda match: ESCAPE_MAP.get(match.group(1)[0], match.group(1)), token[1:-1])
        result = raw.decode("utf-8", "strict")
        if result == r"\N":
            raise ValueError("Literal \\N collides with NULL sentinel")
        return result, False
    if re.fullmatch(rb"-?\d+", token):
        return token.decode("ascii"), False
    raise ValueError("Unsupported SQL literal")


def export(source: Path, output_dir: Path) -> dict:
    before = source.stat()
    output_dir.mkdir(parents=True, exist_ok=True)
    finals = {name: output_dir / f"{name}.csv" for name in SCHEMA}
    partials = {name: output_dir / f"{name}.csv.part" for name in SCHEMA}
    manifest = output_dir / "other_tables_csv_manifest.json"
    for path in (*finals.values(), *partials.values(), manifest):
        if path.exists():
            raise FileExistsError(path)
    counts = {name: 0 for name in SCHEMA}
    nulls = {name: [0] * len(columns) for name, columns in SCHEMA.items()}
    seen_schema = {}
    insert_counts = {name: 0 for name in SCHEMA}
    handles = {}
    try:
        for name, columns in SCHEMA.items():
            handle = partials[name].open("w", encoding="utf-8", newline="", buffering=4 * 1024 * 1024)
            handles[name] = handle
            csv.writer(handle, lineterminator="\n").writerow(columns)
        writers = {name: csv.writer(handles[name], lineterminator="\n") for name in SCHEMA}
        active_ddl = None
        with source.open("rb", buffering=4 * 1024 * 1024) as stream:
            while True:
                line = stream.readline(LIMIT)
                if not line:
                    break
                if not line.endswith(b"\n") and not line.startswith(b"INSERT INTO `"):
                    while line and not line.endswith(b"\n"):
                        line = stream.readline(LIMIT)
                    continue
                create = CREATE.match(line)
                if create:
                    name = create.group(1).decode("utf-8", "strict")
                    active_ddl = name if name in SCHEMA else None
                    if active_ddl:
                        if name in seen_schema:
                            raise ValueError(f"Duplicate CREATE TABLE for {name}")
                        seen_schema[name] = []
                    continue
                if active_ddl:
                    column = COLUMN.match(line)
                    if column:
                        seen_schema[active_ddl].append(column.group(1).decode("utf-8", "strict"))
                    elif line.startswith(b") ENGINE"):
                        if tuple(seen_schema[active_ddl]) != SCHEMA[active_ddl]:
                            raise ValueError(f"Schema changed for {active_ddl}")
                        active_ddl = None
                if not line.startswith(b"INSERT INTO `"):
                    continue
                insert = INSERT.match(line)
                if not insert:
                    raise ValueError("Malformed INSERT prefix")
                name = insert.group(1).decode("utf-8", "strict")
                if name not in SCHEMA:
                    if not line.endswith(b"\n"):
                        while line and not line.endswith(b"\n"):
                            line = stream.readline(LIMIT)
                    continue
                if not line.endswith(b"\n"):
                    raise ValueError(f"{name}: INSERT line exceeds {LIMIT} bytes")
                insert_counts[name] += 1
                body = line[insert.end():].rstrip(b"\r\n")
                offset = 0
                line_rows = 0
                for match in ROWS[name].finditer(body):
                    if body[offset:match.start()] != (b"" if line_rows == 0 else b","):
                        raise ValueError(f"{name}: malformed SQL delimiter at row {counts[name] + 1}")
                    offset = match.end()
                    line_rows += 1
                    row = []
                    for i, token in enumerate(match.groups()):
                        decoded, is_null = value(token)
                        row.append(decoded)
                        nulls[name][i] += is_null
                    writers[name].writerow(row)
                    counts[name] += 1
                if line_rows == 0 or body[offset:] != b";":
                    raise ValueError(f"{name}: incomplete INSERT at row {counts[name]}")
        after = source.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise RuntimeError("Source changed during export")
        if set(seen_schema) != set(SCHEMA):
            raise RuntimeError("Not all expected CREATE TABLE statements were found")
        for name in SCHEMA:
            if counts[name] != EXPECTED[name]:
                raise RuntimeError(f"{name}: expected {EXPECTED[name]} rows, got {counts[name]}")
        for handle in handles.values():
            handle.close()
        handles.clear()
        for name in SCHEMA:
            partials[name].rename(finals[name])
    except BaseException:
        for handle in handles.values():
            handle.close()
        for path in partials.values():
            path.unlink(missing_ok=True)
        raise
    result = {"source_bytes": before.st_size, "source_mtime_ns": before.st_mtime_ns,
              "encoding": "UTF-8", "sql_null": r"\N", "tables": {
                  name: {"columns": SCHEMA[name], "rows": counts[name],
                         "insert_statements": insert_counts[name],
                         "csv_bytes": finals[name].stat().st_size,
                         "sql_null_counts": dict(zip(SCHEMA[name], nulls[name]))}
                  for name in SCHEMA}}
    manifest.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(export(args.source, args.output_dir), ensure_ascii=False, indent=2), flush=True)
