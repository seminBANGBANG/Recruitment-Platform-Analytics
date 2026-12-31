from pathlib import Path
import json
from sql_dump_reader import METADATA, iter_table, decode_time, summarize_minmax

d = METADATA[1]
first_pay = {}
for row in iter_table(d, "complete_subscription"):
    user, when = row[11], decode_time(row[1])
    if user and when and (user not in first_pay or when < first_pay[user]): first_pay[user] = when
page_users = set()
first_page = {}
rows = blank = 0
time_range = [None, None]
for row in iter_table(d, "enter_payment_page"):
    rows += 1
    user, when = row[11], decode_time(row[1])
    summarize_minmax(time_range, when)
    if not user: blank += 1
    else:
        page_users.add(user)
        if when and (user not in first_page or when < first_page[user]): first_page[user] = when
common = page_users & first_pay.keys()
result = {"rows": rows, "blank_user_rows": blank, "unique_users": len(page_users), "time_range": time_range, "users_with_first_pay": len(common), "page_before_or_same_first_pay_users": sum(first_page[u] <= first_pay[u] for u in common), "page_after_first_pay_users": sum(first_page[u] > first_pay[u] for u in common)}
Path("work/payment_page_check.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False))
