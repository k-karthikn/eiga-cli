# Acceptable Use Policy

`eiga-cli` is a source-neutral, extension-driven media runtime. This policy
covers use of the project, its documentation, and the extension ecosystem it
supports. It is a community policy, not legal advice.

## What the project is

- The core resolves media through user-supplied extensions and hands results to
  playback/download tools.
- The project does **not** host, bundle, or provide media sources, catalogues,
  credentials, or DRM-circumvention tools.
- Extensions are third-party Python code and run in-process with the user's
  privileges. Installing one is an explicit trust decision.

## Acceptable use

Use `eiga-cli` only with content and sources you are legally allowed to access.
You are responsible for complying with copyright law, service terms, and the law
where you live.

## Prohibited use

Do not use this project or contribute to it in ways that:

- infringe copyright or distribute content without authorization,
- bypass DRM, paywalls, or access controls,
- include credentials, tokens, or private user data in extensions or configs,
- distribute malware, spyware, or code intended to harm users,
- involve unlawful, harmful, or abusive material.

## Extension authors and operators

- Extension authors are responsible for the legality of their sources and for
  not shipping secrets or malicious code.
- Operators who point `extensions_dir` at a repository or install extensions are
  responsible for that choice.
- The core records install checksums and resolved commits, and
  `eiga-cli extensions verify` flags modified installs. These are integrity aids,
  not a guarantee of legality or safety.

## Enforcement

The maintainers may:

- refuse contributions or remove documentation/artifacts that violate this
  policy or applicable law,
- remove or disable release assets where feasible,
- publish advisories for security issues.

Reports: see [../SECURITY.md](../SECURITY.md) for security and takedown contact.

## No warranty

The software is provided under the MIT License, without warranty. See
[../LICENSE](../LICENSE).
