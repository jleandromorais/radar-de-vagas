"""Busca e leitura de vagas nas páginas públicas do LinkedIn (jobs-guest), sem login.

Cuidados: poucas vagas por busca, pausa entre pedidos e parada imediata se o LinkedIn
responder 429 (muitas requisições). O HTML pode mudar sem aviso; por isso cada campo
tem mais de um seletor.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass

import requests
from bs4 import BeautifulSoup, Tag

GUEST_API = "https://www.linkedin.com/jobs-guest/jobs/api"
SEARCH_URL = f"{GUEST_API}/seeMoreJobPostings/search"
POSTING_URL = f"{GUEST_API}/jobPosting/{{job_id}}"
PUBLIC_VIEW_URL = "https://www.linkedin.com/jobs/view/{job_id}"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    ),
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
}
PAGE_SIZE = 10          # o LinkedIn devolve 10 cartões por página
MAX_RESULTS = 50
PAUSE_SECONDS = 1.5
TIMEOUT_SECONDS = 15
PERIODS = {"24h": "r86400", "7d": "r604800", "30d": "r2592000"}
WORK_MODE_FILTERS = {"presencial": "1,3", "remoto": "2"}  # f_WT: 1 presencial, 2 remoto, 3 híbrido

JOB_ID_PATTERNS = (
    r"currentJobId=(\d+)",
    r"/jobs/view/(?:[^/?#]*-)?(\d+)",
    r"jobPosting[:/](\d+)",
)


class LinkedInError(Exception):
    """Falha ao falar com o LinkedIn (rede, página fora do ar, HTML inesperado)."""


class LinkedInBlocked(LinkedInError):
    """O LinkedIn limitou os pedidos (HTTP 429)."""


@dataclass
class LinkedInJob:
    job_id: str
    title: str
    company: str | None = None
    location: str | None = None
    posted_at: str | None = None
    description: str = ""

    @property
    def url(self) -> str:
        return canonical_url(self.job_id)


# ---------- URLs ----------

def canonical_url(job_id: str) -> str:
    return PUBLIC_VIEW_URL.format(job_id=job_id)


def job_id_from_url(url: str) -> str:
    """Aceita links como /jobs/view/123, /jobs/view/analista-de-bi-123 e ?currentJobId=123."""
    url = url.strip()
    if url.isdigit():
        return url
    for pattern in JOB_ID_PATTERNS:
        if match := re.search(pattern, url):
            return match.group(1)
    raise ValueError("Não reconheci o link. Use o endereço da vaga, ex.: https://www.linkedin.com/jobs/view/1234567890")


# ---------- leitura do HTML ----------

def _first_text(root: Tag, *selectors: str) -> str | None:
    for selector in selectors:
        if (node := root.select_one(selector)) and (text := node.get_text(" ", strip=True)):
            return text
    return None


def parse_search(html: str) -> list[LinkedInJob]:
    soup = BeautifulSoup(html, "html.parser")
    jobs = []
    for card in soup.select("div.base-search-card, div.job-search-card"):
        urn = card.get("data-entity-urn", "")
        link = card.select_one("a.base-card__full-link")
        source = urn or (link.get("href", "") if link else "")
        try:
            job_id = job_id_from_url(source)
        except ValueError:
            continue
        title = _first_text(card, "h3.base-search-card__title", "h3")
        if not title:
            continue
        posted = card.select_one("time")
        jobs.append(LinkedInJob(
            job_id=job_id,
            title=title,
            company=_first_text(card, "h4.base-search-card__subtitle", "h4"),
            location=_first_text(card, "span.job-search-card__location"),
            posted_at=posted.get("datetime") if posted else None,
        ))
    return jobs


def parse_posting(html: str, job_id: str) -> LinkedInJob:
    soup = BeautifulSoup(html, "html.parser")
    description_node = soup.select_one("div.show-more-less-html__markup, div.description__text")
    description = description_node.get_text("\n", strip=True) if description_node else ""
    title = _first_text(soup, "h2.top-card-layout__title", "h1.top-card-layout__title", "h1")
    if not title or not description:
        raise LinkedInError("A página da vaga veio sem título ou descrição (vaga encerrada ou HTML mudou).")
    return LinkedInJob(
        job_id=job_id,
        title=title,
        company=_first_text(soup, "a.topcard__org-name-link", "span.topcard__flavor"),
        location=_first_text(soup, "span.topcard__flavor--bullet"),
        posted_at=_first_text(soup, "span.posted-time-ago__text"),
        description=description,
    )


# ---------- rede ----------

def search_params(term: str, location: str, period: str, work_mode: str = "todos") -> dict[str, str]:
    """Parâmetros de busca do LinkedIn (palavra-chave, local, período e modalidade)."""
    params = {"keywords": term, "location": location or "Brasil", "f_TPR": PERIODS.get(period, PERIODS["7d"])}
    if work_mode in WORK_MODE_FILTERS:
        params["f_WT"] = WORK_MODE_FILTERS[work_mode]
    return params

class LinkedInClient:
    def __init__(self, http: requests.Session | None = None, pause: float = PAUSE_SECONDS):
        self.http = http or requests.Session()
        self.pause = pause

    def _get(self, url: str, params: dict | None = None) -> str:
        try:
            response = self.http.get(url, params=params, headers=HEADERS, timeout=TIMEOUT_SECONDS)
        except requests.RequestException as exc:
            raise LinkedInError(f"Não consegui acessar o LinkedIn: {exc}") from exc
        if response.status_code == 429:
            raise LinkedInBlocked(
                "O LinkedIn limitou os pedidos desta rede (erro 429). Espere alguns minutos "
                "ou importe a vaga colando a descrição."
            )
        if response.status_code == 404:
            raise LinkedInError("Vaga não encontrada no LinkedIn (pode ter sido encerrada).")
        if not response.ok:
            raise LinkedInError(f"O LinkedIn respondeu com erro {response.status_code}.")
        return response.text

    def fetch_job(self, url_or_id: str) -> LinkedInJob:
        """Lê uma vaga. Tenta a API pública e, se falhar, a página pública da vaga."""
        job_id = job_id_from_url(url_or_id)
        try:
            return parse_posting(self._get(POSTING_URL.format(job_id=job_id)), job_id)
        except LinkedInBlocked:
            raise
        except LinkedInError:
            return parse_posting(self._get(canonical_url(job_id)), job_id)

    def search(
        self,
        term: str,
        location: str = "",
        period: str = "7d",
        work_mode: str = "todos",
        limit: int = 15,
    ) -> list[LinkedInJob]:
        """Busca vagas e já traz a descrição de cada uma."""
        limit = max(1, min(limit, MAX_RESULTS))
        cards = self._search_cards(term, location, period, work_mode, limit)
        if not cards:
            return []

        jobs: list[LinkedInJob] = []
        for card in cards:
            time.sleep(self.pause)
            try:
                full = self.fetch_job(card.job_id)
            except LinkedInBlocked:
                if jobs:
                    break  # devolve o que já conseguiu
                raise
            except LinkedInError:
                continue
            full.company = full.company or card.company
            full.location = full.location or card.location
            full.posted_at = card.posted_at or full.posted_at
            jobs.append(full)
        return jobs

    def _search_cards(self, term: str, location: str, period: str, work_mode: str, limit: int) -> list[LinkedInJob]:
        params = search_params(term, location, period, work_mode)

        cards: dict[str, LinkedInJob] = {}
        for start in range(0, limit, PAGE_SIZE):
            if start:
                time.sleep(self.pause)
            page = parse_search(self._get(SEARCH_URL, {**params, "start": start}))
            if not page:
                break
            for card in page:
                cards.setdefault(card.job_id, card)
            if len(cards) >= limit:
                break
        return list(cards.values())[:limit]
