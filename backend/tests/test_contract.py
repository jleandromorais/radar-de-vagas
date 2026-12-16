"""Teste de contrato: garante que a refatoração Clean Architecture não altera nenhuma rota nem método da API."""
from app.main import app

EXPECTED_ROUTES: dict[str, set[str]] = {
    "/health": {"get"},
    "/auth/check": {"get"},
    "/resumes": {"get", "post"},
    "/resumes/text": {"post"},
    "/resumes/{resume_id}": {"get", "delete"},
    "/jobs": {"get"},
    "/jobs/manual": {"post"},
    "/jobs/import-url": {"post"},
    "/jobs/search": {"post"},
    "/jobs/reanalyze-all": {"post"},
    "/jobs/{job_id}": {"get", "delete"},
    "/jobs/{job_id}/favorite": {"post"},
    "/jobs/{job_id}/analyze": {"post"},
    "/jobs/{job_id}/ai-review": {"post"},
    "/jobs/{job_id}/tailored-pdf": {"post"},
    "/jobs/{job_id}/dismiss": {"post"},
    "/applications": {"get", "post"},
    "/applications/{application_id}": {"get", "patch", "delete"},
    "/dashboard": {"get"},
    "/linkedin/status": {"get"},
    "/linkedin/connect": {"post"},
    "/linkedin/session": {"delete"},
    "/skills": {"get", "post"},
    "/skills/categories": {"get"},
    "/skills/suggestions": {"get"},
    "/skills/discover-ai": {"post"},
    "/skills/dismiss": {"post"},
    "/skills/{skill_id}": {"patch", "delete"},
    "/searches": {"get", "post"},
    "/searches/run-all": {"post"},
    "/searches/{search_id}": {"delete"},
    "/searches/{search_id}/run": {"post"},
}


def test_openapi_routes_contract():
    schema = app.openapi()
    actual = {path: set(methods.keys()) for path, methods in schema["paths"].items()}
    assert actual == EXPECTED_ROUTES
