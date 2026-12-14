"""Zagregowane statystyki cen (to, co faktycznie publikujemy) i benchmarki zewnętrzne."""
from django.db import models
from django.db.models import Q

from geo.models import Area, Street

# Minimalne n dla KAŻDEJ zapisanej statystyki (ochrona przed ujawnieniem ceny pojedynczego lokalu).
# Próg strony (MIN_TRANSACTIONS_PER_PAGE = 20) jest osobny i wyższy.
MIN_N_STAT = 10


class PriceStat(models.Model):
    """Statystyka dla obszaru albo ulicy w okresie. Przeliczana po imporcie (compute_stats).
    Zakres (żeby liczba wierszy nie eksplodowała w skali kraju): Q i segmenty tylko dla miast i dzielnic;
    osiedla R12/Y; ulice tylko R24 i market=all. R12 liczymy dla dwóch okien: bieżącego (period_end = Feed.data_until)
    i poprzedniego (rok wcześniej) – do zmiany r/r. Niepełne kwartały (FeedMonth.is_complete) nie są liczone."""

    class Period(models.TextChoices):
        QUARTER = "Q"
        YEAR = "Y"
        ROLLING_12M = "R12"
        ROLLING_24M = "R24"  # ulice – większe okno, żeby przekroczyć próg 20 transakcji

    class Market(models.TextChoices):
        ALL = "all"
        PRIMARY = "pierwotny"
        SECONDARY = "wtorny"

    area = models.ForeignKey(Area, null=True, blank=True, on_delete=models.CASCADE, related_name="stats")
    street = models.ForeignKey(Street, null=True, blank=True, on_delete=models.CASCADE, related_name="stats")
    period = models.CharField(max_length=3, choices=Period.choices)
    period_start = models.DateField()
    period_end = models.DateField()  # włącznie; dla R12/R24 = Feed.data_until
    market = models.CharField(max_length=10, choices=Market.choices, default=Market.ALL)
    segment = models.CharField(max_length=20, default="all")  # all | rooms_1..rooms_4plus | m2_lt40 | ...
    n = models.PositiveIntegerField()
    n_unknown_market = models.PositiveIntegerField(default=0)  # Poznań: all ≠ pierwotny + wtórny
    median_ppm = models.DecimalField(max_digits=9, decimal_places=2)
    p25_ppm = models.DecimalField(max_digits=9, decimal_places=2)
    p75_ppm = models.DecimalField(max_digits=9, decimal_places=2)
    p10_ppm = models.DecimalField(max_digits=9, decimal_places=2, null=True)  # rozkład na stronie ulicy
    p90_ppm = models.DecimalField(max_digits=9, decimal_places=2, null=True)
    mean_ppm = models.DecimalField(max_digits=9, decimal_places=2)  # do porównań z NBP (NBP podaje średnie)
    median_price = models.DecimalField(max_digits=14, decimal_places=2)
    median_area_m2 = models.DecimalField(max_digits=7, decimal_places=2)
    rules_version = models.PositiveSmallIntegerField()
    computed_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(n__gte=MIN_N_STAT), name="pricestat_min_n"),
            models.CheckConstraint(condition=(Q(area__isnull=False, street__isnull=True) |
                                              Q(area__isnull=True, street__isnull=False)),
                                   name="pricestat_area_xor_street"),
            models.UniqueConstraint(fields=["area", "period", "period_start", "market", "segment"],
                                    condition=Q(area__isnull=False), name="pricestat_unique_area"),
            models.UniqueConstraint(fields=["street", "period", "period_start", "market", "segment"],
                                    condition=Q(street__isnull=False), name="pricestat_unique_street"),
        ]


# Koszyki metrażu (segmenty PriceStat, R12, market=all) dla miast, dzielnic i osiedli: (klucz, od m², do m², etykieta).
SIZE_BUCKETS = (
    ("size_lt35", None, 35, "do 35\u00a0m²"),
    ("size_35_50", 35, 50, "35–50\u00a0m²"),
    ("size_50_70", 50, 70, "50–70\u00a0m²"),
    ("size_70plus", 70, None, "70\u00a0m² i więcej"),
)


class Composition(models.Model):
    """Skład transakcji w oknie – do bloku „Co wpływa na cenę”. Same liczniki, nic o pojedynczych lokalach.
    Okna jak w PriceStat: R12 (bieżące i rok wcześniej) i R24 dla obszarów, R24 dla ulic."""

    area = models.ForeignKey(Area, null=True, blank=True, on_delete=models.CASCADE, related_name="compositions")
    street = models.ForeignKey(Street, null=True, blank=True, on_delete=models.CASCADE, related_name="compositions")
    period = models.CharField(max_length=3, choices=PriceStat.Period.choices)
    period_start = models.DateField()
    period_end = models.DateField()
    n = models.PositiveIntegerField()
    n_primary = models.PositiveIntegerField()
    n_secondary = models.PositiveIntegerField()
    n_small = models.PositiveIntegerField()  # poniżej 30 m²
    n_large = models.PositiveIntegerField()  # 4 i więcej izb
    # najwięcej transakcji pod jednym punktem adresowym – sygnał, że medianę kształtuje jedna inwestycja
    n_top_address = models.PositiveIntegerField()
    median_area_m2 = models.DecimalField(max_digits=7, decimal_places=2)
    rules_version = models.PositiveSmallIntegerField()

    SMALL_M2 = 30
    LARGE_ROOMS = 4

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(n__gte=MIN_N_STAT), name="composition_min_n"),
            models.CheckConstraint(condition=(Q(area__isnull=False, street__isnull=True) |
                                              Q(area__isnull=True, street__isnull=False)),
                                   name="composition_area_xor_street"),
            models.UniqueConstraint(fields=["area", "period", "period_start"], condition=Q(area__isnull=False),
                                    name="composition_unique_area"),
            models.UniqueConstraint(fields=["street", "period", "period_start"], condition=Q(street__isnull=False),
                                    name="composition_unique_street"),
        ]

    def share(self, field):
        return getattr(self, field) / self.n if self.n else None


class Benchmark(models.Model):
    """Zewnętrzne punkty odniesienia (NBP BaRN) – kontrola jakości i kontekst w treści."""

    source = models.CharField(max_length=20)  # nbp_barn
    city = models.ForeignKey(Area, on_delete=models.CASCADE, limit_choices_to={"kind": "miasto"})
    quarter_start = models.DateField()
    market = models.CharField(max_length=10)  # pierwotny | wtorny
    price_type = models.CharField(max_length=12)  # transakcyjna | ofertowa
    mean_ppm = models.DecimalField(max_digits=9, decimal_places=2)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["source", "city", "quarter_start", "market", "price_type"],
                                               name="benchmark_unique")]
