from collections import Counter
from datetime import datetime
from pathlib import Path
import json
from statistics import median
from sql_dump_reader import METADATA, iter_table, decode_time

d = METADATA[1]
first_pay = {}
first_renew = {}
for name, target in (("complete_subscription", first_pay), ("renew_subscription", first_renew)):
    for row in iter_table(d, name):
        user, when = row[11], decode_time(row[1])
        if user and when and (user not in target or when < target[user]): target[user] = when
gaps = []
for user in first_pay.keys() & first_renew.keys():
    delta = datetime.fromisoformat(first_renew[user]) - datetime.fromisoformat(first_pay[user])
    gaps.append(delta.total_seconds() / 86400)
ordered = [x for x in gaps if x >= 0]
result = {"users_both": len(gaps), "renew_before_first_pay_users": len(gaps)-len(ordered), "median_days_nonnegative": median(ordered), "renew_within_25_to_35_days": sum(25 <= x <= 35 for x in ordered), "renew_within_20_to_45_days": sum(20 <= x <= 45 for x in ordered)}
Path("work/renewal_gap.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False))
