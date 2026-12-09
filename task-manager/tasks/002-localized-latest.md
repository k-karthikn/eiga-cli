# Task: Support localized Latest Releases
- **Status:** TODO
- **Created:** 2026-11-27

## Objective
Support the `--regional --localized --latest` flag combination in a future release.

## Steps / Checklist
- [ ] Find the source-b endpoint that lists latest localized releases.
- [ ] Add a `latest` branch to the source-b provider's `list_movies` method.
- [ ] Allow the combination in `src/argparser.py` and update its validation.
- [ ] Add provider and CLI tests for the new combination.
- [ ] Update `README.md` flag documentation.
