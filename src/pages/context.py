"""Zmienne dostępne we wszystkich szablonach serwisu."""
from django.conf import settings


def site(request):
    return {
        "ADS_MODE": settings.ADS_MODE,
        "ADSENSE_CLIENT": settings.ADSENSE_CLIENT,
        "PARTNER_MORTGAGE_URL": settings.PARTNER_MORTGAGE_URL,
        "SITE_PUBLIC": settings.SITE_PUBLIC,
    }
