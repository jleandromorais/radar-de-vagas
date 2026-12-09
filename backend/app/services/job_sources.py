"""Busca de vagas em múltiplos portais abertos (Vagas.com, Catho, ProgramaThor, Remotive e RemoteOK)
e importação universal de URLs que publicam dados estruturados Schema.org (JobPosting).

Respeita os sites de origem: pedidos leves, timeout curto, pausa entre páginas e nenhuma tentativa
de contornar bloqueios anti-bot (sites como Indeed e Glassdoor exigem verificação Cloudflare e
continuam suportados via "Colar descrição").
"""
from __future__ import annotations

import json
import re
import time
import unicodedata
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal
from urllib.parse import quote_plus, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

SearchSource = Literal["linkedin", "vagas", "catho", "programathor", "remotive", "remoteok"]
EXTERNAL_SOURCES: tuple[SearchSource, ...] = ("vagas", "catho", "programathor", "remotive", "remoteok")

SOURCE_DISPLAY_NAMES: dict[str, str] = {
    "linkedin": "LinkedIn",
    "vagas": "Vagas.com",
    "catho": "Catho",
    "programathor": "ProgramaThor",
    "remotive": "Remotive",
    "remoteok": "RemoteOK",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
}
TIMEOUT_SECONDS = 12.0
PAUSE_SECONDS = 0.5


class JobSourceError(RuntimeError):
    """Falha ao consultar uma fonte externa de vagas."""


@dataclass
class ExternalJob:
    title: str
    url: str
    description: str
    source: str
    company: str | None = None
    location: str | None = None
    posted_at: str | None = None


# ---------- helpers de texto e HTML ----------

def slugify_term(term: str) -> str:
    normalized = unicodedata.normalize("NFKD", term).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-zA-Z0-9]+", "-", normalized).strip("-").lower()


def html_to_text(raw: str) -> str:
    if "<" not in raw and ">" not in raw:
        return "\n".join(line.strip() for line in raw.splitlines() if line.strip())
    soup = BeautifulSoup(raw, "html.parser")
    text = soup.get_text("\n", strip=True)
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def _normalize_text(value: str) -> str:
    return unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii").lower()


REMOTE_HINTS = ("remot", "home office", "telecommute", "anywhere", "worldwide", "latam", "global", "brazil", "brasil")
SEARCH_STOPWORDS = {"de", "da", "do", "das", "dos", "em", "para", "com", "por", "no", "na", "and", "the", "for", "with"}
PERIOD_MAX_DAYS = {"24h": 1, "7d": 7, "30d": 30}
BROAD_LOCATIONS = {"", "brasil", "brazil", "br", "remoto", "remote", "home office", "worldwide", "latam"}
TERM_ALIASES: dict[str, tuple[str, ...]] = {
    "junior": ("junior", "jr"),
    "jr": ("jr", "junior"),
    "pleno": ("pleno", "pl"),
    "senior": ("senior", "sr"),
    "sr": ("sr", "senior"),
    "fullstack": ("fullstack", "full stack", "full-stack"),
    "backend": ("backend", "back-end", "back end"),
    "frontend": ("frontend", "front-end", "front end"),
}
CITY_TO_UF: dict[str, str] = {
    "aracaju": "se",
    "belem": "pa",
    "belo-horizonte": "mg",
    "blumenau": "sc",
    "boa-vista": "rr",
    "brasilia": "df",
    "campina-grande": "pb",
    "campinas": "sp",
    "campo-grande": "ms",
    "caruaru": "pe",
    "cuiaba": "mt",
    "curitiba": "pr",
    "florianopolis": "sc",
    "fortaleza": "ce",
    "goiania": "go",
    "guarulhos": "sp",
    "jaboatao-dos-guararapes": "pe",
    "joao-pessoa": "pb",
    "joinville": "sc",
    "londrina": "pr",
    "macapa": "ap",
    "maceio": "al",
    "manaus": "am",
    "maringa": "pr",
    "natal": "rn",
    "niteroi": "rj",
    "olinda": "pe",
    "osasco": "sp",
    "palmas": "to",
    "porto-alegre": "rs",
    "porto-velho": "ro",
    "recife": "pe",
    "ribeirao-preto": "sp",
    "rio-branco": "ac",
    "rio-de-janeiro": "rj",
    "salvador": "ba",
    "santo-andre": "sp",
    "santos": "sp",
    "sao-bernardo-do-campo": "sp",
    "sao-jose-dos-campos": "sp",
    "sao-luis": "ma",
    "sao-paulo": "sp",
    "sorocaba": "sp",
    "teresina": "pi",
    "uberlandia": "mg",
    "vitoria": "es",
}


JUNIOR_TOKENS = {"junior", "jr", "estagio", "estagiario", "trainee"}
SENIOR_ONLY_WORDS = ("senior", "sr", "staff", "principal", "tech lead", "especialista", "gerente", "coordenador")


def _term_tokens(term: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9+#]{2,}", _normalize_text(term)) if t not in SEARCH_STOPWORDS]


def _token_in_text(token: str, haystack: str) -> bool:
    variants = TERM_ALIASES.get(token, (token,))
    for variant in variants:
        if len(variant) <= 2:
            if re.search(rf"\b{re.escape(variant)}\b", haystack):
                return True
        elif variant in haystack:
            return True
    return False


def _matches_term(text: str, term: str, *, title: str = "") -> bool:
    tokens = _term_tokens(term)
    if not tokens:
        return True
    haystack = _normalize_text(text)
    title_norm = _normalize_text(title) if title else haystack[:120]

    wants_junior = any(t in JUNIOR_TOKENS for t in tokens)
    core_tokens = [t for t in tokens if t not in JUNIOR_TOKENS] if wants_junior else tokens

    if wants_junior and any(re.search(rf"\b{re.escape(w)}\b", title_norm) for w in SENIOR_ONLY_WORDS):
        return False
    if not core_tokens:
        return any(_token_in_text(t, haystack) for t in tokens)

    hits = sum(1 for token in core_tokens if _token_in_text(token, haystack))
    required = len(core_tokens) if len(core_tokens) <= 2 else len(core_tokens) - 1
    return hits >= required


def _parse_city_uf(location: str) -> tuple[str | None, str | None]:
    """Extrai (slug_cidade, uf) de strings como 'Recife', 'Recife, PE' ou 'São Paulo - SP'."""
    norm = _normalize_text(location).strip()
    if norm in BROAD_LOCATIONS:
        return None, None
    match = re.match(r"^(.+?)(?:\s*[,/-]\s*([a-z]{2}))?$", norm)
    if not match:
        return None, None
    city_slug = slugify_term(match.group(1))
    if not city_slug or city_slug in BROAD_LOCATIONS:
        return None, None
    uf = match.group(2) or CITY_TO_UF.get(city_slug)
    return city_slug, uf


def _matches_period(posted_at: str | None, period: str, today: date | None = None) -> bool:
    max_days = PERIOD_MAX_DAYS.get(period)
    if max_days is None or not posted_at:
        return True
    try:
        posted = date.fromisoformat(posted_at[:10])
    except ValueError:
        return True
    ref = today or date.today()
    return (ref - posted).days <= max_days


def _matches_location(
    job_location: str | None,
    requested_location: str,
    remote_only: bool,
    *,
    accept_same_state: bool = False,
) -> bool:
    loc_norm = _normalize_text(job_location or "")
    if remote_only and not any(k in loc_norm for k in REMOTE_HINTS):
        return False
    city_slug, uf = _parse_city_uf(requested_location)
    if not city_slug:
        return True
    if not loc_norm:
        return False
    city_words = [w for w in city_slug.split("-") if len(w) >= 3]
    if city_words and all(word in loc_norm for word in city_words):
        return True
    return bool(accept_same_state and uf and re.search(rf"\b{re.escape(uf)}\b", loc_norm))


# ---------- parser Schema.org JobPosting (JSON-LD) ----------

def _iter_jsonld_objects(data: Any):
    if isinstance(data, list):
        for item in data:
            yield from _iter_jsonld_objects(item)
    elif isinstance(data, dict):
        yield data
        if "@graph" in data:
            yield from _iter_jsonld_objects(data["@graph"])


def _is_job_posting(obj: dict[str, Any]) -> bool:
    kind = obj.get("@type")
    if isinstance(kind, str):
        return kind.lower() == "jobposting"
    if isinstance(kind, list):
        return any(isinstance(k, str) and k.lower() == "jobposting" for k in kind)
    return False


def _extract_location(obj: dict[str, Any]) -> str | None:
    if str(obj.get("jobLocationType", "")).upper() == "TELECOMMUTE":
        return "Remoto"
    raw = obj.get("jobLocation")
    places = raw if isinstance(raw, list) else ([raw] if isinstance(raw, dict) else [])
    parts: list[str] = []
    for place in places:
        if not isinstance(place, dict):
            continue
        addr = place.get("address")
        if isinstance(addr, str) and addr.strip():
            parts.append(addr.strip())
        elif isinstance(addr, dict):
            city = addr.get("addressLocality") or ""
            region = addr.get("addressRegion") or ""
            country = addr.get("addressCountry")
            if isinstance(country, dict):
                country = country.get("name") or ""
            label = ", ".join(p.strip() for p in (city, region) if isinstance(p, str) and p.strip())
            if not label and isinstance(country, str) and country.strip():
                label = country.strip()
            if label and label not in parts:
                parts.append(label)
    return " / ".join(parts[:2]) or None


def parse_jsonld_job(html: str, url: str, source: str) -> ExternalJob | None:
    """Extrai dados de vaga de qualquer página que contenha Schema.org JobPosting (JSON-LD)."""
    soup = BeautifulSoup(html, "html.parser")
    for script in soup.select('script[type*="ld+json"]'):
        raw = (script.string or script.get_text() or "").strip()
        if not raw:
            continue
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            continue
        for obj in _iter_jsonld_objects(payload):
            if not _is_job_posting(obj):
                continue
            title = str(obj.get("title") or "").strip()
            description = html_to_text(str(obj.get("description") or ""))
            if not title or not description:
                continue
            org = obj.get("hiringOrganization")
            company = org.get("name").strip() if isinstance(org, dict) and isinstance(org.get("name"), str) else None
            posted_at = str(obj.get("datePosted") or "")[:10] or None
            return ExternalJob(
                title=title,
                company=company or None,
                location=_extract_location(obj),
                url=url,
                description=description,
                source=source,
                posted_at=posted_at,
            )
    return None


# ---------- extratores de listagem por portal ----------

def parse_vagas_links(html: str, limit: int) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    urls: list[str] = []
    for anchor in soup.select("a.link-detalhes-vaga, a[href*='/vagas/v']"):
        href = (anchor.get("href") or "").strip()
        if not re.match(r"^/vagas/v\d+/", href):
            continue
        full = urljoin("https://www.vagas.com.br", href.split("?")[0])
        if full not in urls:
            urls.append(full)
        if len(urls) >= limit:
            break
    return urls


def parse_catho_links(html: str, limit: int) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    urls: list[str] = []
    for anchor in soup.select("a[href*='/vagas/']"):
        href = (anchor.get("href") or "").strip()
        path = urlparse(href).path
        if not re.match(r"^/vagas/[^/]+/\d+/?$", path):
            continue
        full = urljoin("https://www.catho.com.br", path.rstrip("/"))
        if full not in urls:
            urls.append(full)
        if len(urls) >= limit:
            break
    return urls


def parse_programathor_links(html: str, limit: int) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    urls: list[str] = []
    for anchor in soup.select("a[href^='/jobs/']"):
        href = (anchor.get("href") or "").strip()
        if not re.match(r"^/jobs/\d+-", href):
            continue
        full = urljoin("https://programathor.com.br", href.split("?")[0])
        if full not in urls:
            urls.append(full)
        if len(urls) >= limit:
            break
    return urls


def parse_remotive_jobs(
    payload: dict[str, Any],
    limit: int,
    term: str = "",
    period: str = "30d",
    today: date | None = None,
) -> list[ExternalJob]:
    jobs: list[ExternalJob] = []
    for item in payload.get("jobs") or []:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        url = str(item.get("url") or "").strip()
        description = html_to_text(str(item.get("description") or ""))
        if not title or not url or not description:
            continue
        posted_at = str(item.get("publication_date") or "")[:10] or None
        if not _matches_period(posted_at, period, today):
            continue
        tags = " ".join(str(t) for t in (item.get("tags") or []))
        if term and not _matches_term(f"{title} {tags} {description}", term, title=title):
            continue
        raw_loc = str(item.get("candidate_required_location") or "").strip()
        location = f"Remoto ({raw_loc})" if raw_loc else "Remoto"
        jobs.append(
            ExternalJob(
                title=title,
                company=str(item.get("company_name") or "").strip() or None,
                location=location,
                url=url,
                description=description,
                source="remotive",
                posted_at=posted_at,
            )
        )
        if len(jobs) >= limit:
            break
    return jobs


def parse_remoteok_jobs(
    payload: list[Any],
    term: str,
    limit: int,
    period: str = "30d",
    today: date | None = None,
) -> list[ExternalJob]:
    jobs: list[ExternalJob] = []
    for item in payload:
        if not isinstance(item, dict) or not item.get("position"):
            continue
        title = str(item.get("position") or "").strip()
        url = str(item.get("url") or "").strip()
        description = html_to_text(str(item.get("description") or ""))
        if not title or not url or not description:
            continue
        posted_at = str(item.get("date") or "")[:10] or None
        if not _matches_period(posted_at, period, today):
            continue
        tags = " ".join(str(t) for t in (item.get("tags") or []))
        if term and not _matches_term(f"{title} {tags} {description}", term, title=title):
            continue
        raw_loc = str(item.get("location") or "").strip()
        location = f"Remoto ({raw_loc})" if raw_loc and "remot" not in raw_loc.lower() else (raw_loc or "Remoto")
        jobs.append(
            ExternalJob(
                title=title,
                company=str(item.get("company") or "").strip() or None,
                location=location,
                url=url,
                description=description,
                source="remoteok",
                posted_at=posted_at,
            )
        )
        if len(jobs) >= limit:
            break
    return jobs


# ---------- clientes HTTP ----------

def _get(client: httpx.Client, url: str) -> httpx.Response:
    try:
        response = client.get(url, headers=HEADERS, follow_redirects=True, timeout=TIMEOUT_SECONDS)
    except httpx.HTTPError as exc:
        raise JobSourceError(f"Não foi possível acessar {url}: {exc}") from exc
    if response.status_code in {403, 429}:
        raise JobSourceError(f"O site bloqueou o acesso temporariamente (HTTP {response.status_code}).")
    if response.status_code >= 400:
        raise JobSourceError(f"O site respondeu erro HTTP {response.status_code}.")
    return response


def _fetch_jsonld_list(
    client: httpx.Client,
    links: list[str],
    source: str,
    location: str,
    period: str,
    remote: bool,
    limit: int,
    term_filter: str = "",
    accept_same_state: bool = False,
) -> list[ExternalJob]:
    jobs: list[ExternalJob] = []
    for index, url in enumerate(links):
        if len(jobs) >= limit:
            break
        if index > 0:
            time.sleep(PAUSE_SECONDS)
        try:
            detail = _get(client, url)
        except JobSourceError:
            continue
        job = parse_jsonld_job(detail.text, url, source)
        if job is None:
            continue
        if not _matches_period(job.posted_at, period):
            continue
        if term_filter and not _matches_term(f"{job.title} {job.description}", term_filter, title=job.title):
            continue
        if _matches_location(job.location, location, remote, accept_same_state=accept_same_state):
            jobs.append(job)
    return jobs


def _vagas_url(term_slug: str, city_slug: str | None, remote: bool) -> str:
    base = f"https://www.vagas.com.br/vagas-de-{term_slug}"
    if city_slug and not remote:
        return f"{base}-em-{city_slug}"
    if remote:
        return f"{base}?m[]=100%25+Home+Office"
    return base


def search_vagas(
    client: httpx.Client, term: str, location: str, period: str, remote: bool, limit: int
) -> list[ExternalJob]:
    slug = slugify_term(term)
    if not slug:
        return []
    city_slug, _ = _parse_city_uf(location)
    response = _get(client, _vagas_url(slug, city_slug, remote))
    links = parse_vagas_links(response.text, limit=max(limit * 3, 10))
    if not links and "-" in slug:
        primary = slug.split("-", 1)[0]
        response = _get(client, _vagas_url(primary, city_slug, remote))
        links = parse_vagas_links(response.text, limit=max(limit * 4, 12))
    return _fetch_jsonld_list(
        client, links, "vagas", location, period, remote, limit, term_filter=term, accept_same_state=bool(city_slug)
    )


def _catho_url(term_slug: str, city_slug: str | None, uf: str | None) -> str:
    if city_slug and uf:
        return f"https://www.catho.com.br/vagas/{term_slug}/{city_slug}-{uf}/"
    return f"https://www.catho.com.br/vagas/{term_slug}/"


def search_catho(
    client: httpx.Client, term: str, location: str, period: str, remote: bool, limit: int
) -> list[ExternalJob]:
    slug = slugify_term(term)
    if not slug:
        return []
    city_slug, uf = _parse_city_uf(location)
    response = _get(client, _catho_url(slug, city_slug if not remote else None, uf if not remote else None))
    links = parse_catho_links(response.text, limit=max(limit * 3, 10))
    if not links and "-" in slug:
        primary = slug.split("-", 1)[0]
        response = _get(client, _catho_url(primary, city_slug if not remote else None, uf if not remote else None))
        links = parse_catho_links(response.text, limit=max(limit * 4, 12))
    return _fetch_jsonld_list(
        client,
        links,
        "catho",
        location,
        period,
        remote,
        limit,
        term_filter=term,
        accept_same_state=bool(city_slug and uf),
    )


def search_programathor(
    client: httpx.Client, term: str, location: str, period: str, remote: bool, limit: int
) -> list[ExternalJob]:
    city_slug, _ = _parse_city_uf(location)
    if remote:
        url = f"https://programathor.com.br/jobs-remote?search={quote_plus(term)}"
    elif city_slug:
        url = f"https://programathor.com.br/jobs-city/{city_slug}?search={quote_plus(term)}"
    else:
        url = f"https://programathor.com.br/jobs?search={quote_plus(term)}"
    response = _get(client, url)
    links = parse_programathor_links(response.text, limit=max(limit * 4, 12))
    return _fetch_jsonld_list(client, links, "programathor", location, period, remote, limit, term_filter=term)


def search_remotive(
    client: httpx.Client, term: str, location: str, period: str, remote: bool, limit: int
) -> list[ExternalJob]:
    city_slug, _ = _parse_city_uf(location)
    if city_slug and not remote:
        return []
    url = f"https://remotive.com/api/remote-jobs?search={quote_plus(term)}"
    response = _get(client, url)
    return parse_remotive_jobs(response.json(), limit, term=term, period=period)


def search_remoteok(
    client: httpx.Client, term: str, location: str, period: str, remote: bool, limit: int
) -> list[ExternalJob]:
    city_slug, _ = _parse_city_uf(location)
    if city_slug and not remote:
        return []
    response = _get(client, "https://remoteok.com/api")
    data = response.json()
    return parse_remoteok_jobs(data if isinstance(data, list) else [], term, limit, period=period)


_SEARCHERS = {
    "vagas": search_vagas,
    "catho": search_catho,
    "programathor": search_programathor,
    "remotive": search_remotive,
    "remoteok": search_remoteok,
}


class MultiSourceJobClient:
    """Consulta uma ou mais fontes abertas (Vagas.com, Catho, ProgramaThor, Remotive, RemoteOK)."""

    def search_source(
        self,
        source: SearchSource,
        *,
        term: str,
        location: str,
        period: str = "7d",
        remote: bool = False,
        limit: int = 10,
    ) -> list[ExternalJob]:
        fn = _SEARCHERS.get(source)
        if fn is None:
            raise JobSourceError(f"Fonte '{source}' não suportada.")
        with httpx.Client() as client:
            return fn(client, term, location, period, remote, limit)

    def fetch_url(self, url: str) -> ExternalJob:
        """Importa uma vaga de qualquer site que publique Schema.org JobPosting (JSON-LD)."""
        parsed = urlparse(url.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise JobSourceError("Informe um link válido começando com http:// ou https://.")
        with httpx.Client() as client:
            response = _get(client, url.strip())
        source = _source_from_host(parsed.netloc)
        job = parse_jsonld_job(response.text, url.strip(), source)
        if job is None:
            raise JobSourceError(
                "Não encontrei dados estruturados da vaga nesse link. "
                "Abra a vaga no navegador e use a aba “Colar descrição”."
            )
        return job


def _source_from_host(host: str) -> str:
    lower = host.lower()
    if "vagas.com.br" in lower:
        return "vagas"
    if "catho.com.br" in lower:
        return "catho"
    if "programathor.com.br" in lower:
        return "programathor"
    if "remotive.com" in lower:
        return "remotive"
    if "remoteok.com" in lower:
        return "remoteok"
    return "url"
