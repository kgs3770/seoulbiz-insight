#!/usr/bin/env python3
"""서울특별시 사업체조사 보고서(PDF) 통계표 파서.

원본: 서울특별시 사업체조사 보고서 (각 연도 기준)
  - 2024년 기준: 2025년 조사(조사기준시점 2024-12-31), 제11차 한국표준산업분류
  - 2023년 기준: 2024년 조사(조사기준시점 2023-12-31), 제10차 한국표준산업분류
  - 2022년 기준: 2023년 조사(조사기준시점 2022-12-31), 제10차 한국표준산업분류
  - 2021년 기준: 2022년 조사(조사기준시점 2021-12-31), 제10차 한국표준산업분류

대상 표: "1. 산업대분류 및 서울특별시 구별 현황" (4쪽 구성, 19개 산업대분류 A~S)
  p9: 합계(사업체·종사자) + A, B, C, D
  p10: E, F, G, H, I
  p11: J, K, L, M, N
  p12: O, P, Q, R, S

출력: data/processed/seoul_business_stats.csv
  year, district, district_code, industry_code, industry_name,
  establishments, workers, suppressed_cells
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)

# 자치구 (표준명) → 행정표준코드 5자리 (GeoJSON properties.code와 동일)
DISTRICTS = {
    "종로구": "11010", "중구": "11020", "용산구": "11030",
    "성동구": "11040", "광진구": "11050", "동대문구": "11060",
    "중랑구": "11070", "성북구": "11080", "강북구": "11090",
    "도봉구": "11100", "노원구": "11110", "은평구": "11120",
    "서대문구": "11130", "마포구": "11140", "양천구": "11150",
    "강서구": "11160", "구로구": "11170", "금천구": "11180",
    "영등포구": "11190", "동작구": "11200", "관악구": "11210",
    "서초구": "11220", "강남구": "11230", "송파구": "11240",
    "강동구": "11250",
}
DISTRICT_BY_ENG = {
    "Jongno-gu": "종로구", "Jung-gu": "중구", "Yongsan-gu": "용산구",
    "Seongdong-gu": "성동구", "Gwangjin-gu": "광진구", "Dongdaemun-gu": "동대문구",
    "Jungnang-gu": "중랑구", "Seongbuk-gu": "성북구", "Gangbuk-gu": "강북구",
    "Dobong-gu": "도봉구", "Nowon-gu": "노원구", "Eunpyeong-gu": "은평구",
    "Seodaemun-gu": "서대문구", "Mapo-gu": "마포구", "Yangcheon-gu": "양천구",
    "Gangseo-gu": "강서구", "Guro-gu": "구로구", "Geumcheon-gu": "금천구",
    "Yeongdeungpo-gu": "영등포구", "Dongjak-gu": "동작구", "Gwanak-gu": "관악구",
    "Seocho-gu": "서초구", "Gangnam-gu": "강남구", "Songpa-gu": "송파구",
    "Gangdong-gu": "강동구",
}

# 제11차 한국표준산업분류 산업대분류 (2024년 기준 보고서 표기)
INDUSTRIES = [
    ("A", "농업, 임업 및 어업", "농림어업"),
    ("B", "광업", "광업"),
    ("C", "제조업", "제조업"),
    ("D", "전기, 가스, 증기 및 공기조절 공급업", "전기가스"),
    ("E", "수도, 하수 및 폐기물 처리, 원료 재생업", "수도환경"),
    ("F", "건설업", "건설업"),
    ("G", "도매 및 소매업", "도소매업"),
    ("H", "운수 및 창고업", "운수창고업"),
    ("I", "숙박 및 음식점업", "숙박음식점업"),
    ("J", "정보통신업", "정보통신업"),
    ("K", "금융 및 보험업", "금융보험업"),
    ("L", "부동산업", "부동산업"),
    ("M", "전문, 과학 및 기술 서비스업", "전문과학기술"),
    ("N", "사업시설 관리, 사업 지원 및 임대 서비스업", "사업시설지원"),
    ("O", "공공행정, 국방 및 사회보장 행정", "공공행정"),
    ("P", "교육 서비스업", "교육서비스업"),
    ("Q", "보건업 및 사회복지 서비스업", "보건복지"),
    ("R", "예술, 스포츠 및 여가관련 서비스업", "예술스포츠여가"),
    ("S", "협회 및 단체, 수리 및 기타 개인 서비스업", "협회기타서비스"),
]
# 각 표 쪽의 5개 세트 (p9는 합계 2열 + A~D 8열)
PAGE_SETS = ["TOTAL", "A", "B", "C", "D"]  # placeholder; 실제 처리는 PAGE_SETS_BY_ORDER

PAGE_SETS_ORDER = [
    ["TOTAL", "A", "B", "C", "D"],
    ["E", "F", "G", "H", "I"],
    ["J", "K", "L", "M", "N"],
    ["O", "P", "Q", "R", "S"],
]

NUM_RE = re.compile(r"^[\d,]+$")
SUPPRESSED = {"갬", "×", "x", "X"}


def _clean_num(tok: str):
    """숫자 토큰 → (값, suppressed 여부). 비공개(×)는 (None, True), 없음(-)은 (None, False)."""
    if tok in SUPPRESSED:
        return None, True
    if tok in ("-", "—"):
        return None, False
    if NUM_RE.match(tok):
        return int(tok.replace(",", "")), False
    return None, False


def _find_header(words):
    """표 헤더 줄(Estab. / Workers 10개)을 찾아 (centers, header_y, first_x0) 반환."""
    toks = [w for w in words if w[4] in ("Estab.", "Workers")]
    buckets: dict[int, list] = {}
    for w in toks:
        buckets.setdefault(round(w[1]), []).append(w)
    best = None
    for yk, ws in buckets.items():
        if len(ws) == 10 and (best is None or yk > best[0]):
            best = (yk, ws)
    if best is None:
        raise ValueError(f"헤더 10컬럼을 찾지 못함 (후보 {[len(v) for v in buckets.values()]})")
    yk, ws = best
    ws = sorted(ws, key=lambda w: w[0])
    centers = [(w[0] + w[2]) / 2 for w in ws]
    header_y = sum(w[1] for w in ws) / len(ws)
    return centers, header_y, min(w[0] for w in ws)


def _is_hangul_word(txt: str) -> bool:
    return bool(re.fullmatch(r"[가-힣]+", txt))


def _anchors_korean(words, header_y, boundary_x):
    """한글 이름 페이지: 첫 숫자열 왼쪽 경계 밖(x1 <= boundary_x)의 한글 토큰으로 구명 재구성."""
    groups: dict[int, list] = {}
    for w in words:
        x0, y0, x1, y1, txt = w[0], w[1], w[2], w[3], w[4]
        if y0 <= header_y + 3 or x1 > boundary_x:
            continue
        if not _is_hangul_word(txt):
            continue
        groups.setdefault(round(y0), []).append(w)
    anchors = []
    for yk in sorted(groups):
        ws = sorted(groups[yk], key=lambda w: w[0])
        name = "".join(w[4] for w in ws)
        if name == "서울특별시" or name in DISTRICTS:
            anchors.append((min(w[1] for w in ws), name))
    return anchors


def _anchors_english(words, header_y):
    anchors = []
    for w in words:
        if w[1] <= header_y + 3:
            continue
        t = w[4].strip()
        if t == "Seoul":
            anchors.append((w[1], "서울특별시"))
        elif t in DISTRICT_BY_ENG:
            anchors.append((w[1], DISTRICT_BY_ENG[t]))
    anchors.sort(key=lambda a: a[0])
    return anchors


def parse_page(page, set_order: int, year: int):
    words = page.get_text("words")
    centers, header_y, first_x0 = _find_header(words)
    ncols = len(centers)  # 10
    boundary_x = first_x0 - 8

    anchors = _anchors_korean(words, header_y, boundary_x)
    name_lang = "ko"
    if len(anchors) < 26:
        anchors = _anchors_english(words, header_y)
        name_lang = "en"
    if len(anchors) != 26:
        raise ValueError(f"{year} 세트{set_order} 앵커 수 {len(anchors)} (기대 26, lang={name_lang})")

    sets = PAGE_SETS_ORDER[set_order]
    rows = []
    for i, (ay, name) in enumerate(anchors):
        y_next = anchors[i + 1][0] if i + 1 < len(anchors) else 1e9
        band = [w for w in words if ay - 4 <= w[1] < y_next - 4 and w[1] > header_y + 3]
        cells: list[list] = [[] for _ in range(ncols)]
        for w in band:
            txt = w[4]
            if name_lang == "ko" and w[2] <= boundary_x:
                continue
            if name_lang == "en" and (txt == "Seoul" or txt in DISTRICT_BY_ENG):
                continue
            if not (NUM_RE.match(txt) or txt in SUPPRESSED or txt in ("-", "—")):
                continue
            cx = (w[0] + w[2]) / 2
            j = min(range(ncols), key=lambda k: abs(centers[k] - cx))
            cells[j].append(txt)
        vals = []
        supp = 0
        for j in range(ncols):
            toks = cells[j]
            v = None
            if toks:
                v, is_supp = _clean_num(toks[0])
                if is_supp:
                    supp += 1
            vals.append(v)
        rec = {"year": year, "district": name, "suppressed": supp}
        for k, ind in enumerate(sets):
            if ind == "TOTAL":
                rec["total_estab"] = vals[0]
                rec["total_workers"] = vals[1]
            else:
                rec[ind] = (vals[2 * k], vals[2 * k + 1])
        rows.append(rec)
    return rows


def parse_report(pdf_path: Path, year: int):
    doc = pymupdf.open(str(pdf_path))
    table_pages = []
    for i in range(0, min(len(doc), 80)):
        t = doc[i].get_text()
        if "Estab." in t and "Workers" in t and "사업체수" in t:
            table_pages.append(i)
    if len(table_pages) < 4:
        raise ValueError(f"{pdf_path.name}: 표 페이지 4개를 찾지 못함 ({table_pages})")
    table_pages = table_pages[:4]
    merged: dict[str, dict] = {}
    for k, pi in enumerate(table_pages):
        rows = parse_page(doc[pi], k, year)
        for r in rows:
            d = merged.setdefault(r["district"], {"year": year, "district": r["district"],
                                                   "suppressed": 0, "values": {}, "total": None})
            d["suppressed"] += r["suppressed"]
            for code, _, _ in INDUSTRIES:
                if code in r:
                    d["values"][code] = r[code]
            if r.get("total_estab") is not None:
                d["total"] = (r["total_estab"], r["total_workers"])
    return merged


def main():
    reports = [
        (2024, RAW / "seoul_biz_report_2024.pdf"),
        (2023, RAW / "seoul_biz_2023_seocho.pdf"),
        (2022, RAW / "seoul_biz_report_2022.pdf"),
        (2021, RAW / "seoul_biz_report_2021.pdf"),
    ]
    out_rows = []
    for year, path in reports:
        if not path.exists():
            print(f"[skip] {year}: {path} 없음", file=sys.stderr)
            continue
        merged = parse_report(path, year)
        print(f"[{year}] districts parsed: {len(merged)}")
        for dname in ["서울특별시"] + list(DISTRICTS):
            if dname not in merged:
                print("  [missing]", dname)
                continue
            m = merged[dname]
            total_estab, total_workers = m["total"] if m.get("total") else (None, None)
            s_est = sum((v[0] or 0) for v in m["values"].values())
            s_wrk = sum((v[1] or 0) for v in m["values"].values())
            if dname == "서울특별시":
                print(f"   서울특별시 total estab={total_estab:,} (sum={s_est:,}, diff={total_estab-s_est}) "
                      f"workers={total_workers:,} (sum={s_wrk:,}, diff={total_workers-s_wrk})")
            elif total_estab is not None and abs((total_estab - s_est)) > 40:
                print(f"   [check] {dname}: total={total_estab:,} sum={s_est:,} diff={total_estab-s_est}")
            dc = "00000" if dname == "서울특별시" else DISTRICTS[dname]
            for code, full, short in INDUSTRIES:
                est, wrk = m["values"].get(code, (None, None))
                out_rows.append({
                    "year": year, "district": dname, "district_code": dc,
                    "industry_code": code, "industry_name": full,
                    "establishments": "" if est is None else est,
                    "workers": "" if wrk is None else wrk,
                    "suppressed_cells": m["suppressed"],
                })
            out_rows.append({
                "year": year, "district": dname, "district_code": dc,
                "industry_code": "ALL", "industry_name": "전 산업",
                "establishments": "" if total_estab is None else total_estab,
                "workers": "" if total_workers is None else total_workers,
                "suppressed_cells": m["suppressed"],
            })

    out_csv = OUT / "seoul_business_stats.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["year", "district", "district_code", "industry_code",
                                          "industry_name", "establishments", "workers",
                                          "suppressed_cells"])
        w.writeheader()
        w.writerows(out_rows)
    print("saved", out_csv, len(out_rows), "rows")


if __name__ == "__main__":
    main()
