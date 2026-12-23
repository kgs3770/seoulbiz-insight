# SeoulBiz Insight — 서울 산업·기업 데이터 분석 플랫폼

[![CI](https://github.com/kgs3770/seoulbiz-insight/actions/workflows/ci.yml/badge.svg)](https://github.com/kgs3770/seoulbiz-insight/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.1%2B-092E20?logo=django&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-KMeans%20%2B%20StandardScaler-F7931E?logo=scikitlearn&logoColor=white)
![D3.js](https://img.shields.io/badge/D3.js-v7-F9A03C?logo=d3dotjs&logoColor=white)

> **서울시 산업·기업 데이터를 분석하여 지역별·업종별 경제 동향을 파악하고,
> 중소기업 및 소상공인 지원 정책을 제안하는 데이터 분석 프로젝트**
>
> **핵심 질문 — “서울에서 어떤 업종이 성장하고 있으며, 어떤 지역과 업종에 정책적 지원이 필요한가?”**

서울특별시 **사업체조사 보고서(2021\~2024년 기준)** 의 원문 통계표를 직접 파싱해 **25개 자치구 × 19개 산업대분류 × 4개년(2,080행)** 의 실측 데이터를 구축하고,
경제학 정량 지표(**성장률 · 입지계수 LQ · 허핀달-허쉬만 지수 HHI · 복합 지원 필요 지수**)와 인터랙티브 시각화(D3.js 단계구분도·이중축 추이·4분면·히트맵),
REST API, 자동 생성 보고서 2종, CI까지 한 파이프라인으로 묶었습니다.

> **데이터 해석 원칙** — *"사업체 수 감소만으로 해당 업종이 위기라고 단정하면 안 된다. 매출, 고용, 폐업률 등의 지표를 함께 확인해야 한다."*
> 이 원칙을 UI 배너·복합 스코어링·보고서·정책 제안서 전체에 반영했습니다. 고위험 모니터링 플래그는 **사업체·종사자 동반 감소 +
> 복합 지수 상위 20% + 종사자 1,000명 이상**일 때만 켜지며, 사업체 감소 하나만으로는 절대 켜지지 않습니다.

---

## 목차

1. [핵심 화면](#1-핵심-화면)
2. [주요 기능](#2-주요-기능)
3. [데이터: 출처·범위·진실성 구분](#3-데이터-출처범위진실성-구분)
4. [분석 방법론](#4-분석-방법론)
5. [아키텍처](#5-아키텍처)
6. [실행 방법](#6-실행-방법)
7. [API 엔드포인트](#7-api-엔드포인트)
8. [테스트 · CI](#8-테스트--ci)
9. [프로젝트 구조](#9-프로젝트-구조)
10. [데이터 한계 및 윤리적 표기](#10-데이터-한계-및-윤리적-표기)
11. [직무 연계 포인트](#11-직무-연계-포인트)

---

## 1. 핵심 화면

### ① 서울시 25개 자치구 단계구분도 대시보드 (`/`)
![서울시 산업 현황 대시보드](docs/screenshots/01_overview_map.png)

- **KPI 카드 5종**: 총 사업체 수(1,176,066개) · 총 종사자 수(5,772,456명) · 평균 종사자 규모(4.9명/사업체) · 성장 업종 수(9/19) · 고위험 모니터링 구×업종(60개)
- **서울시 25개 자치구 GeoJSON 단계구분도**: 크림→오렌지→딥브라운 5단계 팔레트(`#fdf2e9`→`#7a3408`), 한강 밴드, 폴리곤 내부 **자치구명 + 주요 수치 라벨**, 좌상단 테두리 계급 범례
- **지표 전환**: 사업체 수 / 종사자 수 / 종사자 밀도(명/㎢) / 성장률(%) / **지원 필요 지수**
- 자치구 **호버 툴팁 · 클릭 시 상세 패널 연동**(1위 업종·특화 LQ·지원 필요 상위 업종·지역 비교 화면 링크)
- **필터**(기준연도 2021\~2024 · 자치구 · 업종)를 바꾸면 KPI·지도·도넛·TOP 10이 즉시 재계산
- 산업군별 구성 도넛, **자치구 TOP 10** 랭킹(클릭 → 해당 구 필터)

### ② 업종별 성장·쇠퇴 분석 — 이중축 추이 + 4분면 산점도 (`/industries/`)
![업종별 성장·쇠퇴 분석](docs/screenshots/02_industries_growth.png)

- **이중축 추이 + 전망 차트**: 좌축 **네이비 실선 = 규모(사업체 수 / 종사자 수)**, 우축 **레드 점선 = 연간 증감률(%)**,
  우측 연한 블루그레이 음영 **`전망(추세 기반 추정)`** (2025\~2027, 2021\~2024 실측치 단순 선형 추세 외삽 — *참고용 추정, 인과 예측 아님*)
- 호버·고정 **콜아웃 카드**(`2024년 · 실측 / 사업체 수 32,815개 / 증감률 +1.6%`), 7개 연도 가이드라인
- **성장·쇠퇴 4분면 산점도**: X 사업체 증감률, Y 종사자 증감률, 버블 크기 = 종사자 수, 리더선 라벨, 분면별 색상
  (동반성장 `#0b2c52` / 규모화 `#2f7ab8` / 과밀경쟁 `#d98a2b` / 위기주의 `#b51d4c`)
- **업종별 성장·쇠퇴 표**: 검색·정렬(증감률·규모·3년 CAGR·업종명), 행 클릭 시 추이 차트 연동, 제11차 분류 개편 영향 업종(⚠) 표기

### ③ 지역별 산업구조 비교 · LQ 히트맵 · 상권 분석 (`/districts/`)
![지역별 산업구조 비교](docs/screenshots/03_district_compare.png)

- **자치구 A vs B 직접 비교** (기본값 **강남구 vs 금천구**): 좌측 **네이비** 수평 막대(지역 A) vs 우측 **크림슨** 수평 막대(지역 B),
  산업별 비중(%) 19개 행, 필터 바(지역 A·B 드롭다운, 기간 슬라이더 2021\~2024, **차트/표 알약 토글**, 초기화, 데이터 다운로드)
- 비교 요약 스트립: 사업체 수·종사자 수·평균 종사자 규모·**HHI**·**특화 산업(LQ 1위)**
- **표 보기**: 산업별 사업체 수·비중·비중 차이(%p)·A/B LQ 비교

![LQ 히트맵](docs/screenshots/06_lq_heatmap.png)

- **입지계수(LQ) 히트맵**: 25개 자치구 × 19개 산업대분류, 종사자/사업체 기준 전환, LQ 1.5 이상 셀 값 표기, 호버 툴팁
- **산업 집중도(HHI) 순위** + **scikit-learn K-Means(k=4) 산업구조 유형 클러스터**(자치구별 색 점·유형 범례)

![상권 히트맵](docs/screenshots/07_business_district.png)

- **상권 히트맵 & 플로팅 증감배지**: 지도 위 밀집도 히트맵 레이어 + 주요 자치구 배지 카드(`자치구명` + `사업체 수` + 파랑 `+증감률%` / 빨강 `-증감률%`)
- 빠른 필터: **업종 필터(20개 칩)**, **히트맵 지표**(점포 밀집도(실측) / 추정 매출지수·유동인구지수·폐업률(보완·시뮬레이션)), **히트맵/증감배지 전환 토글**
- 상단 배너에 **실측(`실측`)** 과 **보완 지표 시뮬레이션(`시뮬레이션`)** 을 명시적으로 구분

### ④ 기업지원 정책 제안 (`/policy/`)
![기업지원 정책 제안](docs/screenshots/04_policy_proposal.png)

- **성장 상위 업종(서울)** vs **지원 필요 상위 구×업종** 좌우 2단 그룹 비교 수평 막대(네이비 vs 크림슨)
- **복합 지원 필요 지수** 구성 5개 지표·가중치·방향 설명(가중합 0\~100 백분위)
- **고위험 모니터링 구×업종** 표(순위·사업체/종사자 증감률·LQ·종사자 수·지수 바·지원 방향·판정 근거 툴팁)
- **정책 방향 카드 5종**: 경영 컨설팅 / 판로 지원 / 디지털 전환 / 고용 유지 / 성장 지원 — 대상 구×업종 예시 포함

### ⑤ 자동 생성 종합 보고서 (`/report/`, `/report/download/`)
![종합 분석 보고서](docs/screenshots/05_report.png)

- `reports/seoul_industry_growth_report.md` — **서울시 업종별 성장·쇠퇴 분석 보고서**
- `reports/seoul_policy_proposal.md` — **서울시 지역별 기업지원 정책 제안서**
- 웹 뷰(탭 전환·표 렌더) + Markdown 다운로드(`/report/download/?type=growth|policy`)

---

## 2. 주요 기능

| 영역 | 구현 내용 |
| --- | --- |
| **데이터 수집·파싱** | `scripts/parse_seoul_business_reports.py` — 서울특별시 사업체조사 보고서 PDF(2021\~2024년 기준, 총 1,250쪽)의 **‘산업대분류 및 서울특별시 구별 현황’** 표를 좌표 기반으로 파싱. 4개년 × 26행(서울+25개 구) × 19개 산업 검증(산업 합 = 합계, 4개년 모두 오차 0) |
| **데이터 가공** | `scripts/build_processed_data.py` — GeoJSON 경계에서 자치구 면적·중심점 계산, 상권 보완 지표(시뮬레이션) 생성, 메타데이터 기록 |
| **분석 엔진** | `insight/analytics.py` — 개요/지도/업종 성장/지역 비교/LQ·HHI/상권/정책/내보내기. 모든 페이지·API·보고서가 같은 함수를 공유 |
| **복합 스코어링** | `insight/scoring.py` — 5개 지표 z-score 가중합, 작은 셀 축소 보정, 고위험 모니터링 플래그(다중 지표 규칙) |
| **ML** | `scikit-learn` — 자치구 산업구조 유형 분류(K-Means k=4 + StandardScaler) |
| **대시보드** | D3.js v7 — 단계구분도(5단계 팔레트·한강·라벨·범례), 도넛, TOP10 바, 이중축 추이·전망, 4분면 산점도, LQ 히트맵, 히트맵+배지 지도 |
| **보고서** | `insight/reporting.py` — Markdown 보고서 2종 자동 생성(요약·방법론·표·4분면·전망·정책 방향·한계), `insight/md.py`로 웹 렌더 |
| **API** | `/api/*` 10개 엔드포인트(요약·지도·업종·지역비교·LQ·상권·정책·내보내기 CSV/JSON) |
| **수집기** | `collectors/seoul_open_data.py`(서울시 상권분석서비스), `collectors/kosis_api.py`(KOSIS) — API 키만 넣으면 실측값으로 교체 |
| **테스트/CI** | pytest 37개(데이터 무결성·성장률·LQ/HHI·스코어링·보고서) + Django 테스트 21개(화면 200·API 스키마·필터·비교·내보내기·모델), GitHub Actions CI |

---

## 3. 데이터: 출처·범위·진실성 구분

### 3.1 실측 데이터 (핵심)

| 항목 | 내용 |
| --- | --- |
| **출처** | **서울특별시 사업체조사** (서울특별시 데이터전략과, 통계법 제15조·제17조·제18조 / 승인번호 제201005호) |
| **원문** | 서울특별시 사업체조사 보고서 PDF — 2024년 기준(제11차 분류), 2023년 기준(제10차), 2022년 기준(제10차), 2021년 기준(제10차) |
| **대상 표** | ‘1. 산업대분류 및 서울특별시 구별 현황’ — 19개 산업대분류(A\~S) × 25개 자치구 + 서울특별시 |
| **수록 값** | 사업체 수(개), 종사자 수(명) — 조사기준시점 매년 **12월 31일** |
| **규모** | 4개년 × 26행 × 20항목(19개 산업 + 전 산업) = **2,080행** (`data/processed/seoul_business_stats.csv`) |
| **원자료 위치** | `data/raw/*.pdf` (gitignore — 수집 스크립트로 재파싱 가능) |
| **링크** | 서울 열린데이터광장 <https://data.seoul.go.kr/dataList/DT201004O0400042002/S/2/datasetView.do> · 보고서 예: <http://stat.ep.go.kr/wt/wt20/wt204010.do?articleNo=266> |

**연도별 서울특별시 합계 (보고서 표기값과 검증 일치)**

| 연도 | 사업체 수(개) | 종사자 수(명) | 분류 |
| ---: | ---: | ---: | --- |
| 2021 | 1,188,091 | 5,771,226 | 제10차 |
| 2022 | 1,180,025 | 5,795,425 | 제10차 |
| 2023 | 1,177,287 | 5,800,617 | 제10차 |
| 2024 | **1,176,066** | **5,772,456** | 제11차 |

### 3.2 지도 경계 (실측 공개 데이터)

- **southkorea/seoul-maps** — `kostat/2013/json/seoul_municipalities_geo_simple.json` (서울 25개 자치구 GeoJSON, <https://github.com/southkorea/seoul-maps>)
- 자치구 **면적·중심점(라벨 좌표)** 은 경계 좌표에서 shoelace 공식으로 계산 (`scripts/build_processed_data.py`)
- 한강 밴드는 공개 경계에 포함되지 않아 **중심선 좌표를 개략 스케치**해 반투명 밴드로 표현(지도 상 위치 파악용, 통계 아님)

### 3.3 보완 지표 (시뮬레이션 — 실측과 명확히 구분)

| 필드 | 상태 | 설명 |
| --- | --- | --- |
| `sales_index` (추정 매출지수) | **시뮬레이션** (`is_simulated=1`) | 서울시 상권분석서비스(추정매출) API 인증키 필요 |
| `footfall_index` (유동인구지수) | **시뮬레이션** | 서울시 상권분석서비스(길단위인구) API 인증키 필요 |
| `closure_rate_pct` / `opening_rate_pct` (폐업률·개업률) | **시뮬레이션** | 점포(개업·폐업) 통계 API 인증키 필요 |

- 시뮬레이션 값은 **실측 통계(사업체 수·면적·증감률)를 씨앗으로 한 결정론적(deterministic) 난수**이며,
  화면·API·보고서 어디서나 **`시뮬레이션` 배지**로 표시됩니다. **실제 통계로 위장하지 않습니다.**
- `collectors/seoul_open_data.py`에 **`SEOUL_OPEN_API_KEY`를 설정해 실행하면** `data/processed/supplementary_indicators.csv`가
  `is_simulated=0` 실측값으로 교체됩니다(같은 스키마).
- KOSIS 시계열 추가·검증용 `collectors/kosis_api.py`도 같은 방식(`KOSIS_API_KEY`)으로 동작합니다.

---

## 4. 분석 방법론

| 지표 | 공식 / 정의 | 구현 |
| --- | --- | --- |
| **성장률** | `(당해연도 − 전년도) ÷ 전년도 × 100` | `analytics._pct` |
| **3년 CAGR** | `(2024 ÷ 2021)^(1/3) − 1` | `analytics._cagr` |
| **입지계수 LQ** | `(자치구 내 산업 비중) ÷ (서울 전체 산업 비중)` | `analytics._lq` — 1.0 = 서울 평균, ≥1.5 특화, ≥2.0 고도 특화 |
| **산업 집중도 HHI** | `Σ(산업별 비중 %)²` (0\~10,000) | `analytics._hhi` — 서울 전체 HHI 861 (2024, 종사자) |
| **성장·쇠퇴 4분면** | X 사업체 증감률 · Y 종사자 증감률의 부호 | 동반성장(+,+) / 규모화(−,+) / 과밀경쟁(+,−) / 위기주의(−,−) |
| **전망(추세 기반 추정)** | 2021\~2024 실측치에 대한 **단순 선형 추세(OLS) 외삽** → 2025\~2027 | `analytics._forecast_levels` — 참고용, 인과 예측 아님 |
| **산업구조 유형** | 19개 산업 종사자 비중 벡터 표준화 → **K-Means(k=4)** | `analytics.district_clusters` (scikit-learn) |

### 복합 지원 필요 지수 (Support Need Index, 0\~100 백분위)

`insight/scoring.py` — 산정 대상은 **종사자 300명 이상 셀(400개)** 이며, 초소규모 업종(농림어업·광업 등)은 제외합니다.

| 지표 | 가중치 | 방향 | 의미 |
| --- | ---: | --- | --- |
| 사업체 증감률 | 0.30 | 감소할수록 가점 | 규모 축소 신호 |
| 고용(종사자) 증감률 | 0.30 | 감소할수록 가점 | 고용 축소 신호 |
| 특화도(LQ, 종사자 기준) | 0.15 | 높을수록 가점 | 지역 의존도(구조적 리스크) |
| 고용 규모(log 종사자 수) | 0.15 | 클수록 가점 | 충격의 지역 고용 파급력 |
| 변동성(최근 3년 증감률 표준편차) | 0.10 | 클수록 가점 | 불안정성 |

- **작은 셀 축소 보정(shrinkage)**: 전년 규모 가중치 `w = n_prev/(n_prev+20)` (종사자 +50)로 셀 증감률을 서울 동일 업종 성장률에 축소 →
  사업체 1\~2개의 −100% 같은 이상치가 상위를 차지하지 않게 함
- **고위험 모니터링 플래그** = `종사자 1,000명 이상` **AND** `사업체·종사자 모두 감소` **AND** `지수 ≥ 80 (상위 20%)`
  → 2024년 **60개 / 475개 셀** (테스트로 "사업체만 감소한 셀은 플래그 제외"를 검증)
- 정책 방향 분류: 위기주의·고용 5,000명↑ → **고용 유지**, 위기주의·소규모 → **경영 컨설팅**, 과밀경쟁 → **판로 지원**, 규모화 → **디지털 전환**, 동반성장 → **성장 지원**

### 2024년 주요 결과 (실측 기준)

- 서울 전체: 사업체 **1,176,066개(−0.1%)**, 종사자 **5,772,456명(−0.5%)**
- 4분면: 동반성장 9 · 규모화 1 · 과밀경쟁 1 · 위기주의 8 (19개 산업대분류)
- 성장 상위(사업체 증감률): 전기·가스 +14.8%, 금융·보험 +7.5%, 예술·스포츠·여가 +4.9%, 협회·기타서비스 +4.3%, 공공행정 +3.9%
- 고위험 모니터링 상위: **강남구 정보통신**(지수 100.0, 사업체 −12.2%·종사자 −8.6%, LQ 1.45, 종사자 92,747명), 마포구 정보통신, 도봉구 제조업, 구로구 정보통신, 중랑구 제조업 …
- 다중 지표 원칙 예시: **성동구 제조업**은 사업체 −12.5%로 크게 줄었지만 종사자 +2.0%·LQ 2.82 → 위기주의가 아닌 ‘규모화(디지털 전환)’로 분류하고 고위험에서 제외

---

## 5. 아키텍처

```
[서울시 사업체조사 보고서 PDF]        [southkorea/seoul-maps GeoJSON]
        │ scripts/parse_seoul_business_reports.py      │ scripts/build_processed_data.py
        ▼                                              ▼
data/processed/seoul_business_stats.csv  (2,080행 실측)   districts.csv · districts_geo.json
data/processed/supplementary_indicators.csv (시뮬레이션, API 키 연동 시 실측 교체)
        │ manage.py build_dataset                          │ manage.py generate_reports
        ▼                                                 ▼
SQLite (District·Industry·StatRecord·SupplementaryIndicator)   reports/*.md (보고서 2종)
        │
        ▼
Django views ── insight/analytics.py + scoring.py (+ scikit-learn KMeans)
        │                     │
        │                     └─ /api/* JSON·CSV  (overview·map·industries·districts·compare·lq·business-districts·policy·export)
        ▼
D3.js v7 대시보드 (단계구분도 · 이중축 추이/전망 · 4분면 · LQ 히트맵 · 상권 히트맵+배지 · 정책 카드 · 보고서 뷰)
```

- **스택**: Python 3.12 · Django 5.1+ (SQLite) · pandas · numpy · scikit-learn · D3.js v7 · Playwright(스크린샷) · pytest
- 모든 수치·차트는 **실측 CSV → analytics 함수** 한 경로로 계산되며, 하드코딩된 통계는 없습니다(테스트로 합계 검증).

---

## 6. 실행 방법

```bash
cd seoulbiz-insight
python -m venv .venv && source .venv/bin/activate     # (선택)
pip install -r requirements.txt

python manage.py migrate                 # SQLite 스키마
python manage.py build_dataset --force   # data/processed CSV → ORM 적재
python manage.py generate_reports        # reports/*.md 재생성
python manage.py runserver 127.0.0.1:8000
```

- 전 과정 재현(원본 PDF 파싱부터): `bash scripts/run_all.sh`
  (단, `data/raw/*.pdf`는 용량 때문에 저장소에 포함하지 않았거나 gitignore 대상 — 원문은 서울시 보고서 배포처에서 받을 수 있으며,
  이미 파싱된 `data/processed/seoul_business_stats.csv`가 저장소에 포함되어 있어 파싱 없이 바로 실행 가능합니다.)
- 스크린샷 재캡처: `python scripts/capture_screenshots.py --base http://127.0.0.1:8765` (runserver 실행 후)
- 환경변수(선택): `SEOUL_OPEN_API_KEY`, `KOSIS_API_KEY` → 수집기 실행 시 보완 지표 실측 교체

---

## 7. API 엔드포인트

| 경로 | 설명 |
| --- | --- |
| `GET /api/overview/?year=2024&district=강남구&industry=J` | KPI·지도 25개 구·산업 구성·TOP10·구/업종 상세 |
| `GET /api/map/?metric=establishments\|workers\|density\|growth\|support&year=2024&industry=전체` | 지도 지표 전환용 25개 구 값 |
| `GET /api/industries/?year=2024&industry=Q&metric=establishments` | 업종별 성장·쇠퇴·4분면·시계열(2021\~2024)+전망(2025\~2027) |
| `GET /api/districts/compare/?a=강남구&b=금천구&year=2024` | 두 자치구 산업 비중·LQ·HHI·성장률 비교 |
| `GET /api/districts/lq/?year=2024&metric=workers` | LQ 매트릭스(25×19)·HHI 순위·K-Means 클러스터·상권 기본값 |
| `GET /api/business-districts/?year=2024&industry=&metric=density\|sales\|footfall\|closure` | 상권 히트맵 데이터(실측/시뮬레이션 플래그 포함) |
| `GET /api/policy/?year=2024` | 복합 지원 필요 지수·고위험 셀·정책 방향 카드·성장 vs 지원 비교 |
| `GET /api/export/?format=csv\|json&dataset=stats\|policy\|districts` | 원자료·스코어링 결과 내보내기(CSV 2,080행 / JSON 475행) |
| `GET /api/filters/` | 필터 옵션·메타데이터(출처·기준일·한계) |
| `GET /api/districts/` | 자치구 경계 메타·LQ |

응답은 모두 `NaN → null` 로 정리된 순수 JSON이며, 잘못된 `year`/`district`/`industry` 는 기본값으로 안전하게 폴백합니다.

---

## 8. 테스트 · CI

```bash
python manage.py check          # 0 issues
python -m pytest tests -q       # 37 passed
python manage.py test insight   # 21 tests OK
```

- **pytest (`tests/test_analytics.py`)** — 데이터 무결성(2,080행·연도별 서울 합계·산업 합=합계·자치구 합=서울·보고서 표기값 일치),
  성장률 공식, LQ 항등식(Σ x_di/X_i = 1), HHI 공식·범위, 복합 스코어링(가중치 합 1, 플래그 다중 지표 조건,
  "사업체만 감소한 셀은 비플래그", 초소규모 업종 비지배, 가중평균 구 지수), 보고서 생성·내보내기
- **Django (`insight/tests.py`)** — 전 화면 200 응답, API JSON 스키마·필터·비교(`a=강남구&b=금천구`)·내보내기(CSV 2,080행/JSON 475행),
  보고서 다운로드, `build_dataset` 적재 건수(26·20·2,080·25)
- **GitHub Actions CI** (`.github/workflows/ci.yml`) — `manage.py check` → `pytest tests -q` → `manage.py test insight` → `makemigrations --check --dry-run`

![GitHub Actions CI 통과](docs/screenshots/08_github_actions_ci.png)

> CI #1 (`ci: add GitHub Actions workflow`) **Success** — 57s · 모든 단계 통과 (`https://github.com/kgs3770/seoulbiz-insight/actions`)

`docs/ci.yml.example` 은 같은 워크플로의 참고 사본입니다(저장소의 실제 워크플로는 GitHub 웹 UI에서 커밋한 `.github/workflows/ci.yml`).

---

## 9. 프로젝트 구조

```
seoulbiz-insight/
├── manage.py · requirements.txt · pytest.ini · LICENSE
├── seoulbiz/                 Django 설정 (settings·urls·wsgi·asgi)
├── insight/                  앱: 분석 엔진·뷰·API·모델·템플릿·정적 파일
│   ├── analytics.py          개요/지도/업종/지역/LQ·HHI/상권/정책/내보내기
│   ├── scoring.py            복합 지원 필요 지수·고위험 모니터링
│   ├── reporting.py · md.py  자동 보고서 2종 + Markdown 렌더
│   ├── views.py · api.py · urls.py · models.py · tests.py
│   ├── templates/insight/    base · overview · industries · districts · policy · report
│   ├── static/insight/       css/style.css · js/{common,overview,industries,districts,policy}.js · vendor/d3.v7.min.js
│   └── management/commands/  build_dataset · generate_reports
├── collectors/               seoul_open_data.py · kosis_api.py  (API 키 연동 수집기)
├── scripts/                  parse_seoul_business_reports.py · build_processed_data.py · capture_screenshots.py · run_all.sh
├── data/
│   ├── raw/                  원본 PDF·GeoJSON (대용량 PDF는 gitignore)
│   └── processed/            seoul_business_stats.csv(실측 2,080행) · districts.csv · districts_geo.json · supplementary_indicators.csv · metadata.json
├── reports/                  seoul_industry_growth_report.md · seoul_policy_proposal.md
├── docs/
│   ├── screenshots/          01_overview_map · 02_industries_growth · 03_district_compare · 04_policy_proposal · 05_report (+06_lq_heatmap · 07_business_district · 08_github_actions_ci)
│   └── ci.yml.example        GitHub Actions 워크플로 참고 사본 (실제 워크플로는 .github/workflows/ci.yml)
└── tests/                    test_analytics.py (pytest 37)
```

---

## 10. 데이터 한계 및 윤리적 표기

- **제11차 분류 개편(2024년\~)**: 2024년 기준 보고서부터 제11차 한국표준산업분류 적용 — 우편업이 J(정보통신업)→H(운수·창고업),
  사회보장보험이 K(금융·보험업)→O(공공행정)으로 이동. **J·H·K·O의 2024년 증감률은 분류 개편 효과를 포함**하므로
  화면·보고서에서 `⚠` 로 표시하고 2023년(제10차 일관 비교) 증감률을 함께 제공합니다.
- **SBR 전환(2020년\~)**: 기업통계등록부 기반 등록조사로 전환되어 2019년 이전과 직접 비교 부적절.
- **비공개 셀(×)**: 사업체 2개 이하 셀은 비밀보호로 비공개 → 결측 처리, 합계 계산 시 0으로 처리(서울 합계는 보고서 표기값과 오차 0 검증).
- **내재적 한계**: 사업체조사는 연 1회(12/31 기준) 횡단면 조사로 월별·분기 변동과 개업·폐업 동태를 직접 보여주지 않으며,
  매출액은 공표 표에 포함되지 않아 본 분석은 사업체 수·종사자 수 기반입니다.
- **시뮬레이션 지표**: 매출·유동인구·폐업률·개업률은 API 키 미연동 시 시뮬레이션이며 모든 화면에 배지로 명시. 실측 통계로 오인되지 않도록
  배지·배너·README·보고서에 반복 표기하고, API 연동 시 같은 스키마로 자동 교체됩니다.
- **개인정보**: 개인 이름·연락처 등 불필요한 개인정보는 어디에도 포함하지 않았습니다.
- **해석 원칙**: "사업체 수 감소만으로 위기 단정 금지" — 모든 위험 판단은 복합 지표·다중 조건으로만 수행합니다.

---

## 11. 직무 연계 포인트

| 기관/직무 | 연계 포인트 |
| --- | --- |
| **서울연구원** (도시·경제 연구) | 서울 25개 자치구 × 19개 산업 실측 패널 구축, LQ·HHI·4분면·복합 위험도 등 경제학 정량 지표 적용, 정책 제안 보고서 자동 생성 |
| **서울경제진흥원 / 소상공인시장진흥공단** | 자치구·업종 단위 지원 우선순위(고위험 모니터링 60개 구×업종) 도출, 경영 컨설팅·판로·디지털 전환·고용 유지 방향 매핑 |
| **서울AI재단 / 데이터 분석 직무** | 수집(파싱·공개 API) → ETL → 지표 설계 → 스코어링 → 시각화(D3) → REST API → 보고서 → 테스트·CI까지 **재현 가능한 풀스택 데이터 파이프라인** |
| **공공데이터·BI 분석** | 데이터 진실성 원칙(실측 vs 시뮬레이션 구분, 출처·기준일·한계 명시), API 키 연동형 수집기, 자동 보고서·내보내기 |
| **경제학 전공 역량** | 성장률·CAGR, 입지계수(LQ), 허핀달-허쉬만 지수(HHI), 다중 지표 복합 스코어링, 분류 개편·모집단 전환 등 통계 해석 주의 반영 |

---

*데이터 출처: 서울특별시 사업체조사(서울특별시 데이터전략과, 승인번호 제201005호) · 경계: southkorea/seoul-maps · 라이선스: MIT (코드), 데이터는 공공누리 제1유형(출처표시)*
