import hashlib
import logging
import re

from django.conf import settings
from django.core.cache import caches

log = logging.getLogger(__name__)


class NoIndexBeforeLaunchMiddleware:
    """Do startu publicznego (SITE_PUBLIC=0) każda odpowiedź ma X-Robots-Tag: noindex, nofollow."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not settings.SITE_PUBLIC:
            response["X-Robots-Tag"] = "noindex, nofollow"
        return response


# strony serwisu: główna, miasta/dzielnice/osiedla/ulice, kalkulatory, metodologia, mapa strony
CACHEABLE_PATH = re.compile(
    r"^/(?:|sitemap\.xml|metodologia/|sprawdz-cene/|kalkulatory/(?:[a-z-]+/)?|[a-z0-9-]+/(?:(?:dzielnica|osiedle|ulica)/[a-z0-9-]+/)?)$")


def page_cache():
    return caches["pages"]


def clear_page_cache():
    try:
        page_cache().clear()
    except Exception:  # noqa: BLE001 – np. brak katalogu przed pierwszym wdrożeniem; zapis do panelu ma przejść
        log.exception("page cache clear")


class PublicPageCacheMiddleware:
    """Gotowe strony dla niezalogowanych, dopiero po starcie publicznym.

    Pomijamy: zalogowanych (cookie sesji – podgląd szkiców), adresy z parametrami (np. ?cena= w kalkulatorach –
    inaczej każdy mógłby zapchać pamięć dowolnymi parametrami), odpowiedzi ustawiające cookie i inne niż 200/301.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not self.cacheable(request):
            return self.get_response(request)
        key = "page:" + hashlib.sha256(request.path.encode()).hexdigest()
        try:
            response = page_cache().get(key)
        except Exception:  # noqa: BLE001 – pamięć podręczna nie może psuć strony
            log.exception("page cache get")
            response = None
        if response is not None:
            response["X-Page-Cache"] = "hit"
            return response
        response = self.get_response(request)
        if (request.method == "GET" and response.status_code in (200, 301) and not response.cookies
                and not getattr(response, "streaming", False)):
            try:
                page_cache().set(key, response)
            except Exception:  # noqa: BLE001
                log.exception("page cache set")
            response["X-Page-Cache"] = "miss"
        return response

    @staticmethod
    def cacheable(request):
        return (settings.SITE_PUBLIC and request.method in ("GET", "HEAD") and not request.GET
                and settings.SESSION_COOKIE_NAME not in request.COOKIES
                and not request.path.startswith("/" + settings.ADMIN_URL)
                and CACHEABLE_PATH.match(request.path) is not None)
