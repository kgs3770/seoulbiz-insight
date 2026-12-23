#!/usr/bin/env python3
"""원본 GeoJSON·통계 CSV를 분석용 산출물로 가공한다.

산출물 (data/processed/):
  - seoul_business_stats.csv   (parse_seoul_business_reports.py가 생성)
  - districts.csv              자치구 코드·면적·중심점(라벨 좌표)
  - districts_geo.json         자치구 경계 GeoJSON (프론트엔드 지도용)
  - supplementary_indicators.csv  상권 보완 지표(시뮬레이션, API 키 연동 시 대체)
  - metadata.json              출처·기준일·분류·한계
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)

GEO_SRC = RAW / "seoul_municipalities_geo_simple.json"

# 자치구별 대략적 면적 공식 계산용 상수 (서울 위도 기준)
KM_PER_LAT = 110.57
KM_PER_LON = 111.32 * math.cos(math.radians(37.55))


def ring_area_centroid(ring):
    """shoelace 공식으로 (면적 km², 무게중심 lon, lat) 계산."""
    pts = [(x * KM_PER_LON, y * KM_PER_LAT) for x, y in ring]
    a = 0.0
    cx = 0.0
    cy = 0.0
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        cross = x0 * y1 - x1 * y0
        a += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    a *= 0.5
    if abs(a) < 1e-12:
        return 0.0, ring[0][0], ring[0][1]
    cx /= 6 * a
    cy /= 6 * a
    return abs(a), cx / KM_PER_LON, cy / KM_PER_LAT


def enrichment():
    geo = json.loads(GEO_SRC.read_text(encoding="utf-8"))
    rows = []
    for feat in geo["features"]:
        props = feat["properties"]
        geom = feat["geometry"]
        polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        total_area = 0.0
        best = (0.0, None, None)
        for poly in polys:
            outer = poly[0]
            area, cx, cy = ring_area_centroid(outer)
            total_area += area
            if area > best[0]:
                best = (area, cx, cy)
        rows.append({
            "district": props["name"],
            "district_code": props["code"],
            "name_eng": props.get("name_eng", ""),
            "area_km2": round(total_area, 2),
            "centroid_lon": round(best[1], 5),
            "centroid_lat": round(best[2], 5),
        })
    rows.sort(key=lambda r: r["district_code"])
    with (OUT / "districts.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    # 지도 데이터(가벼운 사본)도 processed에 둔다
    (OUT / "districts_geo.json").write_text(json.dumps(geo, ensure_ascii=False), encoding="utf-8")
    return rows, geo


def _det_rand(seed_text: str) -> float:
    h = hashlib.sha256(seed_text.encode()).digest()
    return int.from_bytes(h[:4], "big") / 2 ** 32


def supplementary(districts, stats_csv):
    """상권 보완 지표(시뮬레이션).

    매출·유동인구·폐업률은 서울시 상권분석서비스 / 공공데이터 API 인증키가 있어야
    받을 수 있다. 인증키 미연동 상태에서는 실측 통계(사업체 밀도·증감률)를
    씨앗값으로 결정론적(deterministic) 시뮬레이션 값을 생성하되, is_simulated=1로
    명시해 화면·API·보고서에서 항상 '시뮬레이션' 배지로 구분한다.
    collectors/seoul_open_data.py에서 API 키를 넣고 수집하면 이 파일이 실측값으로 교체된다.
    """
    # 최신연도(2024) 구별 실측값을 씨앗으로 사용
    latest = {}
    with stats_csv.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["industry_code"] == "ALL":
                latest[(int(r["year"]), r["district"])] = (int(r["establishments"] or 0), int(r["workers"] or 0))
    max_est = max(v[0] for v in latest.values())
    rows = []
    for d in districts:
        name = d["district"]
        est, wrk = latest[(2024, name)]
        prev_est, prev_wrk = latest.get((2023, name), (est, wrk))
        dens = est / max(d["area_km2"], 0.1)  # 사업체/㎢
        dens_norm = min(dens / 3000.0, 1.0)  # 서울 최고 밀도 기준 0~1
        r1 = _det_rand(f"sales:{name}")
        r2 = _det_rand(f"foot:{name}")
        r3 = _det_rand(f"closure:{name}")
        r4 = _det_rand(f"open:{name}")
        sales = round(35 + 45 * dens_norm + 20 * r1, 1)          # 매출지수 0~100
        foot = round(30 + 40 * dens_norm + 30 * r2, 1)           # 유동인구지수 0~100
        closure = round(7.0 + 5.0 * (1 - dens_norm) * 0.5 + 3.0 * r3, 2)  # 연간 폐업률(%)
        opening = round(8.0 + 4.0 * r4 + 2.0 * dens_norm * 0.5, 2)       # 연간 개업률(%)
        rows.append({
            "district": name, "district_code": d["district_code"], "year": 2024,
            "sales_index": sales, "footfall_index": foot,
            "closure_rate_pct": closure, "opening_rate_pct": opening,
            "is_simulated": 1,
            "basis": "실측 사업체 수·면적·증감률 기반 결정론적 시뮬레이션(API 키 연동 시 교체)",
        })
    with (OUT / "supplementary_indicators.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return rows


def main():
    districts, geo = enrichment()
    print(f"districts: {len(districts)} (area sum {sum(d['area_km2'] for d in districts):.1f} km²)")
    stats_csv = OUT / "seoul_business_stats.csv"
    supp = supplementary(districts, stats_csv)
    print(f"supplementary indicators: {len(supp)} rows (is_simulated=1)")

    meta = {
        "project": "SeoulBiz Insight",
        "snapshot_date": "2024-12-31",
        "snapshot_label": "2024년 기준 (2025년 조사)",
        "years": [2021, 2022, 2023, 2024],
        "primary_source": {
            "name": "서울특별시 사업체조사 (서울특별시 사업체조사 보고서)",
            "publisher": "서울특별시 데이터전략과",
            "url": "https://data.seoul.go.kr/dataList/DT201004O0400042002/S/2/datasetView.do",
            "report_url": "http://stat.ep.go.kr/wt/wt20/wt204010.do?articleNo=266",
            "survey_stats_approval": "통계법 제15조·제17조·제18조 (승인번호 제201005호)",
            "units": {"establishments": "개", "workers": "명"},
            "years_used": {
                "2024": {"file": "seoul_biz_report_2024.pdf", "classification": "제11차 한국표준산업분류", "basis": "2024-12-31"},
                "2023": {"file": "seoul_biz_2023_seocho.pdf", "classification": "제10차 한국표준산업분류", "basis": "2023-12-31"},
                "2022": {"file": "seoul_biz_report_2022.pdf", "classification": "제10차 한국표준산업분류", "basis": "2022-12-31"},
                "2021": {"file": "seoul_biz_report_2021.pdf", "classification": "제10차 한국표준산업분류", "basis": "2021-12-31"},
            },
            "table": "'1. 산업대분류 및 서울특별시 구별 현황' (19개 산업대분류 A~S × 25개 자치구 + 서울특별시)",
            "suppression_rule": "사업체 2개 이하 셀은 비밀보호로 공개하지 않음(×). 본 데이터에서는 결측(None)으로 두고 합계 계산 시 0으로 처리",
        },
        "geo_source": {
            "name": "southkorea/seoul-maps (kostat/2013/json/seoul_municipalities_geo_simple.json)",
            "url": "https://github.com/southkorea/seoul-maps",
            "note": "2013년 기준 자치구 경계(행정구역 개편 없음). 면적·중심점은 경계 좌표에서 계산",
        },
        "supplementary": {
            "fields": ["sales_index", "footfall_index", "closure_rate_pct", "opening_rate_pct"],
            "is_simulated": True,
            "note": "서울시 상권분석서비스(추정매출·유동인구) 및 폐업률 통계는 공공데이터 API 인증키가 필요하여 "
                    "미연동 상태에서는 시뮬레이션 값으로 채움. collectors/seoul_open_data.py에 API 키를 설정해 실행하면 실측값으로 교체됨.",
        },
        "caveats": [
            "2024년 기준 보고서부터 제11차 한국표준산업분류가 적용되어 2023년 이하(제10차)와 산업대분류 경계가 일부 다를 수 있음(서울시는 2020~2023년 시계열을 제11차로 재분류하여 제공).",
            "2020년 기준 이후 기업통계등록부(SBR) 기반 등록조사로 전환되어 2019년 이전과 직접 비교는 부적절.",
            "사업체 수 증감만으로 업종의 위기를 단정하지 않으며, 종사자 수·특화도(LQ)·고용 규모·변동성을 함께 종합해 판단함.",
            "종사자 밀도는 '종사자 수 ÷ 자치구 면적(㎢)', 평균 종사자 규모는 '종사자 수 ÷ 사업체 수'로 계산.",
        ],
        "counts": {"districts": 25, "industries": 19, "years": 4, "records": 25 * 19 * 4},
    }
    (OUT / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("metadata saved")


if __name__ == "__main__":
    main()
