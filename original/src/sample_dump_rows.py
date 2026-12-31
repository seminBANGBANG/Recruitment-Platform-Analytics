from collections import Counter
from pathlib import Path
import json
import re

project = Path(__file__).resolve().parents[1]
metadata = json.loads((project / "work" / "dump_metadata.json").read_text(encoding="utf-8"))
time_names = {"cdate", "mdate", "found_date", "fund_date", "start_date", "end_date", "timestamp", "date", "client_event_time"}
id_names = {"application_uuid", "company_uuid", "job_uuid", "user_uuid", "user_id", "content.id", "lesson.id"}
fractions = (0.0, 0.25, 0.5, 0.75, 0.95)

def parse_tuple(data, start):
    if data[start:start+1] != b"(":
        return None
    values = []
    value_start = start + 1
    quoted = False
    escaped = False
    for pos in range(start + 1, len(data)):
        byte = data[pos]
        if escaped:
            escaped = False
            continue
        if byte == 92 and quoted:  # backslash escape
            escaped = True
            continue
        if byte == 39:
            quoted = not quoted
            continue
        if not quoted and byte in (44, 41):
            values.append(data[value_start:pos])
            if byte == 41:
                return values, pos + 1
            value_start = pos + 1
    return None

results = []
for dump in metadata:
    file_results = {"file": dump["file"], "tables": {}}
    with Path(dump["file"]).open("rb") as file:
        for table_name, info in dump["tables"].items():
            cols = [c["name"] for c in info["columns"]]
            nulls = Counter()
            seen = {c: set() for c in cols if c in id_names}
            id_counts = {c: Counter() for c in cols if c in ("user_id", "user_uuid")}
            dupes = Counter()
            temporal = {c: [] for c in cols if c in time_names}
            temporal_examples = {c: [] for c in cols if c in time_names}
            total = 0
            per_region = []
            for fraction in fractions:
                offset = info["create_offset"] + int(info["span_bytes"] * fraction)
                file.seek(offset)
                data = file.read(min(2_000_000, max(0, info["end_offset"] - offset)))
                if fraction == 0:
                    prefix = data.find(b"INSERT INTO `")
                    marker = data.find(b" VALUES (", prefix)
                    start = marker + len(b" VALUES ") if marker >= 0 else -1
                else:
                    marker = data.find(b"),(")
                    start = marker + 2 if marker >= 0 else -1
                count = 0
                while start >= 0 and count < 200 and start < len(data):
                    parsed = parse_tuple(data, start)
                    if parsed is None:
                        break
                    values, end = parsed
                    if len(values) == len(cols):
                        count += 1
                        total += 1
                        for name, value in zip(cols, values):
                            if value == b"NULL":
                                nulls[name] += 1
                            elif name in seen:
                                if value in seen[name]:
                                    dupes[name] += 1
                                else:
                                    seen[name].add(value)
                            if name in id_counts:
                                id_counts[name][value] += 1
                            if name in temporal and value != b"NULL":
                                decoded = value.strip(b"'").decode("ascii", "ignore")
                                if decoded and len(temporal_examples[name]) < 3:
                                    temporal_examples[name].append(decoded[:45])
                                if re.match(r"^\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?: UTC)?)?$", decoded):
                                    temporal[name].append(decoded)
                    if data[end:end+2] != b",(":
                        break
                    start = end + 1
                per_region.append(count)
            file_results["tables"][table_name] = {
                "sample_rows": total,
                "sample_regions": per_region,
                "null_counts": dict(nulls),
                "sample_distinct_ids": {name: len(values) for name, values in seen.items()},
                "sample_duplicate_id_values": dict(dupes),
                "id_top_frequency": {name: max(values.values(), default=0) for name, values in id_counts.items()},
                "id_blank_counts": {name: values.get(b"''", 0) for name, values in id_counts.items()},
                "sample_time_ranges": {name: [min(values), max(values)] for name, values in temporal.items() if values},
                "sample_time_examples": {name: values for name, values in temporal_examples.items() if values},
            }
    results.append(file_results)

(project / "work" / "sample_profile.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
for dump in results:
    print(Path(dump["file"]).name)
    for name, table in dump["tables"].items():
        print(name, "sample", table["sample_rows"], "regions", table["sample_regions"], "time", table["sample_time_ranges"])
