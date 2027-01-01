"""기업별 동일 가중 격차와 신뢰구간. 원본 10번의 기업 연결 조건을 적용한다.

이번 포트폴리오 후속 검증용으로 2027년 1월에 추가했다. 프로젝트 당시 팀 분석이나 발표 결과에 포함되지 않는다.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest


def direction(positive, negative, tie):
    """무승부 포함 기술통계와 무승부 제외 탐색적 양측 부호검정을 구분한다."""
    n = positive + negative + tie
    if n == 0 or min(positive, negative, tie) < 0:
        raise ValueError("방향별 기업 수 오류")
    return dict(n=n, positive=positive, negative=negative, tied=tie,
                positive_pct=100 * positive / n, non_ties=positive + negative,
                sign_p=binomtest(positive, positive + negative).pvalue if positive + negative else None)


def cohort(jobs, applications, companies):
    keys = ["job_uuid", "company_uuid", "cdate_kst"]
    if jobs.job_uuid.duplicated().any() or jobs[keys].isna().any().any():
        raise ValueError("공고 키·등록 시각 확인 필요")
    if applications.cdate_kst.isna().any() or applications.empty:
        raise ValueError("지원 시각 확인 필요")
    end = applications.cdate_kst.max()
    days = pd.Timedelta(days=30)
    date = jobs.cdate_kst
    keep = (date.dt.year.isin([2022, 2023]) & date.dt.month.le(11)
            & (date + days <= end) & jobs.job_field.eq("SW 개발")
            & jobs.career_type_string.isin(["경력", "신입,경력"]))
    base = jobs.loc[keep, keys + ["career_type_string"]].copy()
    base["year"] = base.cdate_kst.dt.year
    base["matched"] = base.company_uuid.isin(companies.company_uuid.dropna())
    joined = applications[["job_uuid", "cdate_kst"]].merge(
        base[["job_uuid", "cdate_kst"]], on="job_uuid", validate="many_to_one",
        suffixes=("_apply", "_post"))
    delta = joined.cdate_kst_apply - joined.cdate_kst_post
    supported = joined.loc[delta.ge(pd.Timedelta(0)) & delta.lt(days), "job_uuid"]
    base["zero"] = ~base.job_uuid.isin(supported)
    return base


def paired(frame, year):
    sub = frame.loc[frame.year.eq(year) & frame.matched]
    g = sub.groupby(["company_uuid", "career_type_string"], observed=True).zero
    rates = g.agg(["size", "mean"]).unstack("career_type_string")
    if not {"경력", "신입,경력"}.issubset(rates["size"].columns):
        raise ValueError("한쪽 경력조건 누락")
    keep = rates["size"].ge(2).all(axis=1)
    # A 미확보율 - B 미확보율 = B 첫 지원 확보율 - A 첫 지원 확보율
    d = ((rates["mean"]["경력"] - rates["mean"]["신입,경력"])[keep] * 100).to_numpy()
    if not len(d) or not np.isfinite(d).all():
        raise ValueError("대상 기업 또는 유효 격차 없음")
    rng = np.random.default_rng(year)
    draws = np.array([rng.choice(d, size=len(d), replace=True).mean() for _ in range(2000)])
    stats = direction(int((d > 0).sum()), int((d < 0).sum()), int((d == 0).sum()))
    stats.update(mean_pp=float(d.mean()), median_pp=float(np.median(d)),
                 ci95_pp=np.quantile(draws, [.025, .975]).tolist(),
                 jobs=rates["size"].loc[keep].sum().astype(int).to_dict())
    return stats


def published(data, year):
    target = {2022: (174, 103, 45, 26, 20., 14.13, 26.39, 1467, 888),
              2023: (75, 42, 20, 13, 17.13, 8.03, 27.05, 555, 401)}[year]
    actual = [data[k] for k in ("n", "positive", "negative", "tied", "mean_pp")]
    actual.extend(data["ci95_pp"])
    actual.extend(data["jobs"][k] for k in ("경력", "신입,경력"))
    return bool(np.allclose(actual, target, rtol=0, atol=.005001))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("job", "application", "company"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    table = cohort(pd.read_parquet(args.job, columns=["job_uuid", "company_uuid", "cdate_kst",
                                                      "job_field", "career_type_string"]),
                   pd.read_parquet(args.application, columns=["job_uuid", "cdate_kst"]),
                   pd.read_parquet(args.company, columns=["company_uuid"]))
    result = {y: paired(table, y) for y in (2022, 2023)}
    if not all(published(row, year) for year, row in result.items()):
        raise SystemExit("원본 10번의 표본·격차·신뢰구간과 다름. 사용 중단")
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
