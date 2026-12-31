# 원본 분석 코드

프로젝트 기간에 작성한 노트북 21개(코드 셀 492개)와 데이터 처리 스크립트 18개를 저장된 결과와 함께 수록했다. 핵심 결과는 [정리본](../notebooks)에서 먼저 확인할 수 있다.

## 1. 데이터 이해와 전처리

| 노트북 | 내용 | 정리본 |
| --- | --- | --- |
| [01_원본_데이터_심층_EDA](01_%EC%9B%90%EB%B3%B8_%EB%8D%B0%EC%9D%B4%ED%84%B0_%EC%8B%AC%EC%B8%B5_EDA.ipynb) | 7개 원본 테이블의 상태와 관계 확인 |  |
| [02_테이블별_전처리_검증](02_%ED%85%8C%EC%9D%B4%EB%B8%94%EB%B3%84_%EC%A0%84%EC%B2%98%EB%A6%AC_%EA%B2%80%EC%A6%9D.ipynb) | 팀 공통 전처리 코드의 테이블별 적용과 검증 **(팀 공동)** |  |
| [03_채용플랫폼_비즈니스_진단_EDA](03_%EC%B1%84%EC%9A%A9%ED%94%8C%EB%9E%AB%ED%8F%BC_%EB%B9%84%EC%A6%88%EB%8B%88%EC%8A%A4_%EC%A7%84%EB%8B%A8_EDA.ipynb) | 플랫폼 운영 지표의 1차 진단 |  |

## 2. 문제 정의와 외부 통계 검증

| 노트북 | 내용 | 정리본 |
| --- | --- | --- |
| [04_채용기업_지원확보_심층진단](04_%EC%B1%84%EC%9A%A9%EA%B8%B0%EC%97%85_%EC%A7%80%EC%9B%90%ED%99%95%EB%B3%B4_%EC%8B%AC%EC%B8%B5%EC%A7%84%EB%8B%A8.ipynb) | 지원 확보 문제의 규모와 집중 구간 진단 |  |
| [05_워크넷_데이터_구조검증](05_%EC%9B%8C%ED%81%AC%EB%84%B7_%EB%8D%B0%EC%9D%B4%ED%84%B0_%EA%B5%AC%EC%A1%B0%EA%B2%80%EC%A6%9D.ipynb) | 공공 고용통계의 구조와 품질 검증 |  |
| [05_KECO_직무매핑_예비검증](05_KECO_%EC%A7%81%EB%AC%B4%EB%A7%A4%ED%95%91_%EC%98%88%EB%B9%84%EA%B2%80%EC%A6%9D.ipynb) | 내부 직무와 공공 직업분류의 대응 가능 범위 확인 |  |
| [05_24개월_공공통계_QA](05_24%EA%B0%9C%EC%9B%94_%EA%B3%B5%EA%B3%B5%ED%86%B5%EA%B3%84_QA.ipynb) | 2022~2023년 월별 직종 통계 품질 검사 |  |
| [06_내부_관찰기간_QA](06_%EB%82%B4%EB%B6%80_%EA%B4%80%EC%B0%B0%EA%B8%B0%EA%B0%84_QA.ipynb) | 30일 관찰 기준의 분모와 마감일 민감도 검증 |  |

## 3. 우선순위 선정과 조건 검증

| 노트북 | 내용 | 정리본 |
| --- | --- | --- |
| [07_직무별_지원확보와_노동시장_기초분석](07_%EC%A7%81%EB%AC%B4%EB%B3%84_%EC%A7%80%EC%9B%90%ED%99%95%EB%B3%B4%EC%99%80_%EB%85%B8%EB%8F%99%EC%8B%9C%EC%9E%A5_%EA%B8%B0%EC%B4%88%EB%B6%84%EC%84%9D.ipynb) | 직무별 지원 확보와 구인배수 비교 |  |
| [08_기업_공고_지원확보_심층분석](08_%EA%B8%B0%EC%97%85_%EA%B3%B5%EA%B3%A0_%EC%A7%80%EC%9B%90%ED%99%95%EB%B3%B4_%EC%8B%AC%EC%B8%B5%EB%B6%84%EC%84%9D.ipynb) | 기업·공고 특성별 지원 기록 차이 탐색 |  |
| [09_연도별_자료범위와_공고조건_검증](09_%EC%97%B0%EB%8F%84%EB%B3%84_%EC%9E%90%EB%A3%8C%EB%B2%94%EC%9C%84%EC%99%80_%EA%B3%B5%EA%B3%A0%EC%A1%B0%EA%B1%B4_%EA%B2%80%EC%A6%9D.ipynb) | 세 공고 조건의 연도별, 동일 기업 내 비교 | [02 공고 조건 검증](../notebooks/02_condition_check.ipynb) |
| [10_SW개발_경력조건_층화검증](10_SW%EA%B0%9C%EB%B0%9C_%EA%B2%BD%EB%A0%A5%EC%A1%B0%EA%B1%B4_%EC%B8%B5%ED%99%94%EA%B2%80%EC%A6%9D.ipynb) | 월, 상위 기업, 기업 단위 재표집에 따른 검증 | [02 공고 조건 검증](../notebooks/02_condition_check.ipynb) |

## 4. 통합과 공유

| 노트북 | 내용 | 정리본 |
| --- | --- | --- |
| [12_공고지원확보_통합분석](12_%EA%B3%B5%EA%B3%A0%EC%A7%80%EC%9B%90%ED%99%95%EB%B3%B4_%ED%86%B5%ED%95%A9%EB%B6%84%EC%84%9D.ipynb) | 원본 CSV부터 결론까지 이어지는 통합 실행본 |  |
| [12_공고지원확보_전처리_코호트_퍼널_공공데이터_팀공유](12_%EA%B3%B5%EA%B3%A0%EC%A7%80%EC%9B%90%ED%99%95%EB%B3%B4_%EC%A0%84%EC%B2%98%EB%A6%AC_%EC%BD%94%ED%98%B8%ED%8A%B8_%ED%8D%BC%EB%84%90_%EA%B3%B5%EA%B3%B5%EB%8D%B0%EC%9D%B4%ED%84%B0_%ED%8C%80%EA%B3%B5%EC%9C%A0.ipynb) | 팀원 재실행용 공유본 |  |
| [12_팀원공유_공공데이터부터_개선가설까지](12_%ED%8C%80%EC%9B%90%EA%B3%B5%EC%9C%A0_%EA%B3%B5%EA%B3%B5%EB%8D%B0%EC%9D%B4%ED%84%B0%EB%B6%80%ED%84%B0_%EA%B0%9C%EC%84%A0%EA%B0%80%EC%84%A4%EA%B9%8C%EC%A7%80.ipynb) | 분석 과정과 개선 가설 설명용 공유본 |  |
| [13_공고성과퍼널_분석](13_%EA%B3%B5%EA%B3%A0%EC%84%B1%EA%B3%BC%ED%8D%BC%EB%84%90_%EB%B6%84%EC%84%9D.ipynb) | 직무별 첫 지원 퍼널과 경력조건 최종 분석 | [01 첫 지원 지표](../notebooks/01_first_application.ipynb) |

## 5. 데이터 처리 스크립트

| 파일 | 내용 |
| --- | --- |
| [src/scan_dumps](src/scan_dumps.py) | 대용량 SQL 덤프의 테이블 구성 탐색 |
| [src/sample_dump_rows](src/sample_dump_rows.py) | 덤프의 표본 행 추출 |
| [src/read_specs](src/read_specs.py) | 데이터 명세서 읽기 |
| [src/export_hiring_tables_csv](src/export_hiring_tables_csv.py) | 채용 테이블 7종의 CSV 변환 |
| [src/export_logs_csv](src/export_logs_csv.py) | 로그 테이블의 스트리밍 CSV 변환 |
| [src/audit_hiring_tables_csv](src/audit_hiring_tables_csv.py) | 변환 CSV와 원본 덤프의 필드 단위 대조 |
| [src/audit_log_csv](src/audit_log_csv.py) | 로그 CSV와 원본 덤프의 독립 대조 |
| [src/qa_hiring_tables](src/qa_hiring_tables.py) | 메모리 제한 환경의 테이블 품질 프로파일링 |
| [src/log_parquet](src/log_parquet.py) | 로그 CSV의 Parquet 변환과 검증 |
| [src/load_log_year](src/load_log_year.py) | 연도별 로그 불러오기 |
| [src/eda/sql_dump_reader](src/eda/sql_dump_reader.py) | 덤프 행 판독 공통 모듈 |
| [src/eda/hiring_eda](src/eda/hiring_eda.py) | 채용 테이블 집계 |
| [src/eda/hiring_pair_counts](src/eda/hiring_pair_counts.py) | 테이블 간 연결 건수 집계 |
| [src/eda/hiring_small_tables](src/eda/hiring_small_tables.py) | 소규모 테이블 집계 |
| [src/eda/subscription_eda](src/eda/subscription_eda.py) | 구독 기록 탐색 |
| [src/eda/payment_page_check](src/eda/payment_page_check.py) | 결제 페이지 기록 확인 |
| [src/eda/renewal_gap](src/eda/renewal_gap.py) | 구독 갱신 간격 계산 |
| [src/eda/build_eda_counts](src/eda/build_eda_counts.py) | 집계 결과 통합 |

## 6. 초기 탐색 (archive)

주제를 확정하기 전에 작성한 노트북으로, 최종 결론에는 사용하지 않았다.

| 노트북 | 내용 |
| --- | --- |
| [archive/채용플랫폼_통합_EDA](archive/%EC%B1%84%EC%9A%A9%ED%94%8C%EB%9E%AB%ED%8F%BC_%ED%86%B5%ED%95%A9_EDA.ipynb) | 8개 논리 테이블의 통합 EDA |
| [archive/A_북마크_이후_지원_분석](archive/A_%EB%B6%81%EB%A7%88%ED%81%AC_%EC%9D%B4%ED%9B%84_%EC%A7%80%EC%9B%90_%EB%B6%84%EC%84%9D.ipynb) | 북마크 이후 지원의 연결 가능성 확인 |
| [archive/B_공고_조건별_지원_성과](archive/B_%EA%B3%B5%EA%B3%A0_%EC%A1%B0%EA%B1%B4%EB%B3%84_%EC%A7%80%EC%9B%90_%EC%84%B1%EA%B3%BC.ipynb) | 공고 조건별 성과 지표 후보 검토 |
| [archive/C_지원_로그_시퀀스](archive/C_%EC%A7%80%EC%9B%90_%EB%A1%9C%EA%B7%B8_%EC%8B%9C%ED%80%80%EC%8A%A4.ipynb) | 지원 로그의 단계 분석 가능성 확인 |
| [archive/04_인사이트_AB테스트_설계](archive/04_%EC%9D%B8%EC%82%AC%EC%9D%B4%ED%8A%B8_AB%ED%85%8C%EC%8A%A4%ED%8A%B8_%EC%84%A4%EA%B3%84.ipynb) | 의사결정과 실험 설계 틀 |

## 수록 기준

- **데이터 보호** · 원본 데이터와 사용자·기업·공고 식별자, 개별 기록이 표시된 출력, 서비스명을 제외했다. 연도, 직무명, 집계 결과, 차트는 원본 그대로다.
- **역할 구분** · 02번의 공통 전처리는 팀 공동 작업이다. 조회·북마크·모집기간 검정과 최종 공고 유형 분류 등 팀원이 작성한 코드는 포함하지 않았다.
- **실행** · 비공개 데이터가 필요해 저장된 결과로 열람한다.
