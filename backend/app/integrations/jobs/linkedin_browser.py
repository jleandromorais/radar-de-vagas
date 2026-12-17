"""Busca no LinkedIn com a conta do usuário, usando o Chrome instalado no computador (Playwright).

- O próprio usuário faz o login num Chrome comum (aceita "Continuar com o Google"): o sistema nunca
  vê nem guarda a senha. Só as buscas usam o Chrome controlado pelo Playwright.
- A sessão fica salva em data/linkedin_profile (fora do git) e é reaproveitada nas buscas.
- Para proteger a conta: poucas vagas por busca, pausa aleatória entre páginas e janela visível
  (a navegação é a mesma de uma pessoa usando o site).
"""
from __future__ import annotations

import asyncio
import os
import random
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
from collections.abc import Awaitable, Callable
from contextlib import closing, suppress
from pathlib import Path
from typing import Literal, TypeVar
from urllib.parse import urlencode

from bs4 import BeautifulSoup

from app.core.config import DATA_DIR
from app.integrations.jobs.linkedin import LinkedInError, LinkedInJob, canonical_url, job_id_from_url, search_params

PROFILE_DIR = DATA_DIR / "linkedin_profile"
CONNECTED_MARK = PROFILE_DIR / ".connected"
LOGIN_URL = "https://www.linkedin.com/login"
SEARCH_URL = "https://www.linkedin.com/jobs/search/"
SESSION_COOKIE = "li_at"
LOGIN_PATHS = ("/login", "/authwall", "/checkpoint", "/uas/")

CHROME_PATHS = (
    Path(os.getenv("PROGRAMFILES", r"C:\Program Files")) / "Google/Chrome/Application/chrome.exe",
    Path(os.getenv("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Google/Chrome/Application/chrome.exe",
    Path(os.getenv("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
)
COOKIE_DBS = ("Default/Network/Cookies", "Default/Cookies")

DESCRIPTION_HEADINGS = {"Sobre a vaga", "About the job"}
MIN_DESCRIPTION_CHARS = 100
SEE_MORE = {"…", "...", "mais", "exibir mais", "ver mais", "see more", "more"}
DESCRIPTION_READY = (
    "#job-details, .jobs-description__content, h2:has-text('Sobre a vaga'), h2:has-text('About the job')"
)
EXPAND_BUTTON = "[data-testid='expandable-text-button']"

MAX_RESULTS = 30
LOGIN_TIMEOUT_SECONDS = 600
QUICK_EXIT_SECONDS = 3
PAGE_TIMEOUT_MS = 60_000
PAUSE_RANGE_SECONDS = (2.5, 5.0)
SCROLL_ROUNDS = 14

# "indisponivel": sem Chrome nesta máquina (ex.: API na nuvem); a busca usa só as páginas públicas.
Status = Literal["desconectado", "conectando", "conectado", "indisponivel"]

# Rola a lista de vagas (o LinkedIn carrega os cartões aos poucos)
SCROLL_JOB_LIST_JS = """
() => {
  const link = document.querySelector('a[href*="/jobs/view/"]');
  let box = link && link.parentElement;
  while (box && box.scrollHeight <= box.clientHeight + 10) box = box.parentElement;
  (box || document.scrollingElement).scrollBy(0, 900);
}
"""


class LinkedInLoginRequired(LinkedInError):
    """A conta do LinkedIn não está conectada ou a sessão expirou."""


# ---------- leitura do HTML (páginas de quem está logado) ----------

JOB_ID_IN_PAGE = re.compile(
    r"job-card-component-ref-(\d{6,})"   # layout novo (/jobs/search-results/)
    r"|data-(?:occludable-)?job-id=\"(\d{6,})\""  # layout antigo
    r"|/jobs/view/(\d{6,})"
)


def parse_job_ids(html: str) -> list[str]:
    """IDs das vagas na página de busca, na ordem em que aparecem, sem repetir."""
    ids: list[str] = []
    for match in JOB_ID_IN_PAGE.finditer(html):
        job_id = next(group for group in match.groups() if group)
        if job_id not in ids:
            ids.append(job_id)
    return ids


def _first_text(soup: BeautifulSoup, *selectors: str) -> str | None:
    for selector in selectors:
        if (node := soup.select_one(selector)) and (text := node.get_text(" ", strip=True)):
            return text
    return None


def _description(soup: BeautifulSoup) -> str:
    node = soup.select_one("#job-details, .jobs-description__content, .jobs-box__html-content")
    if node is not None:
        return node.get_text("\n", strip=True)

    # Layout novo (classes embaralhadas): sobe a partir do título "Sobre a vaga" até achar o texto
    heading = soup.find(lambda tag: tag.name in {"h2", "h3"} and tag.get_text(strip=True) in DESCRIPTION_HEADINGS)
    node = heading.parent if heading else None
    while node is not None and len(node.get_text(strip=True)) < MIN_DESCRIPTION_CHARS:
        node = node.parent
    if node is None:
        return ""
    lines = node.get_text("\n", strip=True).split("\n")
    if lines and lines[0] in DESCRIPTION_HEADINGS:
        lines = lines[1:]
    while lines and lines[-1].lower() in SEE_MORE:
        lines.pop()
    return "\n".join(lines)


def parse_logged_posting(html: str, job_id: str) -> LinkedInJob:
    """Lê a página /jobs/view/{id} como ela aparece para quem está logado."""
    soup = BeautifulSoup(html, "html.parser")
    page_title = soup.title.get_text(strip=True) if soup.title else ""
    title_parts = [part.strip() for part in page_title.split("|")]  # "Cargo | Empresa | LinkedIn"

    title = _first_text(soup, ".job-details-jobs-unified-top-card__job-title", "h1") or title_parts[0]
    description = _description(soup)
    if not title or not description:
        raise LinkedInError("A página da vaga veio sem título ou descrição (vaga encerrada ou HTML mudou).")

    company = _first_text(soup, ".job-details-jobs-unified-top-card__company-name")
    if not company and len(title_parts) >= 3:
        company = title_parts[1]
    return LinkedInJob(
        job_id=job_id,
        title=title,
        company=company,
        location=_first_text(
            soup,
            ".job-details-jobs-unified-top-card__tertiary-description-container span",
            ".job-details-jobs-unified-top-card__primary-description-container span",
        ),
        description=description,
    )


def search_url(term: str, location: str, period: str, work_mode: str = "todos") -> str:
    return f"{SEARCH_URL}?{urlencode(search_params(term, location, period, work_mode))}"


# ---------- navegador ----------

def find_chrome() -> str:
    """Caminho do Chrome instalado (ou o informado em CHROME_PATH)."""
    candidates = [Path(p) for p in [os.getenv("CHROME_PATH")] if p] + list(CHROME_PATHS)
    for path in candidates:
        if path.is_file():
            return str(path)
    raise LinkedInError("Não encontrei o Google Chrome. Instale o Chrome ou informe o caminho em CHROME_PATH no .env.")


def chrome_available() -> bool:
    try:
        find_chrome()
    except LinkedInError:
        return False
    return True


def has_session_cookie(profile_dir: Path) -> bool:
    """O Chrome guarda os nomes dos cookies em claro (só o valor é criptografado)."""
    for relative in COOKIE_DBS:
        db = profile_dir / relative
        if not db.is_file():
            continue
        with closing(sqlite3.connect(f"{db.as_uri()}?mode=ro&immutable=1", uri=True)) as conn:
            found = conn.execute(
                "SELECT 1 FROM cookies WHERE name = ? AND host_key LIKE '%linkedin.com' LIMIT 1", (SESSION_COOKIE,)
            ).fetchone()
        if found:
            return True
    return False


_T = TypeVar("_T")


def _run(work: Callable[[], Awaitable[_T]]) -> _T:  # noqa: UP047
    """Roda o Playwright num loop próprio (no Windows precisa do Proactor para abrir o Chrome)."""
    factory = asyncio.ProactorEventLoop if sys.platform == "win32" else asyncio.new_event_loop
    with asyncio.Runner(loop_factory=factory) as runner:
        return runner.run(work())


def _headless() -> bool:
    return os.getenv("LINKEDIN_HEADLESS", "false").lower() in {"1", "true", "sim"}


async def _open_browser(playwright, headless: bool):
    try:
        return await playwright.chromium.launch_persistent_context(
            str(PROFILE_DIR), channel="chrome", headless=headless, viewport=None
        )
    except Exception as exc:  # Chrome não instalado ou perfil em uso
        raise LinkedInError(f"Não consegui abrir o Chrome para o LinkedIn: {exc}") from exc


def _is_login_page(url: str) -> bool:
    return any(path in url for path in LOGIN_PATHS)


async def _pause() -> None:
    await asyncio.sleep(random.uniform(*PAUSE_RANGE_SECONDS))


class LinkedInSession:
    """Guarda o estado da conexão. Só um navegador por vez usa o perfil salvo."""

    def __init__(self, profile_dir: Path = PROFILE_DIR):
        self.profile_dir = profile_dir
        self._lock = threading.Lock()
        self._connecting = False
        self.last_error: str | None = None

    @property
    def status(self) -> Status:
        if self._connecting:
            return "conectando"
        if not chrome_available():
            return "indisponivel"
        return "conectado" if CONNECTED_MARK.exists() else "desconectado"

    # --- login ---

    def start_login(self) -> None:
        """Abre o Chrome na tela de login e espera o usuário entrar (em segundo plano)."""
        if self._connecting:
            return
        if not chrome_available():
            raise LinkedInError(
                "Conectar o LinkedIn só funciona com o JobPilot rodando no seu computador, que tem o Chrome. "
                "Aqui a busca usa as páginas públicas do LinkedIn."
            )
        self._connecting = True
        self.last_error = None
        threading.Thread(target=self._login_worker, daemon=True).start()

    def _login_worker(self) -> None:
        try:
            with self._lock:
                self._login()
        except Exception as exc:
            self.last_error = str(exc)
        finally:
            self._connecting = False

    def _login(self) -> None:
        """Chrome comum (sem automação), para o "Continuar com o Google" funcionar.

        O usuário entra e fecha a janela; depois o sistema confere se o login ficou salvo.
        """
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        CONNECTED_MARK.unlink(missing_ok=True)
        popen_kwargs: dict = {}
        if sys.platform == "win32":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = 1  # SW_SHOWNORMAL
            popen_kwargs["startupinfo"] = startupinfo
        chrome = subprocess.Popen(
            [
                find_chrome(), f"--user-data-dir={self.profile_dir}", "--no-first-run",
                "--no-default-browser-check", "--disable-background-mode", "--new-window", LOGIN_URL,
            ],
            **popen_kwargs,
        )
        started = time.monotonic()
        try:
            chrome.wait(timeout=LOGIN_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            chrome.terminate()
            raise LinkedInLoginRequired("O login não foi concluído em 10 minutos. Tente de novo.") from None

        if time.monotonic() - started < QUICK_EXIT_SECONDS:
            raise LinkedInError("Já existe uma janela de login do sistema aberta. Feche-a e clique em Conectar.")
        if not has_session_cookie(self.profile_dir):
            raise LinkedInLoginRequired("Não encontrei o login do LinkedIn. Entre na conta e só depois feche a janela.")
        CONNECTED_MARK.touch()

    def disconnect(self) -> None:
        """Apaga a sessão salva (o usuário precisará entrar de novo)."""
        with self._lock:
            shutil.rmtree(self.profile_dir, ignore_errors=True)

    def _expired(self) -> LinkedInLoginRequired:
        CONNECTED_MARK.unlink(missing_ok=True)
        return LinkedInLoginRequired("A sessão do LinkedIn expirou. Clique em “Conectar LinkedIn” e entre de novo.")

    # --- busca ---

    def run(self, work: Callable[..., Awaitable]):
        """Abre o navegador logado, executa `work(page)` e fecha."""
        if self.status != "conectado":
            raise LinkedInLoginRequired("Conecte sua conta do LinkedIn antes de buscar (botão “Conectar LinkedIn”).")
        if not self._lock.acquire(blocking=False):
            raise LinkedInError("Já existe uma busca no LinkedIn em andamento. Espere ela terminar.")
        try:
            return _run(lambda: self._with_page(work))
        finally:
            self._lock.release()

    async def _with_page(self, work):
        from playwright.async_api import Error as PlaywrightError
        from playwright.async_api import async_playwright

        async with async_playwright() as playwright:
            browser = await _open_browser(playwright, headless=_headless())
            try:
                page = browser.pages[0] if browser.pages else await browser.new_page()
                page.set_default_timeout(PAGE_TIMEOUT_MS)
                try:
                    return await work(page)
                except LinkedInError:
                    raise
                except PlaywrightError as exc:
                    raise LinkedInError(f"A navegação no LinkedIn foi interrompida: {exc}") from exc
            finally:
                with suppress(Exception):
                    await browser.close()

    async def goto(self, page, url: str) -> None:
        from playwright.async_api import Error as PlaywrightError
        from playwright.async_api import TimeoutError as PlaywrightTimeoutError

        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT_MS)
        except PlaywrightTimeoutError:
            # O LinkedIn às vezes demora para disparar domcontentloaded mesmo com a página já carregada
            if page.url in {"", "about:blank"}:
                raise LinkedInError(
                    "O LinkedIn demorou demais para responder (tempo esgotado). Tente de novo em alguns instantes."
                ) from None
        except PlaywrightError as exc:
            raise LinkedInError(f"Erro ao abrir a página do LinkedIn: {exc}") from exc
        if _is_login_page(page.url):
            raise self._expired()


session = LinkedInSession()


class LinkedInBrowserClient:
    """Mesma interface do LinkedInClient (search / fetch_job), mas navegando logado."""

    def __init__(self, linkedin_session: LinkedInSession = session):
        self.session = linkedin_session

    def fetch_job(self, url_or_id: str) -> LinkedInJob:
        job_id = job_id_from_url(url_or_id)
        return self.session.run(lambda page: self._read_job(page, job_id))

    def search(
        self, term: str, location: str = "", period: str = "7d", work_mode: str = "todos", limit: int = 10
    ) -> list[LinkedInJob]:
        limit = max(1, min(limit, MAX_RESULTS))
        return self.session.run(lambda page: self._search(page, search_url(term, location, period, work_mode), limit))

    async def _read_job(self, page, job_id: str) -> LinkedInJob:
        await self.session.goto(page, canonical_url(job_id) + "/")
        with suppress(Exception):  # segue com o que carregou; o parser tem alternativas
            await page.wait_for_selector(DESCRIPTION_READY, timeout=15_000)
        with suppress(Exception):  # abre o "exibir mais" da descrição, se houver
            await page.click(EXPAND_BUTTON, timeout=2_000)
            await asyncio.sleep(0.5)
        return parse_logged_posting(await page.content(), job_id)

    async def _search(self, page, url: str, limit: int) -> list[LinkedInJob]:
        await self.session.goto(page, url)
        ids = await self._collect_ids(page, limit)
        jobs: list[LinkedInJob] = []
        for job_id in ids:
            await _pause()
            try:
                jobs.append(await self._read_job(page, job_id))
            except LinkedInLoginRequired:
                raise
            except LinkedInError:
                continue
        return jobs

    async def _collect_ids(self, page, limit: int) -> list[str]:
        ids: list[str] = []
        for _ in range(SCROLL_ROUNDS):
            await asyncio.sleep(random.uniform(1.0, 2.0))
            ids = parse_job_ids(await page.content())
            if len(ids) >= limit:
                break
            await page.evaluate(SCROLL_JOB_LIST_JS)
        return ids[:limit]
