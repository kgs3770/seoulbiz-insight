"""SeoulBiz Insight REST API (/api/...)."""
from __future__ import annotations

import csv
import io
import json

from django.http import HttpResponse, JsonResponse

from . import analytics as A
from . import data as D


def _json(payload, status=200):
    return JsonResponse(A.clean_json(payload), json_dumps_params={"ensure_ascii": False}, status=status)


def _q(request, key, default=None):
    v = request.GET.get(key, default)
    return v if v not in ("", "null", "None") else default


# /api/overview/?year=2024&district=전체&industry=전체
def overview_api(request):
    data = A.overview(
        year=_q(request, "year"),
        district=_q(request, "district"),
        industry=_q(request, "industry"),
    )
    return _json(data)


# /api/map/?metric=establishments|workers|density|growth|support&year=2024&industry=전체
def map_api(request):
    metric = _q(request, "metric", "establishments")
    data = A.overview(
        year=_q(request, "year"),
        district=_q(request, "district"),
        industry=_q(request, "industry"),
    )
    rows = []
    for r in data["map"]:
        val = {
            "establishments": r["establishments"],
            "workers": r["workers"],
            "density": r["density"],
            "growth": r["growth"],
            "support": r["support_index"],
        }.get(metric, r["establishments"])
        rows.append({**r, "metric": metric, "value": val})
    return _json({
        "year": data["year"], "metric": metric, "district": data["district"], "industry": data["industry"],
        "rows": rows, "options": data["options"],
    })


# /api/industries/?year=2024&industry=J&metric=establishments
def industries_api(request):
    data = A.industry_growth(year=_q(request, "year"))
    industry = A._norm_industry(_q(request, "industry"))
    metric = _q(request, "metric", "establishments")
    resp = {
        "year": data["year"], "prev_year": data["prev_year"],
        "industries": data["industries"],
        "quadrants": data["quadrants"],
        "top_growth": data["top_growth"], "top_decline": data["top_decline"],
        "top_worker_growth": data["top_worker_growth"], "cagr_top": data["cagr_top"],
        "seoul_total": data["seoul_total"],
        "quadrant_desc": data["quadrant_desc"],
        "forecast_note": data["forecast_note"],
        "classification_note": data["classification_note"],
        "selected": industry, "metric": metric,
    }
    if industry:
        row = next((r for r in data["industries"] if r["code"] == industry), None)
        resp["selected_industry"] = row
    return _json(resp)


# /api/districts/
def districts_api(request):
    year = A._norm_year(_q(request, "year"))
    metric = "establishments" if _q(request, "metric") == "establishments" else "workers"
    return _json({
        "year": year,
        "lq": A.lq_matrix(year, metric),
        "districts": D.load_districts().to_dict(orient="records"),
    })


# /api/districts/compare/?a=강남구&b=금천구&year=2024
def district_compare_api(request):
    data = A.district_compare(
        a=_q(request, "a", "강남구"),
        b=_q(request, "b", "금천구"),
        year=_q(request, "year"),
    )
    return _json(data)


# /api/districts/lq/?year=2024&metric=workers
def district_lq_api(request):
    year = A._norm_year(_q(request, "year"))
    metric = _q(request, "metric", "workers")
    return _json({
        "year": year,
        "lq": A.lq_matrix(year, metric),
        "business": A.business_districts(year, _q(request, "industry"), _q(request, "bd_metric", "density")),
    })


# /api/business-districts/?year=2024&industry=ALL&metric=density|sales|footfall|closure
def business_districts_api(request):
    return _json(A.business_districts(
        year=_q(request, "year"), industry=_q(request, "industry"), metric=_q(request, "metric", "density"),
    ))


# /api/policy/?year=2024
def policy_api(request):
    return _json(A.policy(year=_q(request, "year")))


# /api/export/?format=csv|json&dataset=stats|policy|districts
def export_api(request):
    fmt = (_q(request, "format", "csv") or "csv").lower()
    dataset = _q(request, "dataset", "stats")
    fields, rows = A.export_rows(dataset)
    if fmt == "json":
        payload = {"dataset": dataset, "count": len(rows), "fields": fields, "rows": rows,
                   "source": D.load_metadata()["primary_source"]["name"],
                   "snapshot_date": D.load_metadata()["snapshot_date"]}
        resp = HttpResponse(json.dumps(A.clean_json(payload), ensure_ascii=False),
                            content_type="application/json; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="seoulbiz_{dataset}.json"'
        return resp
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow(r)
    resp = HttpResponse("\ufeff" + buf.getvalue(), content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="seoulbiz_{dataset}.csv"'
    return resp


# /api/filters/ — 필터 옵션·메타
def filters_api(request):
    return _json(A.filter_options())
