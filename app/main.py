from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.checks.headers import make_client
from app.config import get_settings
from app.db import engine, get_session
from app.models import Check, Website
from app.scan import scan

settings = get_settings()
# jinja escapes html by default, so user input can't inject tags
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
Session = Annotated[AsyncSession, Depends(get_session)]


@asynccontextmanager
async def lifespan(app: FastAPI):
    # one shared client for the whole app, reuses connections
    async with make_client() as client:
        app.state.client = client
        yield
    await engine.dispose()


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


async def render_index(request: Request, session: AsyncSession, error=None, status=200):
    sites = (await session.scalars(select(Website).order_by(Website.id))).all()
    # latest check of every site in one query instead of one query per site
    newest = select(func.max(Check.id)).group_by(Check.website_id)
    checks = await session.scalars(select(Check).where(Check.id.in_(newest)))
    latest = {c.website_id: c for c in checks}
    return templates.TemplateResponse(
        request,
        "index.html",
        {"sites": sites, "latest": latest, "error": error},
        status_code=status,
    )


async def save_check(session: AsyncSession, site: Website, result) -> RedirectResponse:
    session.add(Check.from_scan(site.id, result))
    await session.commit()
    # 303 so a browser refresh doesn't post the form again
    return RedirectResponse(f"/websites/{site.id}", status_code=303)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request, session: Session):
    return await render_index(request, session)


@app.post("/websites")
async def add_website(
    request: Request, session: Session, url: Annotated[str, Form(max_length=2048)]
):
    result = await scan(url, request.app.state.client)
    if result.error:  # rejected url is not saved
        return await render_index(request, session, error=result.error, status=400)

    site = await session.scalar(select(Website).where(Website.url == result.url))
    if site is None:
        site = Website(url=result.url)
        session.add(site)
        await session.flush()  # get site.id
    return await save_check(session, site, result)


async def get_site(session: AsyncSession, site_id: int) -> Website:
    site = await session.get(Website, site_id)
    if site is None:
        raise HTTPException(404)
    return site


@app.get("/websites/{site_id}", response_class=HTMLResponse)
async def website(request: Request, session: Session, site_id: int):
    site = await get_site(session, site_id)
    # newest first, capped so the page stays small
    checks = await session.scalars(
        select(Check).where(Check.website_id == site_id).order_by(Check.id.desc()).limit(50)
    )
    return templates.TemplateResponse(
        request, "website.html", {"site": site, "checks": checks.all()}
    )


@app.post("/websites/{site_id}/check")
async def check_again(request: Request, session: Session, site_id: int):
    site = await get_site(session, site_id)
    result = await scan(site.url, request.app.state.client)
    return await save_check(session, site, result)
