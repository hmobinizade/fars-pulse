# Live test results

Run on 12 December 2026 against https://farsnews.ir. Command: `python3 -m pytest tests/test_dates.py tests/test_live.py -q`

**11 passed** in ~19s.

| Test | Result | Notes |
| --- | --- | --- |
| `test_unix_matches_known_article_timestamp` | pass | 1797057694 → `2026-12-12T10:11:34+03:30` |
| `test_zulu_string` | pass | |
| `test_missing_stays_none` | pass | |
| `test_latest_news` | pass | Homepage SSR; page 1 and 2 disjoint; canonical farsnews.ir URLs |
| `test_trending` | pass | 20 topics from homepage hydration (`#` hashtags and topic names) |
| `test_article` | pass | Title/summary/image from public page; `published_at`/`body` omitted when the HTML is a JS shell |
| `test_section_politics` | pass | `/politics/showcase` is JS; results filtered from homepage topic «سیاست» |
| `test_news_by_date` | pass | Sitemap `2026-12-12` returned 903 URLs; first page of 5 |
| `test_search_or_explain` | pass | Search UI is JS; headless Chrome did not return hits → `unsupported` (not fabricated results) |
| `test_invalid_article_host` | pass | Non-farsnews URL refused |
| `test_robots_hybrid` | pass | `/_hybrid/` refused from robots.txt |

REST smoke tests on `http://127.0.0.1:3847`: `/health`, `get_latest_news`, `get_trending_topics`, `get_news_by_date`, `get_article` all 200.

Sample JSON is in `samples/`.
