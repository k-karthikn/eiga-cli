# Task: Add Alternate-language Movie Support
- **Status:** DONE
- **Created:** 2026-11-27

## Objective
Add support for Alternate-language movies via the new `--alternate-language` CLI flag.

## Steps
1. Understand the project by reading `docs/` and the related source code.
2. Add the new `--alternate-language` flag (requires `--search` / `-s`).
3. Configure `--alternate-language` to target the `source-b` provider using the endpoint `https://source-b.green/movie/hollywood-movies-in-alternate-language/`.
4. Reuse the existing `source-b` pagination and scraping logic.
5. Add the `/movie/hollywood-movies-in-alternate-language/` path to `config/config.json` instead of hardcoding it.
6. Handle the `--year` (`-y`) flag appropriately: since this endpoint does not follow a year-based URL pattern like `"source-b_by_year_dubbed": "/regional-{year}-localized-movies/"`, either use the provided year strictly for filtering/verifying search results or ignore it.
7. Do not support `--localized` with `--alternate-language` for now—only implement `--alternate-language`.
8. Do not create a new provider, since `source-b` already hosts Alternate-language movies at this endpoint; reuse the existing scrapers, crawlers, and resolution logic to get the final URL.