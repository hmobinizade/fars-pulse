from __future__ import annotations

from datetime import date, timedelta
from urllib.parse import quote, urlencode, urlparse

from .categories import list_categories, resolve_category
from .chrome import render_html
from .client import ORIGIN, FarsHttp, abs_url
from .dates import parse_date_param, to_tehran_iso
from .errors import FarsNewsError
from .models import (
    Article,
    ArticleSummary,
    Category,
    LatestNewsResult,
    NewsByDateResult,
    Pagination,
    SearchNewsResult,
    SectionNewsResult,
    TrendingResult,
)
from .parse import (
    ARTICLE_PATH,
    articles_from_links,
    articles_from_showcase,
    is_spa_shell,
    missing_of,
    article_body_is_complete,
    merge_article_fields,
    parse_article_page,
    parse_article_url,
    parse_sitemap_urls,
    trends_from_html,
)

HOMEPAGE = f"{ORIGIN}/showcase"
SEARCH = f"{ORIGIN}/search"
TRENDS = f"{ORIGIN}/trends"
SITEMAP_YEAR = f"{ORIGIN}/sitemaps/contents/index{{year}}.xml"
MAX_LIMIT = 50


def _page_limit(page: int | None, limit: int | None) -> tuple[int, int]:
    page_n = 1 if page is None else int(page)
    limit_n = 20 if limit is None else int(limit)
    if page_n < 1:
        raise FarsNewsError("invalid_input", "page must be >= 1")
    if limit_n < 1 or limit_n > MAX_LIMIT:
        raise FarsNewsError("invalid_input", f"limit must be between 1 and {MAX_LIMIT}")
    return page_n, limit_n


def _slice(items: list, page: int, limit: int, native: bool, note: str | None = None) -> tuple[list, Pagination]:
    start = (page - 1) * limit
    window = items[start : start + limit]
    has_more = start + limit < len(items)
    return window, Pagination(
        page=page,
        limit=limit,
        returned=len(window),
        has_more=has_more,
        next_page=page + 1 if has_more else None,
        total_estimated=len(items),
        website_native=native,
        note=note,
    )


def _fetch(http: FarsHttp, url: str, *, allow_browser: bool = True) -> tuple[str, str, str]:
    final, html = http.get_text(url)
    rendering = "ssr"
    if is_spa_shell(html) and allow_browser:
        try:
            html = render_html(url)
            rendering = "browser"
            final = url
        except FarsNewsError:
            if "og:title" in html or "NewsArticle" in html:
                rendering = "ssr"
            else:
                raise
    return final, html, rendering


class FarsNewsReader:
    def __init__(self, http: FarsHttp | None = None) -> None:
        self.http = http or FarsHttp()

    def get_latest_news(self, page: int = 1, limit: int = 20) -> LatestNewsResult:
        page, limit = _page_limit(page, limit)
        _, html, _ = _fetch(self.http, HOMEPAGE, allow_browser=False)
        articles = articles_from_showcase(html)

        # The homepage may return a shell or omit story cards in its initial
        # response. Retry with a real browser, but keep the HTTP result usable
        # when no local browser is installed or rendering fails.
        if not articles:
            try:
                rendered_html = render_html(HOMEPAGE)
            except FarsNewsError:
                rendered_html = None
            if rendered_html:
                rendered_articles = articles_from_showcase(rendered_html)
                if not rendered_articles:
                    rendered_articles = articles_from_links(rendered_html)
                if rendered_articles:
                    articles = rendered_articles

        window, pagination = _slice(
            articles,
            page,
            limit,
            native=False,
            note=(
                "The homepage is server-rendered as one set of stories. "
                "page/limit slice that set; the site does not expose a homepage page number."
            ),
        )
        return LatestNewsResult(
            source_url=HOMEPAGE,
            pagination=pagination,
            articles=window,
            categories_on_homepage=list_categories(),
        )

    def search_news(
        self,
        query: str,
        page: int = 1,
        limit: int = 20,
        category: str | None = None,
    ) -> SearchNewsResult:
        page, limit = _page_limit(page, limit)
        q = (query or "").strip()
        if not q:
            raise FarsNewsError("invalid_input", "query is required")
        params: dict[str, str] = {"query": q}
        resolved = None
        if category:
            resolved = resolve_category(category)
            if resolved is None:
                raise FarsNewsError(
                    "invalid_input",
                    "Unknown category. Use a slug or Persian name from get_latest_news.categories_on_homepage.",
                    details={"category": category},
                )
            params["topic"] = resolved.slug
        source = f"{SEARCH}?{urlencode(params, quote_via=quote)}"
        try:
            _, html, rendering = _fetch(self.http, source, allow_browser=True)
        except FarsNewsError as exc:
            if exc.code in {"unsupported", "website_unavailable"}:
                raise FarsNewsError(
                    "unsupported",
                    "The site search UI is a JavaScript page (schema.org SearchAction: "
                    "/search?query={search_term_string}). Headless rendering did not "
                    "return search hits. Use get_latest_news, get_section_news, or "
                    "get_news_by_date, or run this tool in a browser-capable Pomerado job.",
                    source_url=source,
                    status_code=501,
                ) from exc
            raise
        articles = articles_from_showcase(html) or articles_from_links(html)
        if resolved:
            slug = resolved.slug.lower()
            name = resolved.name_fa
            filtered = [
                a
                for a in articles
                if slug in a.url.lower()
                or (a.category and name.replace("‌", " ") in a.category.replace("‌", " "))
                or (a.category and a.category.lower() == resolved.name_en.lower() if resolved.name_en else False)
            ]
            if filtered:
                articles = filtered
        window, pagination = _slice(
            articles,
            page,
            limit,
            native=False,
            note=(
                "Search results come from the public /search?query= interface. "
                "Category filtering uses the navigation slugs when the rendered "
                "results include a matching topic; the HTML search form does not "
                "document a stable category query parameter."
            ),
        )
        return SearchNewsResult(
            source_url=source,
            query=q,
            pagination=pagination,
            articles=window,
            category_filter=resolved.slug if resolved else None,
            rendering=rendering if rendering in ("ssr", "browser", "fallback") else "browser",
        )

    def get_section_news(
        self,
        category: str,
        page: int = 1,
        limit: int = 20,
    ) -> SectionNewsResult:
        page, limit = _page_limit(page, limit)
        resolved = resolve_category(category)
        if resolved is None:
            raise FarsNewsError(
                "invalid_input",
                "Unknown category. Valid slugs come from homepage navigation.",
                details={"valid": [c.slug for c in list_categories()]},
            )
        rendering: str = "ssr"
        _, html, rendering = _fetch(self.http, resolved.url, allow_browser=False)
        articles = articles_from_showcase(html) or articles_from_links(html)
        if is_spa_shell(html) or not articles:
            _, home, _ = _fetch(self.http, HOMEPAGE, allow_browser=False)
            home_items = articles_from_showcase(home)
            name = resolved.name_fa.replace("‌", " ")
            articles = [
                a
                for a in home_items
                if (a.category and name in a.category.replace("‌", " "))
                or resolved.slug.lower() in a.url.lower()
                or any(name in t.replace("‌", " ") for t in a.topics)
            ]
            rendering = "homepage_filter"
        window, pagination = _slice(
            articles,
            page,
            limit,
            native=False,
            note=(
                "Category showcase pages (/ {slug}/showcase) are JavaScript applications. "
                "When the rendered page has no article list, results are filtered from "
                "the server-rendered homepage and may be incomplete."
                if rendering == "homepage_filter"
                else "page/limit slice the articles collected from the category page."
            ),
        )
        return SectionNewsResult(
            source_url=resolved.url,
            category=resolved,
            pagination=pagination,
            articles=window,
            rendering=rendering if rendering in ("ssr", "browser", "homepage_filter") else "browser",
        )

    def get_article(self, url: str) -> Article:
        raw = (url or "").strip()
        if not raw:
            raise FarsNewsError("invalid_input", "url is required")
        if not raw.startswith("http"):
            raw = abs_url(raw)
        parsed = urlparse(raw)
        host = (parsed.hostname or "").lower()
        if host not in {"farsnews.ir", "www.farsnews.ir"}:
            raise FarsNewsError(
                "invalid_input",
                "url must be a public farsnews.ir article.",
                source_url=raw,
            )
        if not parse_article_url(raw)[1]:
            raise FarsNewsError(
                "invalid_input",
                "url does not look like a Fars article path /{author}/{numericId}.",
                source_url=raw,
            )
        final, html, _ = _fetch(self.http, raw, allow_browser=False)
        article = parse_article_page(final, html)
        if not article_body_is_complete(article.body, article.summary):
            try:
                rendered_html = render_html(raw)
            except FarsNewsError:
                rendered_html = None
            if rendered_html:
                rendered = parse_article_page(final, rendered_html)
                article = merge_article_fields(article, rendered)
        if not article.title and not article.summary and not article.body:
            raise FarsNewsError(
                "unsupported",
                "This article page requires JavaScript and did not include extractable content.",
                source_url=final,
                status_code=501,
            )
        return article

    def get_trending_topics(self) -> TrendingResult:
        _, html, _ = _fetch(self.http, HOMEPAGE, allow_browser=False)
        topics = trends_from_html(html)
        source = HOMEPAGE
        if not topics:
            _, search_html, _ = _fetch(self.http, SEARCH, allow_browser=False)
            topics = trends_from_html(search_html)
            source = SEARCH
        if not topics:
            try:
                _, trend_html, _ = _fetch(self.http, TRENDS, allow_browser=True)
                topics = trends_from_html(trend_html)
                source = TRENDS
            except FarsNewsError:
                pass
        return TrendingResult(source_url=source, topics=topics)

    def get_news_by_date(
        self,
        date_from: str,
        date_to: str | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> NewsByDateResult:
        page, limit = _page_limit(page, limit)
        start = parse_date_param(date_from)
        end = parse_date_param(date_to) if date_to else start
        if start is None:
            raise FarsNewsError("invalid_input", "date_from must be YYYY-MM-DD")
        if end is None:
            raise FarsNewsError("invalid_input", "date_to must be YYYY-MM-DD")
        if end < start:
            raise FarsNewsError("invalid_input", "date_to must be on or after date_from")
        if (end - start).days > 7:
            raise FarsNewsError(
                "invalid_input",
                "date range is limited to 7 days to keep sitemap requests reasonable.",
            )
        articles: list[ArticleSummary] = []
        seen: set[str] = set()
        day = start
        index_urls: list[str] = []
        while day <= end:
            index_urls.extend(self._sitemap_indexes_for_day(day))
            day += timedelta(days=1)
        if not index_urls:
            raise FarsNewsError(
                "not_found",
                "No sitemap indexes were listed for that date range.",
                source_url=SITEMAP_YEAR.format(year=start.year),
            )
        for index_url in index_urls:
            _, xml = self.http.get_text(index_url)
            for loc, lastmod in parse_sitemap_urls(xml):
                if loc in seen:
                    continue
                seen.add(loc)
                user, post_id = parse_article_url(loc)
                published = to_tehran_iso(lastmod)
                articles.append(
                    ArticleSummary(
                        title=_slug_title(loc),
                        url=loc,
                        published_at=published,
                        author=user,
                    )
                )
        for item in articles:
            missing_of(item)
        window, pagination = _slice(
            articles,
            page,
            limit,
            native=True,
            note=(
                "The public search page does not document a working date-range filter. "
                "These URLs come from the date-partitioned sitemaps listed in robots.txt "
                "(sitemaps/contents/YYYY/MM/DD/indexNNN.xml). Titles are taken from the "
                "URL slug when present and are otherwise omitted."
            ),
        )
        return NewsByDateResult(
            source_url=SITEMAP_YEAR.format(year=start.year),
            date_from=start.isoformat(),
            date_to=end.isoformat(),
            pagination=pagination,
            articles=window,
            method="sitemap",
            note=(
                "Fars News does not expose a public archive calendar. Date-range retrieval "
                "uses the content sitemaps advertised in robots.txt."
            ),
        )

    def _sitemap_indexes_for_day(self, day: date) -> list[str]:
        year_url = SITEMAP_YEAR.format(year=day.year)
        _, xml = self.http.get_text(year_url)
        prefix = f"/sitemaps/contents/{day.year:04d}/{day.month:02d}/{day.day:02d}/"
        urls: list[str] = []
        for loc, _ in parse_sitemap_urls(xml):
            if prefix in loc:
                urls.append(loc)
        urls.sort()
        return urls

    def list_categories(self) -> list[Category]:
        return list_categories()


def _slug_title(url: str) -> str | None:
    parsed = urlparse(url)
    match = ARTICLE_PATH.match(parsed.path or "")
    if not match:
        return None
    slug = match.group("slug")
    if not slug:
        return None
    from urllib.parse import unquote

    text = unquote(slug).replace("-", " ").strip()
    return text or None
