"""템플릿 공통 컨텍스트 — 데이터 기준일·출처 배너용."""
from __future__ import annotations

from . import data as D


def site_context(request):
    meta = D.load_metadata()
    return {
        "SITE_NAME": "SeoulBiz Insight",
        "SNAPSHOT_DATE": meta["snapshot_date"],
        "SNAPSHOT_LABEL": meta["snapshot_label"],
        "PRIMARY_SOURCE": meta["primary_source"]["name"],
        "SUPPLEMENTARY_SIM": meta["supplementary"]["is_simulated"],
    }
