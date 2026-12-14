"""Busca de vagas em múltiplos portais abertos (Gupy, Vagas.com, Catho, ProgramaThor, Remotive e RemoteOK)
e importação universal de URLs que publicam dados estruturados Schema.org (JobPosting).

Respeita os sites de origem: pedidos leves, timeout curto, pausa entre páginas e nenhuma tentativa
de contornar bloqueios anti-bot (sites como Indeed e Glassdoor exigem verificação Cloudflare e
continuam suportados via "Colar descrição").
"""
from __future__ import annotations

import json
import os
import re
import time
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from typing import Any, Literal
from urllib.parse import quote_plus, urlencode, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.domain.application_status import WorkMode

SearchSource = Literal[
    "linkedin", "gupy", "vagas", "catho", "programathor", "github", "remotive", "remoteok", "arbeitnow", "wwr"
]
EXTERNAL_SOURCES: tuple[SearchSource, ...] = (
    "gupy", "vagas", "catho", "programathor", "github", "remotive", "remoteok", "arbeitnow", "wwr"
)

SOURCE_DISPLAY_NAMES: dict[str, str] = {
    "linkedin": "LinkedIn",
    "gupy": "Gupy",
    "vagas": "Vagas.com",
    "catho": "Catho",
    "programathor": "ProgramaThor",
    "github": "GitHub Vagas BR",
    "remotive": "Remotive",
    "remoteok": "RemoteOK",
    "arbeitnow": "Arbeitnow",
    "wwr": "We Work Remotely",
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
# Marcas de vaga remota (sem "brasil", que também aparece em vagas presenciais).
REMOTE_MARKERS = ("remot", "home office", "telecommute", "anywhere", "worldwide")
# Regiões de vaga remota que aceitam quem mora no Brasil.
BRAZIL_FRIENDLY = ("brasil", "brazil", "latam", "latin america", "americas", "worldwide", "anywhere", "global")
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
SENIOR_ONLY_WORDS = (
    "pleno", "senior", "sr", "staff", "principal", "lead", "lider", "head",
    "especialista", "gerente", "coordenador", "manager", "mid", "ii", "iii", "iv",
)
# Nível acima de júnior no título; "pl" sozinho é pleno, mas "PL/SQL" é tecnologia.
NOT_JUNIOR_TITLE = re.compile(r"\b(?:" + "|".join(SENIOR_ONLY_WORDS) + r")\b|\bpl\b(?!\s*/)")
# Título de vaga de tecnologia: aceita a vaga quando o termo só aparece na descrição.
TECH_ROLE_TITLE = re.compile(
    r"\b(desenvolv\w*|developer|dev|programador\w*|engenheir\w*|engineer\w*|software|sistemas?|dados|data"
    r"|back-?\s?end|front-?\s?end|full-?\s?stack|ti|tecnologia|cientista|scientist|machine learning|ia|ai"
    r"|qa|devops|cloud|suporte|automacao|tech)\b"
)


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

    if wants_junior and NOT_JUNIOR_TITLE.search(title_norm):
        return False
    if not core_tokens:
        return any(_token_in_text(t, haystack) for t in tokens)

    hits = sum(1 for token in core_tokens if _token_in_text(token, haystack))
    required = len(core_tokens) if len(core_tokens) <= 2 else len(core_tokens) - 1
    if hits < required:
        return False
    # Termo só na descrição ("Gestor de Tráfego ... desejável Python") não basta: o título
    # precisa citar o termo ou ser de uma vaga de tecnologia.
    return any(_token_in_text(t, title_norm) for t in core_tokens) or bool(TECH_ROLE_TITLE.search(title_norm))


def parse_city_uf(location: str) -> tuple[str | None, str | None]:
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


def _is_remote(loc_norm: str) -> bool:
    return any(marker in loc_norm for marker in REMOTE_MARKERS)


def _remote_open_to_brazil(loc_norm: str) -> bool:
    """Remoto sem restrição de país ("Remoto") ou com região que inclui o Brasil."""
    return "(" not in loc_norm or any(region in loc_norm for region in BRAZIL_FRIENDLY)


def _matches_location(
    job_location: str | None,
    requested_location: str,
    work_mode: WorkMode = "todos",
    *,
    accept_same_state: bool = False,
) -> bool:
    loc_norm = _normalize_text(job_location or "")
    if work_mode == "remoto":
        return any(k in loc_norm for k in REMOTE_HINTS)
    if _is_remote(loc_norm):
        return work_mode == "todos" and _remote_open_to_brazil(loc_norm)
    city_slug, uf = parse_city_uf(requested_location)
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
    work_mode: WorkMode,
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
        if _matches_location(job.location, location, work_mode, accept_same_state=accept_same_state):
            jobs.append(job)
    return jobs


def _vagas_url(term_slug: str, city_slug: str | None) -> str:
    # Filtros por query string (?m[]=Home+Office, ?e[]=Estado) respondem 403 para robôs:
    # o remoto é filtrado depois, pela localidade de cada vaga.
    base = f"https://www.vagas.com.br/vagas-de-{term_slug}"
    return f"{base}-em-{city_slug}" if city_slug else base


def _vagas_links(client: httpx.Client, slug: str, city_slug: str | None, limit: int) -> list[str]:
    links = parse_vagas_links(_get(client, _vagas_url(slug, city_slug)).text, limit=limit)
    if not links and city_slug:  # a página da cidade costuma vir vazia: usa a lista geral
        links = parse_vagas_links(_get(client, _vagas_url(slug, None)).text, limit=limit)
    return links


def search_vagas(
    client: httpx.Client, term: str, location: str, period: str, work_mode: WorkMode, limit: int
) -> list[ExternalJob]:
    slug = slugify_term(term)
    if not slug:
        return []
    city_slug, _ = parse_city_uf(location)
    if work_mode == "remoto":
        city_slug = None
    links = _vagas_links(client, slug, city_slug, max(limit * 3, 10))
    if not links and "-" in slug:
        links = _vagas_links(client, slug.split("-", 1)[0], city_slug, max(limit * 4, 12))
    return _fetch_jsonld_list(
        client, links, "vagas", location, period, work_mode, limit, term_filter=term, accept_same_state=bool(city_slug)
    )


def _catho_url(term_slug: str, city_slug: str | None, uf: str | None) -> str:
    if city_slug and uf:
        return f"https://www.catho.com.br/vagas/{term_slug}/{city_slug}-{uf}/"
    return f"https://www.catho.com.br/vagas/{term_slug}/"


def search_catho(
    client: httpx.Client, term: str, location: str, period: str, work_mode: WorkMode, limit: int
) -> list[ExternalJob]:
    slug = slugify_term(term)
    if not slug:
        return []
    city_slug, uf = parse_city_uf(location)
    if work_mode == "remoto":
        city_slug = uf = None
    response = _get(client, _catho_url(slug, city_slug, uf))
    links = parse_catho_links(response.text, limit=max(limit * 3, 10))
    if not links and "-" in slug:
        primary = slug.split("-", 1)[0]
        response = _get(client, _catho_url(primary, city_slug, uf))
        links = parse_catho_links(response.text, limit=max(limit * 4, 12))
    return _fetch_jsonld_list(
        client,
        links,
        "catho",
        location,
        period,
        work_mode,
        limit,
        term_filter=term,
        accept_same_state=bool(city_slug and uf),
    )


def search_programathor(
    client: httpx.Client, term: str, location: str, period: str, work_mode: WorkMode, limit: int
) -> list[ExternalJob]:
    city_slug, _ = parse_city_uf(location)
    if work_mode == "remoto":
        url = f"https://programathor.com.br/jobs?remoto=true&search={quote_plus(term)}"
    elif city_slug:
        url = f"https://programathor.com.br/jobs-city/{city_slug}?search={quote_plus(term)}"
    else:
        url = f"https://programathor.com.br/jobs?search={quote_plus(term)}"
    response = _get(client, url)
    links = parse_programathor_links(response.text, limit=max(limit * 4, 12))
    return _fetch_jsonld_list(client, links, "programathor", location, period, work_mode, limit, term_filter=term)


def _remote_only_source(jobs: list[ExternalJob], location: str, work_mode: WorkMode, limit: int) -> list[ExternalJob]:
    """Em "todos" com cidade escolhida, fica só com as vagas remotas abertas a quem está no Brasil."""
    city_slug, _ = parse_city_uf(location)
    if work_mode == "todos" and city_slug:
        jobs = [job for job in jobs if _matches_location(job.location, location, work_mode)]
    return jobs[:limit]


def search_remotive(
    client: httpx.Client, term: str, location: str, period: str, work_mode: WorkMode, limit: int
) -> list[ExternalJob]:
    if work_mode == "presencial":
        return []
    url = f"https://remotive.com/api/remote-jobs?search={quote_plus(term)}"
    response = _get(client, url)
    jobs = parse_remotive_jobs(response.json(), limit * 3, term=term, period=period)
    return _remote_only_source(jobs, location, work_mode, limit)


def search_remoteok(
    client: httpx.Client, term: str, location: str, period: str, work_mode: WorkMode, limit: int
) -> list[ExternalJob]:
    if work_mode == "presencial":
        return []
    response = _get(client, "https://remoteok.com/api")
    data = response.json()
    jobs = parse_remoteok_jobs(data if isinstance(data, list) else [], term, limit * 3, period=period)
    return _remote_only_source(jobs, location, work_mode, limit)


# ---------- Gupy (API pública do portal de vagas) ----------

GUPY_API = "https://portal.gupy.io/api/job-search/jobs"
GUPY_PAGE_SIZE = 50
GUPY_MAX_PAGES = 4
GUPY_WORKPLACE_LABELS = {"hybrid": "híbrido", "on-site": "presencial"}
# A Gupy busca só no título: "python jr" não acha "Desenvolvedor Python Júnior".
# O nível sai da consulta e é filtrado depois por _matches_term.
LEVEL_WORDS = JUNIOR_TOKENS | {"pleno", "pl", "senior", "sr"}


# Títulos costumam ser o cargo ("Desenvolvedor Backend"), não a tecnologia ("Python"). Quando o termo
# não é um cargo, a Gupy também busca por estes cargos e a tecnologia é conferida na descrição.
TECH_ROLE_QUERIES = ("desenvolvedor", "developer", "engenheiro de software", "programador", "analista de sistemas")


def gupy_query(term: str) -> str:
    words = [w for w in term.split() if _normalize_text(w) not in LEVEL_WORDS]
    return " ".join(words) or term


def gupy_queries(term: str) -> list[str]:
    """Consulta pelo termo e, se ele não for um cargo de tecnologia, também pelos cargos comuns."""
    query = gupy_query(term)
    if TECH_ROLE_TITLE.search(_normalize_text(query)):
        return [query]
    return [query, *TECH_ROLE_QUERIES]


def parse_gupy_jobs(
    payload: dict[str, Any], term: str, period: str, today: date | None = None
) -> list[ExternalJob]:
    jobs: list[ExternalJob] = []
    for item in payload.get("data") or []:
        if not isinstance(item, dict):
            continue
        title = str(item.get("name") or "").strip()
        url = str(item.get("jobUrl") or "").strip()
        description = html_to_text(str(item.get("description") or ""))
        if not title or not url or not description:
            continue
        posted_at = str(item.get("publishedDate") or "")[:10] or None
        if not _matches_period(posted_at, period, today):
            continue
        if term and not _matches_term(f"{title} {description}", term, title=title):
            continue
        jobs.append(
            ExternalJob(
                title=title,
                company=str(item.get("careerPageName") or "").strip() or None,
                location=_gupy_location(item),
                url=url,
                description=description,
                source="gupy",
                posted_at=posted_at,
            )
        )
    return jobs


def _gupy_location(item: dict[str, Any]) -> str | None:
    workplace = str(item.get("workplaceType") or "")
    if workplace == "remote":
        return "Remoto"
    place = ", ".join(str(item.get(k) or "").strip() for k in ("city", "state") if str(item.get(k) or "").strip())
    label = GUPY_WORKPLACE_LABELS.get(workplace)
    return f"{place} ({label})" if place and label else place or None


def _gupy_fetch(client: httpx.Client, params: dict[str, str], term: str, period: str, limit: int) -> list[ExternalJob]:
    """Busca pelo termo e, se faltar vaga, pelos cargos de tecnologia; sem repetir vaga."""
    jobs: dict[str, ExternalJob] = {}
    for index, query in enumerate(gupy_queries(term)):
        if len(jobs) >= limit:
            break
        if index:
            time.sleep(PAUSE_SECONDS)
        for job in _gupy_fetch_query(client, {**params, "jobName": query}, term, period, limit):
            jobs.setdefault(job.url, job)
    return list(jobs.values())[:limit]


def _gupy_fetch_query(
    client: httpx.Client, params: dict[str, str], term: str, period: str, limit: int
) -> list[ExternalJob]:
    jobs: list[ExternalJob] = []
    for page in range(GUPY_MAX_PAGES):
        if page:
            time.sleep(PAUSE_SECONDS)
        query = urlencode({**params, "limit": GUPY_PAGE_SIZE, "offset": page * GUPY_PAGE_SIZE})
        payload = _get(client, f"{GUPY_API}?{query}").json()
        jobs += parse_gupy_jobs(payload, term, period)
        total = int((payload.get("pagination") or {}).get("total") or 0)
        if len(jobs) >= limit or (page + 1) * GUPY_PAGE_SIZE >= total:
            break
    return jobs[:limit]


def search_gupy(
    client: httpx.Client, term: str, location: str, period: str, work_mode: WorkMode, limit: int
) -> list[ExternalJob]:
    """Cidade e remoto são consultas separadas na Gupy; em "todos" junta as duas (cidade primeiro)."""
    base: dict[str, str] = {}
    city_slug, _ = parse_city_uf(location)
    city = re.split(r"[,/-]", location)[0].strip() if city_slug else ""

    def fetch(extra: dict[str, str], wanted: int) -> list[ExternalJob]:
        return _gupy_fetch(client, {**base, **extra}, term, period, wanted)

    if work_mode == "remoto":
        return fetch({"workplaceType": "remote"}, limit)
    if work_mode == "todos" and not city:
        return fetch({}, limit)
    on_site = [job for job in fetch({"city": city} if city else {}, limit * 2) if job.location != "Remoto"][:limit]
    if work_mode == "presencial":
        return on_site
    return (on_site + fetch({"workplaceType": "remote"}, limit))[:limit]


# ---------- GitHub Vagas BR (API pública de issues) ----------

GITHUB_VAGAS_REPOS: tuple[str, ...] = (
    "backend-br/vagas",
    "frontendbr/vagas",
    "react-brasil/vagas",
    "qa-brasil/vagas",
    "soujava/vagas-java",
    "phpdevbr/vagas",
)
GITHUB_API_URL = "https://api.github.com/repos/{repo}/issues"


def _github_headers() -> dict[str, str]:
    headers = {**HEADERS, "Accept": "application/vnd.github+json"}
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _extract_github_meta(title: str, labels: list[str]) -> tuple[str | None, str | None]:
    brackets = re.findall(r"\[([^\]]+)\]", title)
    location: str | None = None
    company: str | None = None
    for tag in [*brackets, *labels]:
        low = _normalize_text(tag)
        if any(k in low for k in ("remot", "home office", "hibrid", "presencial")) or parse_city_uf(tag)[0]:
            location = tag.strip()
            break
    match = re.search(r"(?:@|\bna\s+|\bno\s+)([A-Za-z0-9À-ÿ][A-Za-z0-9À-ÿ ._-]{1,40})", title)
    if match:
        company = match.group(1).strip(" -|[]()")
    return company, location


def parse_github_issues(
    items: list[dict[str, Any]],
    term: str,
    location: str,
    period: str,
    work_mode: WorkMode,
    limit: int,
) -> list[ExternalJob]:
    jobs: list[ExternalJob] = []
    for item in items:
        if not isinstance(item, dict) or "pull_request" in item:
            continue
        title = str(item.get("title") or "").strip()
        url = str(item.get("html_url") or "").strip()
        body = html_to_text(str(item.get("body") or ""))
        if not title or not url or len(body) < 50:
            continue
        posted = str(item.get("created_at") or "")[:10] or None
        if not _matches_period(posted, period):
            continue
        labels = [str(lbl.get("name") or "") for lbl in (item.get("labels") or []) if isinstance(lbl, dict)]
        company, job_loc = _extract_github_meta(title, labels)
        if not _matches_term(f"{title}\n{body}", term, title=title):
            continue
        if not _matches_location(job_loc, location, work_mode, accept_same_state=True):
            continue
        jobs.append(
            ExternalJob(
                title=title,
                company=company,
                location=job_loc,
                url=url,
                description=body,
                source="github",
                posted_at=posted,
            )
        )
        if len(jobs) >= limit:
            break
    return jobs


def search_github_br(
    client: httpx.Client, term: str, location: str, period: str, work_mode: WorkMode, limit: int
) -> list[ExternalJob]:
    headers = _github_headers()
    found: dict[str, ExternalJob] = {}
    errors = 0
    for idx, repo in enumerate(GITHUB_VAGAS_REPOS):
        if len(found) >= limit:
            break
        if idx:
            time.sleep(0.2)
        url = f"{GITHUB_API_URL.format(repo=repo)}?state=open&per_page=30&sort=updated"
        try:
            response = client.get(url, headers=headers, timeout=TIMEOUT_SECONDS, follow_redirects=True)
            if response.status_code == 403:
                errors += 1
                break
            response.raise_for_status()
            data = response.json()
        except (httpx.HTTPError, ValueError):
            errors += 1
            continue
        if not isinstance(data, list):
            continue
        for job in parse_github_issues(data, term, location, period, work_mode, limit - len(found)):
            found.setdefault(job.url, job)
    if not found and errors == len(GITHUB_VAGAS_REPOS):
        raise JobSourceError("Não foi possível consultar os repositórios de vagas no GitHub agora.")
    return list(found.values())[:limit]


# ---------- Arbeitnow (API JSON pública) ----------

ARBEITNOW_API = "https://www.arbeitnow.com/api/job-board-api"


def parse_arbeitnow_jobs(
    payload: dict[str, Any], term: str, period: str, work_mode: WorkMode, limit: int
) -> list[ExternalJob]:
    items = payload.get("data")
    if not isinstance(items, list):
        return []
    jobs: list[ExternalJob] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        is_remote = bool(item.get("remote"))
        if work_mode == "remoto" and not is_remote:
            continue
        if work_mode == "presencial" and is_remote:
            continue
        title = str(item.get("title") or "").strip()
        url = str(item.get("url") or "").strip()
        desc = html_to_text(str(item.get("description") or ""))
        if not title or not url or len(desc) < 50:
            continue
        posted: str | None = None
        ts = item.get("created_at")
        if isinstance(ts, (int, float)):
            posted = datetime.fromtimestamp(ts, tz=UTC).date().isoformat()
        elif isinstance(ts, str):
            posted = ts[:10]
        if not _matches_period(posted, period):
            continue
        tags = " ".join(str(t) for t in (item.get("tags") or []) if t)
        if not _matches_term(f"{title}\n{tags}\n{desc}", term, title=title):
            continue
        loc = "Remoto" if is_remote else (str(item.get("location") or "").strip() or None)
        jobs.append(
            ExternalJob(
                title=title,
                company=str(item.get("company_name") or "").strip() or None,
                location=loc,
                url=url,
                description=desc,
                source="arbeitnow",
                posted_at=posted,
            )
        )
        if len(jobs) >= limit:
            break
    return jobs


def search_arbeitnow(
    client: httpx.Client, term: str, location: str, period: str, work_mode: WorkMode, limit: int
) -> list[ExternalJob]:
    if work_mode == "presencial":
        return []
    found: dict[str, ExternalJob] = {}
    for page in (1, 2):
        if len(found) >= limit:
            break
        if page > 1:
            time.sleep(0.25)
        payload = _get(client, f"{ARBEITNOW_API}?page={page}").json()
        for job in parse_arbeitnow_jobs(payload, term, period, work_mode, limit * 2):
            found.setdefault(job.url, job)
    return _remote_only_source(list(found.values()), location, work_mode, limit)


# ---------- We Work Remotely (RSS público oficial) ----------

WWR_FEEDS: tuple[str, ...] = (
    "https://weworkremotely.com/categories/remote-programming-jobs.rss",
    "https://weworkremotely.com/categories/remote-full-stack-programming-jobs.rss",
)


def parse_wwr_rss(xml_text: str, term: str, period: str, limit: int) -> list[ExternalJob]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    jobs: list[ExternalJob] = []
    for item in root.findall(".//item"):
        raw_title = (item.findtext("title") or "").strip()
        url = (item.findtext("link") or "").strip()
        desc = html_to_text(item.findtext("description") or "")
        if not raw_title or not url or len(desc) < 50:
            continue
        company: str | None = None
        title = raw_title
        if ": " in raw_title:
            company, title = [part.strip() for part in raw_title.split(": ", 1)]
        posted: str | None = None
        pub = (item.findtext("pubDate") or "").strip()
        if pub:
            try:
                posted = parsedate_to_datetime(pub).date().isoformat()
            except (TypeError, ValueError):
                posted = None
        if not _matches_period(posted, period):
            continue
        if not _matches_term(f"{title}\n{desc}", term, title=title):
            continue
        region = (item.findtext("region") or "").strip()
        loc = f"Remoto ({region})" if region else "Remoto"
        jobs.append(
            ExternalJob(
                title=title,
                company=company,
                location=loc,
                url=url,
                description=desc,
                source="wwr",
                posted_at=posted,
            )
        )
        if len(jobs) >= limit:
            break
    return jobs


def search_wwr(
    client: httpx.Client, term: str, location: str, period: str, work_mode: WorkMode, limit: int
) -> list[ExternalJob]:
    if work_mode == "presencial":
        return []
    found: dict[str, ExternalJob] = {}
    for idx, feed_url in enumerate(WWR_FEEDS):
        if len(found) >= limit:
            break
        if idx:
            time.sleep(0.25)
        response = _get(client, feed_url)
        for job in parse_wwr_rss(response.text, term, period, limit * 2):
            found.setdefault(job.url, job)
    return _remote_only_source(list(found.values()), location, work_mode, limit)


_SEARCHERS = {
    "gupy": search_gupy,
    "vagas": search_vagas,
    "catho": search_catho,
    "programathor": search_programathor,
    "github": search_github_br,
    "remotive": search_remotive,
    "remoteok": search_remoteok,
    "arbeitnow": search_arbeitnow,
    "wwr": search_wwr,
}


class MultiSourceJobClient:
    """Consulta uma ou mais fontes abertas (Gupy, Vagas.com, Catho, ProgramaThor, Remotive, RemoteOK)."""

    def search_source(
        self,
        source: SearchSource,
        *,
        term: str,
        location: str,
        period: str = "7d",
        work_mode: WorkMode = "todos",
        limit: int = 10,
    ) -> list[ExternalJob]:
        fn = _SEARCHERS.get(source)
        if fn is None:
            raise JobSourceError(f"Fonte '{source}' não suportada.")
        with httpx.Client() as client:
            return fn(client, term, location, period, work_mode, limit)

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
    if "gupy.io" in lower:
        return "gupy"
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
    if "github.com" in lower:
        return "github"
    if "arbeitnow.com" in lower:
        return "arbeitnow"
    if "weworkremotely.com" in lower:
        return "wwr"
    return "url"
