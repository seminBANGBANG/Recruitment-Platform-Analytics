from pathlib import Path
import json

meta = json.loads(Path("work/dump_metadata.json").read_text(encoding="utf-8"))
sample = json.loads(Path("work/sample_profile.json").read_text(encoding="utf-8"))
h = json.loads(Path("work/hiring_eda.json").read_text(encoding="utf-8"))
hs = json.loads(Path("work/hiring_small_tables.json").read_text(encoding="utf-8"))
s = json.loads(Path("work/subscription_eda.json").read_text(encoding="utf-8"))
pp = json.loads(Path("work/payment_page_check.json").read_text(encoding="utf-8"))
out = ["# 테이블별 규모·기간 점검", "", "기준일: 2026-10-21. **전수**는 해당 테이블의 `INSERT` 튜플을 파싱해 센 수치이고, **추정**은 `),(` 구분자 수로 계산한 값입니다. 표본 기간은 파일 위치 5곳의 최대 1,000행에서 관찰한 범위이며 전체 최소·최대가 아닙니다. 고유 사용자는 빈 ID를 제외한 전수값만 표시합니다. 원본 값은 기록하지 않았습니다.", ""]

for dataset_idx, title in ((0, "채용 플랫폼"), (1, "구독 서비스")):
    out.extend([f"## {title}", "", "| 테이블 | 행 수 | 방법 | 고유 사용자 | 관찰 기간 |", "| --- | ---: | --- | ---: | --- |"])
    for name, info in meta[dataset_idx]["tables"].items():
        exact = h["tables"].get(name) if dataset_idx == 0 else s["tables"].get(name)
        if dataset_idx == 0 and name in hs:
            exact = hs[name]
        if dataset_idx == 1 and name == "enter_payment_page":
            exact = pp
        count = exact["rows"] if exact else info["estimated_rows"]
        method = "전수" if exact else "추정"
        users = exact.get("unique_users") if exact and name not in ("Company", "Job") else None
        users_text = f"{users:,}" if users is not None else "—"
        if exact and name.startswith("log_"):
            time = exact.get("date_range")
        elif exact:
            time = exact.get("plausible_time_range") or exact.get("time_range")
        else:
            time = next(iter(sample[dataset_idx]["tables"][name]["sample_time_ranges"].values()), None)
        time_text = "—" if not time or not all(time) else f"{time[0][:10]}~{time[1][:10]}" + (" (표본)" if not exact else "")
        out.append(f"| `{name}` | {count:,} | {method} | {users_text} | {time_text} |")
    out.append("")

out.extend(["## 해석 범위", "", "- 전수라고 적힌 테이블도 SQL 값의 의미가 정확하다는 뜻은 아닙니다. 후보 키·이벤트 정의·타임존은 별도로 검토해야 합니다.", "- 구독의 `enter_main_page`에 2021년보다 훨씬 이른 시각 10행이 있어 위 기간은 2021~2023의 타당한 범위만 표시했습니다.", "- 채용 로그의 `date` 형식이 깨진 2022년 370행, 2023년 312행은 날짜 범위에서 제외했습니다.", "- 전수 미처리 테이블의 행 수·기간·사용자 수는 이번 주제 선택의 핵심 연결률에 사용하지 않았습니다."])
Path("work/EDA_TABLE_COUNTS.md").write_text("\n".join(out) + "\n", encoding="utf-8")
print("WROTE work/EDA_TABLE_COUNTS.md")
