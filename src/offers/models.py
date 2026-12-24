"""Ceny ofertowe deweloperów z dane.gov.pl (obowiązek z art. 19b ustawy deweloperskiej, licencja przeważnie CC0).

Source to zbiór danych jednego dewelopera, Offer – mieszkanie lub dom w jego cenniku, OfferPrice – historia ceny.
Datę zmiany wykrywamy sami, porównując pliki dzień po dniu: daty podawane w plikach bywają datą wygenerowania pliku.
Pliki nie mówią, czy mieszkanie jest sprzedane – „gone_on” znaczy tylko „zniknęło z cennika”.
"""
from django.db import models

from geo.models import Area


class Source(models.Model):
    class Scope(models.TextChoices):
        UNKNOWN = "unknown", "nie sprawdzono"
        YES = "yes", "ma oferty w naszych miastach"
        NO = "no", "poza naszymi miastami"

    dataset_id = models.PositiveIntegerField(unique=True)  # numer zbioru w dane.gov.pl
    title = models.CharField(max_length=300)
    institution = models.CharField(max_length=300, blank=True)
    hq_city = models.CharField(max_length=100, blank=True)  # siedziba firmy, nie inwestycji
    license = models.CharField(max_length=60, blank=True)
    modified = models.DateTimeField(null=True, blank=True)  # ostatni plik według portalu (bywa opóźnione)
    scope = models.CharField(max_length=10, choices=Scope.choices, default=Scope.UNKNOWN, db_index=True)
    checked_at = models.DateTimeField(null=True, blank=True)  # ostatnia próba, także nieudana
    listed_at = models.DateTimeField(null=True, blank=True)  # ostatnie odświeżenie listy z całego kraju
    ok_at = models.DateTimeField(null=True, blank=True)
    file_date = models.DateField(null=True, blank=True)  # dzień udostępnienia ostatnio wczytanego pliku
    files_key = models.CharField(max_length=300, blank=True)  # numery ostatnio wczytanych plików
    n_units = models.PositiveIntegerField(default=0)  # mieszkań w naszych miastach w ostatnim pliku
    n_no_id = models.PositiveIntegerField(default=0)  # pominięte: bez numeru lokalu
    suspect_days = models.PositiveSmallIntegerField(default=0)  # kolejne pliki bez większości mieszkań
    error = models.CharField(max_length=300, blank=True)

    def __str__(self):
        return f"{self.dataset_id} {self.institution or self.title}"


class Offer(models.Model):
    source = models.ForeignKey(Source, on_delete=models.CASCADE, related_name="offers")
    city = models.ForeignKey(Area, on_delete=models.PROTECT, related_name="+")
    key = models.CharField(max_length=300)  # ulica|numer|lokal po normalizacji
    street = models.CharField(max_length=200, blank=True)
    number = models.CharField(max_length=60, blank=True)
    unit = models.CharField(max_length=120)  # identyfikator lokalu nadany przez dewelopera
    kind = models.CharField(max_length=80, blank=True)
    lat = models.FloatField(null=True, blank=True)
    lon = models.FloatField(null=True, blank=True)
    price_m2 = models.DecimalField(max_digits=12, decimal_places=2)
    price_total = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    first_seen = models.DateField()
    last_seen = models.DateField()
    missing = models.PositiveSmallIntegerField(default=0)  # kolejne pliki bez tego mieszkania
    gone_on = models.DateField(null=True, blank=True)
    # deweloper zmienił numerację całego cennika i nie wiadomo, który nowy wpis to to mieszkanie – nie liczyć jako zniknięcia
    renumbered = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["source", "key"], name="offer_source_key")]
        indexes = [models.Index(fields=["city", "gone_on"])]


class OfferPrice(models.Model):
    """Cena od dnia `date`; wiersz powstaje tylko przy pierwszym wczytaniu i przy zmianie ceny."""

    offer = models.ForeignKey(Offer, on_delete=models.CASCADE, related_name="prices")
    date = models.DateField()
    price_m2 = models.DecimalField(max_digits=12, decimal_places=2)
    price_total = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["offer", "date"], name="offerprice_unique")]
        indexes = [models.Index(fields=["date"])]
