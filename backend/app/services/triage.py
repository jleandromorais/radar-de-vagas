"""Triagem das vagas que chegam de uma busca: descartadas, repetidas entre portais e palavras excluídas."""
import re
import unicodedata

from sqlmodel import Session, select

from app.models import DismissedJob, Job


def _normalize(value: str | None) -> str:
    ascii_text = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode("ascii")
    joined = re.sub(r"[.'’]", "", ascii_text.lower())  # "S.A." -> "sa", "Node.js" -> "nodejs"
    return re.sub(r"[^a-z0-9]+", " ", joined).strip()


def job_key(title: str, company: str | None) -> str:
    """Mesma vaga publicada em portais diferentes tem o mesmo cargo + empresa.

    Sem empresa a chave fica vazia: "Desenvolvedor Python" sozinho é genérico demais para comparar.
    """
    company_norm = _normalize(company)
    return f"{_normalize(title)}|{company_norm}" if company_norm else ""


def clean_terms(terms: list[str]) -> list[str]:
    """Aceita ["java", "php"] ou ["java, php"]; descarta vazios e repetidos."""
    parts = (part for term in terms for part in term.split(","))
    return list(dict.fromkeys(_normalize(part) for part in parts if _normalize(part)))


def title_excluded(title: str, exclude: list[str]) -> bool:
    words = f" {_normalize(title)} "
    return any(f" {term} " in words for term in clean_terms(exclude))


class Triage:
    """Decide, vaga a vaga, se ela entra no resultado da busca."""

    def __init__(self, session: Session, exclude: list[str]):
        dismissed = session.exec(select(DismissedJob)).all()
        self.dismissed_urls = {d.url for d in dismissed if d.url}
        self.dismissed_keys = {d.key for d in dismissed if d.key}
        self.saved_by_key = {key: j for j in session.exec(select(Job)) if (key := job_key(j.title, j.company))}
        self.exclude = clean_terms(exclude)
        self.seen: set[str] = set()
        self.skipped = 0

    def accept(self, title: str, company: str | None, url: str | None) -> bool:
        key = job_key(title, company)
        rejected = (
            (url and url in self.dismissed_urls)
            or (key and (key in self.dismissed_keys or key in self.seen))
            or title_excluded(title, self.exclude)
        )
        if rejected:
            self.skipped += 1
            return False
        if key:
            self.seen.add(key)
        return True

    def saved_twin(self, title: str, company: str | None) -> Job | None:
        """Vaga já salva com o mesmo cargo + empresa (veio de outro portal)."""
        key = job_key(title, company)
        return self.saved_by_key.get(key) if key else None


def dismiss(session: Session, job: Job) -> None:
    """Guarda a vaga como descartada; quem chama apaga a vaga."""
    key = job_key(job.title, job.company)
    if not key and not job.url:
        return  # vaga colada à mão, sem empresa nem link: não há como reconhecê-la depois
    same = DismissedJob.key == key if key else DismissedJob.url == job.url
    if not session.exec(select(DismissedJob).where(same)).first():
        session.add(DismissedJob(url=job.url, key=key, title=job.title, company=job.company))
