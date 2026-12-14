"""PriceStat dla miasta: R12 (miasto/dzielnice/osiedla; bieżące i poprzednie okno), R24 (ulice),
Y (miasto/dzielnice/osiedla), Q (miasto/dzielnice), segmenty miasta (R12: małe lokale, 4+ izby).
Composition (skład transakcji) dla tych samych okien R12/R24 – do bloku „Co wpływa na cenę”.
Tylko lokale „czyste” z kompletnych miesięcy (FeedMonth.is_complete); zapisujemy wyłącznie n ≥ MIN_N_STAT.
Na koniec przypisuje ulicom główne osiedle i dzielnicę."""
from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from geo.models import Area
from rcn.dates import add_months, month_end
from rcn.models import RULES_VERSION, Feed, FeedMonth
from stats.models import MIN_N_STAT, SIZE_BUCKETS, Composition, PriceStat

SUBJECTS = {"city": "u.city_id", "district": "u.district_id", "neighbourhood": "u.neighbourhood_id", "street": "u.street_id"}

SQL = """
SELECT {subject} AS sid, {market_sel} AS market, count(*) AS n,
       count(*) FILTER (WHERE u.market IS NULL) AS n_unknown,
       percentile_cont(0.5)  WITHIN GROUP (ORDER BY u.ppm) AS med,
       percentile_cont(0.25) WITHIN GROUP (ORDER BY u.ppm) AS p25,
       percentile_cont(0.75) WITHIN GROUP (ORDER BY u.ppm) AS p75,
       percentile_cont(0.10) WITHIN GROUP (ORDER BY u.ppm) AS p10,
       percentile_cont(0.90) WITHIN GROUP (ORDER BY u.ppm) AS p90,
       avg(u.ppm) AS mean,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY u.ppm * u.area_m2) AS med_price,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY u.area_m2) AS med_area
FROM rcn_unit u
JOIN rcn_transaction t ON t.id = u.transaction_id
JOIN rcn_feedmonth fm ON fm.feed_id = t.feed_id AND fm.month = date_trunc('month', u.doc_date)::date AND fm.is_complete
WHERE u.is_clean AND u.city_id = %(city)s AND u.doc_date BETWEEN %(start)s AND %(end)s
  AND {subject} IS NOT NULL {market_where} {segment_where}
GROUP BY 1, 2
HAVING count(*) >= %(min_n)s
"""

# segmenty liczone tylko dla miasta (punkt odniesienia w bloku „Co wpływa na cenę”)
SEGMENTS = {
    "m2_lt30": f"AND u.area_m2 < {Composition.SMALL_M2}",
    "rooms_4plus": f"AND u.rooms >= {Composition.LARGE_ROOMS}",
}
# koszyki metrażu – miasto, dzielnice i osiedla (sekcja „Ceny według metrażu” i szacunek ceny)
SIZE_SEGMENTS = {key: " ".join(x for x in (f"AND u.area_m2 >= {lo}" if lo else "",
                                            f"AND u.area_m2 < {hi}" if hi else "") if x)
                 for key, lo, hi, _ in SIZE_BUCKETS}
SEGMENTS.update(SIZE_SEGMENTS)

COMPOSITION_SQL = """
WITH base AS (
  SELECT {subject} AS sid, u.market, u.area_m2, u.rooms, u.address_point_id
  FROM rcn_unit u
  JOIN rcn_transaction t ON t.id = u.transaction_id
  JOIN rcn_feedmonth fm ON fm.feed_id = t.feed_id AND fm.month = date_trunc('month', u.doc_date)::date AND fm.is_complete
  WHERE u.is_clean AND u.city_id = %(city)s AND u.doc_date BETWEEN %(start)s AND %(end)s AND {subject} IS NOT NULL
), top AS (
  SELECT sid, max(c) AS c FROM (
    SELECT sid, address_point_id, count(*) AS c FROM base WHERE address_point_id IS NOT NULL GROUP BY 1, 2) x
  GROUP BY 1
)
SELECT b.sid, count(*),
       count(*) FILTER (WHERE b.market = 'pierwotny'), count(*) FILTER (WHERE b.market = 'wtorny'),
       count(*) FILTER (WHERE b.area_m2 < %(small)s), count(*) FILTER (WHERE b.rooms >= %(large)s),
       coalesce(max(top.c), 0), percentile_cont(0.5) WITHIN GROUP (ORDER BY b.area_m2)
FROM base b LEFT JOIN top ON top.sid = b.sid
GROUP BY b.sid
HAVING count(*) >= %(min_n)s
"""


STREET_AREAS_SQL = """
WITH c AS (
  SELECT street_id, {col} AS area_id, count(*) AS n,
         row_number() OVER (PARTITION BY street_id ORDER BY count(*) DESC, {col}) AS rn
  FROM rcn_unit WHERE is_clean AND city_id = %(city)s AND street_id IS NOT NULL AND {col} IS NOT NULL
  GROUP BY 1, 2
)
UPDATE geo_street s SET {target} = c.area_id FROM c WHERE c.rn = 1 AND s.id = c.street_id
"""


def assign_street_areas(city):
    """Ulica może przecinać kilka osiedli – bierzemy to, w którym leży najwięcej transakcji."""
    with connection.cursor() as c:
        c.execute("UPDATE geo_street SET main_neighbourhood_id = NULL, main_district_id = NULL WHERE city_id = %s",
                  [city.id])
        for col, target in (("neighbourhood_id", "main_neighbourhood_id"), ("district_id", "main_district_id")):
            c.execute(STREET_AREAS_SQL.format(col=col, target=target), {"city": city.id})


def complete_months(feed):
    return set(FeedMonth.objects.filter(feed=feed, is_complete=True).values_list("month", flat=True))


class Command(BaseCommand):
    help = "Przelicza statystyki cen (PriceStat) dla miasta."

    def add_arguments(self, p):
        p.add_argument("--city", required=True)

    def handle(self, *args, **o):
        city = Area.objects.get(kind=Area.Kind.CITY, slug=o["city"])
        feed = Feed.objects.filter(city=city).first()
        if not feed or not feed.data_until:
            raise CommandError("Brak zasilania albo data_until – uruchom refresh_feed_months.")
        until = feed.data_until
        months = complete_months(feed)
        jobs = []
        # okna kroczące (kończą się na ostatnim kompletnym miesiącu)
        r12 = (add_months(until.replace(day=1), -11), until)
        r24 = (add_months(until.replace(day=1), -23), until)
        r12_prev = (add_months(until.replace(day=1), -23), month_end(add_months(until.replace(day=1), -12)))
        comp_jobs = []
        for s in ("city", "district", "neighbourhood"):
            jobs.append((s, "R12", *r12, True))
            comp_jobs += [(s, "R12", *r12), (s, "R24", *r24)]
            if all(add_months(r12_prev[0], k) in months for k in range(12)):
                jobs.append((s, "R12", *r12_prev, True))
                comp_jobs.append((s, "R12", *r12_prev))
        jobs.append(("street", "R24", *r24, False))
        comp_jobs.append(("street", "R24", *r24))
        segment_jobs = [("city", "R12", *r12, False, seg) for seg in SEGMENTS]
        segment_jobs += [(s, "R12", *r12, False, seg) for s in ("district", "neighbourhood") for seg in SIZE_SEGMENTS]
        # pełne lata i kwartały (tylko gdy wszystkie miesiące kompletne)
        for y in range(min(months).year, until.year + 1):
            if all(date(y, m, 1) in months for m in range(1, 13)):
                for s in ("city", "district", "neighbourhood"):
                    jobs.append((s, "Y", date(y, 1, 1), date(y, 12, 31), True))
            for q in range(4):
                qm = [date(y, 3 * q + k, 1) for k in (1, 2, 3)]
                if all(m in months for m in qm):
                    for s in ("city", "district"):
                        jobs.append((s, "Q", qm[0], month_end(qm[2]), True))

        objs = []
        with connection.cursor() as c:
            for subject, period, start, end, by_market, *seg in jobs + segment_jobs:
                segment = seg[0] if seg else "all"
                variants = [("'all'", "")]
                if by_market:
                    variants.append(("u.market", "AND u.market IS NOT NULL"))
                for market_sel, market_where in variants:
                    c.execute(SQL.format(subject=SUBJECTS[subject], market_sel=market_sel, market_where=market_where,
                                         segment_where=SEGMENTS.get(segment, "")),
                              {"city": city.id, "start": start, "end": end, "min_n": MIN_N_STAT})
                    for sid, market, n, n_unk, med, p25, p75, p10, p90, mean, med_price, med_area in c.fetchall():
                        objs.append(PriceStat(
                            area_id=None if subject == "street" else sid, street_id=sid if subject == "street" else None,
                            period=period, period_start=start, period_end=end, market=market, segment=segment, n=n,
                            n_unknown_market=n_unk if market == "all" else 0, median_ppm=round(med, 2),
                            p25_ppm=round(p25, 2), p75_ppm=round(p75, 2), p10_ppm=round(p10, 2),
                            p90_ppm=round(p90, 2), mean_ppm=round(mean, 2),
                            median_price=round(med_price, 2), median_area_m2=round(med_area, 2),
                            rules_version=RULES_VERSION))
            comps = []
            for subject, period, start, end in comp_jobs:
                c.execute(COMPOSITION_SQL.format(subject=SUBJECTS[subject]),
                          {"city": city.id, "start": start, "end": end, "min_n": MIN_N_STAT,
                           "small": Composition.SMALL_M2, "large": Composition.LARGE_ROOMS})
                for sid, n, n_p, n_s, n_small, n_large, n_top, med_area in c.fetchall():
                    comps.append(Composition(
                        area_id=None if subject == "street" else sid, street_id=sid if subject == "street" else None,
                        period=period, period_start=start, period_end=end, n=n, n_primary=n_p, n_secondary=n_s,
                        n_small=n_small, n_large=n_large, n_top_address=n_top, median_area_m2=round(med_area, 2),
                        rules_version=RULES_VERSION))
        with transaction.atomic():
            PriceStat.objects.filter(area__in=Area.objects.filter(city=city)).delete()
            PriceStat.objects.filter(area=city).delete()
            PriceStat.objects.filter(street__city=city).delete()
            PriceStat.objects.bulk_create(objs, batch_size=2000)
            Composition.objects.filter(area__in=Area.objects.filter(city=city)).delete()
            Composition.objects.filter(area=city).delete()
            Composition.objects.filter(street__city=city).delete()
            Composition.objects.bulk_create(comps, batch_size=2000)
            assign_street_areas(city)
        by_period = {}
        for x in objs:
            by_period[x.period] = by_period.get(x.period, 0) + 1
        self.stdout.write(self.style.SUCCESS(f"{city.name}: {len(objs)} statystyk {by_period}, "
                                             f"{len(comps)} składów transakcji, dane do {until}"))
