from django.conf import settings
from django.contrib import admin
from django.urls import path, re_path

from config import views
from pages import views as site

admin.site.site_header = "SprzedanoZa.pl – zaplecze"
admin.site.site_title = "SprzedanoZa.pl"
handler404 = "pages.views.not_found"

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path("robots.txt", views.robots_txt),
    path("ads.txt", views.ads_txt),
    path(f"{settings.INDEXNOW_KEY}.txt", views.indexnow_key),
    path("favicon.ico", views.icon, {"name": "favicon.ico"}),
    path("favicon-48.png", views.icon, {"name": "favicon-48.png"}),
    path("favicon-96.png", views.icon, {"name": "favicon-96.png"}),
    path("favicon-192.png", views.icon, {"name": "favicon-192.png"}),
    path("apple-touch-icon.png", views.icon, {"name": "apple-touch-icon.png"}),
    path("healthz", views.healthz),
    path("sitemap.xml", site.sitemap),
    path("", site.home, name="home"),
    path("metodologia/", site.methodology, name="methodology"),
    path("kalkulatory/", site.calc_index, name="calc_index"),
    path("kalkulatory/rata-kredytu/", site.calc_mortgage, name="calc_mortgage"),
    path("kalkulatory/zdolnosc-kredytowa/", site.calc_capacity, name="calc_capacity"),
    path("kalkulatory/koszty-zakupu/", site.calc_costs, name="calc_costs"),
    path("kalkulatory/oplacalnosc-najmu/", site.calc_rent, name="calc_rent"),
    path("plan-zakupu/", site.plan_page, name="plan"),
    path("gdzie-mnie-stac/", site.afford_page, name="afford"),
    path("porownaj/", site.compare_page, name="compare"),
    path("moje-okolice/", site.favs_page, name="favs"),
    path("moje-okolice/dane", site.favs_data, name="favs_data"),
    path("zgadnij-cene/", site.quiz_page, name="quiz"),
    path("zgadnij-cene/dane", site.quiz_data, name="quiz_data"),
    path("zgadnij-cene/pojedynek", site.duel_create, name="duel_create"),
    path("zgadnij-cene/pseudonim", site.duel_name, name="duel_name"),
    path("zgadnij-cene/pojedynki", site.duel_list, name="duel_list"),
    path("zgadnij-cene/pojedynek/<slug:code>/", site.duel_page, name="duel"),
    path("zgadnij-cene/pojedynek/<slug:code>/wynik", site.duel_finish, name="duel_finish"),
    path("sprawdz-cene/", site.price_check, name="price_check"),
    path("sprawdz-cene/miejsca", site.check_suggest, name="check_suggest"),
    path("porownaj-oferty/", site.offers_page, name="offers"),
    path("porownaj-oferty/wynik", site.offer_result, name="offer_result"),
    path("formalnosci-zakupu/", site.formalities_page, name="formalities"),
    path("poradniki/", site.guides_index, name="guides"),
    path("poradniki/<slug:slug>/", site.guide_page, name="guide"),
    path("dla-mediow/", site.press_page, name="press"),
    path("dla-mediow/ceny-mieszkan-miasta.csv", site.press_table, name="press_table"),
    path("dla-mediow/<slug:slug>.png", site.press_graphic, name="press_graphic"),
    path("o-serwisie/", site.about, name="about"),
    path("polityka-prywatnosci/", site.privacy, name="privacy"),
    path("kontakt/", site.contact, name="contact"),
    path("szukaj/", site.search_page, name="search"),
    path("obraz/start.png", site.share_image, name="share_image_start"),
    re_path(r"^obraz/(?P<path>[a-z0-9-]+(?:/[a-z0-9-]+){0,2})\.png$", site.share_image, name="share_image"),
    path("szukaj/podpowiedzi", site.suggest, name="suggest"),
    path("szukaj/w-poblizu", site.nearby_place, name="nearby"),
    path("raporty/<slug:slug>/", site.report_page, name="report"),
    re_path(r"^(?P<city>[a-z0-9-]+)/$", site.area_page, name="city"),
    re_path(r"^(?P<city>[a-z0-9-]+)/ranking/$", site.ranking_page, name="ranking"),
    re_path(r"^(?P<city>[a-z0-9-]+)/ulice/$", site.streets_page, name="streets"),
    re_path(r"^(?P<city>[a-z0-9-]+)/ulica/(?P<slug>[a-z0-9-]+)/$", site.street_page, name="street"),
    re_path(r"^(?P<city>[a-z0-9-]+)/(?P<kind>dzielnica|osiedle)/(?P<slug>[a-z0-9-]+)/$", site.area_page,
            name="area"),
]
