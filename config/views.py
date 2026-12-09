"""Widoki techniczne serwisu: strona „Wkrótce”, robots.txt, healthcheck."""
from django.conf import settings
from django.db import connection
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe


@require_safe
def coming_soon(request):
    return render(request, "coming_soon.html")


def redirect_calc(request):
    return redirect("calc_mortgage", permanent=False)


@require_safe
def robots_txt(request):
    if settings.SITE_PUBLIC:
        body = ("User-agent: *\nDisallow: /static/admin/\nDisallow: /szukaj/\n\n"
                f"Sitemap: {settings.SITE_URL.rstrip('/')}/sitemap.xml\n")
    else:
        body = "User-agent: *\nDisallow: /\n"
    return HttpResponse(body, content_type="text/plain; charset=utf-8")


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
