from collections import Counter
from pathlib import Path
import json
import re
from sql_dump_reader import METADATA, iter_table, decode_time, summarize_minmax

dump = METADATA[0]
result = {"tables": {}, "joins": {}, "urls": {}, "funnel": {}}
jobs = {}
companies = set()
bookmarks = {}
bookmark_users = set()
applications = []
application_users = set()

def table_stats(name, key_index=None, user_index=None, time_index=None):
    stats = {"rows": 0, "key_null": 0, "key_duplicate_rows": 0, "unique_keys": 0, "user_null": 0, "unique_users": 0, "time_range": [None, None]}
    keys, users = set(), set()
    for row in iter_table(dump, name):
        stats["rows"] += 1
        if key_index is not None:
            key = row[key_index]
            if not key:
                stats["key_null"] += 1
            elif key in keys:
                stats["key_duplicate_rows"] += 1
            else:
                keys.add(key)
        if user_index is not None:
            user = row[user_index]
            if not user:
                stats["user_null"] += 1
            else:
                users.add(user)
        if time_index is not None:
            summarize_minmax(stats["time_range"], decode_time(row[time_index]))
        yield row, stats
    stats["unique_keys"] = len(keys)
    stats["unique_users"] = len(users)
    result["tables"][name] = stats

for row, stat in table_stats("Company", key_index=7, time_index=0):
    if row[7]: companies.add(row[7])
print("Company", result["tables"]["Company"]["rows"], flush=True)

job_company_null = job_company_orphan = 0
for row, stat in table_stats("Job", key_index=8, time_index=0):
    job_id, company_id = row[8], row[9]
    if job_id: jobs[job_id] = company_id
    if not company_id: job_company_null += 1
    elif company_id not in companies: job_company_orphan += 1
result["joins"]["job_company"] = {"null_fk_rows": job_company_null, "orphan_rows": job_company_orphan}
print("Job", result["tables"]["Job"]["rows"], flush=True)

bookmark_job_null = bookmark_job_orphan = 0
bookmark_pair_repeats = 0
for row, stat in table_stats("JobBookmark", user_index=2, time_index=0):
    ts, job_id, user = row
    if not job_id: bookmark_job_null += 1
    elif job_id not in jobs: bookmark_job_orphan += 1
    if user: bookmark_users.add(user)
    if user and job_id:
        pair = (user, job_id)
        when = decode_time(ts)
        if pair in bookmarks:
            bookmark_pair_repeats += 1
            if when and (not bookmarks[pair] or when < bookmarks[pair]): bookmarks[pair] = when
        else:
            bookmarks[pair] = when
result["joins"]["bookmark_job"] = {"null_fk_rows": bookmark_job_null, "orphan_rows": bookmark_job_orphan, "repeated_user_job_rows": bookmark_pair_repeats}
print("JobBookmark", result["tables"]["JobBookmark"]["rows"], flush=True)

app_job_null = app_job_orphan = app_company_null = app_company_orphan = app_company_mismatch = 0
app_prior_bookmark = app_later_bookmark = app_no_bookmark = 0
app_job_ids = set()
for row, stat in table_stats("Application", key_index=4, user_index=3, time_index=0):
    ts, company_id, job_id, user, app_id = row
    if user: application_users.add(user)
    if job_id: app_job_ids.add(job_id)
    if not job_id: app_job_null += 1
    elif job_id not in jobs: app_job_orphan += 1
    if not company_id: app_company_null += 1
    elif company_id not in companies: app_company_orphan += 1
    if job_id in jobs and company_id and jobs[job_id] and company_id != jobs[job_id]: app_company_mismatch += 1
    app_time = decode_time(ts)
    bookmark_time = bookmarks.get((user, job_id)) if user and job_id else None
    if bookmark_time is None: app_no_bookmark += 1
    elif app_time and bookmark_time <= app_time: app_prior_bookmark += 1
    else: app_later_bookmark += 1
    applications.append((user, job_id, app_time))
result["joins"]["application_job"] = {"null_fk_rows": app_job_null, "orphan_rows": app_job_orphan}
result["joins"]["application_company"] = {"null_fk_rows": app_company_null, "orphan_rows": app_company_orphan, "mismatch_with_job_company": app_company_mismatch}
result["funnel"]["application_bookmark_order"] = {"prior_or_same_bookmark_rows": app_prior_bookmark, "bookmark_after_application_rows": app_later_bookmark, "no_observed_bookmark_rows": app_no_bookmark}
result["funnel"]["jobs_with_application"] = len(app_job_ids)
result["funnel"]["jobs_with_bookmark"] = len({job for user, job in bookmarks})
print("Application", result["tables"]["Application"]["rows"], flush=True)

url_patterns = Counter()
job_class = Counter()
log_users = set()
view_users = set()
first_view_by_user = {}
job_key_match = 0
job_query_match = 0
job_related = 0
blank_user = 0
bad_method_or_response = 0
uuid_re = re.compile(rb"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
number_re = re.compile(rb"\b\d+\b")
def normalize(path):
    path = uuid_re.sub(b"{uuid}", path)
    path = number_re.sub(b"{n}", path)
    return path.decode("utf-8", "replace")[:160]

for name in ("log_2022", "log_2023"):
    n = 0
    time_range = [None, None]
    date_range = [None, None]
    table_users = set()
    table_blank = 0
    malformed_date_rows = 0
    timestamp_without_clock_rows = 0
    for row in iter_table(dump, name):
        n += 1
        user, raw_url, ts, date, response, method = row
        timestamp_text = decode_time(ts)
        if timestamp_text and re.match(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$", timestamp_text):
            summarize_minmax(time_range, timestamp_text)
        else:
            timestamp_without_clock_rows += 1
        date_text = decode_time(date)
        date_valid = bool(date_text and re.match(r"^\d{4}-\d{2}-\d{2}$", date_text))
        if date_valid: summarize_minmax(date_range, date_text)
        else: malformed_date_rows += 1
        if user:
            table_users.add(user)
            log_users.add(user)
        else:
            blank_user += 1
            table_blank += 1
        if not raw_url: continue
        raw_path, sep, query = raw_url.partition(b"?")
        path = raw_path.lstrip(b"/")
        if b"://" in path:
            path = path.split(b"://", 1)[1].partition(b"/")[2]
        url_patterns[normalize(path)] += 1
        is_job = path == b"jobs" or path.startswith((b"jobs/", b"api/jobs/", b"api/search/jobs/")) or b"/jobs" in path
        if not is_job: continue
        job_related += 1
        if path == b"jobs/id/id_title":
            cls = "strict_job_detail"
            if date_valid and (method != b"GET" or not (response and response.startswith(b"2"))):
                bad_method_or_response += 1
            if user:
                view_users.add(user)
                when = timestamp_text if timestamp_text and len(timestamp_text) == 19 else None
                if when and (user not in first_view_by_user or when < first_view_by_user[user]): first_view_by_user[user] = when
        elif b"/apply/" in path or path.startswith(b"api/apply_progress"):
            cls = "apply_step"
        elif b"/bookmark" in path:
            cls = "bookmark_api"
        elif path == b"jobs" or path.startswith(b"api/search/jobs/") or path.endswith(b"/jobs"):
            cls = "job_listing_or_search"
        elif path.startswith(b"api/jobs/"):
            cls = "other_job_api"
        else:
            cls = "unclassified_job_url"
        job_class[cls] += 1
        for segment in path.split(b"/"):
            if segment in jobs: job_key_match += 1; break
        if query:
            for param in query.split(b"&"):
                key, equal, candidate = param.partition(b"=")
                if key in (b"job", b"id", b"job_id", b"job_uuid") and candidate in jobs:
                    job_query_match += 1
                    break
    result["tables"][name] = {"rows": n, "unique_users": len(table_users), "blank_user_rows": table_blank, "time_range": time_range, "date_range": date_range, "malformed_date_rows": malformed_date_rows, "timestamp_without_clock_rows": timestamp_without_clock_rows}
    print(name, n, flush=True)

any_view_before_app = 0
for user, job_id, app_time in applications:
    view_time = first_view_by_user.get(user)
    if view_time and app_time and view_time <= app_time: any_view_before_app += 1
result["funnel"]["application_rows_with_any_user_view_before"] = any_view_before_app
result["joins"].update({
    "log_users": len(log_users), "view_users": len(view_users),
    "bookmark_users": len(bookmark_users), "application_users": len(application_users),
    "bookmark_users_in_logs": len(bookmark_users & log_users),
    "application_users_in_logs": len(application_users & log_users),
    "bookmark_users_with_detail_view": len(bookmark_users & view_users),
    "application_users_with_detail_view": len(application_users & view_users),
})
result["urls"] = {
    "job_related_rows": job_related, "classes": dict(job_class),
    "matched_job_id_in_path_rows": job_key_match,
    "matched_job_id_in_query_rows": job_query_match,
    "strict_view_non_get_or_non_2xx": bad_method_or_response,
    "top_normalized_paths": url_patterns.most_common(40),
}
Path("work/hiring_eda.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print("DONE hiring", flush=True)
