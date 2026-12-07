# Task: Built-in explore / global search (epic)

- **Status:** IN_PROGRESS
- **Created:** 2026-12-07
- **Updated:** 2026-12-07
- **Priority:** P1 (new capability)
- **Type:** Epic / super task
- **Repos:** `eiga-cli` (core) + `extensions`
- **Branches:** `feat/explore-v1`, then `feat/explore-v2`
- **Milestones:** v1 = global search without metadata; v2 = metadata disambiguation

## Objective

Let a user search **without naming an extension** (`eiga -s "spider"`). Search all
installed extensions in parallel and present a single flat `[source]` result list.
Ship this in two milestones:

- **v1:** direct fan-out of the raw query (no metadata source). Unblocked; no keys/ToS risk.
- **v2:** optional metadata stage (IMDb suggestion → Cinemeta fallback) that resolves the
  query to one title/year before fan-out, with disambiguation.

This is a **core feature**, not an installable manifest extension: it is the default route
when no command is given, must work with zero extensions, and must not break when a source
extension is removed.

## Architecture recap

```
query ─► [ metadata resolve (v2, optional) ] ─► fan-out to providers ─► merge ─► flat [source] picker ─► resolve
```

- v1 skips the metadata stage: `query` goes straight to fan-out.
- v2 inserts `search_metadata()` + disambiguation before fan-out; the rest is unchanged.
- Extensions expose their existing search as a **non-interactive provider**; core
  orchestrates. Core never calls interactive handlers or extension private modules.

## Global constraints (apply to every subtask)

1. **Core neutrality:** CI runs `rg -i "redacted-source|redacted-source|redacted-source|localized|localized|english" eiga_cli config/config.json`
   and fails on a match. Core must contain **no source names and no per-extension branches**;
   behavior differences are declared by extensions via capability flags.
2. **Additive API:** the provider capability is optional. Bump `API_VERSION` `1.0 → 1.1`.
   Existing extensions declaring `>=1.0,<2.0` still load; extensions using the new provider
   declare `>=1.1,<2.0`. No API 2.0 break.
3. **Do not touch `Link`.** Add a separate `SearchResult`; convert at the adapter boundary.
4. **Import-safety:** importing the new modules must not change CLI behavior; UI/prompt code
   stays out of the engine modules.
5. **Fail soft:** one extension failing/timing out must not block results; per-task timeout +
   partial results + coverage summary.
6. **Feature branch + PR:** land each milestone via PR after CI is green and manual
   verification passes. No direct pushes to `main`.
7. **Two releases:** v1 minor release after `038`; v2 minor release after `041`.

## Subtasks

| ID | Task | Repo | Depends on | Milestone |
| :--- | :--- | :--- | :--- | :--- |
| [032](032-core-search-provider-contract.md) | Core search-provider contract and result types | eiga-cli | — | v1 |
| [033](033-core-explore-fanout-engine.md) | Core explore fan-out and merge engine | eiga-cli | 032 | v1 |
| [034](034-extension-search-adapters.md) | Extension search adapters for explore | extensions | 032 | v1 |
| [035](035-extension-ci-tag-and-pinning.md) | Extension repo CI, tag, and pinning | extensions | 034 | v1 |
| [036](036-core-explore-command-routing.md) | Core explore command routing and picker | eiga-cli | 032, 033, 034 | v1 |
| [037](037-explore-v1-docs.md) | Docs for explore v1 and provider API | both | 032, 034, 036 | v1 |
| [038](038-verify-merge-release-explore-v1.md) | Verify, merge, and release explore v1 | both | 033–037 | v1 |
| [039](039-core-metadata-providers.md) | Core metadata providers for explore v2 | eiga-cli | 032, 038 | v2 |
| [040](040-wire-metadata-disambiguation.md) | Wire metadata disambiguation into explore | eiga-cli | 036, 039 | v2 |
| [041](041-verify-merge-release-explore-v2.md) | Verify, merge, and release explore v2 | both | 039, 040 | v2 |

## Execution order

1. **032** (contract) — foundation for everything.
2. **033** (engine) and **034** (adapters) can proceed in parallel after 032.
3. **035** (extension CI/tag) after 034.
4. **036** (routing/picker) after 032 + 033; live-tested with 034.
5. **037** (docs) in parallel with 036.
6. **038** → v1 release.
7. **039** (metadata) after v1 ships.
8. **040** (v2 wiring) after 036 + 039.
9. **041** → v2 release.

**Cross-repo note:** extensions CI needs the new API importable. Either land the inert
contract (032) on `main` early, or pin extensions CI to the `feat/explore-v1` ref until v1
releases. Decide in 032/035; do not let it deadlock.

## Definition of done (epic)

- [x] `eiga -s "<query>"` with no command searches all installed providers and shows one
      flat `[source]` list, with a coverage summary.
- [x] A dead/slow provider degrades to partial results; it never blocks the list.
- [x] Zero extensions shows a clear install hint; only watch/download is blocked.
- [ ] v2: ambiguous queries get a metadata disambiguation picker; `-y` bypasses it;
      non-interactive mode picks the top candidate; metadata failure falls back to raw fan-out.
- [x] Core stays source-neutral; API is 1.1 and additive.
- [x] Tests cover engine, routing, providers (v1); metadata tests remain for v2.
- [x] v1 released from `main` with green CI and updated docs; v2 pending.

## Risks / watch items

- **Query-shape differences** (query-only vs query+year; year as text vs catalogue path vs
  filter) — owned by capability flags, not core logic.
- **Crawl latency** in redacted-source/redacted-source — timeout + coverage summary are the mitigation.
- **IMDb suggestion** is undocumented and ToS-restricted — v2 must degrade to v1 behavior.
- **Core neutrality check** catches accidental source coupling — treat as a design guardrail.
- **Extensions release ordering** — CI must be able to import the 1.1 API before v1 releases.

## Progress log

- 2026-12-07 — 032–037 implemented on `feat/explore-v1`: API 1.1 contract
  (`SearchResult`, `add_search_provider`), pure fan-out engine, adapters in all four
  extensions (manifests bumped to `0.2.0` / `>=1.1,<2.0`), extensions CI + pin docs,
  core routing/`explore` command/picker, and v1 docs. Verification/release tracked in 038.
- 2026-12-07 — v1 shipped: PR #7 merged (core `cc4994a`), release `v0.9.0` published
  with `SHA256SUMS`; `extensions` repo created, PR #1 merged, tag `v0.2.0` pushed,
  and the pinned install smoke-tested against the released binary. Live fan-out
  (`-s spider`) returned redacted-source/redacted-source results; redacted-source returned 0 for the raw query.
  Next: v2 (039–041).

## Decisions log

- 2026-12-07 — Core feature (not manifest extension); flat `[source]` layout; metadata layer
  optional and deferred to v2; keyless IMDb suggestion default with Cinemeta fallback;
  TMDB/OMDb optional keyed; core-neutral capability flags; two releases.
