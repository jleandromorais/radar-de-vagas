"""Números do painel: quantos currículos enviei, para onde, com qual versão e com que resultado."""
from collections import Counter
from datetime import date, timedelta

from sqlmodel import Session, select

from app.domain.application_status import APPLICATION_STATUSES, INTERVIEW_STATUSES, RESPONDED_STATUSES
from app.models import Analysis, Application, Job, Resume
from app.repositories import applied_job_ids, job_list_item, resume_names
from app.schemas import CountItem, DashboardData, MissingSkill, ResumeUsage

RESPONDED = RESPONDED_STATUSES
INTERVIEWED = INTERVIEW_STATUSES
MONTHS_SHOWN = 6
TOP_SKILLS = 8
TOP_JOBS = 5
NO_RESUME = "Sem currículo informado"


def percent(part: int, total: int) -> float:
    return round(100 * part / total, 1) if total else 0.0


def last_months(today: date, count: int = MONTHS_SHOWN) -> list[str]:
    """Os últimos `count` meses no formato AAAA-MM, do mais antigo para o atual."""
    year, month = today.year, today.month
    months = []
    for _ in range(count):
        months.append(f"{year}-{month:02d}")
        year, month = (year - 1, 12) if month == 1 else (year, month - 1)
    return months[::-1]


def count_by_status(applications: list[Application]) -> list[CountItem]:
    counter = Counter(a.status for a in applications)
    return [CountItem(key=status, count=counter[status]) for status in APPLICATION_STATUSES]


def count_by_month(applications: list[Application], today: date) -> list[CountItem]:
    counter = Counter(a.applied_at.strftime("%Y-%m") for a in applications)
    return [CountItem(key=month, count=counter[month]) for month in last_months(today)]


def count_by_channel(applications: list[Application]) -> list[CountItem]:
    counter = Counter(a.channel for a in applications)
    return [CountItem(key=channel, count=count) for channel, count in counter.most_common()]


def usage_by_resume(applications: list[Application], names: dict[int, str]) -> list[ResumeUsage]:
    sent: Counter[int | None] = Counter()
    interviews: Counter[int | None] = Counter()
    for a in applications:
        sent[a.resume_id] += 1
        interviews[a.resume_id] += a.status in INTERVIEWED
    return [
        ResumeUsage(
            resume_id=resume_id,
            name=names.get(resume_id, NO_RESUME),
            sent=count,
            interviews=interviews[resume_id],
        )
        for resume_id, count in sent.most_common()
    ]


def most_missing_skills(jobs: list[Job], analyses: list[Analysis]) -> list[MissingSkill]:
    """Habilidades que mais faltam no melhor currículo de cada vaga salva — o que vale estudar ou destacar."""
    best_pairs = {(j.id, j.best_resume_id) for j in jobs if j.best_resume_id}
    counter: Counter[tuple[str, str]] = Counter()
    for analysis in analyses:
        if (analysis.job_id, analysis.resume_id) in best_pairs:
            for skill in analysis.details.get("skills", {}).get("missing", []):
                counter[(skill["name"], skill["category"])] += 1
    return [
        MissingSkill(name=name, category=category, jobs=count)
        for (name, category), count in counter.most_common(TOP_SKILLS)
    ]


def build_dashboard(session: Session, today: date | None = None) -> DashboardData:
    today = today or date.today()
    applications = list(session.exec(select(Application)))
    jobs = list(session.exec(select(Job)))
    analyses = list(session.exec(select(Analysis)))
    names = resume_names(session)
    applied = applied_job_ids(session)

    total = len(applications)
    statuses = Counter(a.status for a in applications)
    scores = [a.score for a in applications if a.score is not None]
    week_ago = today - timedelta(days=7)
    unapplied = sorted(
        (j for j in jobs if j.id not in applied and j.best_score is not None),
        key=lambda j: -j.best_score,
    )

    return DashboardData(
        total_resumes=len(session.exec(select(Resume.id)).all()),
        total_jobs=len(jobs),
        total_applications=total,
        sent_last_7_days=sum(a.applied_at > week_ago for a in applications),
        average_score=round(sum(scores) / len(scores), 1) if scores else None,
        response_rate=percent(sum(statuses[s] for s in RESPONDED), total),
        interview_rate=percent(sum(statuses[s] for s in INTERVIEWED), total),
        by_status=count_by_status(applications),
        by_month=count_by_month(applications, today),
        by_channel=count_by_channel(applications),
        by_resume=usage_by_resume(applications, names),
        top_missing_skills=most_missing_skills(jobs, analyses),
        best_unapplied_jobs=[job_list_item(j, names, applied) for j in unapplied[:TOP_JOBS]],
    )
