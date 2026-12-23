"""SeoulBiz Insight ORM 모델 — data/processed CSV의 DB 미러.

분석 엔진(analytics.py)은 CSV를 직접 읽어 계산하지만, 이 모델들은
`python manage.py build_dataset` 으로 적재해 SQLite에서 조회·검증·관리할 수 있다.
"""
from __future__ import annotations

from django.db import models


class District(models.Model):
    code = models.CharField("자치구 코드", max_length=10, primary_key=True)
    name = models.CharField("자치구", max_length=20, unique=True)
    name_eng = models.CharField(max_length=40, blank=True)
    area_km2 = models.FloatField(null=True, blank=True)
    centroid_lon = models.FloatField(null=True, blank=True)
    centroid_lat = models.FloatField(null=True, blank=True)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return self.name


class Industry(models.Model):
    code = models.CharField("산업대분류 코드", max_length=2, primary_key=True)
    name = models.CharField("산업대분류", max_length=80)
    short = models.CharField("약칭", max_length=30)
    group = models.CharField("산업군", max_length=30)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} {self.short}"


class StatRecord(models.Model):
    """사업체조사 실측값 (연도 × 자치구 × 산업대분류)."""
    year = models.IntegerField(db_index=True)
    district = models.ForeignKey(District, on_delete=models.CASCADE, related_name="stats",
                                 to_field="code", db_column="district_code")
    industry = models.ForeignKey(Industry, on_delete=models.CASCADE, related_name="stats",
                                 to_field="code", db_column="industry_code")
    establishments = models.IntegerField(null=True, blank=True)
    workers = models.IntegerField(null=True, blank=True)
    suppressed_cells = models.IntegerField(default=0)

    class Meta:
        unique_together = ("year", "district", "industry")
        indexes = [models.Index(fields=["year", "district"])]

    def __str__(self):
        return f"{self.year} {self.district_id} {self.industry_id}"


class SupplementaryIndicator(models.Model):
    """상권 보완 지표 — is_simulated=True 이면 시뮬레이션 값."""
    district = models.ForeignKey(District, on_delete=models.CASCADE, related_name="supplementary",
                                 to_field="code", db_column="district_code")
    year = models.IntegerField(default=2024)
    sales_index = models.FloatField(null=True, blank=True)
    footfall_index = models.FloatField(null=True, blank=True)
    closure_rate_pct = models.FloatField(null=True, blank=True)
    opening_rate_pct = models.FloatField(null=True, blank=True)
    is_simulated = models.BooleanField(default=True)
    basis = models.CharField(max_length=200, blank=True)

    class Meta:
        unique_together = ("district", "year")

    def __str__(self):
        return f"{self.district_id} {self.year} (sim={self.is_simulated})"
