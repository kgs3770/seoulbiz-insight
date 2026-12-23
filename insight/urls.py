"""SeoulBiz Insight URL 라우팅."""
from django.urls import path

from . import api, views

urlpatterns = [
    # Pages
    path("", views.overview, name="overview"),
    path("industries/", views.industries, name="industries"),
    path("districts/", views.districts, name="districts"),
    path("policy/", views.policy, name="policy"),
    path("report/", views.report_view, name="report"),
    path("report/download/", views.report_download, name="report_download"),
    # JSON / CSV API
    path("api/overview/", api.overview_api, name="api_overview"),
    path("api/map/", api.map_api, name="api_map"),
    path("api/industries/", api.industries_api, name="api_industries"),
    path("api/districts/", api.districts_api, name="api_districts"),
    path("api/districts/compare/", api.district_compare_api, name="api_district_compare"),
    path("api/districts/lq/", api.district_lq_api, name="api_district_lq"),
    path("api/business-districts/", api.business_districts_api, name="api_business_districts"),
    path("api/policy/", api.policy_api, name="api_policy"),
    path("api/export/", api.export_api, name="api_export"),
    path("api/filters/", api.filters_api, name="api_filters"),
]
