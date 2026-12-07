# Extension API (v1.1)

Public imports come from `eiga_cli.api`.

## Core types

- `Link(title, url, referer="")`
- `SearchResult(title, url, source, referer="", year=None, kind=None, score=0.0)` — see
  [Search providers](#search-providers-api-11); separate from `Link`, which is unchanged.
- `Page(url, soup, media_type="", disposition="")` (`.is_media`, `.is_hls`)
- `MediaRequest(url, title="Movie", referer="", kind="media"|"stream"|"magnet", fallbacks=(), headers={}, filename=None)`
- `RequestOptions` (convenience only)

## Context (`ctx`)

Handlers receive `ctx` and `args`:

- `ctx.http` — shared `httpx.AsyncClient`
- `ctx.scraper` — `Scraper` (fetch/parse/select helpers)
- `ctx.prompts` — prompt helpers (`choose_link`, `select`, `confirm`, `text`)
- `ctx.cache` — namespaced `CatalogueCache`
- `ctx.console` / `ctx.log`
- `ctx.settings` — merged extension settings (manifest defaults + core config `extensions.<id>`)
- `ctx.download` — global intent (`False` means `--play`)
- `ctx.data_dir` / `ctx.cache_dir`
- `ctx.extensions.get(id)` — loaded extension module (for dependencies)

## Helpers

- Scraping: `Scraper.fetch_page`, `links`, `entries`, `pages`, `choices`, `latest`
- Crawling: `collect_catalogue(...)`, `walk_choices(...)`
- Matching: `match_score(title, query, mode="smart")`, `matches(...)`,
  `normalize_text(...)`, `compact_text(...)` (use for catalogue filtering;
  `smart` tolerates spacing/punctuation/token-order/typo variation, `strict`
  keeps legacy contiguous-substring matching)
- Resolution: `resolve_chain(...)`, `resolve_all(...)` (non-interactive BFS)
- Prompts: `choose_link`, `select`, `confirm`, `text`, `add_search_args`
- Remote JSON (optional): `fetch_remote_json(ctx, url, validator=..., cache_key=...)`
- Errors: `EigaError`, `ScrapeError`, `NoResultsError`, `ExtensionError`, `ManifestError`, `ApiMismatchError`, `SelectionCancelled`

## Rules

- Return `MediaRequest`; do not call player/download tools directly.
- Use HTTPS URLs.
- Keep selectors/site rules in the extension, not core.

## Search providers (API 1.1)

API 1.1 adds an **optional, additive** capability: an extension can expose its
existing search as a non-interactive provider. Core's global search
(`eiga -s "<query>"` with no command) fans out to every installed provider and
shows one flat `[source] title` list. `Link` is untouched; providers return
`SearchResult` objects.

```python
from eiga_cli.api import MediaRequest, SearchResult, Link


async def search(ctx, query: str | None, year: str | None) -> list[SearchResult]:
    # Use ctx.http / ctx.scraper / ctx.cache like a command handler.
    # Return [] for no matches; raise a clear exception for a per-source error.
    links = [Link("Spider Man", "https://example.invalid/movie", "https://example.invalid/")]
    return [
        SearchResult(title=link.title, url=link.url, source="Example",
                     referer=link.referer)
        for link in links
    ]


async def resolve(ctx, result: SearchResult) -> MediaRequest | None:
    # Optional: custom release/stream flow for this source.
    return MediaRequest(url=result.url, title=result.title, referer=result.referer)


def register(registry) -> None:
    registry.add_search_provider(
        "example",                         # extension id, unique
        search,                            # async (ctx, query, year) -> list[SearchResult]
        supports=("query", "year"),        # subset of {"query", "year"}
        year_mode="text",                  # none | text | catalogue | filter
        resolve=resolve,                   # optional; omit for generic resolve_chain
        defaults={"mode": "default"},      # optional provider defaults in ctx.settings
    )
```

### Contract

- `search` is `async def (ctx, query, year) -> list[SearchResult]`. It **must not
  prompt**. Return an empty list for no matches. Per-source validation failures
  (for example "year required") may raise; the fan-out engine records them as a
  coverage note and continues with the other sources.
- `SearchResult.source` is the display label owned by the extension (for example
  `"Example"`). Core renders `[source] title`; it never invents or rewrites a
  source name.
- `year`, `kind`, `referer`, and `score` are optional. Do not synthesize metadata
  the extension does not know. `score` is only a ranking tiebreaker (higher first).
- `supports=("query",)` is the default. Add `"year"` if `search` can use the
  user's `-y/--year` value. Providers without `"year"` always receive `year=None`.
- `year_mode` describes how the extension handles the year; core does not branch
  on it:
  - `none` — no year support (default)
  - `text` — year is folded into the query string
  - `catalogue` — year selects a catalogue path
  - `filter` — year filters results after fetching
- `aggregate=True` means "skip me during global fan-out"; use it for an extension
  that combines other sources and would duplicate their results. It remains
  usable through its own command.
- `resolve(ctx, result)` is optional. Return a `MediaRequest` (or `None` to let
  core fall back to `resolve_chain`). It may prompt for release/quality because
  it runs after the global result picker.
- `defaults` are merged into `ctx.settings` for this provider (manifest
  `defaults` first, provider `defaults` second, user config last). Use them for
  generic mode flags instead of asking core to special-case a source.

Registration conflicts mirror `add_command`: ids are unique, must match
`[a-z0-9][a-z0-9_-]*`, and capability flags are validated. An extension may
register both a command and a provider with the same id because they are
separate namespaces.

### Compatibility

- Core reports `API_VERSION = "1.1"`.
- Existing extensions declaring `>=1.0,<2.0` still load unchanged.
- Extensions that register a provider should declare `api: ">=1.1,<2.0"`.
- No API 2.0 break is planned; `SearchResult` and `add_search_provider` are
  additions to the stable 1.x surface.

**Planned, not implemented in v1:** a metadata stage (title/year/type
disambiguation before fan-out) is part of explore v2. Do not rely on metadata
fields beyond what your provider returns in `SearchResult`.

## Intentionally kept for API v1

These names are part of the stable `eiga_cli.api` surface even when this repo
does not call them. Do not remove them in a cleanup pass; they are candidates
for the next deliberate API break, not for incidental deletion.

- `RequestOptions` — convenience type; never constructed in core, kept for v1.
- `resolve_all` — documented non-interactive resolution helper.
- `is_secure_url` — kept as part of public v1; reassess at the next deliberate API break.
- `LatestSelectors` / `Scraper.latest` — public scraper surface.
- `ApiMismatchError` — raised when an extension's declared API is incompatible.
- `NoResultsError` — useful SDK error type for extensions.

`fetch_remote_json(...)` accepts `ttl_seconds` for API compatibility but does not
enforce it yet; callers should not rely on expiry.
