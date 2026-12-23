"""Dane z Rejestru Cen Nieruchomości: zasilanie, surowe rekordy, transakcje i lokale.

Warstwy przetwarzania:
  RawRecord   – rekord z WFS 1:1 (JSON), do ponownego przetworzenia po zmianie reguł,
  Transaction – akt notarialny (cena całości, strony, rynek),
  Unit        – lokal w transakcji (powierzchnia, cena lokalu, punkt) + wynik czyszczenia i geokodowania.
Na stronach publikujemy wyłącznie agregaty (stats.PriceStat), nigdy pojedynczych lokali.
"""
from django.contrib.gis.db import models
from django.db.models import Q

from geo.models import SRID, AddressPoint, Area, Street

RULES_VERSION = 1  # podbić przy zmianie reguł czyszczenia -> ponowne przeliczenie Unit i statystyk


class Feed(models.Model):
    """Zasilanie RCN dla powiatu. Opóźnienia są różne per powiat (Kraków ~1 mies., Gdańsk ~9 mies.)."""

    teryt_powiat = models.CharField(max_length=4, unique=True)
    name = models.CharField(max_length=100)
    city = models.ForeignKey(Area, null=True, blank=True, on_delete=models.PROTECT,
                             limit_choices_to={"kind": "miasto"}, related_name="rcn_feeds")
    namespace = models.CharField(max_length=60, blank=True)  # TRAN_PRZESTRZEN_NAZW, np. PL.PZGiK.5346.RCN
    is_active = models.BooleanField(default=True)
    data_until = models.DateField(null=True, blank=True,
                                  help_text="Ostatni pełny miesiąc danych – na stronach jako „dane do: …”.")
    history_from = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)  # np. "Łódź: luka 2019 – VIII 2025"
    # Źródło powiatowe zamiast krajowego WFS: adres API CKAN (package_show) zbioru z plikiem GML RCN,
    # np. Gdańsk publikuje co tydzień cały rejestr (WFS GUGiK ma dla Gdańska ~9 mies. opóźnienia).
    gml_dataset = models.URLField(max_length=300, blank=True)
    gml_resource = models.CharField(max_length=300, blank=True)  # ostatnio zaimportowany plik (adres + data zmiany)

    def __str__(self):
        return f"{self.teryt_powiat} {self.name}"


class FeedMonth(models.Model):
    """Kompletność danych per powiat i miesiąc. Z niej wyliczamy Feed.data_until, maskujemy luki w trendach
    i nie publikujemy niepełnych kwartałów. Każdy import ponownie pobiera ostatnie 12 miesięcy (wpisy dochodzą z opóźnieniem)."""

    feed = models.ForeignKey(Feed, on_delete=models.CASCADE, related_name="months")
    month = models.DateField()  # pierwszy dzień miesiąca
    n_source = models.PositiveIntegerField(null=True)  # numberMatched w WFS – usługa krajowa liczy rekordy, których nie wydaje
    n_raw = models.PositiveIntegerField(default=0)  # pobrane (bez usuniętych ze źródła)
    n_clean = models.PositiveIntegerField(default=0)
    # kompletny = miesiąc zamknięty, pobrano ≥95% n_source i wolumen ≥70% mediany poprzednich 12 kompletnych miesięcy
    is_complete = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["feed", "month"], name="feedmonth_unique")]


class ImportRun(models.Model):
    class Status(models.TextChoices):
        RUNNING = "running"
        OK = "ok"
        PARTIAL = "partial"  # pobrano mniej niż numberMatched (serwer gubi pojedyncze rekordy)
        FAILED = "failed"

    feed = models.ForeignKey(Feed, on_delete=models.CASCADE, related_name="runs")
    layer = models.CharField(max_length=10, default="lokale")  # lokale | budynki | dzialki
    date_from = models.DateField()
    date_to = models.DateField()
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RUNNING)
    hits = models.IntegerField(null=True)
    fetched = models.IntegerField(default=0)
    inserted = models.IntegerField(default=0)
    updated = models.IntegerField(default=0)
    error = models.TextField(blank=True)


class RawRecord(models.Model):
    """Rekord WFS (JSONB bez pustych pól, bez DOK_TWORCA i DOK_OZNACZENIE – nazwisko notariusza i nr aktu
    nie są nam potrzebne). Normalizacja zawsze per cała transakcja (grupa namespace + tran_local_id)."""

    feed = models.ForeignKey(Feed, on_delete=models.CASCADE)
    layer = models.CharField(max_length=10)
    namespace = models.CharField(max_length=60)
    tran_local_id = models.CharField(max_length=64)  # TRAN_LOKALNY_ID_IIP
    object_id = models.CharField(max_length=120)  # LOK_ID_LOKALU / id budynku / id działki
    source_gid = models.BigIntegerField()  # gid z WFS – niestabilny między przeładowaniami usługi, tylko pomocniczo
    version_ts = models.DateTimeField(null=True)  # TRAN_WERSJA_ID
    doc_date = models.DateField(null=True, db_index=True)  # DOK_DATA – okno dat przy wykrywaniu usuniętych rekordów
    payload = models.JSONField()
    payload_hash = models.CharField(max_length=64)  # sha256 – wykrywanie zmian przy ponownym imporcie
    first_run = models.ForeignKey(ImportRun, null=True, on_delete=models.SET_NULL, related_name="+")
    last_run = models.ForeignKey(ImportRun, null=True, on_delete=models.SET_NULL, related_name="+")
    normalized_at = models.DateTimeField(null=True, blank=True)
    # Rekord zniknął ze źródła (korekta/usunięcie w RCN). Liczymy tylko przebiegi OK (fetched == hits) obejmujące
    # datę rekordu; removed_at ustawiamy po 2 kolejnych brakach. Unit takiego rekordu -> exclusion=removed_at_source.
    missing_count = models.PositiveSmallIntegerField(default=0)
    removed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["layer", "namespace", "tran_local_id", "object_id"],
                                               name="raw_natural_key")]
        indexes = [models.Index(fields=["feed", "layer"]),
                   models.Index(fields=["normalized_at"], condition=Q(normalized_at__isnull=True), name="raw_pending")]


class Transaction(models.Model):
    class Type(models.TextChoices):
        FREE_MARKET = "wolnyRynek"
        TENDER = "sprzedazPrzetargowa"
        NON_TENDER = "sprzedazBezprzetargowa"
        DISCOUNT = "sprzedazZBonifikata"
        ENFORCEMENT = "sprzedazWPostepowaniuEgzekucyjnym"
        PUBLIC_PURPOSE = "sprzedazNaCelPubliczny"
        OTHER = "inna"

    class Market(models.TextChoices):
        PRIMARY = "pierwotny"
        SECONDARY = "wtorny"

    class MarketSource(models.TextChoices):
        RCN = "rcn"
        INFERRED = "inferred"  # Poznań: 51% bez rynku – wnioskowane (np. sprzedawca osoba prawna + nowy budynek)
        UNKNOWN = "unknown"

    class Party(models.TextChoices):
        PERSON = "osobaFizyczna"
        COMPANY = "osobaPrawna"
        MUNICIPALITY = "jednostkaSamorzaduTerytorialnego"
        STATE = "skarbPanstwa"
        OTHER = "inna"

    feed = models.ForeignKey(Feed, on_delete=models.PROTECT, related_name="transactions")
    namespace = models.CharField(max_length=60)
    local_id = models.CharField(max_length=64)
    version_ts = models.DateTimeField(null=True)
    doc_date = models.DateField()  # data aktu
    type = models.CharField(max_length=40, choices=Type.choices)
    market = models.CharField(max_length=10, choices=Market.choices, null=True, blank=True)
    market_source = models.CharField(max_length=10, choices=MarketSource.choices)
    seller = models.CharField(max_length=40, choices=Party.choices, blank=True)
    buyer = models.CharField(max_length=40, choices=Party.choices, blank=True)
    price_gross = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    vat = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    property_kind = models.CharField(max_length=40)  # NIER_RODZAJ, np. nieruchomoscLokalowa
    right_type = models.CharField(max_length=60, blank=True)  # NIER_PRAWO
    # Liczniki zawsze wyliczane od nowa przy normalizacji całej transakcji (nie inkrementowane).
    units_count = models.PositiveSmallIntegerField(default=1)  # lokali w transakcji (w Warszawie zawsze 1)
    residential_units_count = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["namespace", "local_id"], name="transaction_natural_key")]
        indexes = [models.Index(fields=["feed", "doc_date"]),
                   models.Index(fields=["feed", "version_ts"])]  # ostatnie wpisy – pages.news


class Unit(models.Model):
    """Lokal w transakcji. Pola doc_date/market/city są zdenormalizowane, żeby statystyki liczyły się bez joinów."""

    class Function(models.TextChoices):
        RESIDENTIAL = "mieszkalna"
        GARAGE = "garaz"
        RETAIL = "handlowoUslugowa"
        OFFICE = "biurowa"
        PRODUCTION = "produkcyjna"
        OTHER = "inna"

    class PriceBasis(models.TextChoices):
        UNIT = "unit"  # LOK_CENA_BRUTTO
        TRANSACTION = "transaction"  # TRAN_CENA_BRUTTO, tylko dla transakcji jednolokalowych

    class Exclusion(models.TextChoices):
        MULTI_UNIT = "multi_unit"  # wielolokalowa bez własnej ceny lokalu lub z >1 lokalem mieszkalnym
        NOT_FREE_MARKET = "not_free_market"
        NON_RESIDENTIAL = "non_residential"
        FRACTIONAL_SHARE = "fractional_share"
        AREA_OUT_OF_RANGE = "area_out_of_range"  # poza 15–250 m²
        NO_PRICE = "no_price"
        PPM_OUT_OF_RANGE = "ppm_out_of_range"  # poza 2–80 tys. zł/m²
        NO_AREA = "no_area"
        NO_GEOMETRY = "no_geometry"
        REMOVED_AT_SOURCE = "removed_at_source"

    class GeocodeMethod(models.TextChoices):
        PRG_NEAREST = "prg_nearest"
        MANUAL = "manual"
        NONE = "none"

    transaction = models.ForeignKey(Transaction, on_delete=models.CASCADE, related_name="units")
    raw = models.OneToOneField(RawRecord, on_delete=models.CASCADE, related_name="unit")
    # --- atrybuty z RCN (lok_id i address_raw są wewnętrzne: nigdy nie renderować) ---
    lok_id = models.CharField(max_length=120)
    function = models.CharField(max_length=20, choices=Function.choices, blank=True)
    rooms = models.PositiveSmallIntegerField(null=True, blank=True)
    floor = models.SmallIntegerField(null=True, blank=True)
    area_m2 = models.DecimalField(max_digits=9, decimal_places=2, null=True, blank=True)
    aux_area_m2 = models.DecimalField(max_digits=9, decimal_places=2, null=True, blank=True)
    price_gross = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)  # LOK_CENA_BRUTTO
    share = models.CharField(max_length=30, blank=True)  # NIER_UDZIAL, np. "1/1"
    address_raw = models.CharField(max_length=300, blank=True)
    geom = models.PointField(srid=SRID, null=True)
    # --- denormalizacja ---
    city = models.ForeignKey(Area, on_delete=models.PROTECT, related_name="+")
    doc_date = models.DateField()
    market = models.CharField(max_length=10, choices=Transaction.Market.choices, null=True, blank=True)
    market_source = models.CharField(max_length=10, choices=Transaction.MarketSource.choices,
                                     default=Transaction.MarketSource.UNKNOWN)
    # --- geokodowanie (PRG) ---
    address_point = models.ForeignKey(AddressPoint, null=True, blank=True, on_delete=models.SET_NULL)
    street = models.ForeignKey(Street, null=True, blank=True, on_delete=models.SET_NULL, related_name="units")
    geocode_method = models.CharField(max_length=12, choices=GeocodeMethod.choices, default=GeocodeMethod.NONE)
    geocode_distance_m = models.FloatField(null=True, blank=True)
    # --- obszary: jeden na poziom (granice w obrębie poziomu się nie nakładają). Przeliczane przy zmianie granic.
    # dzielnica = osiedle.parent, jeśli osiedle przypisane (spójna hierarchia); agregaty (zespol) liczone z dzieci.
    neighbourhood = models.ForeignKey(Area, null=True, blank=True, on_delete=models.SET_NULL, related_name="units_n",
                                      limit_choices_to={"kind": "osiedle"})
    district = models.ForeignKey(Area, null=True, blank=True, on_delete=models.SET_NULL, related_name="units_d",
                                 limit_choices_to={"kind": "dzielnica"})
    # --- wynik czyszczenia ---
    ppm = models.DecimalField("cena za m²", max_digits=9, decimal_places=2, null=True, blank=True)
    price_basis = models.CharField(max_length=12, choices=PriceBasis.choices, blank=True)
    is_clean = models.BooleanField(default=False)
    exclusion = models.CharField(max_length=20, choices=Exclusion.choices, blank=True)
    rules_version = models.PositiveSmallIntegerField(default=0)

    class Meta:
        indexes = [
            # INCLUDE – statystyki liczone z samego indeksu (index-only scan)
            models.Index(fields=["city", "doc_date"], condition=Q(is_clean=True), name="unit_clean_city_date",
                         include=["ppm", "market", "rooms", "area_m2", "district", "neighbourhood"]),
            models.Index(fields=["street", "doc_date"], condition=Q(is_clean=True), name="unit_clean_street_date"),
            models.Index(fields=["rules_version"]),
        ]

