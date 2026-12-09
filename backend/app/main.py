import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

load_dotenv(override=True)

from app.database import init_db  # noqa: E402
from app.routers import applications, dashboard, jobs, linkedin, resumes, searches, skills  # noqa: E402


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Automação Currículo",
    description="Busca de vagas, ATS próprio, compatibilidade currículo x vaga e controle de candidaturas.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

app.include_router(resumes.router)
app.include_router(jobs.router)
app.include_router(applications.router)
app.include_router(dashboard.router)
app.include_router(linkedin.router)
app.include_router(skills.router)
app.include_router(searches.router)


@app.get("/health", tags=["Sistema"])
def health():
    return {"status": "ok"}
