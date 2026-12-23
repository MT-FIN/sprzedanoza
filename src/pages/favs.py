"""„Moje okolice” (/moje-okolice/): miejsca oznaczone gwiazdką.

Lista jest tylko w przeglądarce (localStorage, static/site/js/favs.js), bez kont i cookie. Serwer dostaje ścieżki stron
(/moje-okolice/dane?p=…) i oddaje aktualne agregaty – te same, które są na publicznych stronach tych miejsc."""
import re

from geo.models import Area, Street
from pages import data, news, rankings
from pages.data import Stat
from stats.models import PriceStat

MAX = 12
PATH_RE = re.compile(r"^/([a-z0-9-]{1,80})/(?:(dzielnica|osiedle|ulica)/([a-z0-9-]{1,120})/)?$")


def entry(site, kind, slug, path):
    """Jedno miejsce albo None, gdy strony nie ma, nie jest widoczna lub ma za mało transakcji."""
    if not site.until or not site.link(path):
        return None
    dg = news.digest(site.city, site.until)
    city = site.city.label
    if kind == "ulica":
        st = Street.objects.filter(city=site.city, slug=slug).select_related("main_neighbourhood", "main_district") \
            .defer("main_neighbourhood__geom", "main_district__geom").first()
        ps = st and PriceStat.objects.filter(street=st, period="R24", period_end=site.until, market="all",
                                             segment="all").first()
        if not ps:
            return None
        s, yoy, fresh = Stat.of(ps), None, dg["streets"].get(st.id)
        name, parent = st.label, (st.main_neighbourhood or st.main_district)
        sub = [kind, parent.label if parent else "", city]
    else:
        area = site.city if kind is None else Area.objects.filter(city=site.city, kind=kind, slug=slug) \
            .select_related("parent").defer("geom", "parent__geom").first()
        s = site.r12([area]).get(area.id) if area else None
        if s is None:
            return None
        # zmiana r/r jak w rankingach i porównywarce: rynek wtórny, dość transakcji w obu latach
        sec = site.r12([area], market="wtorny").get(area.id)
        old = site.r12([area], market="wtorny", end=site.prev_until).get(area.id) if site.prev_until else None
        yoy = data.diff_pct(sec.median, old.median) if sec and old and min(sec.n, old.n) >= rankings.YOY_MIN_N else None
        fresh, name = dg["areas"].get(area.id), area.label
        parent = area.parent.label if kind == "osiedle" and area.parent_id else ""
        sub = ["miasto"] if kind is None else [kind, parent if parent != name else "", city]
    return {"path": path, "name": name, "sub": " · ".join(x for x in sub if x), "median": round(s.median), "n": s.n,
            "window": 24 if kind == "ulica" else 12, "until": site.until.isoformat(),
            "yoy": round(yoy, 1) + 0.0 if yoy is not None else None,
            "news": {"n": fresh["n"], "weeks": fresh["weeks"], "end": dg["end"].isoformat()} if fresh else None}


def places(paths, preview):
    cities = {c.slug: c for c in data.visible_cities(preview)}
    sites, out = {}, []
    for path in list(dict.fromkeys(paths))[:MAX]:
        m = PATH_RE.match(path)
        if not m or m[1] not in cities:
            continue
        if m[1] not in sites:
            sites[m[1]] = data.Site(cities[m[1]], preview)
        e = entry(sites[m[1]], m[2], m[3], path)
        if e:
            out.append(e)
    return out
