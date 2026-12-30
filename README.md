# 채용 플랫폼의 첫 지원 확보 문제 진단

**First Application Coverage · 30-Day Posting Cohort**

방세민 · 데이터 분석 부트캠프 팀 프로젝트 · Python / pandas / 코호트 분석

[발표자료 8장](deliverables/presentation.pdf) · [분석보고서 5쪽](deliverables/analysis-report.pdf) · [실행 노트북](analysis/first_application.ipynb) · [상세 사례](docs/case.md)

## 어떤 공고부터 개선할까

상세 조회 주소와 공고 ID를 안정적으로 연결하기 어려웠습니다. 저는 공고 등록 후 30일 안에 첫 고유 지원자가 기록됐는지로 질문을 바꿨습니다. 공고마다 관찰 기간을 맞추고, 지원 기록이 없는 공고도 분모에 남겼습니다.

**미확보 건수가 가장 많은 직군과 미확보 비율이 가장 높은 직군은 달랐습니다.** 저는 영향을 받는 공고의 규모를 기준으로 먼저 검토할 직군을 정하고, 경력 전용 공고와 신입·경력 공고를 비교했습니다. 경력 전용 공고의 확보율이 낮았지만 공고 구성과 노출 조건의 차이가 남았습니다.

## 개인 기여와 팀 결과

- **개인 담당** · 30일 코호트 설계, 고유 지원자 집계, 직군별 규모와 비율 비교, 경력조건 분석, KECO 직종 매핑과 외부 통계 검토
- **공동 작업** · 공통 전처리와 품질 점검, 결과 통합과 발표 구성
- **팀 분석** · 조회·북마크·공고 조건·모집기간 검정과 공고 유형 분류를 함께 검토했습니다. 공고 작성 가이드의 효과는 후속 실험으로 제안했습니다.

## 합성 데이터로 검증하기

가상 직군 A는 미확보 4건으로 규모가 가장 크고 B는 75%로 비율이 가장 높습니다. 이 예제는 등록 시각 포함, 30일 경계 제외, 중복 지원 제거, 미연결 기록과 관찰 기간 부족 공고 처리를 검증합니다.

Python 3.13.15에서 프로젝트 루트 기준으로 실행합니다.

```bash
python -m pip install -r analysis/requirements.txt
cd analysis
python -m unittest discover
python run_notebook.py
```

[집계 코드](analysis/cohort.py) · [테스트](analysis/test_cohort.py)

PDF는 프로젝트 루트에서 `python -m pip install -r docs/requirements.txt` 후 `python docs/build_pdf.py`로 다시 생성합니다. Windows의 Noto Sans KR 가변 글꼴 또는 `PORTFOLIO_FONT_DIR`의 Noto Sans CJK KR 글꼴이 필요합니다.

## 데이터 보호와 해석 범위

부트캠프에서 제공한 실제 기업의 마스킹된 데이터로 분석했습니다. 기업 식별 정보와 내부 수치는 공개하지 않습니다. 공개 코드와 수치 예시는 독립적인 합성 데이터입니다.

마지막 지원 기록 시각을 관측 종료의 대리 기준으로 사용했습니다. 실제 노출 기간과 조기 마감은 미확인입니다. 지원 기록이 없다는 사실만으로 채용 실패나 개선안의 효과를 판단할 수 없습니다.
