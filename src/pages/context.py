"""Zmienne dostępne we wszystkich szablonach serwisu."""
from datetime import date

from django.conf import settings


def site(request):
    return {
        "ADS_MODE": settings.ADS_MODE,
        "ADSENSE_CLIENT": settings.ADSENSE_CLIENT,
        "PARTNER_MORTGAGE_URL": settings.PARTNER_MORTGAGE_URL,
        "SITE_PUBLIC": settings.SITE_PUBLIC,
        # ogólny obrazek do udostępniania; numer tygodnia odświeża go po cotygodniowej aktualizacji danych
        "SHARE_IMAGE": f"{settings.SITE_URL.rstrip('/')}/obraz/start.png?v={date.today():%G-%V}",
        "CONTACT_EMAIL": settings.CONTACT_EMAIL,
        # linki do polityki i kontaktu tylko tam, gdzie strony istnieją (zob. views.info_page)
        "INFO_PAGES": bool(settings.OPERATOR_NAME and settings.OPERATOR_ADDRESS and settings.CONTACT_EMAIL)
        or settings.DEBUG or (request.user.is_authenticated and request.user.is_staff),
    }
