# Pomerado Cloud: Fars News (`farsnews_reader`)

Published 12 December 2026 after Pomerado confirmed each hosted build.

Pomerado names website integrations after the site, not after a local project name. The hosted integration is **Fars News** (`mcp_server_name`: `fars-news`). The local development API in this repo remains **`farsnews_reader`**.

## Confirmed hosted identity

| Field | Value |
| --- | --- |
| Pomerado Integration ID | `int_4ab592f39515afee7b22867634cfc13f` |
| Integration name | Fars News |
| Requested local name | `farsnews_reader` |
| MCP server name | `fars-news` |
| Site | https://farsnews.ir |
| Status | `ready` |
| Visibility | `public` (see limitations) |
| Hosted MCP | https://mcp.pomerado.ai/mcp/integrations/int_4ab592f39515afee7b22867634cfc13f |
| Keyless MCP | https://mcp.pomerado.ai/mcp/integrations/int_4ab592f39515afee7b22867634cfc13f/keyless |
| OpenAPI 3.1 | https://api.pomerado.ai/v1/integrations/int_4ab592f39515afee7b22867634cfc13f/openapi.json |
| Dashboard | https://app.pomerado.ai/integrations/int_4ab592f39515afee7b22867634cfc13f |

## Hosted REST API

Base: `https://api.pomerado.ai/v1`

| Purpose | Endpoint |
| --- | --- |
| Integration | `GET /v1/integrations/int_4ab592f39515afee7b22867634cfc13f` |
| OpenAPI 3.1 | `GET /v1/integrations/int_4ab592f39515afee7b22867634cfc13f/openapi.json` |
| Markdown reference | `GET /v1/integrations/int_4ab592f39515afee7b22867634cfc13f/reference` |
| Run a tool | `POST /v1/integrations/int_4ab592f39515afee7b22867634cfc13f/tools/{tool_id}/runs` |
| Read-only run | `POST /v1/runs/read-only` with `tool_id` |
| Follow a job | `GET /v1/jobs/{job_id}` |

Authorization: `Authorization: Bearer $POMERADO_API_KEY` (do not commit the key).

## Tools (all `effect: read`, no login)

| MCP name | Tool ID | Live test |
| --- | --- | --- |
| `get_latest_news` | `tool_a9b431c4d69af3c17232c6577d23bbdc` | passed |
| `search_news` | `tool_aa49fd600ccf046ca06ebfd1f98d6dc2` | passed |
| `get_section_news` | `tool_e2a6fccdfe53d6c9f3a135bc3adfb0d9` | passed |
| `get_article` | `tool_34808d097445a3985fb47fedaf41aaca` | passed |
| `get_trending_topics` | `tool_3c28c8f5a3038ac22a7125a3823e1285` | passed |
| `get_news_by_date` | `tool_fa3538687bac569ac67ebbb75c73e86a` | passed |

Input schemas: `pomerado/hosted_schemas/*.json`.

## Cursor setup

From `GET /v1/connect?client=cursor&integration_id=int_4ab592f39515afee7b22867634cfc13f` (OAuth, no secret in the snippet):

```json
{
  "mcpServers": {
    "fars-news": {
      "url": "https://mcp.pomerado.ai/mcp/integrations/int_4ab592f39515afee7b22867634cfc13f"
    }
  }
}
```

Paste that into Cursor MCP settings, then sign in when Cursor opens Pomerado OAuth. Refresh the tool list.

API key variant (`auth=api_key`) uses `${env:POMERADO_API_KEY}` as `Authorization: Bearer` and never stores the key in git.

You can also add the general Pomerado MCP at `https://mcp.pomerado.ai/mcp` and call these tools by id.

## Live tests (Pomerado browser / hosted runs)

Each tool was built with Pomerado’s browser against https://farsnews.ir, then run again with real inputs:

| Tool | Input | Result |
| --- | --- | --- |
| `get_latest_news` | `{page:1, limit:5}` | Persian homepage stories with canonical URLs and `+03:30` timestamps |
| `search_news` | `{query:"ایران", page:1, limit:5}` | Live search hits; times often shown as site labels such as “just now” |
| `get_section_news` | `{category:"politics", page:1, limit:5}` | Politics showcase articles, Persian titles, `+03:30` dates |
| `get_article` | Football Iran article URL from the spec | Original title «خطر تعلیق بیخ گوش فوتبال ایران», ISO date `2026-12-12T10:11:34+03:30` |
| `get_trending_topics` | `{}` | Hashtags and topics with canonical URLs and displayed counts |
| `get_news_by_date` | `{date_from,date_to:"2026-12-12", limit:5}` | Sitemap URLs with `lastmod` in Asia/Tehran |

No fabricated article bodies were substituted for missing pages.

## Limitations

- **Visibility is public.** `PUT .../visibility` with `private` returned `business_account_required` on this Personal/Free Pomerado account. Private integrations need a Business account.
- Pomerado’s hosted name is **Fars News** / `fars-news`, not `farsnews_reader`.
- `search_news` returns publication **labels** from the search cards when no exact timestamp is on the card; it does not invent ISO times.
- `get_section_news` `page` is effectively `1` plus a cursor; showcases have no numbered site pages.
- Category search filter is applied only when the live search UI exposes it.
- The local FastAPI server in this repo is a separate development surface and is not the hosted integration.
