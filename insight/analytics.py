"""SeoulBiz Insight 분석 엔진.

모든 페이지·API·보고서가 이 모듈의 함수를 공유한다.
- 성장률: (당해연도 - 전년도) / 전년도 × 100
- LQ(입지계수): (지역 내 해당 산업 비중) / (서울 전체 해당 산업 비중)
- HHI(산업 집중도): Σ(산업별 비중)² × 10,000
- 복합 지원 필요 지수: scoring.build_cells()
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
import pandas as pd

from . import data as D
from . import scoring as S

SEOUL = D.SEOUL
ALL = "ALL"


# ---------------------------------------------------------------------------
# 공통 유틸
# ---------------------------------------------------------------------------
def clean_json(obj):
    """numpy/NaN 를 JSON 직렬화 가능한 순수 파이썬 타입으로 변환."""
    if obj is None or isinstance(obj, (str, bool)):
        return obj
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        v = float(obj)
        return None if (math.isnan(v) or math.isinf(v)) else round(v, 4)
    if isinstance(obj, (int,)):
        return obj
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_json(v) for v in obj]
    if isinstance(obj, (pd.Timestamp,)):
        return obj.isoformat()
    return str(obj)


@lru_cache(maxsize=1)
def _value_map() -> dict:
    """(year, district, industry_code) → (establishments, workers). 결측(×)은 0.0."""
    df = D.load_stats()
    m: dict[tuple[int, str, str], tuple[float, float]] = {}
    for r in df.itertuples(index=False):
        e = 0.0 if pd.isna(r.establishments) else float(r.establishments)
        w = 0.0 if pd.isna(r.workers) else float(r.workers)
        m[(int(r.year), r.district, r.industry_code)] = (e, w)
    return m


def _val(year: int | None, district: str, industry: str) -> tuple[float | None, float | None]:
    if year is None:
        return (None, None)
    return _value_map().get((year, district, industry), (0.0, 0.0))


def _pct(cur, prev) -> float | None:
    """(당해연도 - 전년도) / 전년도 × 100."""
    if cur is None or prev is None:
        return None
    if prev == 0:
        return None
    return (cur - prev) / prev * 100.0


def _norm_year(year) -> int:
    try:
        y = int(year)
    except (TypeError, ValueError):
        return D.LATEST_YEAR
    return y if y in D.YEARS else D.LATEST_YEAR


def _norm_industry(code) -> str | None:
    if code is None:
        return None
    c = str(code).strip().upper()
    return c if c in D.INDUSTRY_CODES else None


def _norm_district(name) -> str | None:
    if name is None:
        return None
    n = str(name).strip()
    if n in ("", "전체", "서울", "서울특별시", "ALL", "all"):
        return None
    return n if n in D.district_names() else None


def _hhi(shares_pct: list[float]) -> float:
    """HHI = Σ(비중)² × 10,000 (비중은 %값)."""
    return float(sum((s / 100.0) ** 2 for s in shares_pct) * 10000.0)


def _lq(x_di: float, x_d: float, X_i: float, X: float) -> float:
    """입지계수 = (지역 산업 비중) / (서울 산업 비중)."""
    if x_d <= 0 or X <= 0 or X_i <= 0:
        return 0.0
    return (x_di / x_d) / (X_i / X)


def filter_options() -> dict:
    meta = D.load_metadata()
    return {
        "years": D.YEARS,
        "latest_year": D.LATEST_YEAR,
        "districts": D.district_names(),
        "industries": [{"code": c, "name": D.INDUSTRY_META[c]["name"], "short": D.INDUSTRY_META[c]["short"],
                        "group": D.INDUSTRY_META[c]["group"]} for c in D.INDUSTRY_ORDER],
        "groups": D.GROUP_ORDER,
        "meta": {
            "snapshot_date": meta["snapshot_date"],
            "snapshot_label": meta["snapshot_label"],
            "source": meta["primary_source"]["name"],
            "publisher": meta["primary_source"]["publisher"],
            "classification_2024": "제11차 한국표준산업분류",
            "classification_note": meta["caveats"][0],
            "supplementary_simulated": meta["supplementary"]["is_simulated"],
            "supplementary_note": meta["supplementary"]["note"],
            "caveats": meta["caveats"],
        },
    }


# ---------------------------------------------------------------------------
# 1. 개요 대시보드
# ---------------------------------------------------------------------------
def overview(year=None, district=None, industry=None) -> dict:
    year = _norm_year(year)
    district = _norm_district(district)
    industry = _norm_industry(industry)
    prev = year - 1 if (year - 1) in D.YEARS else None

    scope_dist = district or SEOUL
    scope_ind = industry or ALL
    est, wrk = _val(year, scope_dist, scope_ind)
    est_prev, wrk_prev = _val(prev, scope_dist, scope_ind) if prev else (None, None)
    g_est = _pct(est, est_prev)
    g_wrk = _pct(wrk, wrk_prev)

    # 성장 업종 수: 선택 범위(구 또는 서울) 안에서 사업체·종사자 모두 증가한 업종
    growing = 0
    comparable = 0
    for code in D.INDUSTRY_CODES:
        e, w = _val(year, scope_dist, code)
        ep, wp = _val(prev, scope_dist, code) if prev else (None, None)
        ge, gw = _pct(e, ep), _pct(w, wp)
        if ge is not None and gw is not None:
            comparable += 1
            if ge > 0 and gw > 0:
                growing += 1

    cells = S.build_cells(year)
    scope_cells = cells[cells["district"] == district] if district else cells
    if industry:
        scope_cells = scope_cells[scope_cells["industry_code"] == industry]
    high_risk = int(scope_cells["flagged"].sum()) if prev else 0

    dist_meta = D.load_districts()
    district_index = S.district_indices(cells).set_index("district")

    map_rows = []
    for dm in dist_meta.itertuples(index=False):
        dname = dm.district
        e, w = _val(year, dname, scope_ind)
        ep, wp = _val(prev, dname, scope_ind) if prev else (None, None)
        ge = _pct(e, ep)
        if industry:
            cell = cells[(cells["district"] == dname) & (cells["industry_code"] == industry)]
            sup_idx = float(cell["support_index"].iloc[0]) if len(cell) else 0.0
        else:
            sup_idx = float(district_index.loc[dname, "support_index"]) if dname in district_index.index else 0.0
        density = w / dm.area_km2 if dm.area_km2 else None
        map_rows.append({
            "district": dname, "code": dm.district_code,
            "area_km2": float(dm.area_km2), "centroid_lon": float(dm.centroid_lon),
            "centroid_lat": float(dm.centroid_lat),
            "establishments": e, "workers": w,
            "density": density,
            "growth": ge,
            "support_index": sup_idx,
        })

    # 업종 구성 (선택 구 또는 서울)
    total_est_scope, total_wrk_scope = _val(year, scope_dist, ALL)
    industry_share = []
    for code in D.INDUSTRY_CODES:
        e, w = _val(year, scope_dist, code)
        ep, wp = _val(prev, scope_dist, code) if prev else (None, None)
        industry_share.append({
            "code": code, "name": D.INDUSTRY_META[code]["name"], "short": D.INDUSTRY_META[code]["short"],
            "group": D.INDUSTRY_META[code]["group"],
            "establishments": e, "workers": w,
            "share_estab": (e / total_est_scope * 100.0) if total_est_scope else 0.0,
            "share_workers": (w / total_wrk_scope * 100.0) if total_wrk_scope else 0.0,
            "growth_estab": _pct(e, ep), "growth_workers": _pct(w, wp),
            "selected": code == industry,
        })
    industry_share.sort(key=lambda r: r["establishments"], reverse=True)

    top_districts = sorted(map_rows, key=lambda r: r["establishments"], reverse=True)[:10]
    seoul_total_sel, _ = _val(year, SEOUL, scope_ind)
    for i, r in enumerate(top_districts, start=1):
        r["rank"] = i
        r["share"] = (r["establishments"] / seoul_total_sel * 100.0) if seoul_total_sel else 0.0

    # 선택 구 상세(클릭 연동 패널용)
    detail = None
    if district:
        d_est, d_wrk = _val(year, district, ALL)
        d_cells = cells[cells["district"] == district].sort_values("support_index", ascending=False)
        detail = {
            "district": district,
            "establishments": d_est, "workers": d_wrk,
            "avg_workers_per_estab": (d_wrk / d_est) if d_est else None,
            "hhi": _hhi([c["share_estab"] for c in industry_share]) if not industry else None,
            "top_industries": [
                {"code": c["code"], "short": c["short"], "establishments": c["establishments"],
                 "share_estab": c["share_estab"], "growth_estab": c["growth_estab"]}
                for c in industry_share[:5]
            ],
            "top_lq": [
                {"code": r.industry_code, "short": r.short, "lq_wrk": float(r.lq_wrk),
                 "workers": float(r.workers), "est_growth": float(r.est_growth) if pd.notna(r.est_growth) else None,
                 "wrk_growth": float(r.wrk_growth) if pd.notna(r.wrk_growth) else None}
                for r in d_cells[d_cells["workers"] >= 300].sort_values("lq_wrk", ascending=False).head(3).itertuples(index=False)
            ],
            "risk_cells": [
                {"industry_code": r.industry_code, "short": r.short,
                 "support_index": float(r.support_index), "flagged": bool(r.flagged),
                 "quadrant": r.quadrant, "direction": r.direction,
                 "est_growth": float(r.est_growth) if pd.notna(r.est_growth) else None,
                 "wrk_growth": float(r.wrk_growth) if pd.notna(r.wrk_growth) else None}
                for r in d_cells.head(3).itertuples(index=False)
            ],
        }

    # 선택 업종 상세
    ind_detail = None
    if industry:
        se, sw = _val(year, SEOUL, industry)
        sep, swp = _val(prev, SEOUL, industry) if prev else (None, None)
        cells_ind = cells[cells["industry_code"] == industry]
        ind_detail = {
            "code": industry, "name": D.INDUSTRY_META[industry]["name"], "short": D.INDUSTRY_META[industry]["short"],
            "establishments": se, "workers": sw,
            "growth_estab": _pct(se, sep), "growth_workers": _pct(sw, swp),
            "share_estab": (se / total_est_scope * 100.0) if total_est_scope and district is None else None,
            "top_districts": [
                {"district": r.district, "establishments": float(r.establishments), "workers": float(r.workers),
                 "lq_wrk": float(r.lq_wrk), "support_index": float(r.support_index)}
                for r in cells_ind.sort_values("establishments", ascending=False).head(5).itertuples(index=False)
            ],
        }

    kpis = {
        "total_establishments": est,
        "total_workers": wrk,
        "avg_workers_per_estab": (wrk / est) if est else None,
        "growing_industries": growing,
        "growing_industries_comparable": comparable,
        "high_risk_cells": high_risk,
        "growth_estab": g_est,
        "growth_workers": g_wrk,
        "prev_year": prev,
    }

    return {
        "year": year, "prev_year": prev,
        "district": district, "industry": industry,
        "scope_label": _scope_label(district, industry),
        "kpis": kpis,
        "map": map_rows,
        "industry_share": industry_share,
        "top_districts": top_districts,
        "district_detail": detail,
        "industry_detail": ind_detail,
        "options": filter_options()["meta"],
    }


def _scope_label(district: str | None, industry: str | None) -> str:
    d = district or "서울시 전체"
    if industry:
        return f"{d} · {D.INDUSTRY_META[industry]['short']}"
    return d


# ---------------------------------------------------------------------------
# 2. 업종별 성장·쇠퇴 분석
# ---------------------------------------------------------------------------
def _forecast_levels(pairs: list[tuple[int, float]]) -> tuple[list[float], float]:
    """단순 선형 추세(OLS) 외삽 — 2025~2027 전망치. (참고용 추세 기반 추정)"""
    xs = np.array([p[0] for p in pairs], dtype=float)
    ys = np.array([p[1] for p in pairs], dtype=float)
    if len(pairs) < 2 or np.ptp(xs) == 0:
        return ([float(ys[-1])] * 3, 0.0)
    slope, intercept = np.polyfit(xs, ys, 1)
    out = [max(0.0, float(intercept + slope * y)) for y in (2025, 2026, 2027)]
    return out, float(slope)


def _cagr(first: float | None, last: float | None, n_years: int) -> float | None:
    if not first or not last or first <= 0 or n_years <= 0:
        return None
    return ((last / first) ** (1.0 / n_years) - 1.0) * 100.0


def industry_growth(year=None) -> dict:
    year = _norm_year(year)
    prev = year - 1 if (year - 1) in D.YEARS else None
    rows = []
    for code in D.INDUSTRY_ORDER:
        est = {y: _val(y, SEOUL, code)[0] for y in D.YEARS}
        wrk = {y: _val(y, SEOUL, code)[1] for y in D.YEARS}
        g_est = _pct(est[year], est[prev]) if prev else None
        g_wrk = _pct(wrk[year], wrk[prev]) if prev else None

        series = []
        for y in D.YEARS:
            series.append({
                "year": y,
                "establishments": est[y], "workers": wrk[y],
                "est_growth": _pct(est[y], est[y - 1]) if (y - 1) in D.YEARS else None,
                "wrk_growth": _pct(wrk[y], wrk[y - 1]) if (y - 1) in D.YEARS else None,
                "forecast": False,
            })
        # 전망: 2021~2024 실측치 단순 선형 외삽
        est_fc, est_slope = _forecast_levels([(y, est[y]) for y in D.YEARS])
        wrk_fc, wrk_slope = _forecast_levels([(y, wrk[y]) for y in D.YEARS])
        prev_est_f, prev_wrk_f = est[D.LATEST_YEAR], wrk[D.LATEST_YEAR]
        forecast = []
        for i, y in enumerate((2025, 2026, 2027)):
            fe, fw = est_fc[i], wrk_fc[i]
            forecast.append({
                "year": y,
                "establishments": fe, "workers": fw,
                "est_growth": _pct(fe, prev_est_f), "wrk_growth": _pct(fw, prev_wrk_f),
                "forecast": True,
            })
            prev_est_f, prev_wrk_f = fe, fw
        full_series = series + forecast

        quadrant = S._quadrant(g_est, g_wrk) if (g_est is not None and g_wrk is not None) else None
        rows.append({
            "code": code, "name": D.INDUSTRY_META[code]["name"], "short": D.INDUSTRY_META[code]["short"],
            "group": D.INDUSTRY_META[code]["group"],
            "establishments": est[year], "workers": wrk[year],
            "establishments_prev": est[prev] if prev else None,
            "workers_prev": wrk[prev] if prev else None,
            "est_growth": g_est, "wrk_growth": g_wrk,
            "cagr3_est": _cagr(est[2021], est[2024], 3),
            "cagr3_wrk": _cagr(wrk[2021], wrk[2024], 3),
            "avg_workers_per_estab": (wrk[year] / est[year]) if est[year] else None,
            "quadrant": quadrant,
            "quadrant_desc": D.QUADRANT_DESC.get(quadrant) if quadrant else None,
            "series": full_series,
            "trend": {"est_slope": est_slope, "wrk_slope": wrk_slope},
            "forecast_method": "2021~2024 실측치에 대한 단순 선형 추세(OLS) 외삽 — 참고용 추정이며 인과 예측이 아님",
        })

    rows_sorted = sorted(rows, key=lambda r: r["establishments"], reverse=True)

    quadrants = {}
    for q in D.QUADRANTS:
        qs = [r for r in rows if r["quadrant"] == q]
        quadrants[q] = {
            "count": len(qs),
            "industries": [{"code": r["code"], "short": r["short"], "est_growth": r["est_growth"],
                            "wrk_growth": r["wrk_growth"], "establishments": r["establishments"]}
                           for r in sorted(qs, key=lambda r: r["establishments"], reverse=True)],
        }

    def _top(key, n=5, reverse=True):
        cand = [r for r in rows if r[key] is not None]
        cand.sort(key=lambda r: r[key], reverse=reverse)
        return [{"code": r["code"], "short": r["short"], "name": r["name"], "establishments": r["establishments"],
                 "workers": r["workers"], "est_growth": r["est_growth"], "wrk_growth": r["wrk_growth"],
                 "cagr3_est": r["cagr3_est"], "quadrant": r["quadrant"]} for r in cand[:n]]

    return {
        "year": year, "prev_year": prev,
        "industries": rows_sorted,
        "quadrants": quadrants,
        "top_growth": _top("est_growth", 5, True),
        "top_decline": _top("est_growth", 5, False),
        "top_worker_growth": _top("wrk_growth", 5, True),
        "cagr_top": _top("cagr3_est", 5, True),
        "seoul_total": {
            "establishments": _val(year, SEOUL, ALL)[0], "workers": _val(year, SEOUL, ALL)[1],
            "est_growth": _pct(_val(year, SEOUL, ALL)[0], _val(prev, SEOUL, ALL)[0]) if prev else None,
            "wrk_growth": _pct(_val(year, SEOUL, ALL)[1], _val(prev, SEOUL, ALL)[1]) if prev else None,
            "series": [{"year": y, "establishments": _val(y, SEOUL, ALL)[0], "workers": _val(y, SEOUL, ALL)[1]}
                       for y in D.YEARS],
        },
        "quadrant_desc": D.QUADRANT_DESC,
        "forecast_note": "전망 구간(2025~2027)은 2021~2024 실측치에 대한 단순 선형 추세 외삽으로, 정책·경기 변수를 반영하지 않은 참고용 추정치입니다.",
        "classification_note": D.load_metadata()["caveats"][0],
    }


# ---------------------------------------------------------------------------
# 3. 지역별 산업구조 비교 · LQ · HHI · 상권
# ---------------------------------------------------------------------------
def _district_summary(district: str, year: int, industry_rows: list[dict], side: str) -> dict:
    """side: 'a' 또는 'b' — district_compare 행에서 해당 구의 요약 지표를 뽑는다."""
    est, wrk = _val(year, district, ALL)
    prev = year - 1 if (year - 1) in D.YEARS else None
    ep, wp = _val(prev, district, ALL) if prev else (None, None)
    shares_e = [r[f"{side}_share_est"] for r in industry_rows]
    shares_w = [r[f"{side}_share_wrk"] for r in industry_rows]
    top = max(industry_rows, key=lambda r: r[f"{side}_share_est"])
    # 특화 1위는 초소규모 업종(종사자 300명 미만: 농림어업·광업 등)을 제외하고 고른다
    lq_cands = [r for r in industry_rows if r[f"{side}_wrk"] >= 300] or industry_rows
    top_lq = max(lq_cands, key=lambda r: r[f"{side}_lq_wrk"])
    dm = D.load_districts().set_index("district").loc[district]
    return {
        "district": district,
        "establishments": est, "workers": wrk,
        "avg_workers_per_estab": (wrk / est) if est else None,
        "growth_est": _pct(est, ep), "growth_wrk": _pct(wrk, wp),
        "hhi_est": _hhi(shares_e), "hhi_wrk": _hhi(shares_w),
        "top_industry": {"code": top["code"], "short": top["short"],
                         "share_estab": top[f"{side}_share_est"]},
        "top_lq": {"code": top_lq["code"], "short": top_lq["short"],
                   "lq_wrk": top_lq[f"{side}_lq_wrk"]},
        "area_km2": float(dm["area_km2"]),
        "density_workers": (wrk / float(dm["area_km2"])) if dm["area_km2"] else None,
    }


def district_compare(a="강남구", b="금천구", year=None) -> dict:
    year = _norm_year(year)
    names = D.district_names()
    if a not in names:
        a = "강남구"
    if b not in names:
        b = "금천구"
    prev = year - 1 if (year - 1) in D.YEARS else None

    a_te, a_tw = _val(year, a, ALL)
    b_te, b_tw = _val(year, b, ALL)
    s_te, s_tw = _val(year, SEOUL, ALL)
    rows = []
    for code in D.INDUSTRY_CODES:
        ae, aw = _val(year, a, code)
        be, bw = _val(year, b, code)
        se, sw = _val(year, SEOUL, code)
        aep, awp = _val(prev, a, code) if prev else (None, None)
        bep, bwp = _val(prev, b, code) if prev else (None, None)
        rows.append({
            "code": code, "short": D.INDUSTRY_META[code]["short"], "name": D.INDUSTRY_META[code]["name"],
            "group": D.INDUSTRY_META[code]["group"],
            "a_est": ae, "a_wrk": aw, "b_est": be, "b_wrk": bw,
            "a_share_est": (ae / a_te * 100.0) if a_te else 0.0,
            "a_share_wrk": (aw / a_tw * 100.0) if a_tw else 0.0,
            "b_share_est": (be / b_te * 100.0) if b_te else 0.0,
            "b_share_wrk": (bw / b_tw * 100.0) if b_tw else 0.0,
            "a_lq_est": _lq(ae, a_te, se, s_te),
            "a_lq_wrk": _lq(aw, a_tw, sw, s_tw),
            "b_lq_est": _lq(be, b_te, se, s_te),
            "b_lq_wrk": _lq(bw, b_tw, sw, s_tw),
            "a_est_growth": _pct(ae, aep), "a_wrk_growth": _pct(aw, awp),
            "b_est_growth": _pct(be, bep), "b_wrk_growth": _pct(bw, bwp),
            "share_diff_pp": ((ae / a_te * 100.0) if a_te else 0.0) - ((be / b_te * 100.0) if b_te else 0.0),
        })
    summary_a = _district_summary(a, year, rows, "a")
    summary_b = _district_summary(b, year, rows, "b")

    return {
        "year": year, "prev_year": prev,
        "a": a, "b": b,
        "summary": {"a": summary_a, "b": summary_b},
        "industries": rows,
        "seoul_total": {"establishments": s_te, "workers": s_tw},
        "note": "비중(%) = 해당 산업 / 자치구 전체(전 산업). LQ = (구 산업 비중) / (서울 산업 비중), 1 초과면 서울 평균보다 특화. HHI = Σ(산업 비중)²×10,000 (높을수록 특정 산업 집중).",
    }


def lq_matrix(year=None, metric="workers") -> dict:
    year = _norm_year(year)
    metric = "establishments" if metric == "establishments" else "workers"
    dist_names = D.district_names()
    s_te, s_tw = _val(year, SEOUL, ALL)
    seoul_ind = {code: _val(year, SEOUL, code) for code in D.INDUSTRY_CODES}
    # 산업 열 순서: 서울 전체 종사자(또는 사업체) 규모순
    idx = 1 if metric == "workers" else 0
    col_order = sorted(D.INDUSTRY_CODES, key=lambda c: seoul_ind[c][idx], reverse=True)

    matrix = []
    hhi_rows = []
    for d in dist_names:
        d_te, d_tw = _val(year, d, ALL)
        row_est, row_wrk = [], []
        for code in D.INDUSTRY_CODES:
            e, w = _val(year, d, code)
            row_est.append(e)
            row_wrk.append(w)
        shares = [(e / d_te * 100.0) if d_te else 0.0 for e in row_est] if metric == "establishments" \
            else [(w / d_tw * 100.0) if d_tw else 0.0 for w in row_wrk]
        hhi = _hhi(shares)
        lq_vals = {}
        for code in col_order:
            x_di = _val(year, d, code)[idx]
            x_d = d_te if metric == "establishments" else d_tw
            X_i = seoul_ind[code][idx]
            X = s_te if metric == "establishments" else s_tw
            lq_vals[code] = _lq(x_di, x_d, X_i, X)
        matrix.append({"district": d, "lq": lq_vals, "hhi": hhi})
        top_share_code = D.INDUSTRY_CODES[int(np.argmax(shares))]
        lq_cands = [c for c in col_order if _val(year, d, c)[1] >= 300] or col_order
        top_lq_code = max(lq_cands, key=lambda c: lq_vals[c])
        hhi_rows.append({
            "district": d, "hhi": hhi,
            "top_industry": {"code": top_share_code, "short": D.INDUSTRY_META[top_share_code]["short"],
                             "share": float(max(shares))},
            "top_lq": {"code": top_lq_code, "short": D.INDUSTRY_META[top_lq_code]["short"],
                       "lq": float(lq_vals[top_lq_code])},
            "establishments": d_te, "workers": d_tw,
        })
    matrix.sort(key=lambda r: r["hhi"], reverse=True)
    hhi_rows.sort(key=lambda r: r["hhi"], reverse=True)

    # 서울 전체 기준 산업별 HHI (비교용)
    seoul_shares = [(seoul_ind[c][idx] / (s_te if metric == "establishments" else s_tw) * 100.0)
                    for c in D.INDUSTRY_CODES]
    clusters = district_clusters(year)
    for row in hhi_rows:
        cl = clusters.get(row["district"], {})
        row["cluster"] = cl.get("cluster")
        row["cluster_name"] = cl.get("cluster_name")
        row["cluster_color"] = cl.get("color")
    cluster_groups = []
    for d in hhi_rows:
        found = next((g for g in cluster_groups if g["cluster"] == d["cluster"]), None)
        if not found:
            found = {"cluster": d["cluster"], "name": d["cluster_name"], "color": d["cluster_color"], "districts": []}
            cluster_groups.append(found)
        found["districts"].append(d["district"])
    return {
        "year": year, "metric": metric,
        "columns": [{"code": c, "short": D.INDUSTRY_META[c]["short"], "name": D.INDUSTRY_META[c]["name"]}
                    for c in col_order],
        "rows": matrix,
        "hhi_ranking": hhi_rows,
        "seoul_hhi": _hhi(seoul_shares),
        "clusters": cluster_groups,
        "cluster_method": "scikit-learn K-Means(k=4) — 종사자 기준 19개 산업 비중 벡터 표준화 후 군집화, 유형명은 서울 대비 상대 비중 상위 2개 업종",
        "note": "LQ(입지계수) = (자치구 내 산업 비중) ÷ (서울 전체 산업 비중). 1.0 = 서울 평균 수준, 1.0 초과 = 특화, 2.0 초과 = 고도 특화. HHI = Σ(산업 비중)²×10,000.",
    }


BUSINESS_METRICS = {
    "density": {"label": "점포 밀집도 (실측)", "unit": "개/㎢", "simulated": False,
                "desc": "자치구 면적당 사업체 수 — 서울시 사업체조사 실측값"},
    "sales": {"label": "추정 매출지수 (보완·시뮬레이션)", "unit": "지수(0~100)", "simulated": True,
              "desc": "서울시 상권분석서비스 추정매출은 API 인증키 필요 — 미연동으로 시뮬레이션 값 표시"},
    "footfall": {"label": "유동인구지수 (보완·시뮬레이션)", "unit": "지수(0~100)", "simulated": True,
                 "desc": "서울시 상권분석서비스 유동인구는 API 인증키 필요 — 미연동으로 시뮬레이션 값 표시"},
    "closure": {"label": "연간 폐업률 (보완·시뮬레이션)", "unit": "%", "simulated": True,
                "desc": "폐업률 통계는 API 인증키 필요 — 미연동으로 시뮬레이션 값 표시"},
}


CLUSTER_COLORS = ["#0b2c52", "#d9762b", "#b51d4c", "#3f6c9e", "#6b8f3a"]


@lru_cache(maxsize=8)
def district_clusters(year=None, k: int = 4) -> dict:
    """자치구 산업구조 유형 분류 (scikit-learn K-Means).

    종사자 기준 19개 산업 비중 벡터를 표준화(StandardScaler)한 뒤 K-Means(k=4)로 묶고,
    각 군집의 서울 대비 상대 비중( = 군집 평균 비중 / 서울 전체 비중) 상위 2개 업종으로 유형 이름을 붙인다.
    """
    from sklearn.cluster import KMeans
    from sklearn.preprocessing import StandardScaler

    year = _norm_year(year)
    dists = D.district_names()
    stats = D.load_stats().fillna(0.0)
    cur = stats[(stats["year"] == year) & (stats["district"].isin(dists)) & (stats["industry_code"] != "ALL")]
    piv = cur.pivot_table(index="district", columns="industry_code", values="workers", aggfunc="sum")
    piv = piv.reindex(index=dists, columns=D.INDUSTRY_ORDER).fillna(0.0)
    shares = piv.div(piv.sum(axis=1).replace(0, 1), axis=0) * 100.0  # 구별 산업 비중(%)
    X = StandardScaler().fit_transform(shares.values)
    n_clusters = min(int(k), len(dists))
    km = KMeans(n_clusters=n_clusters, n_init=10, random_state=42).fit(X)

    seoul_share = (piv.sum(axis=0) / max(piv.values.sum(), 1)) * 100.0
    cluster_names: dict[int, str] = {}
    for c in range(n_clusters):
        idx = [i for i, lab in enumerate(km.labels_) if lab == c]
        mean_share = shares.iloc[idx].mean()
        # 유형명: 평균 비중 2% 이상 업종 중 서울 대비 상대 비중 상위 2개
        cand = mean_share[mean_share >= 2.0]
        if cand.empty:
            cand = mean_share
        rel = (cand / seoul_share[cand.index].replace(0, np.nan)).sort_values(ascending=False)
        top2 = list(rel.index[:2])
        cluster_names[c] = f"{D.INDUSTRY_META[top2[0]]['short']}·{D.INDUSTRY_META[top2[1]]['short']} 중심형"

    out = {}
    for i, d in enumerate(dists):
        c = int(km.labels_[i])
        out[d] = {"cluster": c, "cluster_name": cluster_names[c], "color": CLUSTER_COLORS[c % len(CLUSTER_COLORS)]}
    return out


def business_districts(year=None, industry=None, metric="density") -> dict:
    year = _norm_year(year)
    industry = _norm_industry(industry)
    if metric not in BUSINESS_METRICS:
        metric = "density"
    prev = year - 1 if (year - 1) in D.YEARS else None
    dist_meta = D.load_districts()
    sup = D.load_supplementary().set_index("district")

    districts = []
    for dm in dist_meta.itertuples(index=False):
        dname = dm.district
        scope_ind = industry or ALL
        e, w = _val(year, dname, scope_ind)
        ep, wp = _val(prev, dname, scope_ind) if prev else (None, None)
        ge = _pct(e, ep)
        density = e / float(dm.area_km2) if dm.area_km2 else 0.0
        srow = sup.loc[dname] if dname in sup.index else None
        sales = float(srow["sales_index"]) if srow is not None else None
        foot = float(srow["footfall_index"]) if srow is not None else None
        closure = float(srow["closure_rate_pct"]) if srow is not None else None
        opening = float(srow["opening_rate_pct"]) if srow is not None else None

        if metric == "density":
            value = density
        elif metric == "sales":
            value = sales
        elif metric == "footfall":
            value = foot
        else:
            value = closure

        districts.append({
            "district": dname, "code": dm.district_code,
            "centroid_lon": float(dm.centroid_lon), "centroid_lat": float(dm.centroid_lat),
            "area_km2": float(dm.area_km2),
            "establishments": e, "workers": w, "growth": ge,
            "density": density,
            "sales_index": sales, "footfall_index": foot,
            "closure_rate_pct": closure, "opening_rate_pct": opening,
            "value": value,
            "is_simulated": BUSINESS_METRICS[metric]["simulated"],
        })
    return {
        "year": year, "industry": industry, "industry_short": D.INDUSTRY_META[industry]["short"] if industry else "전체 업종",
        "metric": metric, "metric_label": BUSINESS_METRICS[metric]["label"],
        "metric_unit": BUSINESS_METRICS[metric]["unit"],
        "is_simulated": BUSINESS_METRICS[metric]["simulated"],
        "metrics": [{"key": k, "label": v["label"], "simulated": v["simulated"], "unit": v["unit"]} for k, v in BUSINESS_METRICS.items()],
        "districts": districts,
        "supplementary_note": "매출·유동인구·폐업률·개업률은 공공데이터 API 키 미연동 상태의 보완(시뮬레이션) 지표입니다. 사업체 수·증감률·밀집도는 서울시 사업체조사 실측값입니다.",
    }


# ---------------------------------------------------------------------------
# 4. 기업지원 정책 제안
# ---------------------------------------------------------------------------
DIRECTION_META = {
    "경영 컨설팅": {
        "icon": "📋", "title": "경영 컨설팅 · 구조 전환",
        "desc": "사업체·종사자가 함께 줄어든 소규모 업종에는 구조 전환·비용 효율화 중심의 경영 컨설팅을 우선 배분.",
    },
    "판로 지원": {
        "icon": "🛒", "title": "판로 · 마케팅 지원",
        "desc": "사업체는 늘었지만 고용이 줄어든 밀집 업종은 과밀경쟁 완화를 위한 판로 개척·공동 마케팅 지원.",
    },
    "디지털 전환": {
        "icon": "💻", "title": "디지털 전환 · 생산성",
        "desc": "사업체는 줄고 고용이 늘어난 업종은 자동화·디지털 전환으로 생산성을 높일 수 있는 시점.",
    },
    "고용 유지": {
        "icon": "🧑‍💼", "title": "고용 유지 · 일자리",
        "desc": "고용 규모가 큰데 동반 감소한 구×업종은 지역 고용 충격이 크므로 고용 유지·재교육·전직 지원을 우선.",
    },
    "성장 지원": {
        "icon": "🚀", "title": "성장 지원 · 스케일업",
        "desc": "사업체·종사자가 동반 성장 중인 업종은 규제 해소·투자·수출·지식재산 등 성장 촉진형 지원이 적합.",
    },
}


def policy(year=None) -> dict:
    year = _norm_year(year)
    cells = S.build_cells(year).copy()
    dist_idx = S.district_indices(cells)
    dist_meta = D.load_districts().set_index("district")

    flagged = cells[cells["flagged"]].sort_values("support_index", ascending=False)
    top_flagged = []
    for r in flagged.head(24).itertuples(index=False):
        top_flagged.append({
            "rank": len(top_flagged) + 1,
            "district": r.district, "district_code": r.district_code,
            "industry_code": r.industry_code, "short": r.short, "name": r.name,
            "establishments": float(r.establishments), "workers": float(r.workers),
            "est_growth": float(r.est_growth), "wrk_growth": float(r.wrk_growth),
            "lq_wrk": float(r.lq_wrk), "lq_est": float(r.lq_est),
            "volatility": float(r.volatility),
            "support_index": float(r.support_index),
            "quadrant": r.quadrant, "direction": r.direction, "reason": r.reason,
        })

    # 자치구 단위 요약 (지원 필요 지수 가중평균 순)
    district_summary = []
    for r in dist_idx.itertuples(index=False):
        d_cells = cells[cells["district"] == r.district].sort_values("support_index", ascending=False)
        district_summary.append({
            "district": r.district, "district_code": r.district_code,
            "support_index": float(r.support_index),
            "flagged_count": int(r.flagged_count),
            "top_cell_index": float(r.top_cell_index),
            "establishments": float(r.establishments), "workers": float(r.workers),
            "top_industries": [
                {"short": c.short, "industry_code": c.industry_code, "support_index": float(c.support_index),
                 "direction": c.direction, "est_growth": float(c.est_growth) if pd.notna(c.est_growth) else None,
                 "wrk_growth": float(c.wrk_growth) if pd.notna(c.wrk_growth) else None,
                 "flagged": bool(c.flagged)}
                for c in d_cells.head(3).itertuples(index=False)
            ],
            "growth_est": _pct(float(r.establishments), _val(year - 1, r.district, ALL)[0]) if (year - 1) in D.YEARS else None,
            "growth_wrk": _pct(float(r.workers), _val(year - 1, r.district, ALL)[1]) if (year - 1) in D.YEARS else None,
        })
    district_summary.sort(key=lambda x: x["support_index"], reverse=True)

    # 성장 상위 업종 (서울)
    ig = industry_growth(year)
    growth_top = [r for r in ig["industries"] if r["est_growth"] is not None]
    growth_top = sorted(growth_top, key=lambda r: r["est_growth"], reverse=True)[:5]
    growth_bars = [{
        "label": r["short"], "code": r["code"], "value": r["est_growth"],
        "sub": f"종사자 {r['wrk_growth']:+.1f}%" if r["wrk_growth"] is not None else "종사자 n/a",
        "establishments": r["establishments"], "workers": r["workers"],
        "caution": (year == 2024 and r["code"] in ("J", "H", "K", "O")),
    } for r in growth_top]

    # 지원 필요 상위 구×업종
    support_bars = [{
        "label": f"{c['district']} · {c['short']}", "district": c["district"], "code": c["industry_code"],
        "value": c["support_index"],
        "sub": f"사업체 {c['est_growth']:+.1f}% · 종사자 {c['wrk_growth']:+.1f}%",
        "direction": c["direction"],
    } for c in top_flagged[:5]]

    # 정책 방향 카드 4종(+성장 지원 참고)
    direction_cards = []
    eligible_cells = cells[cells["support_index"].notna()]
    for key in ["경영 컨설팅", "판로 지원", "디지털 전환", "고용 유지", "성장 지원"]:
        sub = eligible_cells[eligible_cells["direction"] == key].sort_values("support_index", ascending=False)
        meta = DIRECTION_META[key]
        direction_cards.append({
            "key": key, "icon": meta["icon"], "title": meta["title"], "desc": meta["desc"],
            "count": int(len(sub)),
            "flagged_count": int(sub["flagged"].sum()) if key != "성장 지원" else 0,
            "avg_support_index": float(sub["support_index"].mean()) if len(sub) else 0.0,
            "targets": [
                {"district": r.district, "short": r.short, "industry_code": r.industry_code,
                 "support_index": float(r.support_index), "est_growth": float(r.est_growth),
                 "wrk_growth": float(r.wrk_growth), "workers": float(r.workers),
                 "flagged": bool(r.flagged), "reason": r.reason}
                for r in sub.head(4).itertuples(index=False)
            ],
        })

    # 산업별 서울 수준 요약(정책 참고)
    industry_risk = []
    for code in D.INDUSTRY_ORDER:
        sub = eligible_cells[eligible_cells["industry_code"] == code]
        industry_risk.append({
            "code": code, "short": D.INDUSTRY_META[code]["short"], "name": D.INDUSTRY_META[code]["name"],
            "avg_support_index": float(sub["support_index"].mean()) if len(sub) else None,
            "flagged_count": int(sub["flagged"].sum()),
            "est_growth": float(sub["est_growth"].mean()) if sub["est_growth"].notna().any() else None,
            "wrk_growth": float(sub["wrk_growth"].mean()) if sub["wrk_growth"].notna().any() else None,
        })
    industry_risk.sort(key=lambda r: (r["avg_support_index"] is not None, r["avg_support_index"] or 0), reverse=True)

    return {
        "year": year,
        "weights": S.WEIGHT_DESC,
        "flag_threshold": S.FLAG_THRESHOLD,
        "eligible_min_workers": S.ELIGIBLE_MIN_WORKERS,
        "flag_min_workers": S.FLAG_MIN_WORKERS,
        "total_cells": int(len(cells)),
        "eligible_cells": int(eligible_cells.shape[0]),
        "flagged_count": int(cells["flagged"].sum()),
        "flagged_cells": top_flagged,
        "district_summary": district_summary,
        "growth_bars": growth_bars,
        "support_bars": support_bars,
        "direction_cards": direction_cards,
        "industry_risk": industry_risk,
        "principle": "사업체 수 감소만으로 해당 업종이 위기라고 단정하지 않습니다. 사업체 증감률, 고용(종사자) 증감률, 특화도(LQ), 고용 규모, 변동성을 함께 겹쳐 본 복합 지표로 지원 우선순위를 정합니다.",
        "method_note": "지원 필요 지수 = 0.30×z(사업체 감소율) + 0.30×z(고용 감소율) + 0.15×z(특화도 LQ) + 0.15×z(고용 규모) + 0.10×z(3년 변동성) → 0~100 백분위 점수(상위 20%가 80점 이상). 고위험 모니터링 = 사업체·종사자 모두 감소 AND 지수 ≥ 80 AND 종사자 1,000명 이상.",
        "caveats": D.load_metadata()["caveats"],
    }


# ---------------------------------------------------------------------------
# 5. 내보내기 (CSV/JSON)
# ---------------------------------------------------------------------------
def export_rows(dataset: str = "stats") -> tuple[list[str], list[dict]]:
    """내보내기용 tidy 데이터. dataset: stats | policy | districts"""
    dataset = (dataset or "stats").lower()
    if dataset == "policy":
        cells = S.build_cells(D.LATEST_YEAR)
        fields = ["district", "district_code", "industry_code", "short", "establishments", "workers",
                  "est_growth", "wrk_growth", "lq_est", "lq_wrk", "volatility", "support_index",
                  "quadrant", "flagged", "direction", "reason"]
        out = []
        for r in cells.itertuples(index=False):
            out.append({k: clean_json(getattr(r, k)) for k in fields})
        return fields, out
    if dataset == "districts":
        df = D.load_districts()
        fields = list(df.columns)
        return fields, df.to_dict(orient="records")
    df = D.load_stats().copy()
    df["suppressed"] = df["suppressed_cells"].astype(int) > 0
    fields = ["year", "district", "district_code", "industry_code", "industry_name",
              "establishments", "workers", "suppressed_cells"]
    out = []
    for r in df.itertuples(index=False):
        out.append({k: clean_json(getattr(r, k)) for k in fields})
    return fields, out
