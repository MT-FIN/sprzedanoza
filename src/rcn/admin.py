from django.contrib import admin

from .models import Feed, FeedMonth, ImportRun


@admin.register(Feed)
class FeedAdmin(admin.ModelAdmin):
    list_display = ("teryt_powiat", "name", "city", "data_until", "history_from", "is_active")


@admin.register(FeedMonth)
class FeedMonthAdmin(admin.ModelAdmin):
    list_display = ("feed", "month", "n_raw", "n_clean", "is_complete")
    list_filter = ("feed", "is_complete")


@admin.register(ImportRun)
class ImportRunAdmin(admin.ModelAdmin):
    list_display = ("feed", "layer", "date_from", "date_to", "status", "hits", "fetched", "inserted", "updated",
                    "started_at", "finished_at")
    list_filter = ("feed", "status")
