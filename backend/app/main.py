from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.access import install_access_guard
from app.api.error_handlers import register_error_handlers
from app.api.routes import applications, dashboard, jobs, linkedin, resumes, searches, skills
from app.core.config import settings
from app.core.database import init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    application = FastAPI(
        title="Automação Currículo",
        description="Busca de vagas, ATS próprio, compatibilidade currículo x vaga e controle de candidaturas.",
        version="0.1.0",
        lifespan=lifespan,
    )

    install_access_guard(application)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.frontend_origins,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition"],
    )

    register_error_handlers(application)

    application.include_router(resumes.router)
    application.include_router(jobs.router)
    application.include_router(applications.router)
    application.include_router(dashboard.router)
    application.include_router(linkedin.router)
    application.include_router(skills.router)
    application.include_router(searches.router)

    @application.get("/health", tags=["Sistema"])
    def health():
        return {"status": "ok"}

    return application


app = create_app()
