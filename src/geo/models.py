"""Geografia: źródła danych, obszary (miasto/dzielnica/osiedle), ulice i punkty adresowe PRG.

Cała geometria jest przechowywana w EPSG:2180 (metry, zgodnie z RCN i PRG); do map i GeoJSON
transformujemy przy wyjściu (ST_Transform / .transform(4326)).
"""
from django.contrib.gis.db import models
from django.db.models import Q

SRID = 2180


class Dataset(models.Model):
    """Źródło danych – do atrybucji w stopce i pilnowania warunków licencji."""

    code = models.SlugField(unique=True)  # np. "prg-ad", "um-warszawa-msi", "osm", "rcn-wfs", "nbp-barn"
    name = models.CharField(max_length=200)
    url = models.URLField(max_length=500, blank=True)
    licence = models.CharField(max_length=100)  # "CC-BY", "ODbL-1.0", "PRG otwarte", "UM Warszawa – warunki"
    attribution = models.CharField(max_length=300)  # tekst do stopki strony
    obligations = models.TextField(blank=True)  # np. "zgłosić przetworzenie mailem do UM", "podać datę pozyskania"
    source_version = models.CharField(max_length=100, blank=True)
    fetched_at = models.DateTimeField(null=True, blank=True)
    # Blokada publikacji: strony z obszarami z tego źródła nie mogą być zatwierdzone, dopóki obowiązki nie są spełnione
    publication_allowed = models.BooleanField(default=False)
    obligations_met_at = models.DateField(null=True, blank=True)

    def __str__(self):
        return self.code


class Area(models.Model):
    """Obszar w hierarchii stron. Miasto jest też obszarem (korzeń)."""

    class Kind(models.TextChoices):
        CITY = "miasto"
        DISTRICT = "dzielnica"
        NEIGHBOURHOOD = "osiedle"
        CLUSTER = "zespol"  # agregat potoczny ponad oficjalnym podziałem, np. Zaspa = Młyniec + Rozstaje

    kind = models.CharField(max_length=10, choices=Kind.choices)
    name = models.CharField(max_length=150)  # nazwa oficjalna
    display_name = models.CharField(max_length=150, blank=True)  # nazwa na stronie, jeśli inna niż oficjalna
    # Fraza z przyimkiem do tytułów: „w Krakowie”, „na Zabłociu” (data/locatives/*.tsv, load_locatives)
    name_locative = models.CharField(max_length=160, blank=True)
    slug = models.SlugField(max_length=150)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
    city = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="city_areas",
        help_text="Korzeń (miasto) – denormalizacja dla szybkich zapytań; puste tylko dla kind=miasto.",
    )
    teryt = models.CharField(max_length=7, blank=True)  # powiat dla miasta (np. 1465), gmina/dzielnica (146502)
    official_code = models.CharField(max_length=50, blank=True)  # nr osiedla z uchwały, id MSI, id jednostki
    is_historical = models.BooleanField(default=False, help_text="Dawna dzielnica (np. Krzyki, Jeżyce).")
    geom = models.MultiPolygonField(srid=SRID)
    area_km2 = models.FloatField(null=True, blank=True)
    # Zmiana granic = nadpisanie geom w miejscu + przeliczenie przypisań (FK nie zrywają się);
    # historia granic w archiwum plików źródłowych (Dataset.source_version).
    dataset = models.ForeignKey(Dataset, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            # Te same nazwy na różnych poziomach (Bronowice dzielnica/osiedle) są dozwolone – slug unikalny w (miasto, poziom).
            models.UniqueConstraint(fields=["city", "kind", "slug"], name="area_unique_slug_per_city_kind"),
            # Miasta o tej samej nazwie w skali kraju: slug z dopiskiem powiatu, np. "jozefow-otwocki".
            models.UniqueConstraint(fields=["slug"], condition=Q(kind="miasto"), name="area_unique_city_slug"),
            models.CheckConstraint(condition=Q(kind="miasto") | Q(city__isnull=False), name="area_city_required"),
        ]
        indexes = [models.Index(fields=["city", "kind"])]

    def __str__(self):
        return f"{self.get_kind_display()} {self.name}"

    @property
    def label(self):
        return self.display_name or self.name

    @property
    def locative(self):
        """„na Zabłociu”; bez odmiany bezpieczny zapis „w obszarze Zabłocie”."""
        if self.name_locative:
            return self.name_locative
        return f"{'w dzielnicy' if self.kind == self.Kind.DISTRICT else 'w obszarze'} {self.label}"


class AreaAlias(models.Model):
    """Nazwy potoczne i skróty: „Łazarz” dla „Św. Łazarz”, „Wesoła” dla „Wesoła I”, „Morena” w Piecki-Migowo."""

    class Kind(models.TextChoices):
        COLLOQUIAL = "potoczna"
        SHORT = "skrot"
        PART = "czesc"  # nazwa części obszaru (np. Gądów w Gądów-Popowice Płd.)

    area = models.ForeignKey(Area, on_delete=models.CASCADE, related_name="aliases")
    name = models.CharField(max_length=150)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    use_in_title = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["area", "name"], name="alias_unique_per_area")]


class Street(models.Model):
    """Ulica z PRG/TERYT ULIC. Klucz: SIMC miejscowości + SYM_UL (ten sam SYM_UL występuje w wielu miastach)."""

    city = models.ForeignKey(Area, on_delete=models.PROTECT, limit_choices_to={"kind": "miasto"}, related_name="streets")
    simc = models.CharField(max_length=7)
    ulic = models.CharField(max_length=5)
    name = models.CharField(max_length=200)  # pełna nazwa z PRG, np. "Aleksandra Fredry"
    short_name = models.CharField(max_length=100, blank=True)  # "Fredry" – do tytułów
    prefix = models.CharField(max_length=10, blank=True)  # "ul.", "al.", "pl.", "os."
    slug = models.SlugField(max_length=200)
    geom = models.MultiLineStringField(srid=SRID, null=True, blank=True)
    dataset = models.ForeignKey(Dataset, on_delete=models.PROTECT)
    # Fraza do tytułu: „przy ul. Myśliwskiej”. Puste = reguła w geo.grammar (bez odmiany przy niepewności).
    title_phrase = models.CharField(max_length=220, blank=True)
    # Obszary, w których leży większość transakcji z ulicy (przeliczane w compute_stats) – okruszki i porównania.
    main_neighbourhood = models.ForeignKey("Area", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    main_district = models.ForeignKey("Area", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    # Odległa część ulicy o tym samym kodzie TERYT (Warszawa: Wesoła i Ursus mają ulice o nazwach z centrum
    # i tym samym SIMC/SYM_UL). 0 = część główna; podział robi split_streets.
    part = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["simc", "ulic", "part"], name="street_unique_teryt_part"),
            models.UniqueConstraint(fields=["city", "slug"], name="street_unique_slug_per_city"),
        ]

    def __str__(self):
        return self.name

    @property
    def bare_name(self):
        """Nazwa bez słowa „ulica”/„aleja”/„plac” na początku (PRG Warszawy: „ulica Prosta”)."""
        from geo.grammar import strip_street_type
        return strip_street_type(self.name) if self.prefix in ("ul.", "al.", "pl.") else self.name

    @property
    def label(self):
        """„ul. Myśliwska” – na kartach i w okruszkach."""
        if self.prefix in ("ul.", "al.", "pl."):
            return f"{self.prefix} {self.bare_name}"
        return self.name

    @property
    def phrase(self):
        from geo.grammar import street_phrase
        return self.title_phrase or street_phrase(self.prefix, self.bare_name)


class AddressPoint(models.Model):
    """Punkt adresowy PRG – cel geokodowania transakcji (najbliższy punkt w promieniu 150 m)."""

    prg_id = models.CharField(max_length=60, unique=True)  # idLokalny
    street = models.ForeignKey(Street, null=True, blank=True, on_delete=models.PROTECT, related_name="addresses")
    simc = models.CharField(max_length=7)
    number = models.CharField(max_length=20)
    postcode = models.CharField(max_length=6, blank=True)
    geom = models.PointField(srid=SRID)
    version = models.CharField(max_length=30, blank=True)  # idWersja z PRG
    dataset = models.ForeignKey(Dataset, on_delete=models.PROTECT)

    class Meta:
        indexes = [models.Index(fields=["simc"])]
