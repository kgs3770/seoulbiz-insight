#!/usr/bin/env bash
# 전체 재현 파이프라인: 원본 PDF 파싱 → 가공 → DB 적재 → 보고서 생성 → 테스트
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== 1/5 원본 보고서 PDF 파싱 (data/raw/*.pdf → data/processed/seoul_business_stats.csv)"
python3 scripts/parse_seoul_business_reports.py

echo "== 2/5 자치구 메타·GeoJSON·보완 지표 생성"
python3 scripts/build_processed_data.py

echo "== 3/5 SQLite 적재"
python3 manage.py migrate --noinput
python3 manage.py build_dataset --force

echo "== 4/5 자동 보고서 2종 생성"
python3 manage.py generate_reports

echo "== 5/5 테스트"
python3 -m pytest tests -q
python3 manage.py test insight
python3 manage.py check
echo "완료."
