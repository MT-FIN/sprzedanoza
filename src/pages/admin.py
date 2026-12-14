from django.contrib import admin, messages
from django.utils import timezone

from geo.models import Dataset

from .models import Page, Parameter


def blocking_dataset(page):
    """Źródło danych, które blokuje publikację strony (warunki licencji niespełnione), albo None."""
    datasets = []
    if page.area_id:
        datasets.append(page.area.dataset)
        if page.area.city_id:
            datasets.append(page.area.city.dataset)
    if page.street_id:
        datasets.append(page.street.dataset)
    return next((d for d in datasets if not d.publication_allowed), None)


@admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    list_display = ("path", "kind", "status", "eligible", "eligibility_n", "needs_review", "approved_at")
    list_filter = ("status", "kind", "eligible", "needs_review")
    search_fields = ("path",)
    readonly_fields = ("eligible", "eligibility_n", "eligibility_checked_at", "approved_by", "approved_at")
    actions = ["approve"]

    @admin.action(description="Zatwierdź zaznaczone strony")
    def approve(self, request, queryset):
        ok, blocked, retired = 0, [], 0
        for page in queryset.select_related("area__dataset", "area__city__dataset", "street__dataset"):
            if page.status == Page.Status.RETIRED:  # wycofana strona zostaje przekierowaniem
                retired += 1
                continue
            ds = blocking_dataset(page)
            if ds:
                blocked.append(f"{page.path} ({ds.code})")
                continue
            page.status, page.needs_review = Page.Status.APPROVED, False
            page.approved_by, page.approved_at = request.user, timezone.now()
            page.published_at = page.published_at or timezone.now()
            page.save()
            ok += 1
        self.message_user(request, f"Zatwierdzono {ok}." + (f" Pominięto wycofane: {retired}." if retired else ""))
        if blocked:
            self.message_user(request, "Zablokowane przez warunki licencji źródła: " + ", ".join(blocked[:20]),
                              level=messages.WARNING)

    def save_model(self, request, obj, form, change):
        if change and "intro" in form.changed_data:
            obj.needs_review = True  # zmiana treści wymaga ponownego przeglądu
        super().save_model(request, obj, form, change)


@admin.register(Parameter)
class ParameterAdmin(admin.ModelAdmin):
    list_display = ("key", "valid_from", "value")
