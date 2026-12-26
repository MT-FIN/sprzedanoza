"""Widoki techniczne serwisu: strona „Wkrótce”, robots.txt, healthcheck."""
from django.conf import settings
from django.db import connection
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe


@require_safe
def coming_soon(request):
    return render(request, "coming_soon.html")


@require_safe
def robots_txt(request):
    if settings.SITE_PUBLIC:
        body = ("User-agent: *\nDisallow: /static/admin/\nDisallow: /szukaj/\nDisallow: /moje-okolice/dane\n\n"
                f"Sitemap: {settings.SITE_URL.rstrip('/')}/sitemap.xml\n")
    else:
        body = "User-agent: *\nDisallow: /\n"
    return HttpResponse(body, content_type="text/plain; charset=utf-8")


@require_safe
def indexnow_key(request):
    return HttpResponse(settings.INDEXNOW_KEY, content_type="text/plain; charset=utf-8")


@require_safe
def ads_txt(request):
    """Autoryzowani sprzedawcy reklam (IAB ads.txt). Działa też przy ADS_MODE=off – AdSense weryfikuje nim witrynę."""
    client = settings.ADSENSE_CLIENT.strip()
    if not client.startswith("ca-pub-"):
        return HttpResponse("", content_type="text/plain; charset=utf-8", status=404)
    body = f"google.com, {client.removeprefix('ca-')}, DIRECT, f08c47fec0942fa0\n"
    return HttpResponse(body, content_type="text/plain; charset=utf-8")


@require_safe
def icon(request, name):
    """Ikony pod stałymi adresami w katalogu głównym (robot Google pyta o /favicon.ico); nazwy tylko z urls.py."""
    body = (settings.BASE_DIR / "static" / "site" / "img" / name).read_bytes()
    response = HttpResponse(body, content_type="image/x-icon" if name.endswith(".ico") else "image/png")
    response["Cache-Control"] = "public, max-age=86400"
    return response


@never_cache
@require_safe
def healthz(request):
    """Dla monitoringu: 200, jeśli działa aplikacja i baza."""
    try:
        with connection.cursor() as c:
            c.execute("SELECT 1")
            c.fetchone()
    except Exception:
        return HttpResponse("db error\n", status=503, content_type="text/plain")
    return HttpResponse("ok\n", content_type="text/plain")
