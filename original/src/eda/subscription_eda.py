from collections import Counter
from datetime import datetime, timedelta
from hashlib import blake2b
from pathlib import Path
import json
from sql_dump_reader import METADATA, iter_table, decode_time, summarize_minmax

dump = METADATA[1]
result = {"tables": {}, "joins": {}, "cohort": {}, "quality": {}}
first = {}
users_by_table = {}
rows_by_table = {}

def scan(name, user_index=11, time_index=1, dedupe=False):
    stats = {"rows": 0, "blank_user_rows": 0, "unique_users": 0, "time_range": [None, None], "plausible_time_range": [None, None], "time_outlier_rows": 0, "exact_duplicate_rows": None}
    users = set()
    seen_rows = set() if dedupe else None
    duplicates = 0
    for row in iter_table(dump, name):
        stats["rows"] += 1
        user = row[user_index]
        if not user:
            stats["blank_user_rows"] += 1
        else:
            users.add(user)
        event_time = decode_time(row[time_index])
        summarize_minmax(stats["time_range"], event_time)
        if event_time and "2021-01-01" <= event_time < "2024-01-01":
            summarize_minmax(stats["plausible_time_range"], event_time)
        else:
            stats["time_outlier_rows"] += 1
        if seen_rows is not None:
            fingerprint = blake2b(b"\x1f".join(x if x is not None else b"\x00" for x in row), digest_size=16).digest()
            if fingerprint in seen_rows: duplicates += 1
            else: seen_rows.add(fingerprint)
        yield row, stats
    stats["unique_users"] = len(users)
    stats["exact_duplicate_rows"] = duplicates if dedupe else None
    result["tables"][name] = stats
    users_by_table[name] = users
    print(name, stats["rows"], flush=True)

signup_repeated_user_rows = 0
for row, stats in scan("complete_signup", dedupe=True):
    user, when = row[11], decode_time(row[1])
    if user and when:
        if user in first:
            signup_repeated_user_rows += 1
            if when < first[user]: first[user] = when
        else: first[user] = when
signup = first
result["quality"]["signup_repeated_user_rows"] = signup_repeated_user_rows

first = {}
paid_amount_null = 0
for row, stats in scan("complete_subscription", dedupe=True):
    user, when = row[11], decode_time(row[1])
    if row[13] is None: paid_amount_null += 1
    if user and when and (user not in first or when < first[user]): first[user] = when
first_pay = first
result["quality"]["first_pay_repeated_user_rows"] = result["tables"]["complete_subscription"]["rows"] - len(first_pay) - result["tables"]["complete_subscription"]["blank_user_rows"]
result["quality"]["paid_amount_null_rows"] = paid_amount_null

first = {}
renew_before_first = renew_after_first = renew_without_first = 0
for row, stats in scan("renew_subscription", dedupe=True):
    user, when = row[11], decode_time(row[1])
    if user and when and (user not in first or when < first[user]): first[user] = when
    if not user or not when: continue
    if user not in first_pay: renew_without_first += 1
    elif when < first_pay[user]: renew_before_first += 1
    else: renew_after_first += 1
first_renew = first
result["quality"].update({"renew_rows_after_first_pay": renew_after_first, "renew_rows_before_first_pay": renew_before_first, "renew_rows_without_first_pay": renew_without_first})

first = {}
for row, stats in scan("resubscribe_subscription", dedupe=True):
    user, when = row[11], decode_time(row[1])
    if user and when and (user not in first or when < first[user]): first[user] = when
first_resub = first

first = {}
trial_price_null = 0
for row, stats in scan("start_free_trial", dedupe=True):
    user, when = row[11], decode_time(row[1])
    if row[12] is None: trial_price_null += 1
    if user and when and (user not in first or when < first[user]): first[user] = when
first_trial = first
result["quality"]["trial_price_null_rows"] = trial_price_null

first = {}
content_start_pairs = {}
start_content_id_null = 0
for row, stats in scan("start_content", dedupe=True):
    user, when, content = row[11], decode_time(row[1]), row[12]
    if not content: start_content_id_null += 1
    if user and when and (user not in first or when < first[user]): first[user] = when
    if user and content and when:
        pair = (user, content)
        if pair not in content_start_pairs or when < content_start_pairs[pair]: content_start_pairs[pair] = when
first_content = first
result["quality"]["start_content_id_null_rows"] = start_content_id_null

first = {}
end_pairs = set()
end_pair_after_start = end_pair_before_start = end_pair_without_start = 0
recent_end_pairs = set()
recent_end_after_start = recent_end_without_start = recent_end_before_start = 0
start_collection = result["tables"]["start_content"]["time_range"][0]
for row, stats in scan("end_content", dedupe=True):
    user, when, content = row[11], decode_time(row[1]), row[12]
    if user and when and (user not in first or when < first[user]): first[user] = when
    if user and content and when:
        pair = (user, content)
        if pair in end_pairs: continue
        end_pairs.add(pair)
        start_when = content_start_pairs.get(pair)
        if start_when is None: end_pair_without_start += 1
        elif start_when <= when: end_pair_after_start += 1
        else: end_pair_before_start += 1
        if when >= start_collection:
            recent_end_pairs.add(pair)
            if start_when is None: recent_end_without_start += 1
            elif start_when <= when: recent_end_after_start += 1
            else: recent_end_before_start += 1
first_end = first
result["joins"]["content_start_end_pairs"] = {"unique_end_pairs": len(end_pairs), "start_before_or_same_end": end_pair_after_start, "end_before_start": end_pair_before_start, "no_start_event": end_pair_without_start}
result["joins"]["content_start_end_pairs_since_start_collection"] = {"cutoff": start_collection, "unique_end_pairs": len(recent_end_pairs), "start_before_or_same_end": recent_end_after_start, "end_before_start": recent_end_before_start, "no_start_event": recent_end_without_start}

for name in ("click_cancel_plan_button", "enter_main_page", "enter_signup_page"):
    for row, stats in scan(name, dedupe=(name == "click_cancel_plan_button")):
        pass

def ordered_overlap(left, right):
    common = left.keys() & right.keys()
    return {"left_users": len(left), "right_users": len(right), "common_users": len(common), "right_after_or_same_left": sum(right[u] >= left[u] for u in common), "right_before_left": sum(right[u] < left[u] for u in common)}

result["joins"].update({
    "signup_to_first_pay": ordered_overlap(signup, first_pay),
    "signup_to_trial": ordered_overlap(signup, first_trial),
    "signup_to_content_start": ordered_overlap(signup, first_content),
    "first_pay_to_renew": ordered_overlap(first_pay, first_renew),
    "first_pay_to_resubscribe": ordered_overlap(first_pay, first_resub),
    "first_pay_to_content_start": ordered_overlap(first_pay, first_content),
    "content_start_to_first_pay": ordered_overlap(first_content, first_pay),
    "trial_to_first_pay": ordered_overlap(first_trial, first_pay),
})
result["joins"]["cancel_users_with_first_pay"] = len(users_by_table["click_cancel_plan_button"] & users_by_table["complete_subscription"])
result["joins"]["main_page_users_with_signup"] = len(users_by_table["enter_main_page"] & users_by_table["complete_signup"])
result["joins"]["signup_page_users_with_signup"] = len(users_by_table["enter_signup_page"] & users_by_table["complete_signup"])

observation_end = max(stats["time_range"][1] for stats in result["tables"].values() if stats["time_range"][1])
end_day = datetime.fromisoformat(observation_end[:19])
result["cohort"]["observed_event_end"] = observation_end
for days in (30, 60, 90):
    cutoff = (end_day - timedelta(days=days)).isoformat(sep=" ")
    eligible = {u for u, when in first_pay.items() if when <= cutoff}
    renewed = {u for u in eligible if u in first_renew and first_renew[u] >= first_pay[u]}
    result["cohort"][f"first_pay_{days}d_proxy"] = {"cutoff": cutoff, "users_with_full_window": len(eligible), "users_with_any_later_renew": len(renewed)}
    signup_eligible = {u for u, when in signup.items() if when <= cutoff}
    result["cohort"][f"signup_{days}d_proxy"] = {"users_with_full_window": len(signup_eligible)}

Path("work/subscription_eda.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print("DONE subscription", flush=True)
