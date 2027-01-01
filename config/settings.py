"""Ustawienia projektu. Konfiguracja przez zmienne środowiskowe (patrz .env.example)."""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "src"))

from django.core.exceptions import ImproperlyConfigured


def env_list(name, default=""):
    return [x.strip() for x in os.environ.get(name, default).split(",") if x.strip()]


# Domyślnie tryb produkcyjny; lokalnie DJANGO_DEBUG=1 ustawia scripts/dev/manage.sh.
DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-insecure-change-me")
if not DEBUG and SECRET_KEY.startswith("dev-insecure"):
    raise ImproperlyConfigured("Ustaw DJANGO_SECRET_KEY (produkcja) albo DJANGO_DEBUG=1 (lokalnie).")
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")
ADMIN_URL = os.environ.get("DJANGO_ADMIN_URL", "admin/")  # na produkcji nieoczywista ścieżka
# Do startu publicznego: robots.txt blokuje wszystko, każda odpowiedź ma X-Robots-Tag: noindex.
SITE_PUBLIC = os.environ.get("SITE_PUBLIC", "0") == "1"
SITE_URL = os.environ.get("SITE_URL", "https://sprzedanoza.pl")  # adresy kanoniczne i sitemap
# Reklamy: off | placeholder (zarezerwowane, oznaczone miejsca – podgląd układu) | adsense
ADS_MODE = os.environ.get("ADS_MODE", "placeholder")
ADSENSE_CLIENT = os.environ.get("ADSENSE_CLIENT", "")
# Moduł partnerski kredytów: bez adresu partnera moduł się nie wyświetla (nie pokazujemy fikcyjnego partnera)
PARTNER_MORTGAGE_URL = os.environ.get("PARTNER_MORTGAGE_URL", "")
# Administrator danych i kontakt (polityka prywatności, strona kontaktowa). Bez nich strony pokazują ostrzeżenie
# w podglądzie, a dla odwiedzających zwracają 404 – nie startujemy z niepełną polityką.
OPERATOR_NAME = os.environ.get("OPERATOR_NAME", "")        # imię i nazwisko / nazwa firmy
OPERATOR_ADDRESS = os.environ.get("OPERATOR_ADDRESS", "")  # adres do korespondencji
OPERATOR_ID = os.environ.get("OPERATOR_ID", "")            # np. „NIP 1234567890” (opcjonalnie)
CONTACT_EMAIL = os.environ.get("CONTACT_EMAIL", "")
PRESS_EMAIL = os.environ.get("PRESS_EMAIL", "")  # strona „Dla mediów”; puste = CONTACT_EMAIL
PRESS_PHONE = os.environ.get("PRESS_PHONE", "")  # publiczny numer; puste = bez telefonu

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
    "geo",
    "rcn",
    "stats",
    "pages",
    "offers",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "config.middleware.NoIndexBeforeLaunchMiddleware",
    "config.middleware.PublicPageCacheMiddleware",
]

ROOT_URLCONF = "config.urls"

# „pages”: gotowe strony dla niezalogowanych (config.middleware.PublicPageCacheMiddleware) – na produkcji w plikach,
# wspólne dla wszystkich procesów gunicorna; czyszczone po imporcie, wdrożeniu i zmianie strony w panelu.
# Tabela cen według budynków na stronie ulicy: tylko lokalny podgląd, na produkcji wyłączona (decyzja po opinii prawnej).
BUILDINGS_ENABLED = DEBUG

PAGE_CACHE_DIR = os.environ.get("DJANGO_PAGE_CACHE_DIR", "" if DEBUG else str(BASE_DIR.parent / "cache" / "pages"))
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
    "pages": ({"BACKEND": "django.core.cache.backends.filebased.FileBasedCache", "LOCATION": PAGE_CACHE_DIR,
               "TIMEOUT": 6 * 3600, "OPTIONS": {"MAX_ENTRIES": 20000}}
              if PAGE_CACHE_DIR else {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "pages"}),
}
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "pages.context.site",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": os.environ.get("PGDATABASE", "seo"),
        "USER": os.environ.get("PGUSER", "seo"),
        "PASSWORD": os.environ.get("PGPASSWORD", ""),
        "HOST": os.environ.get("PGHOST", "127.0.0.1"),
        "PORT": os.environ.get("PGPORT", "5432"),
    }
}

# Na Linuksie (VPS, WSL) GDAL/GEOS są znajdowane automatycznie; na Windows można wskazać DLL.
if os.environ.get("GDAL_LIBRARY_PATH"):
    GDAL_LIBRARY_PATH = os.environ["GDAL_LIBRARY_PATH"]
if os.environ.get("GEOS_LIBRARY_PATH"):
    GEOS_LIBRARY_PATH = os.environ["GEOS_LIBRARY_PATH"]

LANGUAGE_CODE = "pl"
TIME_ZONE = "Europe/Warsaw"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = Path(os.environ.get("DJANGO_STATIC_ROOT", BASE_DIR / "staticfiles"))
if not DEBUG:  # nazwy plików z hashem -> nginx może cache'ować je na długo
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.ManifestStaticFilesStorage"},
    }

# --- Produkcja za nginx + Cloudflare (HTTPS kończy się na nginx) ---
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_REDIRECT_EXEMPT = [r"^healthz$"]  # lokalny healthcheck po gnieździe, bez TLS
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    # HSTS zaczynamy krótko; po starcie i sprawdzeniu podnieść do roku (31536000)
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_HSTS_SECONDS", "3600"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
    SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
    # Świadomie: bez HSTS dla subdomen i bez listy preload, dopóki serwis nie wystartuje publicznie.
    SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Projekt ---
MIN_TRANSACTIONS_PER_PAGE = 20  # próg indeksowania strony (R12 dla obszarów, R24 dla ulic)
RCN_WFS_URL = "https://mapy.geoportal.gov.pl/wss/service/rcn"
PRG_ADDRESS_API = "https://ogcapi.geoportal.gov.pl/res/ims/maps/prg_ad/apiFeatures/collections/PunktAdresowy/items"
HTTP_USER_AGENT = "sprzedanoza.pl-importer/0.1"
# IndexNow (src/pages/indexnow.py): klucz jest publiczny, leży pod /<klucz>.txt
INDEXNOW_KEY = "3c0b9ebe27901cb1b947d9769fdaaa82"
INDEXNOW_URL = "https://www.bing.com/indexnow"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(levelname)s %(name)s: %(message)s"}},  # czas dodaje journald
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {"django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False}},
}

# --- ceny ofertowe deweloperów (offers) ---
OFFERS_CITIES = ["krakow"]
OFFERS_HISTORY_FROM = "2026-11-11"  # początek wspólnego formatu; starsze pliki mają inną numerację lokali
OFFERS_RAW_DIR = os.environ.get("OFFERS_RAW_DIR", "")  # oryginały plików; puste = nie zapisujemy
