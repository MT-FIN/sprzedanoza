"""Reguła czyszczenia lokali (RULES_VERSION w rcn.models). Czysta funkcja – bez bazy, testowana w tests.py."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

AREA_MIN, AREA_MAX = Decimal("15"), Decimal("250")
PPM_MIN, PPM_MAX = Decimal("2000"), Decimal("80000")


def to_decimal(value) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value).replace(",", "."))
    except InvalidOperation:
        return None


@dataclass
class CleanResult:
    is_clean: bool
    exclusion: str  # "" gdy czysty
    ppm: Decimal | None
    price_basis: str  # "unit" | "transaction" | ""


def classify(*, tran_type: str, function: str, share: str, area_m2, unit_price, tran_price,
             units_count: int, residential_units_count: int, has_geometry: bool,
             removed: bool = False) -> CleanResult:
    """Zwraca wynik dla lokalu. Kolejność warunków ustala, który powód wykluczenia zostanie zapisany."""

    def no(reason):
        return CleanResult(False, reason, None, "")

    if removed:
        return no("removed_at_source")
    if tran_type != "wolnyRynek":
        return no("not_free_market")
    if function != "mieszkalna":
        return no("non_residential")
    if share not in ("1/1", ""):
        return no("fractional_share")

    unit_price = to_decimal(unit_price)
    tran_price = to_decimal(tran_price)
    if units_count > 1:
        # Wielolokalowa: OK tylko gdy dokładnie jeden lokal mieszkalny i ma własną cenę (np. mieszkanie + garaż).
        if residential_units_count != 1 or not unit_price or unit_price <= 0:
            return no("multi_unit")
        price, basis = unit_price, "unit"
    elif unit_price and unit_price > 0:
        price, basis = unit_price, "unit"
    else:
        price, basis = tran_price, "transaction"

    area = to_decimal(area_m2)
    if area is None or area <= 0:
        return no("no_area")
    if not (AREA_MIN <= area <= AREA_MAX):
        return no("area_out_of_range")
    if not price or price <= 0:
        return no("no_price")
    ppm = (price / area).quantize(Decimal("0.01"))
    if not (PPM_MIN <= ppm <= PPM_MAX):
        return no("ppm_out_of_range")
    if not has_geometry:
        return no("no_geometry")
    return CleanResult(True, "", ppm, basis)
