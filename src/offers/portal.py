"""Klient dane.gov.pl. Lista plików zbioru idzie z opisu DCAT (catalog/dataset/{id}.jsonld), bo zwykły adres
/datasets/{id}/resources w grudniu 2026 zwracał błąd „all shards failed”."""
import ipaddress
import json
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.dane.gov.pl/"
AGENT = "SprzedanoZa.pl (dane o cenach mieszkan)"
MAX_FILE = 25_000_000


class PortalError(Exception):
    pass


def _check(url):
    """Pliki bywają przekierowane na serwery deweloperów – tylko http(s) i tylko publiczne adresy."""
    p = urllib.parse.urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise PortalError("niedozwolony adres pliku")
    try:
        ips = {i[4][0] for i in socket.getaddrinfo(p.hostname, p.port or 443, proto=socket.IPPROTO_TCP)}
    except (OSError, ValueError) as e:
        raise PortalError(f"nieznany host {p.hostname}") from e
    if not all(ipaddress.ip_address(ip).is_global for ip in ips):
        raise PortalError("adres spoza internetu publicznego")


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_opener = urllib.request.build_opener(_Redirects)


def fetch(url, timeout=60, tries=2, limit=MAX_FILE):
    _check(url)
    # adresy z portalu miewają polskie znaki i spacje
    url = urllib.parse.quote(url, safe=":/?&=%#,;+@!$'()*[]~")
    for attempt in range(tries):
        try:
            started = time.monotonic()
            with _opener.open(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=timeout) as r:
                parts, size = [], 0
                while chunk := r.read(262_144):
                    parts.append(chunk)
                    size += len(chunk)
                    if size > limit:
                        raise PortalError("plik za duży")
                    if time.monotonic() - started > 180:
                        raise PortalError("pobieranie trwa za długo")
                return b"".join(parts)
        except urllib.error.HTTPError as e:
            err = PortalError(f"HTTP {e.code}")
            if e.code in (400, 401, 403, 404, 410):
                raise err from e
        except (OSError, ValueError) as e:  # timeout, zerwane połączenie, certyfikat
            err = PortalError(f"{type(e).__name__}: {e}"[:200])
        except Exception as e:  # http.client.HTTPException itp.
            if isinstance(e, PortalError):
                raise
            err = PortalError(f"{type(e).__name__}"[:200])
        if attempt + 1 < tries:
            time.sleep(5)
    raise err


def pages(path, params, max_pages=200):
    for page in range(1, max_pages + 1):
        q = urllib.parse.urlencode({**params, "per_page": 100, "page": page})
        data = json.loads(fetch(f"{API}1.4/{path}?{q}", tries=3))
        yield from data["data"]
        if page * 100 >= data["meta"]["count"]:
            return


def _first(v, key="@value"):
    if isinstance(v, list):
        v = v[0] if v else ""
    return str(v.get(key, "") if isinstance(v, dict) else v or "")


def latest_files(dataset_id, max_files=12):
    """Pliki z ostatniego dnia: [(numer zasobu, data udostępnienia 'RRRR-MM-DD', adres)]."""
    graph = json.loads(fetch(f"{API}catalog/dataset/{int(dataset_id)}.jsonld", timeout=90)).get("@graph", [])
    found = []
    for x in graph:
        m = re.search(r"/resource/(\d+)", str(x.get("@id", "")))
        url = _first(x.get("dcat:downloadURL"), "@id")
        day = _first(x.get("dct:issued"))[:10]
        if m and url and re.fullmatch(r"\d{4}-\d\d-\d\d", day):
            found.append((int(m[1]), day, url))
    if not found:
        raise PortalError("zbiór bez plików")
    newest = max(d for _, d, _ in found)
    return sorted((f for f in found if f[1] == newest), reverse=True)[:max_files]
