# Extension Manifest

Each extension directory must contain `eiga-extension.json`.

```json
{
  "schema_version": 1,
  "id": "redacted-source",
  "name": "redacted-source",
  "version": "0.2.0",
  "api": ">=1.1,<2.0",
  "description": "localized catalogue extension",
  "module": "eiga_ext_redacted-source",
  "entrypoint": "register",
  "requires": [],
  "defaults": {}
}
```

## Fields

- `schema_version` (required): currently `1`
- `id` (required): `[a-z0-9][a-z0-9_-]*`, unique
- `name`, `version`, `description` (required)
- `api` (required): core API range (`1.0`, `1.x`, or `>=1.0,<2.0`). Extensions that register a search provider should require API 1.1: `>=1.1,<2.0`. Older ranges still load against core 1.1.
- `module` (required): importable Python module
- `entrypoint` (optional): callable name, default `register`
- `requires` (optional): extension ids that must load first
- `defaults` (optional): default settings merged into `ctx.settings`

Invalid manifests are reported by `--list-extensions` and do not block other extensions.
