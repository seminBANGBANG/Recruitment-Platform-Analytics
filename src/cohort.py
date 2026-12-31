"""30일 공고 코호트와 기업 단위 재표집. 01·02번 노트북의 계산을 다시 확인할 때 쓴다."""
import numpy as np
import pandas as pd

WINDOW = pd.Timedelta(days=30)


def posting_funnel(job, app, last_app):
    """등록 후 30일을 모두 관찰한 공고에 지원 결과를 붙인다. 정확히 30일 뒤의 지원은 제외한다."""
    if not job['job_uuid'].is_unique:
        raise ValueError('공고 키가 중복됐습니다.')
    if job[['job_uuid', 'cdate_kst']].isna().any().any() or app.isna().any().any():
        raise ValueError('필수 값이 비어 있습니다.')
    if job['cdate_kst'].dt.tz is None or app['cdate_kst'].dt.tz is None or last_app.tz is None:
        raise ValueError('시간대가 필요합니다.')

    base = job[job['cdate_kst'] + WINDOW <= last_app].copy()
    linked = app.merge(
        base[['job_uuid', 'cdate_kst']],
        on='job_uuid', how='inner', suffixes=('_apply', '_post'), validate='many_to_one'
    )
    within = linked[
        linked['cdate_kst_apply'].ge(linked['cdate_kst_post'])
        & linked['cdate_kst_apply'].lt(linked['cdate_kst_post'] + WINDOW)
    ]
    per_job = within.groupby('job_uuid').agg(
        application_records_30d=('user_uuid', 'size'),
        unique_applicants_30d=('user_uuid', 'nunique'),
    )
    funnel = base.merge(per_job, on='job_uuid', how='left', validate='one_to_one')
    count_columns = ['application_records_30d', 'unique_applicants_30d']
    funnel[count_columns] = funnel[count_columns].fillna(0).astype(int)
    funnel['has_first_application'] = funnel['unique_applicants_30d'].ge(1)
    funnel['has_2plus_applicants'] = funnel['unique_applicants_30d'].ge(2)
    return funnel


def draw_company_rates(group, repeats=2000, seed=42):
    """기업을 복원추출해 경력조건별 세 확보율을 구한다. 분모가 0인 지표만 결측으로 남긴다."""
    company_counts = group.groupby(['company_uuid', 'career_type_string']).agg(
        n=('job_uuid', 'size'),
        first=('has_first_application', 'sum'),
        two=('has_2plus_applicants', 'sum'),
    ).unstack(fill_value=0)
    if company_counts.empty:
        raise ValueError('뽑을 기업이 없습니다.')

    rng = np.random.default_rng(seed)
    samples = np.full((repeats, 2, 3), np.nan)
    for i in range(repeats):
        ids = rng.integers(0, len(company_counts), size=len(company_counts))
        totals = company_counts.iloc[ids].sum()
        for j, career_type in enumerate(['경력', '신입,경력']):
            n = totals.get(('n', career_type), 0)
            first = totals.get(('first', career_type), 0)
            two = totals.get(('two', career_type), 0)
            if n:
                samples[i, j, 0] = first / n
                samples[i, j, 2] = two / n
            if first:
                samples[i, j, 1] = two / first
    return samples


def example():
    """답을 미리 알 수 있는 공고 19건. 경계 시각, 반복 지원, 관찰 기간 부족, 연결 실패를 넣었다."""
    origin = pd.Timestamp('2023-01-01', tz='Asia/Seoul')
    counts = {'A': [0, 0, 0, 0, 1, 2, 1, 3], 'B': [0, 0, 0, 1], 'C': [0, 1, 2, 1, 2, 1]}
    jobs, events = [], []
    for field, applicants in counts.items():
        for i, count in enumerate(applicants):
            posted = origin + pd.Timedelta(days=i)
            career_type = '경력' if field == 'A' and i in (0, 1, 2, 4) else '신입,경력'
            jobs.append((f'{field}{i}', f'firm{i % 4}', field, career_type, posted))
            events += [(f'{field}{i}', f'person{j}', posted + pd.Timedelta(days=j)) for j in range(count)]
    jobs.append(('late', 'firm0', 'C', '신입,경력', origin + pd.Timedelta(days=45)))
    events += [
        ('A4', 'person0', origin + pd.Timedelta(days=6)),
        ('A0', 'person1', origin + pd.Timedelta(days=30)),
        ('A0', 'person2', origin - pd.Timedelta(seconds=1)),
        ('unknown', 'person3', origin),
    ]
    job = pd.DataFrame(jobs, columns=['job_uuid', 'company_uuid', 'job_field', 'career_type_string', 'cdate_kst'])
    app = pd.DataFrame(events, columns=['job_uuid', 'user_uuid', 'cdate_kst'])
    return job, app, origin + pd.Timedelta(days=60)
