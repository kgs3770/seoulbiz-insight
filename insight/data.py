"""데이터 로딩 계층 — data/processed/*.csv 를 읽어 DataFrame/dict로 제공한다.

모든 수치는 서울특별시 사업체조사 보고서(2021~2024년 기준)에서 파싱한 실측값이다.
상권 보완 지표(supplementary_indicators.csv)만 is_simulated=1 로 표시된 시뮬레이션이다.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import pandas as pd
from django.conf import settings

YEARS = [2021, 2022, 2023, 2024]
LATEST_YEAR = 2024
SEOUL = "서울특별시"

# 19개 산업대분류 메타 (표시명·약칭·대분류 그룹)
INDUSTRY_ORDER = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R", "S"]
INDUSTRY_META: dict[str, dict] = {
    "A": {"name": "농업, 임업 및 어업", "short": "농림어업", "group": "문화·기타"},
    "B": {"name": "광업", "short": "광업", "group": "제조·건설"},
    "C": {"name": "제조업", "short": "제조업", "group": "제조·건설"},
    "D": {"name": "전기, 가스, 증기 및 공기조절 공급업", "short": "전기·가스", "group": "제조·건설"},
    "E": {"name": "수도, 하수 및 폐기물 처리, 원료 재생업", "short": "수도·환경", "group": "제조·건설"},
    "F": {"name": "건설업", "short": "건설업", "group": "제조·건설"},
    "G": {"name": "도매 및 소매업", "short": "도소매업", "group": "유통·소비"},
    "H": {"name": "운수 및 창고업", "short": "운수·창고", "group": "유통·소비"},
    "I": {"name": "숙박 및 음식점업", "short": "숙박·음식점", "group": "유통·소비"},
    "J": {"name": "정보통신업", "short": "정보통신", "group": "지식서비스"},
    "K": {"name": "금융 및 보험업", "short": "금융·보험", "group": "지식서비스"},
    "L": {"name": "부동산업", "short": "부동산", "group": "부동산·사업지원"},
    "M": {"name": "전문, 과학 및 기술 서비스업", "short": "전문·과학기술", "group": "지식서비스"},
    "N": {"name": "사업시설 관리, 사업 지원 및 임대 서비스업", "short": "사업시설·지원", "group": "부동산·사업지원"},
    "O": {"name": "공공행정, 국방 및 사회보장 행정", "short": "공공행정", "group": "공공·복지"},
    "P": {"name": "교육 서비스업", "short": "교육서비스", "group": "공공·복지"},
    "Q": {"name": "보건업 및 사회복지 서비스업", "short": "보건·복지", "group": "공공·복지"},
    "R": {"name": "예술, 스포츠 및 여가관련 서비스업", "short": "예술·스포츠·여가", "group": "문화·기타"},
    "S": {"name": "협회 및 단체, 수리 및 기타 개인 서비스업", "short": "협회·기타서비스", "group": "문화·기타"},
}
INDUSTRY_CODES = INDUSTRY_ORDER[:]
GROUP_ORDER = ["제조·건설", "유통·소비", "부동산·사업지원", "지식서비스", "공공·복지", "문화·기타"]
QUADRANTS = ["동반성장", "규모화", "과밀경쟁", "위기주의"]
QUADRANT_DESC = {
    "동반성장": "사업체·종사자 모두 증가 — 확장 국면",
    "규모화": "사업체는 감소, 종사자 증가 — 구조조정·생산성 개선 신호",
    "과밀경쟁": "사업체는 증가, 종사자 감소 — 신규 진입은 많으나 고용 창출 약함",
    "위기주의": "사업체·종사자 모두 감소 — 다중 지표 추가 확인 필요",
}

DATA_DIR = Path(settings.DATA_DIR)


@lru_cache(maxsize=1)
def load_stats() -> pd.DataFrame:
    """tidy 통계표: year, district, district_code, industry_code, industry_name, establishments, workers."""
    df = pd.read_csv(DATA_DIR / "seoul_business_stats.csv", dtype={"district_code": str})
    df["establishments"] = pd.to_numeric(df["establishments"], errors="coerce")
    df["workers"] = pd.to_numeric(df["workers"], errors="coerce")
    df["year"] = df["year"].astype(int)
    return df


@lru_cache(maxsize=1)
def load_districts() -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / "districts.csv", dtype={"district_code": str})
    return df.sort_values("district_code").reset_index(drop=True)


@lru_cache(maxsize=1)
def load_geo() -> dict:
    return json.loads((DATA_DIR / "districts_geo.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_supplementary() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / "supplementary_indicators.csv", dtype={"district_code": str})


@lru_cache(maxsize=1)
def load_metadata() -> dict:
    return json.loads((DATA_DIR / "metadata.json").read_text(encoding="utf-8"))


def district_names() -> list[str]:
    return load_districts()["district"].tolist()


def clear_caches() -> None:
    for fn in (load_stats, load_districts, load_geo, load_supplementary, load_metadata):
        fn.cache_clear()
