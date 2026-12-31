"""Bounded-memory quality profile for the seven non-log hiring CSV tables.

Only aggregate counts leave this process. Source IDs remain in memory for joins;
the optional JSON output contains no row-level values.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path


SCHEMA = {
    "Company": ("cdate", "mdate", "found_date", "employee_count", "view_count", "follow_count", "reference_count", "company_uuid"),
    "Job": ("cdate", "mdate", "job_field", "career_type_string", "start_date", "end_date", "allow_remote", "can_show_salary", "job_uuid", "company_uuid"),
    "Application": ("cdate", "company_uuid", "job_uuid", "user_uuid", "application_uuid"),
    "JobBookmark": ("cdate", "job_uuid", "user_uuid"),
    "CompanyAddress": ("name", "company_uuid", "address"),
    "CompanyFund": ("fund_date", "round_type", "raised", "currency", "company_uuid"),
    "JobAddress": ("name", "job_uuid", "address"),
}
UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATETIME = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
AUDIT_DATE = date(2026, 10, 23)


def parse_date(value: str) -> date | None:
    if not DATE.fullmatch(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def parse_datetime(value: str) -> datetime | None:
    if not DATETIME.fullmatch(value):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def profile(csv_dir: Path) -> dict:
    csv.field_size_limit(2**31 - 1)
    report: dict = {"tables": {}, "relationships": {}, "cross_field": {}}
    company_ids = set()
    job_ids = set()
    job_company = {}
    job_created = {}
    job_end = {}
    application_ids = set()
    app_pairs = set()
    bookmark_pairs = set()
    app_users = set()
    company_address_by_parent = Counter()
    job_address_by_parent = Counter()
    company_fund_by_parent = Counter()

    for name, columns in SCHEMA.items():
        path = csv_dir / f"{name}.csv"
        stat_before = path.stat()
        count = 0
        blanks = Counter()
        sql_nulls = Counter()
        invalid_uuid = Counter()
        date_invalid = Counter()
        date_minmax = {}
        row_hashes = set()
        repeated_row_fingerprints = 0
        duplicate_digests = set()
        missing_parent_keys = {}
        by_cdate_year = {}
        extras = Counter()
        category_counts = {c: Counter() for c in ("allow_remote", "can_show_salary") if c in columns}
        numeric_ranges = {c: [None, None] for c in ("view_count", "follow_count", "reference_count") if c in columns}

        with path.open("r", encoding="utf-8", newline="") as file:
            reader = csv.reader(file)
            if tuple(next(reader, ())) != columns:
                raise ValueError(f"{name}: header mismatch")
            for row in reader:
                count += 1
                if len(row) != len(columns):
                    raise ValueError(f"{name}: row {count} has wrong width")
                d = dict(zip(columns, row))
                year_bucket = None
                if name in ("Job", "Application", "JobBookmark"):
                    year_bucket = by_cdate_year.setdefault(d["cdate"][:4], Counter())
                    year_bucket["rows"] += 1
                for column, value in d.items():
                    blanks[column] += value == ""
                    sql_nulls[column] += value == r"\N"
                    if column.endswith("_uuid") and value not in ("", r"\N"):
                        invalid_uuid[column] += not bool(UUID.fullmatch(value))
                digest = hashlib.blake2b(
                    json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
                    digest_size=16,
                ).digest()
                if digest in row_hashes:
                    repeated_row_fingerprints += 1
                    duplicate_digests.add(digest)
                row_hashes.add(digest)

                for column in ("cdate", "mdate", "found_date", "start_date", "end_date", "fund_date"):
                    if column not in d or d[column] in ("", r"\N"):
                        continue
                    parsed = parse_datetime(d[column]) if column in ("cdate", "mdate") else parse_date(d[column])
                    if parsed is None:
                        date_invalid[column] += 1
                    else:
                        displayed = parsed.isoformat(sep=" ") if isinstance(parsed, datetime) else parsed.isoformat()
                        if column not in date_minmax:
                            date_minmax[column] = [displayed, displayed]
                        else:
                            date_minmax[column][0] = min(date_minmax[column][0], displayed)
                            date_minmax[column][1] = max(date_minmax[column][1], displayed)

                if name == "Company":
                    key = d["company_uuid"]
                    extras["duplicate_company_uuid_rows"] += key in company_ids
                    company_ids.add(key)
                    created = parse_datetime(d["cdate"])
                    modified = parse_datetime(d["mdate"])
                    if created and modified:
                        extras["mdate_before_cdate"] += modified < created
                    founded = parse_date(d["found_date"])
                    if founded:
                        extras["found_date_after_audit_date"] += founded > AUDIT_DATE
                    for column in numeric_ranges:
                        try:
                            number = int(d[column])
                        except ValueError:
                            extras[f"{column}_not_integer"] += 1
                            continue
                        extras[f"{column}_negative"] += number < 0
                        bounds = numeric_ranges[column]
                        bounds[0] = number if bounds[0] is None else min(bounds[0], number)
                        bounds[1] = number if bounds[1] is None else max(bounds[1], number)
                elif name == "Job":
                    key = d["job_uuid"]
                    extras["duplicate_job_uuid_rows"] += key in job_ids
                    job_ids.add(key)
                    job_company.setdefault(key, d["company_uuid"])
                    created = parse_datetime(d["cdate"])
                    modified = parse_datetime(d["mdate"])
                    job_created.setdefault(key, created)
                    job_end.setdefault(key, parse_date(d["end_date"]))
                    if created and modified:
                        extras["mdate_before_cdate"] += modified < created
                        year_bucket["mdate_before_cdate"] += modified < created
                        extras["mdate_before_cdate_gt_1day"] += created - modified > timedelta(days=1)
                    start = parse_date(d["start_date"])
                    end = parse_date(d["end_date"])
                    if start:
                        extras["start_date_before_2000"] += start.year < 2000
                    if end:
                        extras["end_date_after_2026"] += end.year > 2026
                    if start and end:
                        extras["start_after_end"] += start > end
                    if d["company_uuid"] not in company_ids:
                        extras["company_uuid_missing_parent"] += 1
                        year_bucket["company_uuid_missing_parent"] += 1
                        missing_parent_keys.setdefault("company_uuid", set()).add(d["company_uuid"])
                    for column in category_counts:
                        category_counts[column][d[column]] += 1
                elif name == "Application":
                    key = d["application_uuid"]
                    extras["duplicate_application_uuid_rows"] += key in application_ids
                    application_ids.add(key)
                    pair = (d["user_uuid"], d["job_uuid"])
                    extras["repeat_user_job_pair_rows"] += pair in app_pairs
                    app_pairs.add(pair)
                    app_users.add(d["user_uuid"])
                    job_ok = d["job_uuid"] in job_ids
                    if not job_ok:
                        extras["job_uuid_missing_parent"] += 1
                        year_bucket["job_uuid_missing_parent"] += 1
                        missing_parent_keys.setdefault("job_uuid", set()).add(d["job_uuid"])
                    if d["company_uuid"] not in company_ids:
                        extras["company_uuid_missing_parent"] += 1
                        year_bucket["company_uuid_missing_parent"] += 1
                        missing_parent_keys.setdefault("company_uuid", set()).add(d["company_uuid"])
                    if job_ok:
                        extras["company_uuid_disagrees_with_job"] += d["company_uuid"] != job_company[d["job_uuid"]]
                        event = parse_datetime(d["cdate"])
                        created = job_created[d["job_uuid"]]
                        if event and created:
                            extras["cdate_before_job_cdate"] += event < created
                            extras["cdate_before_job_cdate_gt_1day"] += event < created - timedelta(days=1)
                        end = job_end[d["job_uuid"]]
                        if event and end:
                            extras["cdate_after_job_end_gt_1day"] += event.date() > end + timedelta(days=1)
                elif name == "JobBookmark":
                    pair = (d["user_uuid"], d["job_uuid"])
                    extras["repeat_user_job_pair_rows"] += pair in bookmark_pairs
                    bookmark_pairs.add(pair)
                    if d["job_uuid"] not in job_ids:
                        extras["job_uuid_missing_parent"] += 1
                        year_bucket["job_uuid_missing_parent"] += 1
                        missing_parent_keys.setdefault("job_uuid", set()).add(d["job_uuid"])
                    extras["user_uuid_not_in_applications"] += d["user_uuid"] not in app_users
                    if d["job_uuid"] in job_ids:
                        event = parse_datetime(d["cdate"])
                        created = job_created[d["job_uuid"]]
                        if event and created:
                            extras["cdate_before_job_cdate"] += event < created
                            extras["cdate_before_job_cdate_gt_1day"] += event < created - timedelta(days=1)
                elif name == "CompanyAddress":
                    if d["company_uuid"] not in company_ids:
                        extras["company_uuid_missing_parent"] += 1
                        missing_parent_keys.setdefault("company_uuid", set()).add(d["company_uuid"])
                    company_address_by_parent[d["company_uuid"]] += 1
                elif name == "CompanyFund":
                    if d["company_uuid"] not in company_ids:
                        extras["company_uuid_missing_parent"] += 1
                        missing_parent_keys.setdefault("company_uuid", set()).add(d["company_uuid"])
                    company_fund_by_parent[d["company_uuid"]] += 1
                elif name == "JobAddress":
                    if d["job_uuid"] not in job_ids:
                        extras["job_uuid_missing_parent"] += 1
                        missing_parent_keys.setdefault("job_uuid", set()).add(d["job_uuid"])
                    job_address_by_parent[d["job_uuid"]] += 1

        stat_after = path.stat()
        if (stat_before.st_size, stat_before.st_mtime_ns) != (stat_after.st_size, stat_after.st_mtime_ns):
            raise RuntimeError(f"{name}: CSV changed during scan")
        exact_duplicate_rows = 0
        duplicate_groups = 0
        if duplicate_digests:
            candidate_rows = Counter()
            with path.open("r", encoding="utf-8", newline="") as file:
                reader = csv.reader(file)
                next(reader)
                for row in reader:
                    digest = hashlib.blake2b(
                        json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
                        digest_size=16,
                    ).digest()
                    if digest in duplicate_digests:
                        candidate_rows[tuple(row)] += 1
            exact_duplicate_rows = sum(n - 1 for n in candidate_rows.values() if n > 1)
            duplicate_groups = sum(n > 1 for n in candidate_rows.values())
        report["tables"][name] = {
            "rows": count,
            "columns": len(columns),
            "csv_bytes": stat_before.st_size,
            "empty_strings": {c: blanks[c] for c in columns if blanks[c]},
            "sql_nulls": {c: sql_nulls[c] for c in columns if sql_nulls[c]},
            "invalid_uuid_format": {c: invalid_uuid[c] for c in columns if invalid_uuid[c]},
            "invalid_nonempty_date": {c: date_invalid[c] for c in columns if date_invalid[c]},
            "valid_date_minmax": date_minmax,
            "repeated_row_fingerprints": repeated_row_fingerprints,
            "exact_duplicate_rows": exact_duplicate_rows,
            "exact_duplicate_groups": duplicate_groups,
            "distinct_missing_parent_ids": {c: len(values) for c, values in missing_parent_keys.items()},
            "checks": dict(extras),
        }
        if by_cdate_year:
            report["tables"][name]["by_cdate_year"] = {
                year: dict(counts) for year, counts in sorted(by_cdate_year.items())
            }
        if category_counts:
            report["tables"][name]["categorical_counts"] = {c: dict(values) for c, values in category_counts.items()}
        if numeric_ranges:
            report["tables"][name]["numeric_minmax"] = numeric_ranges
        row_hashes.clear()

    report["relationships"] = {
        "company_uuid_distinct": len(company_ids),
        "job_uuid_distinct": len(job_ids),
        "application_uuid_distinct": len(application_ids),
        "application_user_uuid_distinct": len(app_users),
        "application_user_job_pairs_distinct": len(app_pairs),
        "bookmark_user_job_pairs_distinct": len(bookmark_pairs),
        "company_address_distinct_companies": len(company_address_by_parent),
        "company_address_max_rows_per_company": max(company_address_by_parent.values(), default=0),
        "company_fund_distinct_companies": len(company_fund_by_parent),
        "company_fund_max_rows_per_company": max(company_fund_by_parent.values(), default=0),
        "job_address_distinct_jobs": len(job_address_by_parent),
        "job_address_max_rows_per_job": max(job_address_by_parent.values(), default=0),
    }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv_dir", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = profile(args.csv_dir)
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        if args.output.exists():
            raise FileExistsError(args.output)
        args.output.write_text(rendered, encoding="utf-8")
        print(args.output)
    else:
        print(rendered)
