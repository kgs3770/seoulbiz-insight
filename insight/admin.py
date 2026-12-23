from django.contrib import admin

from .models import District, Industry, StatRecord, SupplementaryIndicator


@admin.register(District)
class DistrictAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "area_km2", "centroid_lon", "centroid_lat")
    search_fields = ("name", "name_eng")


@admin.register(Industry)
class IndustryAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "short", "group")
    list_filter = ("group",)


@admin.register(StatRecord)
class StatRecordAdmin(admin.ModelAdmin):
    list_display = ("year", "district", "industry", "establishments", "workers", "suppressed_cells")
    list_filter = ("year", "district", "industry")
    search_fields = ("district__name", "industry__name")


@admin.register(SupplementaryIndicator)
class SupplementaryIndicatorAdmin(admin.ModelAdmin):
    list_display = ("district", "year", "sales_index", "footfall_index", "closure_rate_pct",
                    "opening_rate_pct", "is_simulated")
    list_filter = ("year", "is_simulated")
