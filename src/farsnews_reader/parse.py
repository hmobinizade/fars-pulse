from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import quote, unquote, urlparse

from bs4 import BeautifulSoup

from .client import ORIGIN, abs_url
from .dates import to_tehran_iso
from .models import Article, ArticleSummary, TrendingTopic

ARTICLE_PATH = re.compile(
    r"^/(?P<user>[A-Za-z0-9_]+)/(?P<id>\d{10,})(?:/(?P<slug>[^?#]*))?$"
)
HYDRATION_RE = re.compile(
    r'window\.__hydrationDataString\s*=\s*("(?:\\.|[^"\\])*")',
    re.S,
)


def is_spa_shell(html: str) -> bool:
    if "window.__hydrationDataString" in html:
        return False
    return 'id="app"' in html and "NewsArticle" not in html and len(html) < 20_000


def load_hydration(html: str) -> dict[str, Any] | None:
    match = HYDRATION_RE.search(html)
    if not match:
        return None
    try:
        return json.loads(json.loads(match.group(1)))
    except (json.JSONDecodeError, TypeError, ValueError):
        return None


def _api_cache(hydration: dict[str, Any], key_prefix: str) -> Any:
    cache = hydration.get("apiCache") or {}
    for key, value in cache.items():
        if key == key_prefix or key.startswith(key_prefix):
            if isinstance(value, list) and value:
                return value[0]
            return value
    return None


def image_from_sid(sid: str | None) -> str | None:
    if not sid:
        return None
    return f"https://c.next-portal.com/guest/{sid}?centerCrop=true"


def missing_of(item: ArticleSummary | Article) -> list[str]:
    fields = ["title", "published_at", "category", "author", "image_url", "summary"]
    if isinstance(item, Article):
        fields.append("body")
    missing = []
    for name in fields:
        value = getattr(item, name)
        if value is None or value == "" or value == []:
            missing.append(name)
    item.missing_fields = missing
    return missing


def parse_article_url(url: str) -> tuple[str | None, str | None]:
    parsed = urlparse(url)
    match = ARTICLE_PATH.match(parsed.path or "")
    if not match:
        return None, None
    return match.group("user"), match.group("id")


def canonical_article_url(username: str, post_id: str, slug: str | None = None) -> str:
    path = f"/{username}/{post_id}"
    if slug:
        path += "/" + quote(unquote(slug), safe="%-")
    return ORIGIN + path


def _json_ld_nodes(data: Any):
    """Yield JSON-LD objects from arrays, @graph wrappers, and nested graphs."""
    if isinstance(data, list):
        for item in data:
            yield from _json_ld_nodes(item)
    elif isinstance(data, dict):
        yield data
        graph = data.get("@graph")
        if graph is not None:
            yield from _json_ld_nodes(graph)


def parse_json_ld_article(html: str) -> dict[str, Any] | None:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup.find_all("script", attrs={"type": "application/ld+json"}):
        text = tag.string or tag.get_text() or ""
        try:
            data = json.loads(text)
        except (json.JSONDecodeError, TypeError, ValueError):
            continue
        for node in _json_ld_nodes(data):
            kinds = node.get("@type", [])
            if isinstance(kinds, str):
                kinds = [kinds.rsplit("/", 1)[-1]]
            if any(str(kind).rsplit("/", 1)[-1] == "NewsArticle" for kind in kinds):
                return node
    return None


def _text_parts(value: Any) -> list[str]:
    """Normalize text-like values while retaining paragraph boundaries."""
    if value is None:
        return []
    if isinstance(value, str):
        return [part.strip() for part in re.split(r"\n\s*\n", value) if part.strip()]
    if isinstance(value, list):
        out: list[str] = []
        for item in value:
            out.extend(_text_parts(item))
        return out
    if isinstance(value, dict):
        for key in ("articleBody", "text", "content", "body", "paragraphs", "children"):
            if key in value:
                parts = _text_parts(value[key])
                if parts:
                    return parts
    return []


def _normalize_paragraphs(parts: list[str]) -> str | None:
    cleaned: list[str] = []
    seen: set[str] = set()
    for part in parts:
        text = re.sub(r"[ \t\r\f\v]+", " ", part).strip()
        if not text:
            continue
        key = re.sub(r"\s+", " ", text)
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(text)
    return "\n\n".join(cleaned) or None


def _body_is_complete(body: str | None, summary: str | None = None) -> bool:
    if not body:
        return False
    paragraphs = [p for p in body.split("\n\n") if p.strip()]
    words = re.findall(r"\w+", body, flags=re.UNICODE)
    if summary and re.sub(r"\s+", " ", body).strip() == re.sub(r"\s+", " ", summary).strip():
        return False
    return len(body) >= 350 and len(words) >= 45 and len(paragraphs) >= 2


def article_body_is_complete(body: str | None, summary: str | None = None) -> bool:
    """Public predicate used by the reader before invoking the browser fallback."""
    return _body_is_complete(body, summary)


def _article_dom_body(soup: BeautifulSoup) -> str | None:
    """Extract article paragraphs from semantic roots or a generic page body."""
    selectors = (
        "article [itemprop='articleBody']", "[itemprop='articleBody']",
        "article .article-body", "article .article-content", "article .content",
        ".article-body", ".article-content", ".post-content", ".post-body",
        ".news-content", ".news-body", ".story-body", "main article", "article",
        "main [class*='article']", "main [class*='content']",
    )
    excluded = (
        "nav, header, footer, aside, form, button, script, style, "
        "figure figcaption, .caption, [class*='caption'], "
        "[class*='advert'], [id*='advert'], [class*='related'], "
        "[class*='recommend'], [class*='social'], [class*='share'], "
        "[class*='comment'], [class*='breadcrumb'], [class*='tag'], "
        "[class*='navigation'], [class*='menu'], [class*='sidebar']"
    )

    def extract(root: Any) -> str | None:
        clone = BeautifulSoup(str(root), "lxml")
        for bad in clone.select(excluded):
            bad.decompose()
        paragraphs: list[str] = []
        for node in clone.select("p, h2, h3, blockquote, li"):
            text = node.get_text(" ", strip=True)
            if len(text) >= 35:
                paragraphs.append(text)
        return _normalize_paragraphs(paragraphs)

    candidates: list[tuple[int, str]] = []
    seen_roots: set[int] = set()
    for selector in selectors:
        for root in soup.select(selector):
            if id(root) in seen_roots:
                continue
            seen_roots.add(id(root))
            body = extract(root)
            if body:
                score = len(body) + 100 * body.count("\\n\\n")
                candidates.append((score, body))

    if candidates:
        return max(candidates, key=lambda item: item[0])[1]

    # Some current Fars News article pages render the story as plain <p>
    # elements under generic divs, without article/main tags or known classes.
    # In that layout, use page-level paragraphs after excluding navigation,
    # ads, related content, comments and other non-editorial regions.
    fallback_root = soup.body or soup
    return extract(fallback_root)


def _hydration_article(hydration: Any) -> tuple[dict[str, Any] | None, list[str]]:
    """Find /post/get payloads despite cache wrappers and varying response shapes."""
    cache = hydration.get("apiCache") if isinstance(hydration, dict) else None
    payloads: list[Any] = []
    if isinstance(cache, dict):
        for key, value in cache.items():
            if "/post/get" in str(key):
                payloads.append(value)
    if isinstance(hydration, dict):
        for key in ("post", "posts", "article", "data", "result"):
            if key in hydration:
                payloads.append(hydration[key])
    posts: list[dict[str, Any]] = []
    for payload in payloads:
        if isinstance(payload, list):
            posts.extend(x for x in payload if isinstance(x, dict))
        elif isinstance(payload, dict):
            for key in ("posts", "post", "article", "data", "result"):
                value = payload.get(key)
                if isinstance(value, dict):
                    posts.append(value)
                elif isinstance(value, list):
                    posts.extend(x for x in value if isinstance(x, dict))
            if any(k in payload for k in ("postID", "ID", "text", "extraData")):
                posts.append(payload)
    unique: list[dict[str, Any]] = []
    seen: set[str] = set()
    for post in posts:
        key = str(post.get("postID") or post.get("ID") or id(post))
        if key not in seen:
            seen.add(key)
            unique.append(post)
    parts: list[str] = []
    for post in unique:
        for key in ("articleBody", "text", "body", "content", "paragraphs"):
            parts.extend(_text_parts(post.get(key)))
        extra = post.get("extraData")
        if isinstance(extra, dict):
            parts.extend(_text_parts(extra.get("articleBody")))
    return (unique[0] if unique else None), parts


def merge_article_fields(primary: Article, supplemental: Article) -> Article:
    """Merge richer extraction results without replacing already valid metadata."""
    updates: dict[str, Any] = {}
    for field in ("title", "published_at", "date_published_raw", "category",
                  "author", "image_url", "summary", "language", "canonical_url"):
        if not getattr(primary, field) and getattr(supplemental, field):
            updates[field] = getattr(supplemental, field)
    if supplemental.topics:
        updates["topics"] = list(dict.fromkeys([*primary.topics, *supplemental.topics]))
        updates["category"] = primary.category or supplemental.category
    bodies = [x for x in (primary.body, supplemental.body) if x]
    if bodies:
        richest = max(bodies, key=lambda x: (len(x), x.count("\n\n")))
        updates["body"] = richest
    if not primary.canonical_url and supplemental.canonical_url:
        updates["url"] = supplemental.url
    merged = primary.model_copy(update=updates)
    missing_of(merged)
    return merged

def meta_content(soup: BeautifulSoup, *keys: str) -> str | None:
    for key in keys:
        tag = soup.find("meta", attrs={"property": key}) or soup.find(
            "meta", attrs={"name": key}
        )
        if tag and tag.get("content"):
            return str(tag["content"]).strip() or None
    return None


def users_by_id(block: dict[str, Any]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for user in block.get("usersSummary") or []:
        if isinstance(user, dict) and user.get("userID"):
            out[str(user["userID"])] = user
    return out


def _clean(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def summary_from_post(
    post: dict[str, Any],
    users: dict[str, dict[str, Any]],
) -> ArticleSummary | None:
    post_id = str(post.get("postID") or post.get("ID") or "")
    if not post_id or post_id == "0":
        return None
    extra = post.get("extraData") or {}
    if extra.get("campaign") and not extra.get("title"):
        return None
    title = extra.get("title") or post.get("displayingText") or post.get("title")
    text = post.get("text") or post.get("displayingText")
    topics = []
    for topic in extra.get("topics") or []:
        name = (topic or {}).get("name")
        if name:
            topics.append(str(name))
    media = extra.get("media") or []
    image = None
    if media:
        first = media[0] or {}
        image = first.get("url") or image_from_sid(first.get("SID"))
    user = users.get(str(post.get("userID") or ""))
    username = _clean((user or {}).get("username"))
    author = _clean((user or {}).get("displayName"))
    url = canonical_article_url(username, post_id) if username else f"{ORIGIN}/{post_id}"
    item = ArticleSummary(
        title=_clean(title),
        url=url,
        published_at=to_tehran_iso(post.get("createdTime")),
        category=topics[0] if topics else None,
        author=author,
        image_url=_clean(image),
        summary=_clean(text),
        language=_clean(post.get("language")),
        topics=topics,
    )
    missing_of(item)
    return item


def articles_from_showcase(html: str) -> list[ArticleSummary]:
    """Prefer visible homepage article links; enrich them from hydration when present."""
    linked = articles_from_links(html)
    hydration = load_hydration(html)
    if not hydration:
        return linked
    block = _api_cache(hydration, "/showcase/block/listV2") or {}
    users = users_by_id(block)
    by_id: dict[str, ArticleSummary] = {}
    for post in block.get("showcaseContents") or []:
        if not isinstance(post, dict):
            continue
        summary = summary_from_post(post, users)
        if not summary:
            continue
        _, post_id = parse_article_url(summary.url)
        if post_id:
            by_id[post_id] = summary
    if not linked:
        return list(by_id.values())
    merged: list[ArticleSummary] = []
    seen: set[str] = set()
    for item in linked:
        _, post_id = parse_article_url(item.url)
        extra = by_id.get(post_id or "")
        if extra:
            item = extra.model_copy(
                update={
                    "url": item.url,
                    "title": extra.title or item.title,
                    "author": extra.author or item.author,
                }
            )
            missing_of(item)
        if item.url in seen:
            continue
        seen.add(item.url)
        merged.append(item)
    return merged


def articles_from_links(html: str) -> list[ArticleSummary]:
    soup = BeautifulSoup(html, "lxml")
    items: list[ArticleSummary] = []
    seen: set[str] = set()
    for anchor in soup.find_all("a", href=True):
        href = abs_url(anchor["href"])
        user, post_id = parse_article_url(href)
        if not user or not post_id:
            continue
        parsed = urlparse(href)
        match = ARTICLE_PATH.match(parsed.path or "")
        slug = match.group("slug") if match else None
        url = canonical_article_url(user, post_id, slug)
        if url in seen:
            continue
        seen.add(url)
        title = anchor.get_text(" ", strip=True) or None
        item = ArticleSummary(title=title, url=url, author=user)
        missing_of(item)
        items.append(item)
    return items


def trends_from_html(html: str) -> list[TrendingTopic]:
    hydration = load_hydration(html)
    topics: list[TrendingTopic] = []
    if hydration:
        payload = _api_cache(hydration, "/trend/list") or {}
        rows = payload.get("trends") if isinstance(payload, dict) else None
        if isinstance(rows, list):
            for row in rows:
                if not isinstance(row, dict) or not row.get("word"):
                    continue
                word = str(row["word"])
                kind = row.get("type")
                url = None
                if kind == "hashtag":
                    tag = word.lstrip("#")
                    url = f"{ORIGIN}/hashtag/{quote(tag)}"
                topics.append(
                    TrendingTopic(
                        word=word,
                        type=kind,
                        count=row.get("count"),
                        topic_id=row.get("topicID") or None,
                        url=url,
                    )
                )
    if topics:
        return topics

    # The current homepage can expose its "hot topics" as /topic/{id}/{slug}
    # links instead of /hashtag/ links or a /trend/list hydration payload.
    soup = BeautifulSoup(html, "lxml")
    seen: set[str] = set()
    digit_translation = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
    for anchor in soup.find_all("a", href=True):
        href = str(anchor["href"])
        text = anchor.get_text(" ", strip=True)
        if not text:
            continue

        if "/topic/" in href:
            match = re.search(r"/topic/(?P<id>\\d+)(?:/|$)", href)
            topic_id = match.group("id") if match else None
            label = text
            count = None
            count_match = re.search(r"\\s+([0-9۰-۹٠-٩]+)\\s*(?:خبر)?\\s*$", label)
            if count_match:
                raw_count = count_match.group(1).translate(digit_translation)
                try:
                    count = int(raw_count)
                except ValueError:
                    count = None
                label = label[:count_match.start()].strip()
            key = topic_id or label
            if key not in seen:
                seen.add(key)
                topics.append(
                    TrendingTopic(
                        word=label,
                        type="topic",
                        count=count,
                        topic_id=topic_id,
                        url=abs_url(href),
                    )
                )
        elif "/hashtag/" in href:
            if text not in seen:
                seen.add(text)
                topics.append(
                    TrendingTopic(
                        word=text if text.startswith("#") else f"#{text}",
                        type="hashtag",
                        url=abs_url(href),
                    )
                )
        elif "/trends" in href:
            if text not in seen:
                seen.add(text)
                topics.append(TrendingTopic(word=text, url=abs_url(href)))
    return topics


def parse_article_page(url: str, html: str) -> Article:
    soup = BeautifulSoup(html, "lxml")
    ld = parse_json_ld_article(html) or {}
    hydration = load_hydration(html)
    root, hydration_parts = _hydration_article(hydration or {})
    canonical = None
    link = soup.find("link", rel="canonical")
    if link and link.get("href"):
        canonical = str(link["href"])
    title = _clean(ld.get("headline") or ld.get("name"))
    published_raw = ld.get("datePublished")
    published = to_tehran_iso(published_raw)
    author = None
    auth = ld.get("author")
    if isinstance(auth, list):
        auth = next((x for x in auth if isinstance(x, dict)), None)
    if isinstance(auth, dict):
        author = _clean(auth.get("name"))
    elif isinstance(auth, str):
        author = _clean(auth)
    image_value = ld.get("image")
    if isinstance(image_value, list):
        image_value = image_value[0] if image_value else None
    if isinstance(image_value, dict):
        image_value = image_value.get("url") or image_value.get("contentUrl")
    image = _clean(image_value)
    canonical = _clean(ld.get("url")) or canonical
    summary = _clean(ld.get("description")) or meta_content(soup, "og:description", "description", "twitter:description")
    language = None
    html_lang = soup.find("html")
    if html_lang and html_lang.get("lang"):
        language = str(html_lang["lang"])
    locale = meta_content(soup, "og:locale")
    if locale:
        language = locale
    topics = []
    if root:
        extra = root.get("extraData") if isinstance(root.get("extraData"), dict) else {}
        title = _clean(extra.get("title") or root.get("title")) or title
        summary = _clean(extra.get("description") or root.get("summary") or root.get("displayingText")) or summary
        language = _clean(root.get("language")) or language
        published = published or to_tehran_iso(root.get("createdTime"))
        media = extra.get("media")
        if not image and isinstance(media, list):
            for item in media:
                if isinstance(item, dict):
                    image = _clean(item.get("url")) or (image_from_sid(item.get("SID")) if item.get("SID") else None)
                    if image:
                        break
        for topic in extra.get("topics") or []:
            if isinstance(topic, dict) and topic.get("name"):
                name = str(topic["name"]).strip()
                if name and name not in topics:
                    topics.append(name)
        if not author:
            users = hydration.get("usersSummary") if isinstance(hydration, dict) else []
            for user in users or []:
                if isinstance(user, dict) and str(user.get("userID")) == str(root.get("userID")):
                    author = _clean(user.get("displayName") or user.get("username"))
                    break
    if not title:
        title = meta_content(soup, "og:title", "twitter:title")
        if title and title.lower().startswith(("farsnews | ", "fars | ")):
            title = title.split("|", 1)[1].strip()
    if not image:
        image = meta_content(soup, "og:image", "twitter:image")
    if not author:
        user, _ = parse_article_url(canonical or url)
        author = user
    dom_body = _article_dom_body(soup)
    json_body = _text_parts(ld.get("articleBody"))
    body_parts = json_body + hydration_parts + (_text_parts(dom_body) if dom_body else [])
    body = _normalize_paragraphs(body_parts)
    if not _body_is_complete(body, summary):
        body = None
    article = Article(
        title=title.strip() if isinstance(title, str) and title.strip() else None,
        url=canonical or url,
        canonical_url=canonical,
        published_at=published,
        date_published_raw=str(published_raw) if published_raw is not None else None,
        category=topics[0] if topics else None,
        author=author,
        image_url=image,
        summary=summary.strip() if isinstance(summary, str) and summary.strip() else None,
        language=language,
        topics=topics,
        body=body,
    )
    missing_of(article)
    return article

def parse_sitemap_urls(xml: str) -> list[tuple[str, str | None]]:
    soup = BeautifulSoup(xml, "lxml-xml")
    rows: list[tuple[str, str | None]] = []
    for url in soup.find_all("url"):
        loc = url.find("loc")
        lastmod = url.find("lastmod")
        if loc and loc.get_text(strip=True):
            rows.append(
                (
                    loc.get_text(strip=True),
                    lastmod.get_text(strip=True) if lastmod else None,
                )
            )
    if rows:
        return rows
    for loc in soup.find_all("loc"):
        text = loc.get_text(strip=True)
        if text:
            rows.append((text, None))
    return rows
