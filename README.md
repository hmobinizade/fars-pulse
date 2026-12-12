# Fars News Reader (`farsnews_reader`)

Read-only tools for the public website of [Fars News Agency](https://farsnews.ir). Persian titles and body text are kept as published. Dates are converted to ISO 8601 using the **Asia/Tehran** timezone when a timestamp is present. Missing fields are omitted, never filled in.

The client only issues HTTP GET requests. It does not sign in, comment, follow, or upload. It honors `robots.txt` (`Disallow: /_hybrid/`).

## What was discovered on the site

Inspected 12 December 2026 (21 آذر ۱۴۰۵):

| Surface | URL | Behavior |
| --- | --- | --- |
| Homepage | `https://farsnews.ir/showcase` | Server-rendered HTML plus `window.__hydrationDataString` (article list, authors, trends) |
| Search | `https://farsnews.ir/search?query={search_term_string}` | Documented in JSON-LD `SearchAction`. Result pages are a JavaScript app |
| Categories | `https://farsnews.ir/{slug}/showcase` | Taken from homepage navigation. Usually a JavaScript app |
| Article | `https://farsnews.ir/{desk}/{numericId}/{slug}` | Persian articles are typically SSR with `schema.org/NewsArticle` |
| Trends | `https://farsnews.ir/trends` (+ `?type=hashtag`, `?type=keyword`) | Linked from `sitemap.xml`; JS app. Trend words also appear in homepage hydration |
| Date range | Content sitemaps in `robots.txt` | `https://farsnews.ir/sitemaps/contents/{YYYY}/{MM}/{DD}/indexNNN.xml` |
| Languages | `?lang=fa`, `?lang=en`, `?lang=ar` | English homepage exists; many English article bodies still need JS |

There is no documented public archive calendar. `/archive` is a user profile, not a date index. `/news` returned HTTP 401. The site’s JSON API at `a.next-portal.com` is encrypted/msgpack and is **not** used.

## Tools

| Tool | What it does |
| --- | --- |
| `get_latest_news` | Latest stories from the homepage. `page`, `limit` |
| `search_news` | Public search UI (`query` Persian or English). Optional `category`, `page`, `limit` |
| `get_section_news` | Category showcase from navigation slugs. `page`, `limit` |
| `get_article` | One article by URL: title, date, category, author, image, summary, body |
| `get_trending_topics` | Popular hashtags and topics |
| `get_news_by_date` | Articles whose sitemap `lastmod` falls in `date_from`–`date_to` (max 7 days) |

## Run locally

```bash
python3 -m pip install -e ".[dev]"
HOST=127.0.0.1 PORT=3847 python3 -m farsnews_reader.api
```

- Explorer UI: `/`
- OpenAPI 3.1: `/openapi.json`
- Swagger: `/docs`

Examples:

```bash
curl "http://127.0.0.1:3847/v1/tools/get_latest_news?limit=5"
curl "http://127.0.0.1:3847/v1/tools/get_article?url=https://farsnews.ir/Football_Iran_Sports/1797057694537301643"
curl "http://127.0.0.1:3847/v1/tools/get_news_by_date?date_from=2026-12-12&limit=5"
```

## Tests

```bash
python3 -m pytest tests/test_dates.py tests/test_live.py -q
```

`test_live.py` hits the real website with a small number of GETs.

## Pomerado Cloud

Hosted as one Pomerado website integration. Pomerado’s catalog name is **Fars News** (`fars-news`); this repo’s local API remains `farsnews_reader`. Details: [`pomerado/CLOUD.md`](pomerado/CLOUD.md).

| | |
| --- | --- |
| Integration ID | `int_4ab592f39515afee7b22867634cfc13f` |
| Hosted MCP | https://mcp.pomerado.ai/mcp/integrations/int_4ab592f39515afee7b22867634cfc13f |
| OpenAPI 3.1 | https://api.pomerado.ai/v1/integrations/int_4ab592f39515afee7b22867634cfc13f/openapi.json |
| REST | `GET/POST https://api.pomerado.ai/v1/integrations/int_4ab592f39515afee7b22867634cfc13f/...` |

Cursor MCP (OAuth, no key in git):

```json
{
  "mcpServers": {
    "fars-news": {
      "url": "https://mcp.pomerado.ai/mcp/integrations/int_4ab592f39515afee7b22867634cfc13f"
    }
  }
}
```

`scripts/publish_pomerado.py` rebuilds the six **read** tools from `pomerado/tool_specs.json` when `POMERADO_API_KEY` is set, then requests **private** visibility (Business accounts only).

## Limitations

- Search and most category showcases need JavaScript. Locally they use headless Chrome when installed; otherwise `search_news` returns `unsupported`.
- `get_news_by_date` uses sitemaps, not a date picker. Titles are taken from URL slugs when present.
- English article HTML often has Open Graph tags only; full body may need a browser.
- Homepage `page` is a slice of the server-rendered homepage set, not a native page number.
