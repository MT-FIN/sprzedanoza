"""IndexNow: powiadamianie Binga (i innych wyszukiwarek z tego protokołu) o nowych i zmienionych stronach.

Klucz nie jest tajny – z założenia leży publicznie pod /<klucz>.txt i potwierdza, że zgłasza właściciel domeny.
"""
import json
import urllib.request
from datetime import timedelta
from urllib.parse import urlsplit

from django.conf import settings
from django.utils import timezone

from pages.views import sitemap_entries

BATCH = 10000  # limit protokołu na jedno zgłoszenie


def urls(days=None):
    """Adresy z mapy strony; days – tylko strony zmienione w ostatnich tylu dniach."""
    entries = sitemap_entries()
    if days is None:
        return [u for u, _ in entries]
    since = timezone.now() - timedelta(days=days)
    return [u for u, changed in entries if changed and changed >= since]


def submit(addresses):
    """Wysyła adresy; zwraca listę kodów HTTP (200/202 = przyjęte). Błąd HTTP zgłasza wyjątkiem."""
    if not (settings.SITE_PUBLIC and settings.INDEXNOW_KEY) or settings.DEBUG:
        raise RuntimeError("IndexNow działa tylko na publicznym serwisie.")
    base, codes = settings.SITE_URL.rstrip("/"), []
    for i in range(0, len(addresses), BATCH):
        body = json.dumps({"host": urlsplit(base).netloc, "key": settings.INDEXNOW_KEY,
                           "keyLocation": f"{base}/{settings.INDEXNOW_KEY}.txt", "urlList": addresses[i:i + BATCH]})
        req = urllib.request.Request(settings.INDEXNOW_URL, data=body.encode(), method="POST", headers={
            "Content-Type": "application/json; charset=utf-8", "User-Agent": settings.HTTP_USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as r:
            codes.append(r.status)
    return codes
