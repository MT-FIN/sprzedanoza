from django.conf import settings
from django.contrib import admin
from django.urls import path

from config import views

admin.site.site_header = "SprzedanoZa.pl – zaplecze"
admin.site.site_title = "SprzedanoZa.pl"

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path("robots.txt", views.robots_txt),
    path("healthz", views.healthz),
    path("", views.coming_soon, name="home"),
]
