# Task: Built-in explore / global search (epic)

- **Status:** DONE
- **Created:** 2026-12-07
- **Updated:** 2026-12-07
- **Priority:** P1 (new capability)
- **Type:** Epic / super task
- **Repos:** `eiga-cli` (core) + `extensions`
- **Branches:** `feat/explore-v1`, `feat/search-quality`, then `feat/explore-v2`
- **Milestones:** v1 = global search without metadata; v1.1 = search quality/performance;
  v2 = metadata disambiguation

## Objective

Let a user search **without naming an extension** (`eiga -s "spider"`). Search all
installed extensions in parallel and present a single flat `[source]` result list.
Ship this in three milestones:

- **v1:** direct fan-out of the raw query (no metadata source). Unblocked; no keys/ToS risk.
- **v1.1:** fix result truncation and prompt UX, relax catalogue title matching, parallelize
  catalogue crawling, and harden transient HTTP retries.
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
7. **Releases:** v1 minor after `038`; v1.1 quality release after `047`; v2 minor after `041`.
8. **No source-specific fixes:** truncation, matching, crawling, and retry changes are core
   behavior. Extensions only add endpoints or provider-specific prompt labels.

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
| [042](042-global-search-result-truncation.md) | Fix global search result truncation before the picker | eiga-cli | 033, 036, 038 | v1.1 |
| [043](043-smart-query-matching.md) | Smart query matching for catalogue search | eiga-cli | 032, 038, 042 | v1.1 |
| [044](044-concurrent-catalogue-crawl.md) | Bounded concurrent catalogue crawling | eiga-cli | 043 | v1.1 |
| [045](045-transient-http-retry.md) | Harden transient HTTP fetching (503/429) | eiga-cli | 038 | v1.1 |
| [046](046-interactive-picker-ux.md) | Interactive picker and stream-prompt UX | both | 036, 042 | v1.1 |
| [047](047-verify-merge-release-search-quality.md) | Verify, merge, and release search quality v1.1 | both | 042–046 | v1.1 |
| [048](048-extension-native-search-endpoints.md) | Optional native search endpoints for catalogue extensions | extensions | 034, 038 | v1.1 (stretch) |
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
7. **042** (truncation) first: it is a user-visible v1 correctness bug.
8. **043** (matching), **045** (retry), and **046** (picker UX) can proceed in parallel
   after 042.
9. **044** (concurrency) after 043 to avoid conflicting edits in `crawl.py`.
10. **048** (native endpoints) is a stretch performance spike; run after 044 if time allows.
11. **047** → v1.1 release.
12. **039** (metadata) after v1.1 ships.
13. **040** (v2 wiring) after 036 + 039.
14. **041** → v2 release.

**Cross-repo note:** v1 shipped with extensions CI pinned to core `v0.9.0`. If v1.1 changes
only core, keep that pin until the v1.1 core tag exists, then update the extensions workflow
and re-run its CI. If v1.1 changes extension code (046/048), release extensions and bump the
tag together with the core release.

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
- [x] v1.1: the picker contains every non-aggregate provider result within configured limits;
      filtering by a year finds a result that exists in the named command.
- [x] v1.1: catalogue matching tolerates `spiderman` / `spider brand new day`, and crawling
      is concurrent and deterministic.
- [x] v1.1: transient 5xx/429 retries recover when possible and fail soft otherwise.
- [x] v1.1: zero-match picker input re-prompts instead of cancelling; stream prompt is clear.

## Risks / watch items

- **Query-shape differences** (query-only vs query+year; year as text vs catalogue path vs
  filter) — owned by capability flags, not core logic.
- **Crawl latency** in redacted-source/redacted-source — timeout + coverage summary are the mitigation;
  v1.1 parallelizes pagination and adds a configurable retry policy.
- **Per-source truncation** — the v1 `merge()` cap of 15 can hide a result the named command
  can reach; tracked as 042.
- **Strict title matching** — contiguous normalized substring misses `spiderman` vs
  `spider man`; tracked as 043.
- **Upstream 503/429** — redacted-source can return real 503s behind Cloudflare; core retries are
  bounded and must never block other sources; tracked as 045.
- **Picker zero-match** — InquirerPy returns `None` when Enter is pressed with no matches;
  v1 treats it as cancellation; tracked as 046.
- **IMDb suggestion** is undocumented and ToS-restricted — v2 must degrade to v1 behavior.
- **Core neutrality check** catches accidental source coupling — treat as a design guardrail.
- **Extensions release ordering** — CI must be able to import the API version before the
  corresponding core release; pin to the released tag after each core release.

## Progress log

- 2026-12-07 — 032–037 implemented on `feat/explore-v1`: API 1.1 contract
  (`SearchResult`, `add_search_provider`), pure fan-out engine, adapters in all four
  extensions (manifests bumped to `0.2.0` / `>=1.1,<2.0`), extensions CI + pin docs,
  core routing/`explore` command/picker, and v1 docs. Verification/release tracked in 038.
- 2026-12-07 — v1 shipped: PR #7 merged (core `cc4994a`), release `v0.9.0` published
  with `SHA256SUMS`; `extensions` repo created, PR #1 merged, tag `v0.2.0` pushed,
  and the pinned install smoke-tested against the released binary. Live fan-out
  (`-s spider`) returned redacted-source/redacted-source results; redacted-source returned 0 for the raw query.
  Next was planned as v2 (039–041); field reports then inserted v1.1 (042–048).
- 2026-12-07 — post-v1 field reports verified:
  - global `spiderman` coverage says `redacted-source 26`, but the picker has 18 rows because
    `merge()` caps each source at 15; `Spider-Man: Brand New Day (2026)` is redacted-source result #19,
    so filtering `2026` gives `0/18` (tracked as 042);
  - catalogue matching is a contiguous substring (`spiderman` misses `Spider Man`), tracked
    as 043;
  - catalogue crawling is sequential per provider, tracked as 044;
  - redacted-source `503` is an upstream/Cloudflare response (fresh probes later returned 200), tracked
    as 045 for bounded retry;
  - zero-match Enter in the fuzzy picker returns `None` and cancels, tracked as 046.
  v1.1 tasks 042–048 added; v2 remains 039–041.

## Decisions log

- 2026-12-07 — Core feature (not manifest extension); flat `[source]` layout; metadata layer
  optional and deferred to v2; keyless IMDb suggestion default with Cinemeta fallback;
  TMDB/OMDb optional keyed; core-neutral capability flags; milestone releases v1 and v2,
  plus a v1.1 quality release after field reports.
- 2026-12-07 — v1.1 quality milestone: keep every provider result up to a high/configurable
  limit, use smart (compact/all-token/fuzzy) matching with a strict fallback, parallelize
  catalogue pagination with async workers (not threads/processes), and add bounded HTTP
  retries. Picker/stream prompt polish is part of the same release.

- 2026-12-07 — v1.1 search-quality implemented on `feat/search-quality`: 042 raised/configured
  global merge limits and truthful truncation reporting; 043 added smart/strict title matching
  in crawl+explore ranking; 044 added bounded concurrent catalogue crawling; 045 hardened
  transient HTTP retries (429/5xx/Retry-After, no 403/404 retry); 046 fixed picker zero-match
  re-prompt and clarified redacted-source stream prompt/cancel. 048 stretch probe found no confirmed native
  search endpoint; no endpoint invented. Core tests/verify/neutrality green; extensions tests green.

- 2026-12-07 — v1.1 released: core v0.10.0 (PR #8, release workflow green, SHA256SUMS verified) and extensions v0.3.0 (PR #2 merged, CI pin PR #3 merged, tag v0.3.0). Live smoke showed global spiderman fan-out returning redacted-source 26 results.
