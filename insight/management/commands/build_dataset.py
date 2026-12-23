"""data/processed CSV → SQLite(ORM) 적재.

사용: python manage.py build_dataset [--force]
"""
from __future__ import annotations

from django.core.management.base import BaseCommand
from django.db import transaction

from insight import data as D
from insight.models import District, Industry, StatRecord, SupplementaryIndicator


class Command(BaseCommand):
    help = "data/processed/*.csv 를 SQLite(ORM)로 적재한다."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="기존 데이터를 지우고 다시 적재")

    @transaction.atomic
    def handle(self, *args, **options):
        if options["force"]:
            StatRecord.objects.all().delete()
            SupplementaryIndicator.objects.all().delete()
            Industry.objects.all().delete()
            District.objects.all().delete()

        districts = D.load_districts()
        for r in districts.itertuples(index=False):
            District.objects.update_or_create(
                code=str(r.district_code),
                defaults={
                    "name": r.district, "name_eng": r.name_eng, "area_km2": float(r.area_km2),
                    "centroid_lon": float(r.centroid_lon), "centroid_lat": float(r.centroid_lat),
                },
            )
        # 서울특별시(집계 행)용 District
        District.objects.update_or_create(
            code="00000",
            defaults={"name": D.SEOUL, "name_eng": "Seoul", "area_km2": 604.1, "centroid_lon": None, "centroid_lat": None},
        )
        for code in D.INDUSTRY_ORDER:
            m = D.INDUSTRY_META[code]
            Industry.objects.update_or_create(code=code, defaults={"name": m["name"], "short": m["short"], "group": m["group"]})
        Industry.objects.update_or_create(code="ALL", defaults={"name": "전 산업", "short": "전 산업", "group": "전체"})

        stats = D.load_stats()
        n = 0
        for r in stats.itertuples(index=False):
            StatRecord.objects.update_or_create(
                year=int(r.year), district_id=str(r.district_code), industry_id=str(r.industry_code),
                defaults={
                    "establishments": None if r.establishments != r.establishments else int(r.establishments),
                    "workers": None if r.workers != r.workers else int(r.workers),
                    "suppressed_cells": int(r.suppressed_cells),
                },
            )
            n += 1

        supp = D.load_supplementary()
        m = 0
        for r in supp.itertuples(index=False):
            SupplementaryIndicator.objects.update_or_create(
                district_id=str(r.district_code), year=int(r.year),
                defaults={
                    "sales_index": float(r.sales_index), "footfall_index": float(r.footfall_index),
                    "closure_rate_pct": float(r.closure_rate_pct), "opening_rate_pct": float(r.opening_rate_pct),
                    "is_simulated": bool(int(r.is_simulated)), "basis": str(r.basis),
                },
            )
            m += 1
        self.stdout.write(self.style.SUCCESS(
            f"적재 완료: District {District.objects.count()} · Industry {Industry.objects.count()} · "
            f"StatRecord {n} · SupplementaryIndicator {m}"))
