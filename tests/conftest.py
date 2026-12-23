"""pytest 공통 설정 — Django 설정 로드 (pytest-django 없이)."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "seoulbiz.settings")

import django  # noqa: E402

django.setup()
