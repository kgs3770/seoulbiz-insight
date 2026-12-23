"""SeoulBiz Insight — 분석 파이프라인 단위 테스트 (pytest).

실제 data/processed/*.csv 를 대상으로
  1) 데이터 무결성  2) 성장률 공식  3) LQ/HHI 계산  4) 복합 위험도 스코어링  5) 보고서 생성
을 검증한다.
"""
from __future__ import annotations

import math

import pandas as pd
import pytest

from insight import analytics as A
from insight import data as D
from insight import reporting
from insight import scoring as S


# ---------------------------------------------------------------------------
# 1. 데이터 무결성
# ---------------------------------------------------------------------------
class TestDataIntegrity:
    def test_row_counts(self):
        df = D.load_stats()
        assert len(df) == 4 * 26 * 20  # 4개년 × (25개 구 + 서울) × (19개 산업 + 전산업)
        assert set(df["year"]) == {2021, 2022, 2023, 2024}
        assert df["district"].nunique() == 26
        assert df["industry_code"].nunique() == 20

    def test_districts_match_geo(self):
        geo = D.load_geo()
        geo_names = {f["properties"]["name"] for f in geo["features"]}
        names = set(D.district_names())
        assert len(geo_names) == 25
        assert geo_names == names
        codes = set(D.load_districts()["district_code"])
        assert codes == {f["properties"]["code"] for f in geo["features"]}

    @pytest.mark.parametrize("year,est,wrk", [
        (2021, 1188091, 5771226),
        (2022, 1180025, 5795425),
        (2023, 1177287, 5800617),
        (2024, 1176066, 5772456),
    ])
    def test_seoul_totals_from_report(self, year, est, wrk):
        """서울특별시 사업체조사 보고서 표기값과 일치."""
        e, w = A._val(year, "서울특별시", "ALL")
        assert e == est
        assert w == wrk

    @pytest.mark.parametrize("year", [2021, 2022, 2023, 2024])
    def test_industry_sums_equal_totals(self, year):
        """19개 산업대분류 합 == 전산업(ALL) 값 (서울 및 모든 자치구)."""
        df = D.load_stats()
        df = df[df["year"] == year].fillna(0)
        ind = df[df["industry_code"] != "ALL"].groupby("district")[["establishments", "workers"]].sum()
        allr = df[df["industry_code"] == "ALL"].set_index("district")[["establishments", "workers"]]
        diff_e = (allr["establishments"] - ind["establishments"]).abs()
        diff_w = (allr["workers"] - ind["workers"]).abs()
        assert diff_e.max() <= 2, diff_e.sort_values().tail()
        assert diff_w.max() <= 2
        # 서울특별시 행은 정확히 일치
        assert allr.loc["서울특별시", "establishments"] == ind.loc["서울특별시", "establishments"]
        assert allr.loc["서울특별시", "workers"] == ind.loc["서울특별시", "workers"]

    def test_sum_of_districts_equals_seoul(self):
        df = D.load_stats().fillna(0)
        d = df[(df["year"] == 2024) & (df["industry_code"] == "ALL")].set_index("district")
        districts = d.drop(index="서울특별시")
        assert districts["establishments"].sum() == d.loc["서울특별시", "establishments"]
        assert districts["workers"].sum() == d.loc["서울특별시", "workers"]

    def test_no_negative_values(self):
        df = D.load_stats().dropna(subset=["establishments", "workers"])
        assert (df["establishments"] >= 0).all()
        assert (df["workers"] >= 0).all()

    def test_known_district_values(self):
        """보고서 표기값 샘플 검증 (2024년)."""
        assert A._val(2024, "강남구", "ALL") == (101160, 755251)
        assert A._val(2024, "금천구", "ALL") == (48067, 257675)
        assert A._val(2024, "강남구", "J") == (7754, 92747)
        assert A._val(2024, "금천구", "C") == (5888, 38144)

    def test_supplementary_is_flagged_simulated(self):
        sup = D.load_supplementary()
        assert len(sup) == 25
        assert (sup["is_simulated"] == 1).all()
        meta = D.load_metadata()
        assert meta["supplementary"]["is_simulated"] is True
        assert meta["snapshot_date"] == "2024-12-31"


# ---------------------------------------------------------------------------
# 2. 성장률 공식
# ---------------------------------------------------------------------------
class TestGrowth:
    def test_pct_formula(self):
        assert A._pct(120, 100) == pytest.approx(20.0)
        assert A._pct(80, 100) == pytest.approx(-20.0)
        assert A._pct(100, 100) == pytest.approx(0.0)
        assert A._pct(100, 0) is None
        assert A._pct(None, 100) is None

    def test_industry_growth_matches_manual(self):
        ig = A.industry_growth(2024)
        c = next(r for r in ig["industries"] if r["code"] == "C")
        assert c["establishments"] == 62032 and c["workers"] == 237097
        assert c["est_growth"] == pytest.approx((62032 - 67269) / 67269 * 100)
        assert c["wrk_growth"] == pytest.approx((237097 - 241919) / 241919 * 100)
        assert c["quadrant"] == "위기주의"

    def test_growth_2023_uses_prev_year(self):
        ig = A.industry_growth(2023)
        assert ig["prev_year"] == 2022
        c = next(r for r in ig["industries"] if r["code"] == "C")
        assert c["est_growth"] == pytest.approx((67269 - 75641) / 75641 * 100)

    def test_series_and_forecast_structure(self):
        ig = A.industry_growth(2024)
        r = ig["industries"][0]
        assert [p["year"] for p in r["series"]] == [2021, 2022, 2023, 2024, 2025, 2026, 2027]
        actual = [p for p in r["series"] if not p["forecast"]]
        fc = [p for p in r["series"] if p["forecast"]]
        assert len(actual) == 4 and len(fc) == 3
        assert all(p["establishments"] >= 0 for p in r["series"])
        assert r["series"][0]["est_growth"] is None  # 2021은 전년 없음

    def test_quadrant_partition(self):
        ig = A.industry_growth(2024)
        total = sum(q["count"] for q in ig["quadrants"].values())
        assert total == 19
        for r in ig["industries"]:
            e, w = r["est_growth"], r["wrk_growth"]
            if e >= 0 and w >= 0:
                assert r["quadrant"] == "동반성장"
            elif e < 0 and w >= 0:
                assert r["quadrant"] == "규모화"
            elif e >= 0 and w < 0:
                assert r["quadrant"] == "과밀경쟁"
            else:
                assert r["quadrant"] == "위기주의"

    def test_cagr(self):
        assert A._cagr(100, 121, 2) == pytest.approx(10.0)
        assert A._cagr(0, 100, 2) is None


# ---------------------------------------------------------------------------
# 3. LQ · HHI
# ---------------------------------------------------------------------------
class TestLQHHI:
    def test_lq_helper(self):
        # 지역 비중 30%, 서울 비중 15% → LQ 2.0
        assert A._lq(30, 100, 150, 1000) == pytest.approx(2.0)
        assert A._lq(1, 100, 0, 1000) == 0.0

    def test_lq_identity_weighted_average_is_one(self):
        """모든 자치구의 (x_di / X_i) 합은 1 — LQ 가중평균이 1 이 되는 성질."""
        stats = D.load_stats().fillna(0)
        s24 = stats[stats["year"] == 2024]
        seoul = s24[s24["district"] == "서울특별시"].set_index("industry_code")["workers"]
        d = s24[(s24["district"] != "서울특별시") & (s24["industry_code"] != "ALL")]
        for code in D.INDUSTRY_CODES:
            ratio = d[d["industry_code"] == code]["workers"].sum() / seoul[code]
            assert ratio == pytest.approx(1.0, abs=1e-9)

    def test_lq_manual_geumcheon_manufacturing(self):
        dc = A.district_compare("강남구", "금천구", 2024)
        row = next(r for r in dc["industries"] if r["code"] == "C")
        expected = (5888 / 48067) / (62032 / 1176066)
        assert row["b_lq_est"] == pytest.approx(expected)
        # 종사자 기준 LQ: 금천구 제조업은 서울 평균의 3배 이상
        expected_w = (38144 / 257675) / (237097 / 5772456)
        assert row["b_lq_wrk"] == pytest.approx(expected_w)
        assert row["b_lq_wrk"] > 3.0

    def test_hhi_bounds_and_formula(self):
        assert A._hhi([100]) == pytest.approx(10000.0)
        assert A._hhi([50, 50]) == pytest.approx(5000.0)
        assert A._hhi([10] * 10) == pytest.approx(1000.0)
        lm = A.lq_matrix(2024, "workers")
        assert len(lm["rows"]) == 25
        assert len(lm["columns"]) == 19
        for r in lm["rows"]:
            assert 0 < r["hhi"] <= 10000
            assert len(r["lq"]) == 19
        # HHI 순위는 내림차순
        hhis = [x["hhi"] for x in lm["hhi_ranking"]]
        assert hhis == sorted(hhis, reverse=True)

    def test_hhi_manual_geumcheon(self):
        stats = D.load_stats().fillna(0)
        s = stats[(stats["year"] == 2024) & (stats["district"] == "금천구") & (stats["industry_code"] != "ALL")]
        total = s["workers"].sum()
        shares = s["workers"] / total * 100  # %
        expected = float((shares ** 2).sum())  # _hhi = Σ(비중%)²
        lm = A.lq_matrix(2024, "workers")
        row = next(r for r in lm["rows"] if r["district"] == "금천구")
        assert row["hhi"] == pytest.approx(expected, rel=1e-6)


# ---------------------------------------------------------------------------
# 4. 복합 위험도 스코어링
# ---------------------------------------------------------------------------
class TestScoring:
    @pytest.fixture(scope="class")
    def cells(self):
        return S.build_cells(2024)

    def test_cell_shape_and_index_range(self, cells):
        assert len(cells) == 25 * 19
        assert cells["district"].nunique() == 25
        # 지수는 산정 대상(eligible: 종사자 300명↑) 셀에만 부여되고 0~100 범위
        assert cells["support_index"].dropna().between(0, 100).all()
        assert cells.loc[cells["eligible"], "support_index"].notna().all()
        assert cells.loc[~cells["eligible"], "support_index"].isna().all()
        assert set(cells["quadrant"]) <= set(D.QUADRANTS)

    def test_weights_sum_to_one(self):
        assert sum(S.WEIGHTS.values()) == pytest.approx(1.0)

    def test_flag_requires_multiple_indicators(self, cells):
        f = cells[cells["flagged"]]
        assert len(f) > 0
        # 플래그 조건: 사업체·종사자 모두 감소 + 지수 ≥ 80 + 종사자 1,000명 이상
        assert (f["est_growth"] < 0).all()
        assert (f["wrk_growth"] < 0).all()
        assert (f["support_index"] >= S.FLAG_THRESHOLD).all()
        assert (f["workers"] >= S.FLAG_MIN_WORKERS).all()

    def test_single_indicator_decline_is_not_flagged(self, cells):
        """사업체만 감소(종사자 증가, 규모화)한 셀은 고위험으로 분류하지 않는다."""
        only_est_down = cells[(cells["est_growth"] < 0) & (cells["wrk_growth"] >= 0)]
        assert len(only_est_down) > 0
        assert not only_est_down["flagged"].any()

    def test_small_cells_do_not_dominate(self, cells):
        """축소 보정 덕분에 초소규모 업종(종사자 1,000명 미만)이 상위권을 차지하지 않는다."""
        top10 = cells.sort_values("support_index", ascending=False).head(10)
        assert (top10["workers"] >= S.FLAG_MIN_WORKERS).all()
        assert not (cells[cells["industry_code"].isin(["A", "B"])]["flagged"]).any()

    def test_top_risk_is_gangnam_it(self, cells):
        top = cells.sort_values("support_index", ascending=False).iloc[0]
        assert top["district"] == "강남구"
        assert top["industry_code"] == "J"
        assert top["flagged"]

    def test_district_index_weighted_mean(self, cells):
        di = S.district_indices(cells)
        assert len(di) == 25
        # 가중평균은 셀 지수의 최소·최대 사이
        assert di["support_index"].between(cells["support_index"].min(), cells["support_index"].max()).all()

    def test_2021_has_no_growth_flags(self):
        cells21 = S.build_cells(2021)
        assert not cells21["flagged"].any()


# ---------------------------------------------------------------------------
# 5. 보고서 생성
# ---------------------------------------------------------------------------
class TestReports:
    def test_generate_reports(self, tmp_path):
        from django.test import override_settings
        with override_settings(REPORTS_DIR=str(tmp_path)):
            paths = reporting.write_reports(2024)
            assert set(paths) == {"growth", "policy"}
            growth = paths["growth"].read_text(encoding="utf-8")
            policy = paths["policy"].read_text(encoding="utf-8")
            for kw in ["서울시 업종별 성장·쇠퇴 분석 보고서", "핵심 요약", "서울시 전체 추이", "4분면",
                       "추세 기반 전망", "사업체 수 감소만으로", "1,176,066", "5,772,456"]:
                assert kw in growth, kw
            for kw in ["서울시 지역별 기업지원 정책 제안서", "복합 지원 필요 지수", "고위험 모니터링",
                       "경영 컨설팅", "판로", "디지털 전환", "고용 유지",
                       "사업체 수 감소만으로", "강남구"]:
                assert kw in policy, kw
            assert growth.count("|") > 100 and policy.count("|") > 100

    def test_reports_exist_in_repo(self):
        from pathlib import Path
        from django.conf import settings as dj_settings
        for name in reporting.REPORT_FILES.values():
            p = Path(dj_settings.REPORTS_DIR) / name
            assert p.exists(), p
            assert p.stat().st_size > 5000

    def test_export_rows(self):
        fields, rows = A.export_rows("stats")
        assert len(rows) == 2080
        assert "establishments" in fields
        f2, r2 = A.export_rows("policy")
        assert len(r2) == 475 and "support_index" in f2

    def test_clean_json_handles_nan(self):
        out = A.clean_json({"a": float("nan"), "b": float("inf"), "c": 1.23456})
        assert out["a"] is None and out["b"] is None
        assert out["c"] == pytest.approx(1.2346)
