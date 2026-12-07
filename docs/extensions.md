# Extensions

`eiga-cli` is a source-neutral runtime. Source/catalogue logic lives in external extensions.

## How it works

- Core owns CLI bootstrap, config, HTTP client, scraper/crawler helpers, prompts/cache, and media playback/download handoff.
- Extensions own source-specific search, parsing, selection flow, and final media resolution.
- An extension returns a `MediaRequest`; core decides how to play/download it.

## Extension directory

The runtime resolves extensions from:

1. `--extensions-dir PATH`
2. `EIGA_EXTENSIONS_DIR`
3. `extensions_dir` in config
4. repo-local `./extensions/` (source checkout convenience)
5. platform default data dir (`~/.local/share/eiga-cli/extensions` on Linux)

This repo's default `config/config.json` points to `../extensions`.

To install extensions into the default extensions directory instead of pointing
config at a checkout, use the built-in manager:

```bash
eiga-cli extensions install /path/to/extensions
eiga-cli extensions install https://github.com/HaimiyaKurotsuki/extensions.git
eiga-cli extensions list
eiga-cli extensions update --all
eiga-cli extensions remove redacted-source
```

See [extension-distribution.md](extension-distribution.md) for sources, pinning,
version/API compatibility and security notes.

## Global search

When a search is present and no command is given, core searches every installed
extension that registers a search provider:

```bash
eiga-cli -s "spider"
eiga-cli -s "spider" -y 2002
```

Results are one flat list labelled `[source] title`, preceded by a coverage
summary such as `✓ redacted-source 8  ✓ redacted-source 5  ✗ redacted-source (timeout)`. A failed or slow
source never blocks the others. With no extensions installed, core prints an
install hint and exits non-zero.

Aggregator extensions (`aggregate=True`) are skipped during global fan-out to
avoid duplicate results; their own command still works.

**Planned, not implemented in v1:** explore v2 will add an optional metadata
stage that resolves the free-text query to a title/year/type before fan-out.
Until then, global search passes the raw query directly to providers.

## Commands

```bash
eiga-cli --list-extensions
eiga-cli --extension-info redacted-source
eiga-cli redacted-source -s leo -y 2023
eiga-cli redacted-source -s "spider man" --play
```

Global flags include `--play/--download`, `--extensions-dir`, `--list-extensions`, `--extension-info`, `--no-extensions`, `--player-version`.

## Writing an extension

**Start with the step-by-step guide:** [extension-starter.md](extension-starter.md) (copy-paste template, ctx usage, common pitfalls).

Minimal shape — a directory with `eiga-extension.json` and a Python module:

```json
{
  "schema_version": 1,
  "id": "demo",
  "name": "Demo",
  "version": "0.2.0",
  "api": ">=1.1,<2.0",
  "description": "Demo extension",
  "module": "eiga_ext_demo",
  "entrypoint": "register"
}
```

```python
from eiga_cli.api import MediaRequest, add_search_args

def configure_parser(parser):
    add_search_args(parser)

async def run(ctx, args):
    # use ctx.http, ctx.scraper, ctx.prompts, ctx.cache
    return MediaRequest(url="https://example.invalid/video.mp4", title="Demo")

def register(registry):
    registry.add_command(name="demo", help="Demo", configure=configure_parser, handler=run)
```

To participate in global search, register a provider too (API 1.1). It returns
`SearchResult` objects, never prompts, and is independent of the command handler:

```python
from eiga_cli.api import SearchResult

async def search(ctx, query, year):
    return [SearchResult("Example", "https://example.invalid/movie", "Demo")]

def register(registry):
    registry.add_command(name="demo", help="Demo", configure=configure_parser, handler=run)
    registry.add_search_provider("demo", search, supports=("query",), year_mode="none")
```

Declare capability flags truthfully (`supports`, `year_mode`, `aggregate`) and
use `resolve=` only when the source needs a custom release/stream flow. See
[extension-api.md](extension-api.md#search-providers-api-11) for the full contract.

Then verify it loads:

```bash
eiga-cli --extensions-dir /path/to/extensions-root --list-extensions
eiga-cli --extensions-dir /path/to/extensions-root --extension-info demo
```

See [extension-starter.md](extension-starter.md) for the full guide, [extension-api.md](extension-api.md) for the SDK surface, [extension-manifest.md](extension-manifest.md) for the manifest schema, and [extension-distribution.md](extension-distribution.md) for installing/updating. Real reference extensions: `redacted-source` (simplest) and `redacted-source` (most complex) in [`extensions`](https://github.com/HaimiyaKurotsuki/extensions).
