#!/usr/bin/env python3
"""KOSIS(국가데이터처) Open API 수집기 — 서울 사업체조사 시계열 교체·확장용.

인증키 발급: https://kosis.kr/openapi → 인증키 신청(무료)
사용 예:
    export KOSIS_API_KEY=your_key
    python collectors/kosis_api.py --tbl INH_1K52D08_11 --org 101 --year 2020-2024 \
        --out data/processed/kosis_seoul_industry_series.csv

대상 표(예):
  - 101.INH_1K52D08_11  서울특별시·산업별 사업체수, 종사자수 및 매출액(’20~ , 등록기반·10차/11차)
  - 201.DT_201004_O0400042002  사업체현황(산업대분류별 구별) — 서울특별시 기본통계
  - 101.INH_1K52B01_11  서울특별시 산업·사업체구분별 사업체수, 종사자수

출력: long-format CSV
  year, region, industry_code, industry_name, establishments, workers, source_tbl

본 프로젝트의 기본 데이터(2021~2024, 자치구×산업대분류 실측)는 서울시 사업체조사 보고서 PDF를
파싱한 data/processed/seoul_business_stats.csv 이며, 이 수집기로 KOSIS 시계열을 추가 검증·
교체할 수 있다.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KOSIS_URL = "https://kosis.kr/openapi/Param/statisticsParameterData.do"


def fetch_table(api_key: str, org_id: str, tbl_id: str, start: int = 1, end: int = 500) -> list[dict]:
    """KOSIS 통계표를 JSON으로 조회한다(모든 분류·시점)."""
    params = {
        "method": "getList",
        "apiKey": api_key,
        "itmId": "ALL",
        "objL1": "ALL",
        "objL2": "ALL",
        "objL3": "ALL",
        "objL4": "ALL",
        "objL5": "ALL",
        "objL6": "ALL",
        "objL7": "ALL",
        "objL8": "ALL",
        "objL9": "ALL",
        "objL10": "ALL",
        "objL11": "ALL",
        "format": "json",
        "jsonVD": "Y",
        "prdSe": "Y",
        "newEstPrdCnt": "7",
        "orgId": org_id,
        "tblId": tbl_id,
        "startCount": str(start),
        "endCount": str(end),
    }
    url = KOSIS_URL + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "seoulbiz-insight-collector/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode("utf-8"))
    if isinstance(data, dict) and data.get("err"):
        raise RuntimeError(f"KOSIS error {data.get('err')}: {data.get('errMsg')}")
    return data


def to_long(rows: list[dict], tbl_id: str) -> list[dict]:
    """KOSIS 응답(행=분류×시점)을 long format으로 변환.

    응답 예: {"TBL_ID":..., "PRD_DE":"2024", "C1_OBJ_NM":"산업별", "C1_NM":"제조업",
              "ITM_NM":"사업체수", "DT":"62032", ...}
    분류명(C*_NM) 중 산업대분류명은 19개 대분류와 매칭되며, ITM_NM 이 사업체수/종사자수인 행만 사용한다.
    """
    out: list[dict] = []
    for r in rows:
        itm = str(r.get("ITM_NM", ""))
        if not any(k in itm for k in ("사업체수", "종사자수")):
            continue
        names = [str(r.get(k, "")) for k in ("C1_NM", "C2_NM", "C3_NM") if r.get(k)]
        region = next((n for n in names if n.endswith("구") or n in ("서울특별시", "서울")), "")
        industry = names[-1] if names else ""
        out.append({
            "year": str(r.get("PRD_DE", ""))[:4],
            "region": region,
            "industry_name": industry,
            "metric": itm,
            "value": r.get("DT", ""),
            "source_tbl": tbl_id,
        })
    return out


def main():
    ap = argparse.ArgumentParser(description="KOSIS Open API 수집기")
    ap.add_argument("--tbl", required=True, help="tblId (예: INH_1K52D08_11)")
    ap.add_argument("--org", required=True, help="orgId (예: 101 국가데이터처, 201 서울특별시)")
    ap.add_argument("--out", default=str(ROOT / "data" / "processed" / "kosis_series.csv"))
    ap.add_argument("--key", default=os.environ.get("KOSIS_API_KEY", ""))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.dry_run:
        print(f"orgId={args.org} tblId={args.tbl} → {args.out}")
        print("KOSIS_URL:", KOSIS_URL)
        return
    if not args.key:
        print("[안내] KOSIS_API_KEY 환경변수가 없습니다.\n"
              "  - 인증키: https://kosis.kr/openapi → 인증키 신청(무료)\n"
              "  - 예: KOSIS_API_KEY=... python collectors/kosis_api.py --org 101 --tbl INH_1K52D08_11", file=sys.stderr)
        sys.exit(2)

    rows = fetch_table(args.key, args.org, args.tbl)
    long = to_long(rows, args.tbl)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["year", "region", "industry_name", "metric", "value", "source_tbl"])
        w.writeheader()
        w.writerows(long)
    print(f"저장 완료: {out} ({len(long)} rows / raw {len(rows)})")


if __name__ == "__main__":
    main()
