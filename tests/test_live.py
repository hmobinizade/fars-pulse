"""Live tests against https://farsnews.ir. Keep request volume low."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from farsnews_reader.errors import FarsNewsError
from farsnews_reader.tools import FarsNewsReader

SAMPLES = Path(__file__).resolve().parents[1] / "samples"
SAMPLES.mkdir(exist_ok=True)


@pytest.fixture(scope="module")
def reader() -> FarsNewsReader:
    return FarsNewsReader()


def _dump(name: str, payload) -> None:
    path = SAMPLES / f"{name}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def test_latest_news(reader: FarsNewsReader) -> None:
    result = reader.get_latest_news(page=1, limit=5)
    assert result.articles
    assert all(a.url.startswith("https://farsnews.ir/") for a in result.articles)
    assert result.pagination.returned == len(result.articles)
    page2 = reader.get_latest_news(page=2, limit=5)
    urls1 = {a.url for a in result.articles}
    urls2 = {a.url for a in page2.articles}
    assert urls1.isdisjoint(urls2) or page2.pagination.returned == 0
    _dump("get_latest_news", result.model_dump())


def test_trending(reader: FarsNewsReader) -> None:
    result = reader.get_trending_topics()
    assert result.topics
    assert all(t.word for t in result.topics)
    _dump("get_trending_topics", result.model_dump())


def test_article(reader: FarsNewsReader) -> None:
    latest = reader.get_latest_news(page=1, limit=8)
    url = next(
        (a.url for a in latest.articles if a.category and "ورزش" in a.category),
        latest.articles[-1].url,
    )
    article = reader.get_article(url)
    assert article.url.startswith("https://farsnews.ir/")
    assert article.title
    assert article.body and len(article.body) >= 350
    assert "body" not in article.missing_fields
    assert len([p for p in article.body.split("\n\n") if len(p.strip()) > 25]) >= 2
    assert article.summary and article.body.strip() != article.summary.strip()
    _dump("get_article", article.model_dump())



def test_section_politics(reader: FarsNewsReader) -> None:
    result = reader.get_section_news("politics", page=1, limit=5)
    assert result.category.slug == "politics"
    _dump("get_section_news", result.model_dump())


def test_news_by_date(reader: FarsNewsReader) -> None:
    result = reader.get_news_by_date("2026-12-12", "2026-12-12", page=1, limit=5)
    assert result.articles
    assert all(a.url.startswith("https://farsnews.ir/") for a in result.articles)
    _dump("get_news_by_date", result.model_dump())


def test_search_or_explain(reader: FarsNewsReader) -> None:
    try:
        result = reader.search_news("ایران", page=1, limit=5)
        assert result.query == "ایران"
        _dump("search_news", result.model_dump())
    except FarsNewsError as exc:
        assert exc.code in {"unsupported", "website_unavailable"}
        _dump("search_news_error", exc.to_model().model_dump())


def test_invalid_article_host(reader: FarsNewsReader) -> None:
    with pytest.raises(FarsNewsError) as exc:
        reader.get_article("https://example.com/x")
    assert exc.value.code == "invalid_input"


def test_robots_hybrid(reader: FarsNewsReader) -> None:
    with pytest.raises(FarsNewsError) as exc:
        reader.http.get_text("https://farsnews.ir/_hybrid/foo")
    assert exc.value.code == "robots_disallowed"
