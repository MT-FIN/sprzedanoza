"""Zmienne dostępne we wszystkich szablonach serwisu."""
from datetime import date

from django.conf import settings

from pages import guides, menu, press


def site(request):
    preview = settings.DEBUG or (request.user.is_authenticated and request.user.is_staff)
    return {
        # funkcja: zapytania dopiero, gdy szablon naprawdę rysuje nagłówek
        "MENU": lambda: menu.menu(request.path, preview),
        "ADS_MODE": settings.ADS_MODE,
        "ADSENSE_CLIENT": settings.ADSENSE_CLIENT,
        "PARTNER_MORTGAGE_URL": settings.PARTNER_MORTGAGE_URL,
        "SITE_PUBLIC": settings.SITE_PUBLIC,
        # ogólny obrazek do udostępniania; numer tygodnia odświeża go po cotygodniowej aktualizacji danych
        "SHARE_IMAGE": f"{settings.SITE_URL.rstrip('/')}/obraz/start.png?v={date.today():%G-%V}",
        "CONTACT_EMAIL": settings.CONTACT_EMAIL,
        # linki do polityki i kontaktu tylko tam, gdzie strony istnieją (zob. views.info_page)
        "INFO_PAGES": bool(settings.OPERATOR_NAME and settings.OPERATOR_ADDRESS and settings.CONTACT_EMAIL)
        or preview,
        # poradniki i „O serwisie” – linki dopiero po publikacji (pages/guides.py)
        "GUIDES_LINK": bool(guides.visible(preview)),
        "PRESS_LINK": bool(preview or (press.PUBLISHED and settings.OPERATOR_NAME)),
        "ABOUT_LINK": bool(preview or (guides.ABOUT_PUBLISHED and settings.OPERATOR_NAME)),
    }
