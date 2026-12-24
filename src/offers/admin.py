from django.contrib import admin

from .models import Source


@admin.register(Source)
class SourceAdmin(admin.ModelAdmin):
    list_display = ("dataset_id", "institution", "hq_city", "scope", "n_units", "n_no_id", "file_date", "ok_at", "error")
    list_filter = ("scope",)
    search_fields = ("institution", "title", "dataset_id")
