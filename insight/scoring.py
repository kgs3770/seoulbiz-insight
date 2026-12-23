"""복합 지원 필요 지수(Support Need Index) — 자치구×업종 단위 스코어링.

데이터 해석 원칙
  "사업체 수 감소만으로 해당 업종이 위기라고 단정하면 안 된다.
   매출, 고용, 폐업률 등의 지표를 함께 확인해야 한다."

이 모듈은 사업체 수 증감률 하나가 아니라
  ① 사업체 증감률  ② 고용(종사자) 증감률  ③ 특화도(입지계수 LQ, 종사자 기준)
  ④ 고용 규모(종사자 수)  ⑤ 최근 3년 변동성
다섯 지표를 표준화(z-score)해 가중 합산한 복합 지수를 만든다.
'고위험 모니터링' 플래그는 사업체·종사자 **모두** 감소하고 복합 지수가
상위 구간(≥60)일 때만 켜진다 — 단일 지표(사업체 감소)만으로는 켜지지 않는다.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from . import data as D

# 지표별 가중치 (합 = 1.00)
WEIGHTS = {
    "사업체 증감률": 0.30,
    "고용 증감률": 0.30,
    "특화도(LQ)": 0.15,
    "고용 규모": 0.15,
    "변동성": 0.10,
}
WEIGHT_DESC = [
    {"key": "사업체 증감률", "weight": 0.30, "direction": "감소할수록 가점",
     "desc": "전년 대비 사업체 수 증감률(%)의 역방향 표준화 — 규모 축소 신호"},
    {"key": "고용 증감률", "weight": 0.30, "direction": "감소할수록 가점",
     "desc": "전년 대비 종사자 수 증감률(%)의 역방향 표준화 — 고용 축소 신호"},
    {"key": "특화도(LQ)", "weight": 0.15, "direction": "높을수록 가점",
     "desc": "종사자 기준 입지계수 LQ — 해당 업종에 대한 지역 의존도(구조적 리스크)"},
    {"key": "고용 규모", "weight": 0.15, "direction": "클수록 가점",
     "desc": "종사자 수의 로그값 — 충격이 발생했을 때 지역 고용에 미치는 영향력"},
    {"key": "변동성", "weight": 0.10, "direction": "클수록 가점",
     "desc": "최근 3년 사업체 증감률의 표준편차(%p) — 변동이 큰 업종은 불안정"},
]
FLAG_THRESHOLD = 80.0          # 지원 필요 지수 상위 20% (백분위) 이상
FLAG_MIN_WORKERS = 1000.0      # 고위험 모니터링 최소 고용 규모
ELIGIBLE_MIN_WORKERS = 300.0   # 지수 산정 대상 최소 고용 규모 (초소규모 셀 제외)
SHRINK_EST_K = 20.0            # 사업체 수 스무딩 상수 (작은 셀의 -100% 같은 이상치 완화)
SHRINK_WRK_K = 50.0            # 종사자 수 스무딩 상수


def _z(series: pd.Series) -> pd.Series:
    std = series.std(ddof=0)
    if not np.isfinite(std) or std == 0:
        return pd.Series(0.0, index=series.index)
    return (series - series.mean()) / std


def _quadrant(est_g: float, wrk_g: float) -> str:
    if est_g >= 0 and wrk_g >= 0:
        return "동반성장"
    if est_g < 0 and wrk_g >= 0:
        return "규모화"
    if est_g >= 0 and wrk_g < 0:
        return "과밀경쟁"
    return "위기주의"


def _direction(quadrant: str, workers: float) -> str:
    if quadrant == "위기주의":
        return "고용 유지" if workers >= 5000 else "경영 컨설팅"
    if quadrant == "과밀경쟁":
        return "판로 지원"
    if quadrant == "규모화":
        return "디지털 전환"
    return "성장 지원"


def _reason(est_g: float | None, wrk_g: float | None, lq: float, workers: float, vol: float) -> str:
    if est_g is None or wrk_g is None:
        return "전년 자료 없음 — 수준 지표만 산출"
    if est_g < 0 and wrk_g < 0:
        head = f"사업체 {est_g:.1f}%·종사자 {wrk_g:.1f}% 동반 감소"
    elif est_g < 0:
        head = f"사업체 {est_g:.1f}% 감소·종사자 {wrk_g:+.1f}% 증가"
    elif wrk_g < 0:
        head = f"사업체 {est_g:+.1f}% 증가·종사자 {wrk_g:.1f}% 감소"
    else:
        head = f"사업체 {est_g:+.1f}%·종사자 {wrk_g:+.1f}% 동반 증가"
    parts = [head]
    if lq >= 1.5:
        parts.append(f"종사자 기준 LQ {lq:.2f}(지역 특화도 높음)")
    if workers >= 5000:
        parts.append(f"종사자 {workers:,.0f}명으로 고용 영향 큼")
    parts.append(f"3년 변동성 {vol:.1f}%p")
    return " · ".join(parts)


@lru_cache(maxsize=6)
def build_cells(year: int) -> pd.DataFrame:
    """자치구×업종 셀(25×19=475행)별 복합 지원 필요 지수 DataFrame.

    반환 DataFrame은 캐시되므로 호출자는 수정하지 말고 필요한 경우 copy()를 쓸 것.
    """
    year = int(year)
    stats = D.load_stats()
    districts = D.load_districts()[["district", "district_code", "area_km2"]]

    cur = stats[(stats["year"] == year) & (stats["district"] != D.SEOUL)].copy()
    prev_year = year - 1
    prev = stats[(stats["year"] == prev_year) & (stats["district"] != D.SEOUL)].copy() if prev_year in D.YEARS else None
    seoul_cur = stats[(stats["year"] == year) & (stats["district"] == D.SEOUL)].set_index("industry_code")
    seoul_prev = stats[(stats["year"] == prev_year) & (stats["district"] == D.SEOUL)].set_index("industry_code") \
        if prev_year in D.YEARS else None

    ind = cur[cur["industry_code"] != "ALL"][
        ["district", "district_code", "industry_code", "industry_name", "establishments", "workers"]
    ].copy()
    ind["establishments"] = ind["establishments"].fillna(0.0)
    ind["workers"] = ind["workers"].fillna(0.0)
    ind["name"] = ind["industry_code"].map(lambda c: D.INDUSTRY_META[c]["name"])
    ind["short"] = ind["industry_code"].map(lambda c: D.INDUSTRY_META[c]["short"])
    ind["group"] = ind["industry_code"].map(lambda c: D.INDUSTRY_META[c]["group"])

    # 구별 합계 · 서울 산업별 합계 (LQ 계산용)
    dist_total = cur[cur["industry_code"] == "ALL"].set_index("district")[["establishments", "workers"]]
    dist_total.columns = ["dist_est_total", "dist_wrk_total"]
    seoul = seoul_cur[["establishments", "workers"]]
    seoul_total_est = float(seoul.loc["ALL", "establishments"])
    seoul_total_wrk = float(seoul.loc["ALL", "workers"])

    ind = ind.merge(dist_total, left_on="district", right_index=True, how="left")
    ind["seoul_ind_est"] = ind["industry_code"].map(seoul["establishments"].fillna(0.0))
    ind["seoul_ind_wrk"] = ind["industry_code"].map(seoul["workers"].fillna(0.0))

    # 입지계수 LQ = (지역 산업 비중) / (서울 산업 비중)
    with np.errstate(divide="ignore", invalid="ignore"):
        ind["lq_est"] = ((ind["establishments"] / ind["dist_est_total"]) /
                         (ind["seoul_ind_est"] / seoul_total_est)).replace([np.inf, -np.inf], np.nan)
        ind["lq_wrk"] = ((ind["workers"] / ind["dist_wrk_total"]) /
                         (ind["seoul_ind_wrk"] / seoul_total_wrk)).replace([np.inf, -np.inf], np.nan)
    ind["lq_est"] = ind["lq_est"].fillna(0.0)
    ind["lq_wrk"] = ind["lq_wrk"].fillna(0.0)

    # 전년 대비 증감률 (원값) + 작은 셀 스무딩(서울 동일 업종 성장률로 축소)
    if prev is not None:
        p = prev[prev["industry_code"] != "ALL"].set_index(["district", "industry_code"])[["establishments", "workers"]]
        p.columns = ["est_prev", "wrk_prev"]
        ind = ind.merge(p, left_on=["district", "industry_code"], right_index=True, how="left")
        ind["est_prev"] = ind["est_prev"].fillna(0.0)
        ind["wrk_prev"] = ind["wrk_prev"].fillna(0.0)
        with np.errstate(divide="ignore", invalid="ignore"):
            ind["est_growth_raw"] = np.where(ind["est_prev"] > 0,
                                              (ind["establishments"] - ind["est_prev"]) / ind["est_prev"] * 100, np.nan)
            ind["wrk_growth_raw"] = np.where(ind["wrk_prev"] > 0,
                                              (ind["workers"] - ind["wrk_prev"]) / ind["wrk_prev"] * 100, np.nan)
        # 서울 동일 업종 성장률 (스무딩 목표값)
        seoul_g_est, seoul_g_wrk = {}, {}
        for code in D.INDUSTRY_CODES:
            if seoul_prev is not None and code in seoul_cur.index and code in seoul_prev.index:
                ce, cw = float(seoul_cur.loc[code, "establishments"] or 0), float(seoul_cur.loc[code, "workers"] or 0)
                pe, pw = float(seoul_prev.loc[code, "establishments"] or 0), float(seoul_prev.loc[code, "workers"] or 0)
                seoul_g_est[code] = (ce - pe) / pe * 100.0 if pe > 0 else 0.0
                seoul_g_wrk[code] = (cw - pw) / pw * 100.0 if pw > 0 else 0.0
            else:
                seoul_g_est[code] = 0.0
                seoul_g_wrk[code] = 0.0
        tgt_e = ind["industry_code"].map(seoul_g_est)
        tgt_w = ind["industry_code"].map(seoul_g_wrk)
        w_e = ind["est_prev"] / (ind["est_prev"] + SHRINK_EST_K)
        w_w = ind["wrk_prev"] / (ind["wrk_prev"] + SHRINK_WRK_K)
        ind["est_growth"] = np.where(ind["est_prev"] > 0, w_e * ind["est_growth_raw"] + (1 - w_e) * tgt_e, tgt_e)
        ind["wrk_growth"] = np.where(ind["wrk_prev"] > 0, w_w * ind["wrk_growth_raw"] + (1 - w_w) * tgt_w, tgt_w)
        ind["est_growth"] = ind["est_growth"].astype(float)
        ind["wrk_growth"] = ind["wrk_growth"].astype(float)
    else:
        ind["est_prev"] = np.nan
        ind["wrk_prev"] = np.nan
        ind["est_growth_raw"] = np.nan
        ind["wrk_growth_raw"] = np.nan
        ind["est_growth"] = np.nan
        ind["wrk_growth"] = np.nan

    # 변동성: 2022년~해당 연도 사업체 증감률의 표준편차
    vol_years = [y for y in D.YEARS if y >= 2022 and y <= year]
    if len(vol_years) >= 2:
        g = stats[stats["industry_code"] != "ALL"]
        piv = g.pivot_table(index=["district", "industry_code"], columns="year", values="establishments", aggfunc="sum")
        growth_cols = []
        for y in vol_years:
            if y - 1 in piv.columns and y in piv.columns:
                growth_cols.append((piv[y] - piv[y - 1]) / piv[y - 1].replace(0, np.nan) * 100)
        if growth_cols:
            growth_df = pd.concat(growth_cols, axis=1)
            vol = growth_df.std(axis=1, ddof=0).fillna(0.0).rename("volatility").reset_index()
            ind = ind.merge(vol, on=["district", "industry_code"], how="left")
        else:
            ind["volatility"] = 0.0
    else:
        ind["volatility"] = 0.0
    ind["volatility"] = ind["volatility"].fillna(0.0)

    ind["workers_log"] = np.log1p(ind["workers"])
    ind["lq_wrk_capped"] = ind["lq_wrk"].clip(upper=5.0)
    g_est = ind["est_growth"].fillna(0.0)
    g_wrk = ind["wrk_growth"].fillna(0.0)

    # 지수 산정 대상(eligible): 종사자 300명 이상 셀.
    # 농림어업·광업 등 초소규모 셀이 LQ·증감률 이상치로 상위를 차지하지 않도록 제외한다.
    ind["eligible"] = (ind["workers"] >= ELIGIBLE_MIN_WORKERS)
    elig = ind["eligible"]

    def _z_elig(s: pd.Series) -> pd.Series:
        m = s[elig].mean()
        sd = s[elig].std(ddof=0)
        if not np.isfinite(sd) or sd == 0:
            return pd.Series(0.0, index=s.index)
        return (s - m) / sd

    ind["z_est"] = _z_elig(-g_est)
    ind["z_wrk"] = _z_elig(-g_wrk)
    ind["z_lq"] = _z_elig(ind["lq_wrk_capped"])
    ind["z_scale"] = _z_elig(ind["workers_log"])
    ind["z_vol"] = _z_elig(ind["volatility"])

    ind["raw_score"] = (WEIGHTS["사업체 증감률"] * ind["z_est"]
                        + WEIGHTS["고용 증감률"] * ind["z_wrk"]
                        + WEIGHTS["특화도(LQ)"] * ind["z_lq"]
                        + WEIGHTS["고용 규모"] * ind["z_scale"]
                        + WEIGHTS["변동성"] * ind["z_vol"])
    # 0~100 백분위 점수 (산정 대상 셀 내 상대 순위 — 상위 20%가 80점 이상). 비대상 셀은 NaN.
    ind["support_index"] = np.nan
    if elig.any():
        ind.loc[elig, "support_index"] = (ind.loc[elig, "raw_score"].rank(pct=True, method="average") * 100.0).round(1)

    has_growth = ind["est_growth"].notna() & ind["wrk_growth"].notna()
    ind["quadrant"] = [(_quadrant(e, w) if ok else None)
                       for e, w, ok in zip(g_est, g_wrk, has_growth)]
    # 단일 지표(사업체 감소)만으로는 고위험 플래그가 켜지지 않는다.
    # 조건: ① 산정 대상(종사자 300명↑) ② 사업체·종사자 동반 감소 ③ 지수 상위 20% ④ 고용 규모 1,000명 이상
    ind["flagged"] = (elig & (ind["est_growth"] < 0) & (ind["wrk_growth"] < 0)
                      & (ind["support_index"] >= FLAG_THRESHOLD) & (ind["workers"] >= FLAG_MIN_WORKERS))
    ind["direction"] = [(_direction(q, w) if q else "성장 지원")
                        for q, w in zip(ind["quadrant"].fillna("동반성장"), ind["workers"])]
    ind["reason"] = [
        _reason(e if pd.notna(e) else None, w if pd.notna(w) else None, lq, s, v)
        for e, w, lq, s, v in zip(ind["est_growth"], ind["wrk_growth"], ind["lq_wrk"],
                                  ind["workers"], ind["volatility"])
    ]
    ind = ind.merge(districts[["district", "area_km2"]], on="district", how="left")
    ind["density_workers"] = ind["workers"] / ind["area_km2"].replace(0, np.nan)
    return ind.reset_index(drop=True)


def district_indices(cells: pd.DataFrame) -> pd.DataFrame:
    """자치구 단위 지원 필요 지수 — 산정 대상 셀의 지수를 종사자 수로 가중평균."""
    df = cells[cells["support_index"].notna()].copy()
    df["w"] = df["workers"].clip(lower=1)
    g = df.groupby(["district", "district_code"], as_index=False).apply(
        lambda x: pd.Series({
            "support_index": float(np.average(x["support_index"], weights=x["w"])),
            "flagged_count": int(x["flagged"].sum()),
            "top_cell_index": float(x["support_index"].max()),
            "workers": float(x["workers"].sum()),
            "establishments": float(x["establishments"].sum()),
        }),
        include_groups=False,
    )
    g["support_index"] = g["support_index"].round(1)
    g["top_cell_index"] = g["top_cell_index"].round(1)
    return g.sort_values("support_index", ascending=False).reset_index(drop=True)
