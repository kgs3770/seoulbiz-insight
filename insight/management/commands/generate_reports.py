"""자동 보고서 2종 생성: python manage.py generate_reports [--year 2024]"""
from __future__ import annotations

from django.core.management.base import BaseCommand

from insight import reporting


class Command(BaseCommand):
    help = "reports/seoul_industry_growth_report.md · reports/seoul_policy_proposal.md 를 생성한다."

    def add_arguments(self, parser):
        parser.add_argument("--year", type=int, default=2024)

    def handle(self, *args, **options):
        paths = reporting.write_reports(options["year"])
        for key, p in paths.items():
            self.stdout.write(self.style.SUCCESS(f"{key}: {p} ({p.stat().st_size:,} bytes)"))
