"""Strony portalu i proces zatwierdzania (na starcie człowiek zatwierdza publikacje)."""
from django.conf import settings
from django.core.signals import setting_changed
from django.db import models
from django.db.models import Q
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from geo.models import Area, Street


class Page(models.Model):
    class Kind(models.TextChoices):
        CITY = "miasto"
        DISTRICT = "dzielnica"
        NEIGHBOURHOOD = "osiedle"
        CLUSTER = "zespol"
        STREET = "ulica"
        TOOL = "narzedzie"  # kalkulatory
        STATIC = "statyczna"
        RANKING = "ranking"  # ranking dzielnic i osiedli miasta (/krakow/ranking/), liczony na bieżąco
        REPORT = "raport"  # raport z zamrożonymi liczbami (Report), /raporty/<slug>/

    class Status(models.TextChoices):
        DRAFT = "draft"  # czeka na przegląd człowieka
        APPROVED = "approved"
        RETIRED = "retired"  # wycofana – 301 na redirect_to

    kind = models.CharField(max_length=12, choices=Kind.choices)
    area = models.ForeignKey(Area, null=True, blank=True, on_delete=models.PROTECT, related_name="pages")
    street = models.ForeignKey(Street, null=True, blank=True, on_delete=models.PROTECT, related_name="pages")
    path = models.CharField(max_length=300, unique=True)  # np. /krakow/osiedle/ruczaj/
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    # Proces redakcyjny (status) jest oddzielony od indeksowania: indexable = approved AND eligible.
    # Gdy n spadnie poniżej progu, strona sama przechodzi na noindex; zmiana intro -> needs_review.
    needs_review = models.BooleanField(default=True)
    # kwalifikacja do indeksowania – przeliczana automatycznie (próg z settings.MIN_TRANSACTIONS_PER_PAGE)
    eligible = models.BooleanField(default=False)
    eligibility_n = models.PositiveIntegerField(default=0)
    eligibility_checked_at = models.DateTimeField(null=True, blank=True)
    # treść redakcyjna (AI + człowiek)
    title_override = models.CharField(max_length=200, blank=True)
    meta_description = models.CharField(max_length=300, blank=True)
    intro = models.TextField(blank=True)  # bez liczb – liczby wstawia wyłącznie szablon z PriceStat
    intro_ai_generated = models.BooleanField(default=False)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    approved_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    content_updated_at = models.DateTimeField(null=True, blank=True)  # do <lastmod> w sitemap
    redirect_to = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(Q(kind__in=["ulica"], street__isnull=False, area__isnull=True)
                           | Q(kind__in=["miasto", "dzielnica", "osiedle", "zespol"], area__isnull=False, street__isnull=True)
                           | Q(kind__in=["narzedzie", "statyczna", "ranking", "raport"], area__isnull=True,
                             street__isnull=True)),
                name="page_subject_matches_kind"),
            models.UniqueConstraint(fields=["area"], condition=Q(area__isnull=False) & ~Q(status="retired"),
                                    name="page_one_live_per_area"),
            models.UniqueConstraint(fields=["street"], condition=Q(street__isnull=False) & ~Q(status="retired"),
                                    name="page_one_live_per_street"),
        ]
        indexes = [models.Index(fields=["status", "kind"])]

    def __str__(self):
        return self.path

    @property
    def indexable(self):
        return self.status == self.Status.APPROVED and self.eligible and not self.needs_review


class Report(models.Model):
    """Edycja raportu cen. Liczby są zamrożone w chwili budowy (build_report), żeby cytaty w mediach
    zgadzały się ze stroną także po kolejnych aktualizacjach danych. Publikacja – przez Page (kind=raport)."""

    slug = models.SlugField(max_length=120, unique=True)  # ceny-mieszkan-grudzien-2026
    edition = models.DateField()  # pierwszy dzień miesiąca wydania
    title = models.CharField(max_length=200)
    payload = models.JSONField()
    built_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-edition"]

    def __str__(self):
        return self.title

    @property
    def path(self):
        return f"/raporty/{self.slug}/"


class Parameter(models.Model):
    """Parametry kalkulatorów z historią: PCC, taksa notarialna, WIBOR/WIRON, marże, opłaty sądowe."""

    key = models.SlugField(max_length=60)  # np. pcc_rate, notary_fee_table, wiron_3m
    value = models.JSONField()  # liczba albo tabela progów
    valid_from = models.DateField()
    source_url = models.URLField(max_length=500, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["key", "valid_from"], name="parameter_unique_version")]


class Duel(models.Model):
    """Pojedynek 1 na 1 w quizie (pages/duels.py). Kasowany po 30 dniach (purge_duels), poza kopiami zapasowymi."""

    code = models.CharField(max_length=8, unique=True)  # część linku
    mode = models.CharField(max_length=60)  # slug miasta albo „piec-miast”
    rounds = models.JSONField()  # okolice z medianami z chwili utworzenia
    a_name = models.CharField(max_length=16)
    a_guesses = models.JSONField()
    b_name = models.CharField(max_length=16, blank=True)
    b_guesses = models.JSONField(null=True, blank=True)  # NULL = rywal jeszcze nie zagrał
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    parent = models.OneToOneField("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="rematch")
    a_was = models.CharField(max_length=1, blank=True)  # kim był gracz a w pojedynku parent: a albo b
    # mecz do 2 albo 3 wygranych to kilka pojedynków (starć); stan sprzed starcia jest zapisany, bo starsze mogą wygasnąć
    target = models.PositiveSmallIntegerField(default=1)  # do ilu wygranych
    leg = models.PositiveSmallIntegerField(default=1)  # które starcie w meczu
    a_before = models.PositiveSmallIntegerField(default=0)
    b_before = models.PositiveSmallIntegerField(default=0)

    def __str__(self):
        return self.code

    @property
    def path(self):
        return f"/zgadnij-cene/pojedynek/{self.code}/"


# zmiana strony albo parametru kalkulatora w panelu → gotowe strony w pamięci podręcznej są nieaktualne
@receiver([post_save, post_delete], sender=Page)
@receiver([post_save, post_delete], sender=Parameter)
@receiver([post_save, post_delete], sender=Report)
def _clear_page_cache(**kwargs):
    from config.middleware import clear_page_cache
    clear_page_cache()


# zmiana ustawień (w testach przez override_settings) – strony zbudowane przy innych ustawieniach są nieaktualne
@receiver(setting_changed)
def _clear_page_cache_on_settings(**kwargs):
    from config.middleware import clear_page_cache
    clear_page_cache()
