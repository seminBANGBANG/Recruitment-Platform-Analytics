from pathlib import Path
import json

METADATA = json.loads(Path("work/dump_metadata.json").read_text(encoding="utf-8"))

def value(token: bytes) -> bytes | None:
    if token == b"NULL":
        return None
    if token.startswith(b"'") and token.endswith(b"'"):
        return token[1:-1]
    return token

def fields_slow(row: bytes) -> list[bytes]:
    output = []
    start = 0
    quoted = False
    escaped = False
    for i, byte in enumerate(row):
        if escaped:
            escaped = False
        elif quoted and byte == 92:
            escaped = True
        elif byte == 39:
            quoted = not quoted
        elif byte == 44 and not quoted:
            output.append(row[start:i])
            start = i + 1
    output.append(row[start:])
    return output

def tuple_chunks_slow(payload: bytes):
    start = 0
    quoted = False
    escaped = False
    for i, byte in enumerate(payload):
        if escaped:
            escaped = False
        elif quoted and byte == 92:
            escaped = True
        elif byte == 39:
            quoted = not quoted
        elif not quoted and payload[i:i+3] == b"),(":
            yield payload[start:i]
            start = i + 3
    yield payload[start:]

def iter_table(dump: dict, name: str):
    info = dump["tables"][name]
    expected = len(info["columns"])
    file_path = Path(dump["file"])
    with file_path.open("rb", buffering=4 * 1024 * 1024) as file:
        file.seek(info["create_offset"])
        while file.tell() < info["end_offset"]:
            line = file.readline()
            if not line.startswith(b"INSERT INTO `"):
                continue
            marker = line.find(b" VALUES ")
            if marker < 0:
                raise ValueError(f"Missing VALUES in {name}")
            payload = line[marker + len(b" VALUES "):].rstrip(b"\r\n")
            if not payload.endswith(b";") or not payload.startswith(b"("):
                raise ValueError(f"Unexpected INSERT shape in {name}")
            payload = payload[1:-2]
            raw_chunks = payload.split(b"),(")
            parsed = []
            fallback = False
            for row in raw_chunks:
                parts = row.split(b",")
                if len(parts) != expected:
                    parts = fields_slow(row)
                if len(parts) != expected:
                    fallback = True
                    break
                parsed.append(parts)
            if fallback:
                parsed = []
                for row in tuple_chunks_slow(payload):
                    parts = fields_slow(row)
                    if len(parts) != expected:
                        raise ValueError(f"Wrong field count in {name}: {len(parts)} vs {expected}")
                    parsed.append(parts)
            for parts in parsed:
                yield [value(p) for p in parts]

def decode_time(raw: bytes | None) -> str | None:
    if not raw:
        return None
    return raw[:19].decode("ascii", "ignore")

def summarize_minmax(current: list[str | None], value: str | None):
    if value is None:
        return
    if current[0] is None or value < current[0]:
        current[0] = value
    if current[1] is None or value > current[1]:
        current[1] = value
