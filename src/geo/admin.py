from django.contrib.gis import admin

from .models import AddressPoint, Area, AreaAlias, Dataset, Street


@admin.register(Dataset)
class DatasetAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "licence", "publication_allowed", "obligations_met_at")
    list_editable = ("publication_allowed",)


class AliasInline(admin.TabularInline):
    model = AreaAlias
    extra = 1


@admin.register(Area)
class AreaAdmin(admin.GISModelAdmin):
    list_display = ("name", "kind", "city", "parent", "is_historical", "dataset")
    list_filter = ("kind", "city", "is_historical")
    search_fields = ("name", "slug")
    inlines = [AliasInline]


@admin.register(Street)
class StreetAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "slug", "ulic")
    list_filter = ("city",)
    search_fields = ("name",)


@admin.register(AddressPoint)
class AddressPointAdmin(admin.ModelAdmin):
    list_display = ("street", "number", "postcode")
    search_fields = ("street__name", "number")
    raw_id_fields = ("street",)
