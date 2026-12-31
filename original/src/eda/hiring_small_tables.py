from pathlib import Path
import json
from sql_dump_reader import METADATA, iter_table, decode_time, summarize_minmax

dump = METADATA[0]
companies = {row[7] for row in iter_table(dump, "Company") if row[7]}
jobs = {row[8] for row in iter_table(dump, "Job") if row[8]}
specs = {
    "CompanyAddress": (1, companies, None),
    "CompanyFund": (4, companies, 0),
    "JobAddress": (1, jobs, None),
}
result = {}
for name, (fk_index, target, time_index) in specs.items():
    rows = null_fk = orphan = 0
    seen_fk = set()
    date_range = [None, None]
    for row in iter_table(dump, name):
        rows += 1
        fk = row[fk_index]
        if not fk: null_fk += 1
        else:
            seen_fk.add(fk)
            if fk not in target: orphan += 1
        if time_index is not None: summarize_minmax(date_range, decode_time(row[time_index]))
    result[name] = {"rows": rows, "unique_parent_ids": len(seen_fk), "null_fk_rows": null_fk, "orphan_rows": orphan, "time_range": date_range}
Path("work/hiring_small_tables.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False))
