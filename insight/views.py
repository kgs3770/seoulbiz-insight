"""SeoulBiz Insight 화면 뷰."""
from __future__ import annotations

from django.http import HttpResponse
from django.shortcuts import render

from . import data as D
from . import reporting
from .md import md_to_html


def _ctx(active: str, title: str) -> dict:
    return {"active": active, "page_title": title}


def overview(request):
    ctx = _ctx("overview", "서울시 산업 현황 대시보드")
    ctx["meta"] = D.load_metadata()
    ctx["geo"] = D.load_geo()
    return render(request, "insight/overview.html", ctx)


def industries(request):
    ctx = _ctx("industries", "업종별 성장·쇠퇴 분석")
    ctx["meta"] = D.load_metadata()
    return render(request, "insight/industries.html", ctx)


def districts(request):
    ctx = _ctx("districts", "지역별 산업구조 비교 · 상권 분석")
    ctx["meta"] = D.load_metadata()
    ctx["geo"] = D.load_geo()
    return render(request, "insight/districts.html", ctx)


def policy(request):
    ctx = _ctx("policy", "기업지원 정책 제안")
    ctx["meta"] = D.load_metadata()
    return render(request, "insight/policy.html", ctx)


def report_view(request):
    ctx = _ctx("report", "종합 분석 보고서")
    ctx["meta"] = D.load_metadata()
    tab = request.GET.get("tab", "growth")
    tab = tab if tab in reporting.REPORT_FILES else "growth"
    growth_md = reporting.read_report("growth")
    policy_md = reporting.read_report("policy")
    ctx["tab"] = tab
    ctx["growth_html"] = md_to_html(growth_md or "")
    ctx["policy_html"] = md_to_html(policy_md or "")
    ctx["growth_raw"] = growth_md or ""
    ctx["policy_raw"] = policy_md or ""
    ctx["report_files"] = reporting.REPORT_FILES
    ctx["report_titles"] = reporting.REPORT_TITLES
    return render(request, "insight/report.html", ctx)


def report_download(request):
    kind = request.GET.get("type", "growth")
    kind = kind if kind in reporting.REPORT_FILES else "growth"
    md = reporting.read_report(kind)
    if md is None:
        md = "# 보고서를 찾을 수 없습니다."
    resp = HttpResponse(md, content_type="text/markdown; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{reporting.REPORT_FILES[kind]}"'
    return resp
