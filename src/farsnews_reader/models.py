from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ErrorCode = Literal[
    "invalid_input",
    "not_found",
    "unsupported",
    "website_unavailable",
    "robots_disallowed",
    "rate_limited",
]


class ToolError(BaseModel):
    code: ErrorCode
    message: str
    source_url: str | None = None
    details: dict[str, Any] | None = None


class Pagination(BaseModel):
    page: int
    limit: int
    returned: int
    has_more: bool
    next_page: int | None = None
    total_estimated: int | None = None
    website_native: bool = Field(
        default=False,
        description="True when the website itself served this page of results.",
    )
    note: str | None = None


class ArticleSummary(BaseModel):
    title: str | None = None
    url: str
    published_at: str | None = None
    category: str | None = None
    author: str | None = None
    image_url: str | None = None
    summary: str | None = None
    language: str | None = None
    topics: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)


class Article(ArticleSummary):
    body: str | None = None
    date_published_raw: str | None = None
    canonical_url: str | None = None


class Category(BaseModel):
    slug: str
    name_fa: str
    name_en: str | None = None
    url: str


class TrendingTopic(BaseModel):
    word: str
    type: str | None = None
    count: int | None = None
    topic_id: str | None = None
    url: str | None = None


class LatestNewsResult(BaseModel):
    source_url: str
    pagination: Pagination
    articles: list[ArticleSummary]
    categories_on_homepage: list[Category] = Field(default_factory=list)


class SearchNewsResult(BaseModel):
    source_url: str
    query: str
    pagination: Pagination
    articles: list[ArticleSummary]
    category_filter: str | None = None
    rendering: Literal["ssr", "browser", "fallback"] = "ssr"


class SectionNewsResult(BaseModel):
    source_url: str
    category: Category
    pagination: Pagination
    articles: list[ArticleSummary]
    rendering: Literal["ssr", "browser", "homepage_filter"] = "ssr"


class TrendingResult(BaseModel):
    source_url: str
    topics: list[TrendingTopic]


class NewsByDateResult(BaseModel):
    source_url: str
    date_from: str
    date_to: str
    pagination: Pagination
    articles: list[ArticleSummary]
    method: Literal["sitemap"] = "sitemap"
    note: str | None = None
