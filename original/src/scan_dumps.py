from pathlib import Path
import json
import re
import time

root = Path(__file__).resolve().parents[1] / "data" / "row data"
out = Path(__file__).resolve().parents[1] / "work" / "dump_metadata.json"
create_re = re.compile(rb"^CREATE TABLE `([^`]+)` \(")
insert_re = re.compile(rb"^INSERT INTO `([^`]+)` VALUES ")
col_re = re.compile(r"^\s*`([^`]+)`\s+(.+?)(?:,)?$", re.S)
key_re = re.compile(r"^\s*(PRIMARY KEY|UNIQUE KEY|KEY|CONSTRAINT)\b", re.I)

results = []
for path in sorted(root.rglob("*.sql")):
    item = {"file": str(path), "size_bytes": path.stat().st_size, "tables": {}, "scan_seconds": None}
    active_table = None
    ddl_table = None
    ddl_lines = []
    insert_table = None
    insert_tail = b""
    start = time.monotonic()
    last_progress = 0
    at_line_start = True
    with path.open("rb", buffering=4 * 1024 * 1024) as file:
        while True:
            offset = file.tell()
            segment = file.readline(4 * 1024 * 1024)
            if not segment:
                break
            end_line = segment.endswith(b"\n")
            if at_line_start:
                create_match = create_re.match(segment)
                if create_match:
                    table = create_match.group(1).decode("utf-8", "replace")
                    if active_table is not None:
                        item["tables"][active_table]["end_offset"] = offset
                    active_table = table
                    item["tables"][table] = {"create_offset": offset, "columns": [], "indexes": [], "insert_statements": 0, "estimated_rows": 0}
                    ddl_table = table
                    ddl_lines = []
                insert_match = insert_re.match(segment)
                if insert_match:
                    insert_table = insert_match.group(1).decode("utf-8", "replace")
                    if insert_table in item["tables"]:
                        item["tables"][insert_table]["insert_statements"] += 1
                        item["tables"][insert_table]["estimated_rows"] += 1
                    insert_tail = b""
                elif insert_table is not None:
                    insert_table = None
                    insert_tail = b""
                if ddl_table is not None and not create_match:
                    line = segment.decode("utf-8", "replace").rstrip("\r\n")
                    if line.startswith(") ENGINE") or line == ");":
                        table_obj = item["tables"][ddl_table]
                        for ddl_line in ddl_lines:
                            m = col_re.match(ddl_line)
                            if m:
                                name, body = m.groups()
                                type_match = re.match(r"([^ ]+(?:\([^)]*\))?)", body)
                                table_obj["columns"].append({"name": name, "type": type_match.group(1) if type_match else "", "not_null": "NOT NULL" in body.upper(), "auto_increment": "AUTO_INCREMENT" in body.upper()})
                            elif key_re.match(ddl_line):
                                table_obj["indexes"].append(ddl_line.strip().rstrip(","))
                        ddl_table = None
                        ddl_lines = []
                    else:
                        ddl_lines.append(line)
            if insert_table in item["tables"]:
                item["tables"][insert_table]["estimated_rows"] += (insert_tail + segment).count(b"),(")
                insert_tail = segment[-2:] if not end_line else b""
            at_line_start = end_line
            gb = file.tell() // 1_000_000_000
            if gb > last_progress:
                print(f"PROGRESS {path.name}: {gb} GB scanned", flush=True)
                last_progress = gb
        if active_table is not None:
            item["tables"][active_table]["end_offset"] = file.tell()
    for table in item["tables"].values():
        table["span_bytes"] = table["end_offset"] - table["create_offset"]
    item["scan_seconds"] = round(time.monotonic() - start, 1)
    results.append(item)
    print(f"DONE {path.name}: {len(item['tables'])} tables in {item['scan_seconds']}s", flush=True)

out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"METADATA {out}", flush=True)
