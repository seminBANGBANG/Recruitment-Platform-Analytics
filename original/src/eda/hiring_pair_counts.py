from pathlib import Path
import json
from sql_dump_reader import METADATA, iter_table

d = METADATA[0]
jobs = {r[8] for r in iter_table(d, "Job") if r[8]}
bookmarked_jobs = set()
bookmark_pairs = set()
for r in iter_table(d, "JobBookmark"):
    if r[1]: bookmarked_jobs.add(r[1])
    if r[1] and r[2]: bookmark_pairs.add((r[2], r[1]))
applied_jobs = set()
app_pairs = set()
for r in iter_table(d, "Application"):
    if r[2]: applied_jobs.add(r[2])
    if r[2] and r[3]: app_pairs.add((r[3], r[2]))
result = {
    "jobs_with_bookmark": len(bookmarked_jobs & jobs),
    "jobs_with_application": len(applied_jobs & jobs),
    "unique_bookmark_user_job_pairs": len(bookmark_pairs),
    "unique_application_user_job_pairs": len(app_pairs),
    "application_pairs_with_any_bookmark": len(app_pairs & bookmark_pairs),
}
Path("work/hiring_pair_counts.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False))
