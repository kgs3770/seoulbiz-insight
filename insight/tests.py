"""Django 화면 · API · 모델 테스트 (python manage.py test insight)."""
from __future__ import annotations

import csv
import io
import json

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from . import analytics as A
from . import data as D
from .models import District, Industry, StatRecord, SupplementaryIndicator


class PageTests(TestCase):
    def test_pages_return_200(self):
        for name in ["overview", "industries", "districts", "policy", "report"]:
            resp = self.client.get(reverse(name))
            self.assertEqual(resp.status_code, 200, name)
            self.assertContains(resp, "SeoulBiz Insight")
            self.assertContains(resp, "데이터 기준일 2024-12-31")

    def test_report_tab_switch(self):
        resp = self.client.get(reverse("report") + "?tab=policy")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "지역별 기업지원 정책 제안서")
        self.assertContains(resp, "md-body")

    def test_overview_has_map_geo_and_kpi_slots(self):
        resp = self.client.get(reverse("overview"))
        self.assertContains(resp, "geo-data")
        self.assertContains(resp, "자치구 TOP 10")
        self.assertContains(resp, "seoul-map")
        self.assertContains(resp, "고위험 모니터링")
        self.assertContains(resp, "FeatureCollection")

    def test_districts_has_three_tabs(self):
        resp = self.client.get(reverse("districts"))
        self.assertContains(resp, "지역 비교")
        self.assertContains(resp, "LQ 히트맵")
        self.assertContains(resp, "상권 분석")
        self.assertContains(resp, "시뮬레이션")


class ApiTests(TestCase):
    def _json(self, url):
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200, url)
        self.assertEqual(resp["Content-Type"].split(";")[0], "application/json")
        return json.loads(resp.content.decode("utf-8"))

    def test_filters_api(self):
        d = self._json("/api/filters/")
        self.assertEqual(d["years"], [2021, 2022, 2023, 2024])
        self.assertEqual(len(d["districts"]), 25)
        self.assertEqual(len(d["industries"]), 19)
        self.assertTrue(d["meta"]["supplementary_simulated"])
        self.assertEqual(d["meta"]["snapshot_date"], "2024-12-31")

    def test_overview_api_schema(self):
        d = self._json("/api/overview/")
        self.assertEqual(d["year"], 2024)
        k = d["kpis"]
        self.assertEqual(k["total_establishments"], 1176066)
        self.assertEqual(k["total_workers"], 5772456)
        self.assertAlmostEqual(k["avg_workers_per_estab"], 5772456 / 1176066, places=2)
        self.assertEqual(len(d["map"]), 25)
        self.assertEqual(len(d["industry_share"]), 19)
        self.assertEqual(len(d["top_districts"]), 10)
        self.assertEqual(d["top_districts"][0]["district"], "강남구")
        self.assertEqual(k["high_risk_cells"], d["kpis"]["high_risk_cells"])
        self.assertGreater(k["high_risk_cells"], 0)
        row = d["map"][0]
        for key in ["district", "code", "establishments", "workers", "density", "growth",
                    "support_index", "centroid_lon", "centroid_lat", "area_km2"]:
            self.assertIn(key, row)

    def test_overview_filters(self):
        d = self._json("/api/overview/?year=2023&district=강남구&industry=J")
        self.assertEqual(d["year"], 2023)
        self.assertEqual(d["district"], "강남구")
        self.assertEqual(d["industry"], "J")
        self.assertEqual(d["kpis"]["total_establishments"], A._val(2023, "강남구", "J")[0])
        self.assertIsNotNone(d["district_detail"])
        self.assertIsNotNone(d["industry_detail"])
        # 잘못된 필터는 전체로 폴백
        d2 = self._json("/api/overview/?year=1999&district=없는구&industry=ZZ")
        self.assertEqual(d2["year"], 2024)
        self.assertIsNone(d2["district"])
        self.assertIsNone(d2["industry"])

    def test_overview_year_2021_growth_none(self):
        d = self._json("/api/overview/?year=2021")
        self.assertIsNone(d["kpis"]["growth_estab"])
        self.assertEqual(d["kpis"]["high_risk_cells"], 0)

    def test_map_api_metric(self):
        d = self._json("/api/map/?metric=growth&year=2024")
        self.assertEqual(d["metric"], "growth")
        self.assertEqual(len(d["rows"]), 25)
        for r in d["rows"]:
            self.assertIn("value", r)
            self.assertAlmostEqual(r["value"], r["growth"], places=4)
        d2 = self._json("/api/map/?metric=density")
        self.assertTrue(all(r["value"] == r["density"] for r in d2["rows"]))

    def test_industries_api(self):
        d = self._json("/api/industries/?year=2024&industry=C")
        self.assertEqual(len(d["industries"]), 19)
        self.assertEqual(d["selected_industry"]["code"], "C")
        sel = d["selected_industry"]
        self.assertAlmostEqual(sel["est_growth"], -7.79, places=1)
        self.assertEqual(sel["quadrant"], "위기주의")
        self.assertEqual(len(sel["series"]), 7)
        self.assertEqual(sum(1 for p in sel["series"] if p["forecast"]), 3)
        self.assertEqual(d["selected_industry"]["code"], "C")
        # 분면 집계 합 = 19
        self.assertEqual(sum(v["count"] for v in d["quadrants"].values()), 19)

    def test_districts_compare_api_default(self):
        d = self._json("/api/districts/compare/")
        self.assertEqual(d["a"], "강남구")
        self.assertEqual(d["b"], "금천구")
        self.assertEqual(len(d["industries"]), 19)
        self.assertEqual(d["summary"]["a"]["establishments"], 101160)
        self.assertEqual(d["summary"]["b"]["establishments"], 48067)
        self.assertGreater(d["summary"]["a"]["hhi_wrk"], 0)
        row = next(r for r in d["industries"] if r["code"] == "C")
        self.assertGreater(row["b_lq_wrk"], row["a_lq_wrk"])

    def test_districts_compare_custom(self):
        d = self._json("/api/districts/compare/?a=마포구&b=송파구&year=2023")
        self.assertEqual(d["a"], "마포구")
        self.assertEqual(d["b"], "송파구")
        self.assertEqual(d["year"], 2023)

    def test_district_lq_api(self):
        d = self._json("/api/districts/lq/?year=2024&metric=workers")
        lq = d["lq"]
        self.assertEqual(len(lq["rows"]), 25)
        self.assertEqual(len(lq["columns"]), 19)
        self.assertEqual(len(lq["hhi_ranking"]), 25)
        self.assertIn("seoul_hhi", lq)
        self.assertEqual(d["business"]["metric"], "density")

    def test_business_districts_api(self):
        d = self._json("/api/business-districts/?metric=density")
        self.assertFalse(d["is_simulated"])
        self.assertEqual(len(d["districts"]), 25)
        d2 = self._json("/api/business-districts/?metric=sales&industry=J")
        self.assertTrue(d2["is_simulated"])
        self.assertEqual(d2["industry"], "J")
        self.assertTrue(all(x["is_simulated"] for x in d2["districts"]))
        self.assertEqual(len(d2["metrics"]), 4)

    def test_policy_api(self):
        d = self._json("/api/policy/?year=2024")
        self.assertEqual(d["total_cells"], 475)
        self.assertGreater(d["flagged_count"], 0)
        self.assertEqual(len(d["weights"]), 5)
        self.assertAlmostEqual(sum(w["weight"] for w in d["weights"]), 1.0)
        self.assertEqual(len(d["growth_bars"]), 5)
        self.assertEqual(len(d["support_bars"]), 5)
        self.assertEqual(len(d["direction_cards"]), 5)
        top = d["flagged_cells"][0]
        for key in ["district", "short", "est_growth", "wrk_growth", "lq_wrk", "workers",
                    "support_index", "direction", "reason"]:
            self.assertIn(key, top)
        # 플래그 셀은 모두 사업체·종사자 동반 감소
        self.assertTrue(all(c["est_growth"] < 0 and c["wrk_growth"] < 0 for c in d["flagged_cells"]))
        self.assertIn("사업체 수 감소만으로", d["principle"])

    def test_export_csv_stats(self):
        resp = self.client.get("/api/export/?format=csv&dataset=stats")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/csv", resp["Content-Type"])
        self.assertIn("attachment", resp["Content-Disposition"])
        rows = list(csv.DictReader(io.StringIO(resp.content.decode("utf-8-sig"))))
        self.assertEqual(len(rows), 2080)
        self.assertEqual(rows[0]["district"], "서울특별시")

    def test_export_json_policy(self):
        resp = self.client.get("/api/export/?format=json&dataset=policy")
        self.assertEqual(resp.status_code, 200)
        d = json.loads(resp.content.decode("utf-8"))
        self.assertEqual(d["count"], 475)
        self.assertIn("support_index", d["fields"])
        self.assertIn("rows", d)


class ReportTests(TestCase):
    def test_report_download_markdown(self):
        for kind, fname in [("growth", "seoul_industry_growth_report.md"),
                            ("policy", "seoul_policy_proposal.md")]:
            resp = self.client.get(reverse("report_download") + f"?type={kind}")
            self.assertEqual(resp.status_code, 200)
            self.assertIn("text/markdown", resp["Content-Type"])
            self.assertIn(fname, resp["Content-Disposition"])
            body = resp.content.decode("utf-8")
            self.assertGreater(len(body), 5000)
            self.assertIn("# ", body)
        # 잘못된 type 은 growth 로 폴백
        resp = self.client.get(reverse("report_download") + "?type=zzz")
        self.assertIn("seoul_industry_growth_report.md", resp["Content-Disposition"])


class ModelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("build_dataset", verbosity=0)

    def test_counts(self):
        self.assertEqual(District.objects.count(), 26)
        self.assertEqual(Industry.objects.count(), 20)
        self.assertEqual(StatRecord.objects.count(), 2080)
        self.assertEqual(SupplementaryIndicator.objects.count(), 25)

    def test_total_matches_csv(self):
        rec = StatRecord.objects.get(year=2024, district_id="00000", industry_id="ALL")
        self.assertEqual(rec.establishments, 1176066)
        self.assertEqual(rec.workers, 5772456)

    def test_admin_models_registered(self):
        from django.contrib import admin
        from .models import District as Dm, Industry as Im, StatRecord as Sr, SupplementaryIndicator as Si
        for m in (Dm, Im, Sr, Si):
            self.assertIn(m, admin.site._registry)
