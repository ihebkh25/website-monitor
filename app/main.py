from fastapi import FastAPI

from app.config import get_settings

settings = get_settings()

# api docs only in debug, no reason to publish them in prod
app = FastAPI(
    title="Website Monitor",
    docs_url="/docs" if settings.debug else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.debug else None,
)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    # for docker/k8s probes, keep it cheap (no db call)
    return {"status": "ok"}
