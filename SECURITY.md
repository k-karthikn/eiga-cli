# Security and legal contact

## Supported versions

Security fixes are applied to the latest release on `main` (currently the
`1.0.x` line). Older releases are not maintained.

## Reporting a vulnerability

Please **do not** open a public issue for a security problem.

- Preferred: use GitHub's private vulnerability reporting at
  <https://github.com/k-karthikn/eiga-cli/security/advisories/new>.
- Include affected version/commit, reproduction steps, and impact.

We will acknowledge reports, investigate, and coordinate a fix and disclosure.
Because the core runs extensions in-process, reports about malicious or
tampering extensions are in scope for guidance even though the extension code is
supplied by third parties.

## Reporting illegal or infringing content

`eiga-cli` does not host or bundle media sources. Source/catalogue logic lives in
external extensions. If you believe a repository artifact, documentation, or
release in this project infringes your rights or violates policy:

1. Open a GitHub issue titled `Takedown request`, or use the repository
   maintainer contact listed in `PKGBUILD`.
2. Identify the exact file, release asset, tag, or URL and the basis of the
   request.
3. We will review and remove or disable the offending artifact from the current
   tree and, where feasible, from releases.

Do not include your private personal information in a public issue; ask for a
private channel first.

## Scope

- **Core (`eiga_cli/`, `config/`, installers):** in scope for this project.
- **Extensions:** third-party code with its own maintainers. Report issues to the
  extension source. The core only installs, verifies checksums of, and loads
  them.
- **Media content:** not hosted or distributed by this project.

See [docs/acceptable-use.md](docs/acceptable-use.md) for the acceptable-use
policy and [docs/extension-distribution.md](docs/extension-distribution.md) for
the extension trust model.

## Release verification

- Release downloads are verified by SHA-256 checksums (`SHA256SUMS`).
- When a release also includes `SHA256SUMS.minisig`, verify it with minisign
  using the project's published release public key (see `docs/verification.md`).
- Checksums prove **integrity** (the file was not altered after publication).
  A valid signature proves **publisher authenticity** when you trust the public
  key.
- The `v1.0.0` release predates the signing/pin-ordering workflow fix and is
  checksum-only; do not rewrite published tags. Prefer `v1.0.1+` for
  signature-capable verification.

This document is a project policy, not legal advice.
