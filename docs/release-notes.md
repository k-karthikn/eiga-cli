# Release notes draft (extension-runtime refactor)

> Draft for the next release after the extension-runtime refactor. Validate live/manual behavior before publishing.

## Breaking changes

- **Source-specific CLI flags removed from core.** Old flags such as `--localized`, `--english`, `--localized`, `--redacted-source`, and provider-coupled `-s/-y/--latest` top-level usage are no longer part of the core parser. Use extension commands instead (see migration).
- **Core is source-neutral.** `eiga_cli/` and `config/config.json` contain no site/provider-specific domains, selectors, or endpoints. Source logic lives in extensions.
- **Config schema is v2.** Core config now uses `schema_version`, `extensions_dir`, `download_path`, `headers`, `cache_ttl_seconds`, and `extensions.<id>`. Old provider keys (`domains`, `endpoints`, `junk_titles`) are ignored by core.
- **Provider implementations removed from core.** `src/providers/*` provider classes are gone. Legacy `src/*` runtime modules remain as deprecated re-export shims through **0.7.x** and are scheduled for removal in **0.8.0**.

## Added

- Extension runtime: manifest discovery/validation, command registration, dependency ordering, and `ExtensionContext`.
- Public extension SDK: `eiga_cli.api` (`MediaRequest`, `Link/Page`, `Scraper`, prompt/cache/resolve helpers, errors).
- Built-in extension manager command: `eiga-cli extensions install|list|update|remove`.
- New extension-focused docs: architecture, CLI, API, manifest, starter, distribution, migration, verification.
- Reference extensions are ported to `extensions` (`redacted-source`, `redacted-source`, `localized`, `redacted-source`).

## Migration summary

| Old | New |
|---|---|
| `eiga-cli --localized -s leo -y 2023` | `eiga-cli redacted-source -s leo -y 2023` |
| `eiga-cli --localized --latest` | `eiga-cli redacted-source --latest` |
| `eiga-cli --english -s "avatar" -y 2009` | `eiga-cli redacted-source --english -s "avatar" -y 2009` |
| `eiga-cli --localized --localized -s "spider man"` | `eiga-cli localized -s "spider man"` |
| `eiga-cli --redacted-source -s "jjk" --play` | `eiga-cli redacted-source -s "jjk" --play` |

Install extensions into the configured extensions dir:

```bash
eiga-cli extensions install https://github.com/HaimiyaKurotsuki/extensions.git
eiga-cli --list-extensions
```

See [migration.md](migration.md) and [extension-distribution.md](extension-distribution.md).

## Compatibility / deprecations

- Supported Python: 3.10–3.13.
- `src/*` imports are deprecated shims (removal 0.8.0); use `eiga_cli` / `eiga_cli.api`.
- `src.argparser.ArgParse` exits with a migration hint; `src.providers` has no provider classes.
- Live/manual playback and real-site verification remain maintainer-run before release.
