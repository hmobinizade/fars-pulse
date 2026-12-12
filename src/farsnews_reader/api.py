from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .categories import list_categories
from .errors import FarsNewsError
from .tools import FarsNewsReader

READER = FarsNewsReader()
STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title="Fars News Reader",
    version=__version__,
    description=(
        "Read-only tools for the public Fars News Agency website (https://farsnews.ir). "
        "Persian text is preserved. Dates are ISO 8601 in Asia/Tehran. "
        "The client never signs in, posts, or hits robots.txt Disallow: /_hybrid/."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[],
    allow_methods=["GET", "HEAD", "OPTIONS"],
    allow_headers=["Accept", "Content-Type"],
)


def _refuse_cross_site_write(request: Request) -> None:
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    site = request.headers.get("sec-fetch-site")
    if site is not None and site not in {"same-origin", "none"}:
        raise HTTPException(status_code=403, detail="Cross-site state-changing requests are refused.")


@app.middleware("http")
async def csrf_and_errors(request: Request, call_next):
    try:
        _refuse_cross_site_write(request)
    except HTTPException as exc:
        return JSONResponse({"error": {"code": "invalid_input", "message": exc.detail}}, status_code=exc.status_code)
    return await call_next(request)


@app.exception_handler(FarsNewsError)
async def fars_error(_request: Request, exc: FarsNewsError) -> JSONResponse:
    return JSONResponse({"error": exc.to_model().model_dump()}, status_code=exc.status_code)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "farsnews_reader"}


@app.get("/v1/categories")
def categories() -> dict[str, Any]:
    return {"source_url": "https://farsnews.ir/showcase", "categories": [c.model_dump() for c in list_categories()]}


@app.get("/v1/tools/get_latest_news")
def get_latest_news(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=50),
) -> dict[str, Any]:
    return READER.get_latest_news(page=page, limit=limit).model_dump()


@app.get("/v1/tools/search_news")
def search_news(
    query: str = Query(..., min_length=1),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=50),
    category: str | None = Query(None, description="Optional navigation slug or Persian category name"),
) -> dict[str, Any]:
    return READER.search_news(query=query, page=page, limit=limit, category=category).model_dump()


@app.get("/v1/tools/get_section_news")
def get_section_news(
    category: str = Query(..., description="Navigation slug such as politics, Sports, world"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=50),
) -> dict[str, Any]:
    return READER.get_section_news(category=category, page=page, limit=limit).model_dump()


@app.get("/v1/tools/get_article")
def get_article(url: str = Query(..., description="Canonical farsnews.ir article URL")) -> dict[str, Any]:
    return READER.get_article(url).model_dump()


@app.get("/v1/tools/get_trending_topics")
def get_trending_topics() -> dict[str, Any]:
    return READER.get_trending_topics().model_dump()


@app.get("/v1/tools/get_news_by_date")
def get_news_by_date(
    date_from: str = Query(..., description="Inclusive start date YYYY-MM-DD (Asia/Tehran calendar day via sitemap lastmod)"),
    date_to: str | None = Query(None, description="Inclusive end date YYYY-MM-DD; defaults to date_from"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=50),
) -> dict[str, Any]:
    return READER.get_news_by_date(date_from=date_from, date_to=date_to, page=page, limit=limit).model_dump()


@app.get("/", response_class=HTMLResponse)
def explorer() -> str:
    index = STATIC_DIR / "index.html"
    return index.read_text(encoding="utf-8")


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def main() -> None:
    import os

    import uvicorn

    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "3847"))
    uvicorn.run("farsnews_reader.api:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
