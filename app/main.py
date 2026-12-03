from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.checks.headers import make_client
from app.config import get_settings
from app.scan import scan

settings = get_settings()
# jinja escapes html by default, so user input can't inject tags
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # one shared client for the whole app, reuses connections
    async with make_client() as client:
        app.state.client = client
        yield


# api docs only in debug, no reason to publish them in prod
app = FastAPI(
    title="Website Monitor",
    lifespan=lifespan,
    docs_url="/docs" if settings.debug else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.debug else None,
)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    # for docker/k8s probes, keep it cheap (no db call)
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
async def index(request: Request, url: Annotated[str, Query(max_length=2048)] = ""):
    result = await scan(url, request.app.state.client) if url.strip() else None
    return templates.TemplateResponse(request, "index.html", {"url": url, "result": result})
