#!/usr/bin/env python3
"""서울 열린데이터광장(data.seoul.go.kr) 수집기 — 상권 보완 지표를 실측값으로 교체.

인증키 발급: https://data.seoul.go.kr → 마이페이지 → 인증키 신청(무료)
사용 예:
    export SEOUL_OPEN_API_KEY=your_key
    python collectors/seoul_open_data.py --year 2024

수집 흐름(API 키가 있으면):
  1) 서울시 상권분석서비스(추정매출)  → 자치구별 매출 합계 → sales_index (0~100 정규화)
  2) 서울시 상권분석서비스(길단위인구) → 자치구별 유동인구 → footfall_index (0~100 정규화)
  3) 서울시 상권분석서비스(점포)      → 점포 수·개업·폐업 → opening_rate_pct / closure_rate_pct
  4) data/processed/supplementary_indicators.csv 를 is_simulated=0 으로 덮어쓴다.

인증키가 없으면 아무것도 덮어쓰지 않고 안내만 출력한다(현재 파일은 build_processed_data.py가
만든 결정론적 시뮬레이션 값이며 앱·보고서에서 항상 '시뮬레이션'으로 표시된다).

주의: 서울시 API 서비스명은 개편될 수 있으므로, 발급 후 열린데이터광장의
'서울시 상권분석서비스' 상세 페이지에서 서비스명(URL 경로)을 확인해 아래 SERVICES 를 맞춘다.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "supplementary_indicators.csv"
BASE = "http://openapi.seoul.go.kr:8088"
MAX_ROWS = 1000  # 한 번의 요청 최대(서울시 API 규격)

# 서울시 상권분석서비스(행정동 단위 분기) 서비스명 — 열린데이터광장 상세 페이지에서 확인/수정
SERVICES = {
    "sales": "VwsmTrdarSelngQq",     # 추정매출-행정동
    "footfall": "VwsmTrdarFlpopQq",  # 길단위인구(유동인구)-행정동
    "store": "VwsmTrdarStorQq",      # 점포-행정동
}

# 서울시 상권분석서비스 분기 코드(예: 20241 = 2024년 1분기). 최신 연도 4개 분기 합산.
QUARTERS_BY_YEAR = {
    2024: ["20241", "20242", "20243", "20244"],
    2023: ["20231", "20232", "20233", "20234"],
}


def _get(key: str, service: str, start: int, end: int, extra: str = "") -> dict:
    url = f"{BASE}/{key}/json/{service}/{start}/{end}/{extra}"
    req = urllib.request.Request(url, headers={"User-Agent": "seoulbiz-insight-collector/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_service(key: str, service: str) -> list[dict]:
    """서비스 전체 행을 페이지네이션으로 수집한다."""
    rows: list[dict] = []
    start = 1
    while True:
        payload = _get(key, service, start, start + MAX_ROWS - 1)
        block = payload.get(service) or {}
        if "row" not in block:
            # 오류 응답: {"RESULT": {"CODE": "...", "MESSAGE": "..."}}
            msg = payload.get("RESULT", payload)
            raise RuntimeError(f"{service}: {msg}")
        rows.extend(block["row"])
        if len(block["row"]) < MAX_ROWS:
            break
        start += MAX_ROWS
    return rows


def _district(row: dict) -> str | None:
    """행에서 자치구명 추출 (상권분석서비스 필드명 예: '자치구 코드 명')."""
    for k in ("자치구 코드 명", "자치구_코드_명", "자치구명"):
        if row.get(k):
            v = str(row[k]).strip()
            return v if v.endswith("구") else None
    return None


def _num(v) -> float:
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return 0.0


def collect_sales(key: str, year: int) -> dict[str, float]:
    quarters = QUARTERS_BY_YEAR.get(year, [])
    totals: dict[str, float] = defaultdict(float)
    for q in quarters:
        for row in fetch_service(key, f"{SERVICES['sales']}/{q}"):
            d = _district(row)
            if d:
                totals[d] += _num(row.get("당월_매출_금액", row.get("당월매출금액", 0)))
    return totals


def collect_footfall(key: str, year: int) -> dict[str, float]:
    quarters = QUARTERS_BY_YEAR.get(year, [])
    totals: dict[str, float] = defaultdict(float)
    for q in quarters:
        for row in fetch_service(key, f"{SERVICES['footfall']}/{q}"):
            d = _district(row)
            if d:
                totals[d] += _num(row.get("총_유동인구_수", row.get("길단위_유동인구_수", 0)))
    return totals


def collect_store(key: str, year: int) -> dict[str, dict[str, float]]:
    quarters = QUARTERS_BY_YEAR.get(year, [])
    out: dict[str, dict[str, float]] = defaultdict(lambda: {"open": 0.0, "close": 0.0, "total": 0.0})
    for q in quarters:
        for row in fetch_service(key, f"{SERVICES['store']}/{q}"):
            d = _district(row)
            if not d:
                continue
            out[d]["open"] += _num(row.get("개업_점포_수", 0))
            out[d]["close"] += _num(row.get("폐업_점포_수", 0))
            out[d]["total"] += _num(row.get("점포_수", 0))
    return out


def _norm100(values: dict[str, float]) -> dict[str, float]:
    if not values:
        return {}
    lo, hi = min(values.values()), max(values.values())
    if hi <= lo:
        return {k: 50.0 for k in values}
    return {k: round((v - lo) / (hi - lo) * 100.0, 1) for k, v in values.items()}


def main():
    ap = argparse.ArgumentParser(description="서울 열린데이터광장 상권 보완 지표 수집기")
    ap.add_argument("--year", type=int, default=2024)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--key", default=os.environ.get("SEOUL_OPEN_API_KEY", ""))
    ap.add_argument("--dry-run", action="store_true", help="API 호출 없이 설정만 확인")
    args = ap.parse_args()

    if args.dry_run:
        print("services:", SERVICES)
        print("year quarters:", QUARTERS_BY_YEAR.get(args.year))
        print("out:", args.out)
        return

    if not args.key:
        print("[안내] SEOUL_OPEN_API_KEY 환경변수가 없습니다.\n"
              "  - 인증키: https://data.seoul.go.kr → 마이페이지 → 인증키 신청(무료)\n"
              "  - 현재 data/processed/supplementary_indicators.csv 는 시뮬레이션(is_simulated=1) 값입니다.\n"
              "  - 키를 넣고 다시 실행하면 실측값(is_simulated=0)으로 교체됩니다.", file=sys.stderr)
        sys.exit(2)

    base_csv = Path(args.out)
    districts = []
    if base_csv.exists():
        with base_csv.open(encoding="utf-8") as f:
            districts = [r["district"] for r in csv.DictReader(f)]
    if not districts:
        print("[오류] 먼저 scripts/build_processed_data.py 로 기본 산출물을 만드세요.", file=sys.stderr)
        sys.exit(1)

    sales = _norm100(collect_sales(args.key, args.year))
    foot = _norm100(collect_footfall(args.key, args.year))
    store = collect_store(args.key, args.year)

    out_rows = []
    for d in districts:
        st = store.get(d, {"open": 0.0, "close": 0.0, "total": 0.0})
        total = st["total"] or 0.0
        out_rows.append({
            "district": d, "district_code": "", "year": args.year,
            "sales_index": sales.get(d, ""),
            "footfall_index": foot.get(d, ""),
            "closure_rate_pct": round(st["close"] / total * 100.0, 2) if total else "",
            "opening_rate_pct": round(st["open"] / total * 100.0, 2) if total else "",
            "is_simulated": 0,
            "basis": "서울시 상권분석서비스(추정매출·길단위인구·점포) API 실측 수집",
        })
    # district_code 유지
    if base_csv.exists():
        with base_csv.open(encoding="utf-8") as f:
            codes = {r["district"]: r["district_code"] for r in csv.DictReader(f)}
        for r in out_rows:
            r["district_code"] = codes.get(r["district"], "")

    with base_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)
    print(f"저장 완료: {base_csv} ({len(out_rows)}개 자치구, is_simulated=0)")


if __name__ == "__main__":
    main()
