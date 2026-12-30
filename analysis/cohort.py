"""Synthetic posting cohorts. No external inputs or production data."""
import numpy as np
import pandas as pd


def example():
    """Hand-built scenarios with ties, duplicates and incomplete windows."""
    origin = pd.Timestamp("2050-01-01", tz="Asia/Seoul")
    jobs, events = [], []
    for field, counts in {"A": [0, 0, 0, 0, 1, 2, 1, 3],
                          "B": [0, 0, 0, 1], "C": [0, 1, 2, 1, 2, 1]}.items():
        for i, count in enumerate(counts):
            job = field + str(i)
            start = origin + pd.Timedelta(days=i)
            jobs.append((job, field, start))
            for j in range(count):
                events.append((job, f"person{j}", start + pd.Timedelta(days=j)))
    jobs.append(("late", "C", origin + pd.Timedelta(days=45)))
    events.extend([("A4", "person0", origin + pd.Timedelta(days=6)),
                   ("A0", "person1", origin + pd.Timedelta(days=30)),
                   ("A0", "person2", origin - pd.Timedelta(seconds=1)),
                   ("unknown", "person3", origin)])
    return (pd.DataFrame(jobs, columns=["job", "field", "start"]),
            pd.DataFrame(events, columns=["job", "person", "time"]),
            origin + pd.Timedelta(days=60))


def cohort(jobs, events, cutoff):
    """Use an explicit observation cutoff and the half-open interval [start, start+30d)."""
    if not jobs.job.is_unique or jobs.isna().any().any() or events.isna().any().any():
        raise ValueError("Duplicate posting or missing input")
    if any(x.tz is None for x in (jobs.start.dt, events.time.dt, cutoff)):
        raise ValueError("Timezone required")
    window = pd.Timedelta(days=30)
    eligible = jobs.loc[jobs.start + window <= cutoff].copy()
    linked = events.merge(eligible, on="job", validate="many_to_one")
    valid = linked.loc[(linked.time >= linked.start) & (linked.time < linked.start + window)]
    eligible["people"] = eligible.job.map(valid.groupby("job").person.nunique()).fillna(0).astype(int)
    audit = {"excluded": len(jobs) - len(eligible), "unlinked": int((~events.job.isin(jobs.job)).sum()),
             "outside": len(linked) - len(valid), "records": len(valid),
             "unique_pairs": int(eligible.people.sum())}
    return eligible, audit


def compare(frame):
    """Rank the number of affected postings separately from the within-field rate."""
    grouped = frame.assign(missing=frame.people.eq(0)).groupby("field")
    table = grouped.agg(postings=("job", "size"), missing=("missing", "sum"))
    table["rate"] = table.missing / table.postings
    return table.sort_values("missing", ascending=False)


def draw_company_rates(group, repeats=2000, seed=42):
    """Keep undefined rates as NaN, independently for each denominator."""
    counts = group.groupby(["company", "career"]).agg(
        n=("job", "size"),
        first=("has_first_application", "sum"),
        two=("has_2plus_applicants", "sum"),
    ).unstack(fill_value=0)
    if counts.empty:
        raise ValueError("No companies to sample")
    rng = np.random.default_rng(seed)
    samples = np.full((repeats, 2, 3), np.nan)
    for i in range(repeats):
        ids = rng.integers(0, len(counts), size=len(counts))
        totals = counts.iloc[ids].sum()
        for j, career in enumerate(["경력", "신입,경력"]):
            n = totals.get(("n", career), 0)
            first = totals.get(("first", career), 0)
            two = totals.get(("two", career), 0)
            if n:
                samples[i, j, 0] = first / n
                samples[i, j, 2] = two / n
            if first:
                samples[i, j, 1] = two / first
    return samples
