from __future__ import annotations

import argparse
import asyncio
import os
import sys
from contextlib import AsyncExitStack, nullcontext
from pathlib import Path
from typing import Any
from urllib.request import Request

import httpx

from .api.cache import CatalogueCache
from .api.errors import EigaError, ExtensionError, SelectionCancelled
from .api.fetch import Scraper
from .api.prompts import Prompts, add_search_args, choose_search_result
from .api.resolve import ResolveSpec, resolve_chain
from .api.types import Link, MediaRequest, SearchProvider, SearchResult
from .cli import _extract_globals, parse_argv
from .config import Config
from .explore import SearchTask, coverage, fan_out, merge_with_stats
from .extensions.loader import load_extensions
from .extensions.context import ExtensionAccess, ExtensionContext, ExtensionInfo
from .extensions.registry import ExtensionRegistry
from .logger import Logger
from .media import Media
from .player import player_main
from .ui import console, detail, error, info, status, status_style, success, warn
from .utils import safe_header_items


def _print_extensions(result) -> None:
    from rich.table import Table
    from .ui import format_status

    roots = result.roots or ([result.root] if result.root else [])
    if len(roots) == 1:
        info(f"Extension directory: {roots[0]}")
    elif roots:
        info("Extension directories:")
        for r in roots:
            detail(f"  - {r}")
    else:
        info("Extension directory: (none)")
    if not result.extensions:
        warn("No extensions found.")
        info("Set extensions_dir in config, or pass --extensions-dir PATH.")
        return
    table = Table(show_header=True, header_style="header")
    table.add_column("ID", style="label")
    table.add_column("Status")
    table.add_column("Commands")
    table.add_column("Name")
    for ext in result.extensions:
        commands = ", ".join(spec.name for spec in result.registry.by_extension.get(ext.manifest.id, [])) or "—"
        label = format_status(ext.status)
        st_style = status_style(ext.status)
        status_text = f"[{st_style}]{label}[/{st_style}]"
        if ext.error:
            status_text += f"\n[muted]{ext.error}[/muted]"
        table.add_row(ext.manifest.id, status_text, commands, ext.manifest.name)
    console.print("")
    console.print(table)


def _print_version() -> None:
    from .self_cmd import format_version_line
    print(format_version_line())


def _print_extension_info(result, ext_id: str) -> int:
    for ext in result.extensions:
        if ext.manifest.id == ext_id:
            info(f"ID: {ext.manifest.id}")
            info(f"Name: {ext.manifest.name}")
            info(f"Version: {ext.manifest.version}")
            info(f"API: {ext.manifest.api}")
            info(f"Status: {ext.status}")
            info(f"Path: {ext.manifest.path}")
            info(f"Description: {ext.manifest.description}")
            if ext.manifest.requires:
                info(f"Requires: {', '.join(ext.manifest.requires)}")
            if ext.error:
                error(f"Error: {ext.error}")
            commands = result.registry.by_extension.get(ext.manifest.id, [])
            if commands:
                info("Commands:")
                for spec in commands:
                    aliases = f" (aliases: {', '.join(spec.aliases)})" if spec.aliases else ""
                    console.print(f"  - {spec.name}{aliases}: {spec.help}")
            return 0
    error(f"Unknown extension: {ext_id}")
    return 2


def _resolve_extensions_dirs(config: Config, override: str | list[str] | None) -> list[Path]:
    if override:
        if isinstance(override, str):
            items = [override]
        else:
            items = list(override)
        dirs: list[Path] = []
        for item in items:
            # Support pathsep-separated values for convenience.
            for part in str(item).split(os.pathsep):
                part = part.strip()
                if part:
                    dirs.append(Path(part).expanduser())
        # Deduplicate preserving order.
        seen: set[Path] = set()
        unique: list[Path] = []
        for d in dirs:
            if d in seen:
                continue
            seen.add(d)
            unique.append(d)
        return unique
    return list(config.core.extensions_dirs)


def _build_command_parser(registry: ExtensionRegistry, command_name: str):
    spec = registry.resolve(command_name)
    if spec is None:
        return None, None
    parser = argparse.ArgumentParser(prog=f"eiga-cli {spec.name}", description=spec.description or spec.help)
    spec.configure(parser)
    # global convenience flags accepted after command too
    parser.add_argument("-p", "--play", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("-d", "--download", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--print-url", action="store_true", help=argparse.SUPPRESS)
    return parser, spec


def _extension_context_inputs(config: Config, registry: ExtensionRegistry,
                              extension_id: str,
                              extra_defaults: dict[str, Any] | None = None):
    """Merge manifest/provider defaults and config, and prepare per-extension info."""
    manifest = registry.manifests.get(extension_id)
    if manifest is None:
        raise ExtensionError(f"Extension metadata missing for {extension_id}")
    merged = dict(manifest.defaults)
    if extra_defaults:
        merged.update(extra_defaults)
    merged.update(config.extension_settings(extension_id))
    ext_info = ExtensionInfo(id=manifest.id, name=manifest.name, version=manifest.version,
                             api=manifest.api, description=manifest.description,
                             path=manifest.path or Path("."), manifest=manifest)
    headers = dict(config.headers)
    for key, value in safe_header_items(merged.get("headers")):
        headers[key] = value
    return manifest, merged, ext_info, headers


def _build_extension_context(config: Config, ext_info: ExtensionInfo, settings: dict[str, Any],
                             client: httpx.AsyncClient, modules: dict,
                             download: bool) -> ExtensionContext:
    cache_dir = config.core.cache_dir / "extensions" / ext_info.id / "catalogue"
    data_dir = config.core.cache_dir / "extensions" / ext_info.id / "data"
    cache = CatalogueCache(cache_dir, ttl_seconds=config.core.cache_ttl_seconds)
    return ExtensionContext(
        extension=ext_info,
        config=config.core,
        settings=settings,
        http=client,
        scraper=Scraper(),
        cache=cache,
        prompts=Prompts(),
        log=Logger,
        console=console,
        download=download,
        data_dir=data_dir,
        cache_dir=cache_dir.parent,
        extensions=ExtensionAccess(modules),
    )


def _finalize_media(config: Config, result: MediaRequest, client: httpx.AsyncClient,
                    headers: dict[str, str], download: bool, print_url: bool,
                    player: str | None = None, ask: bool | None = None) -> int:
    # Assemble headers/cookies for the final URL.
    final_headers = dict(headers)
    for key, value in safe_header_items(result.headers):
        final_headers[key] = value
    if result.referer:
        final_headers["Referer"] = result.referer
    cookie_request = Request(result.url)
    client.cookies.jar.add_cookie_header(cookie_request)
    cookie = cookie_request.get_header("Cookie")
    if cookie:
        final_headers["Cookie"] = cookie

    media = Media(result.url, result.title, config.download_path, final_headers,
                  kind=result.kind, fallbacks=tuple(result.fallbacks),
                  player=player, ask=ask)
    # filename hint: if provided, set output path name safely
    if result.filename:
        safe = Media._safe_name(Path(result.filename).stem)
        suffix = Path(result.filename).suffix or Path(media.filename).suffix or ".mp4"
        name = safe + suffix.lower()
        media.filename = name
        media.output_path = Media._available_path(media.download_dir / name)

    if print_url:
        print(media.url)
        return 0

    # Polished summary
    try:
        kind_label = "Stream" if result.kind == "stream" else ("Magnet" if str(result.url).startswith("magnet:") else "Media")
        info(f"Resolved ({kind_label}): {result.title or 'Untitled'}")
    except Exception:
        pass
    console.print(f"URL: {media.url}", markup=False, soft_wrap=True)
    action = "Download" if download else ("Open stream in player" if result.kind == "stream" else "Play in player")
    return 0 if media.process(download) else 1


async def _run_command(config: Config, registry: ExtensionRegistry, modules: dict, spec, args,
                       download: bool, *, print_url: bool = False,
                       player: str | None = None, ask: bool | None = None) -> int:
    manifest, merged, ext_info, headers = _extension_context_inputs(
        config, registry, spec.extension_id)

    async with httpx.AsyncClient(follow_redirects=True, timeout=30, headers=headers) as client:
        ctx = _build_extension_context(config, ext_info, merged, client, modules, download)
        result = await spec.handler(ctx, args)
        if not isinstance(result, MediaRequest):
            raise ExtensionError(f"Extension {spec.extension_id!r} returned an invalid result")
        return _finalize_media(config, result, client, headers, download, print_url,
                               player=player, ask=ask)


def _explore_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="eiga-cli explore",
        description="Search every installed extension in parallel and pick one result.",
    )
    add_search_args(parser)
    return parser


def _has_search_flag(argv: list[str]) -> bool:
    return any(token in ("-s", "--search") or token.startswith("--search=")
               for token in argv)


def _is_explore_invocation(argv: list[str], registry: ExtensionRegistry) -> bool:
    """True when argv asks for global search rather than a registered command.

    Only the first token can name a command. A search flag in front of it means
    global search even when the query text happens to equal a command or alias,
    so a one-word search is never mistaken for the command spelled the same way.
    """
    if not argv:
        return False
    if argv[0] == "explore":
        return True
    known = set(registry.commands) | set(registry.aliases) | {"extensions", "self", "explore"}
    if argv[0] in known:
        return False
    return _has_search_flag(argv)


def _format_coverage(outcomes, merge_stats=None) -> str:
    parts: list[str] = []
    for source, count, state in coverage(outcomes):
        shown = merge_stats.shown_label(source, count) if merge_stats is not None else str(count)
        if state == "ok":
            parts.append(f"[{status_style('ok')}]✓ {source} {shown}[/{status_style('ok')}]")
        elif state == "timeout":
            parts.append(f"[{status_style('warning')}]✗ {source} (timeout)[/{status_style('warning')}]")
        else:
            parts.append(f"[{status_style('error')}]✗ {source} (error)[/{status_style('error')}]")
    return "  ".join(parts)


def _provider_label(registry: ExtensionRegistry, provider: SearchProvider) -> str:
    manifest = registry.manifests.get(provider.extension_id)
    if manifest is not None and manifest.name:
        return manifest.name
    return provider.id


def _unique_label(label: str, used: dict[str, int]) -> str:
    count = used.get(label, 0)
    used[label] = count + 1
    return label if count == 0 else f"{label} ({count + 1})"


async def _run_explore(config: Config, result, globals_, args: argparse.Namespace) -> int:
    providers = [provider for provider in result.registry.search_providers.values()
                 if not provider.aggregate]
    if not providers:
        if not result.extensions:
            warn("No extensions are installed, so global search has no sources.")
            info("Install extensions with: eiga extensions install <git-url> [--ref TAG]")
        else:
            warn("Installed extensions do not expose global search providers.")
            info("Update them to a provider-capable version, or run a command explicitly.")
        return 1

    query = " ".join(args.search or []).strip()
    if not query:
        warn("Enter a search query, for example: eiga -s \"movie title\"")
        return 2

    download = not globals_.play
    console_status = status if sys.stderr.isatty() else nullcontext

    async with AsyncExitStack() as stack:
        contexts: dict[str, ExtensionContext] = {}
        headers_by_provider: dict[str, dict[str, str]] = {}
        tasks: list[SearchTask] = []
        providers_by_source: dict[str, SearchProvider] = {}
        used_labels: dict[str, int] = {}

        for provider in providers:
            manifest, merged, ext_info, headers = _extension_context_inputs(
                config, result.registry, provider.extension_id,
                extra_defaults=dict(provider.defaults))
            client = await stack.enter_async_context(
                httpx.AsyncClient(follow_redirects=True, timeout=30, headers=headers))
            contexts[provider.id] = _build_extension_context(
                config, ext_info, merged, client, result.modules, download)
            headers_by_provider[provider.id] = headers
            source = _unique_label(_provider_label(result.registry, provider), used_labels)
            providers_by_source[source] = provider

            def make_run(provider=provider, context=contexts[provider.id]):
                async def run() -> list[SearchResult]:
                    year = args.year if "year" in provider.supports else None
                    found = await provider.search(context, query, year)
                    return [item for item in (found or []) if isinstance(item, SearchResult)]
                return run

            tasks.append(SearchTask(source=source, run=make_run()))

        with console_status("Searching installed extensions..."):
            outcomes = await fan_out(tasks)

        merged_results, merge_stats = merge_with_stats(
            outcomes,
            per_source=config.core.search_per_source,
            max_results=config.core.search_max_results,
            query=query,
            year=args.year,
        )
        console.print(_format_coverage(outcomes, merge_stats))
        for outcome in outcomes:
            if outcome.error:
                detail(f"{outcome.source}: {outcome.error}")
        truncated = [(source, merge_stats.provider[source], merge_stats.shown.get(source, 0))
                     for source in merge_stats.provider
                     if merge_stats.truncated(source)]
        if truncated:
            summary = ", ".join(f"{source} {shown}/{total}" for source, total, shown in truncated)
            info(f"Showing a capped list for: {summary}. Set search.per_source/search.max_results to 0 to disable limits.")

        if not merged_results:
            warn("No results found across the installed extensions.")
            return 1

        provider_by_result: dict[int, SearchProvider] = {}
        for outcome in outcomes:
            provider = providers_by_source.get(outcome.source)
            if provider is None:
                continue
            for item in outcome.results:
                provider_by_result[id(item)] = provider

        labels = [f"[{item.source}] {item.title}" for item in merged_results]
        if sys.stdin.isatty() and not globals_.print_url:
            chosen = await choose_search_result(
                "Select a result (type to filter):", merged_results, labels=labels)
        else:
            chosen = merged_results[0]
            detail(f"Selected: {labels[0]}")

        provider = provider_by_result.get(id(chosen))
        if provider is None:
            error("Internal error: the selected result has no source provider.")
            return 1
        ctx = contexts[provider.id]
        headers = headers_by_provider[provider.id]

        request = None
        if provider.resolve is not None:
            request = await provider.resolve(ctx, chosen)
            if request is not None and not isinstance(request, MediaRequest):
                raise ExtensionError(
                    f"Search provider {provider.id!r} returned an invalid resolve result")
        if request is None:
            link = Link(chosen.title, chosen.url, chosen.referer)
            resolved = await resolve_chain(ctx.http, ctx.scraper, ctx.cache, link, ResolveSpec())
            request = MediaRequest(
                url=resolved.url,
                title=chosen.title or resolved.title,
                referer=resolved.referer,
                kind=chosen.kind or "media",
            )
        return _finalize_media(config, request, ctx.http, headers, download,
                              globals_.print_url,
                              player=globals_.player, ask=globals_.ask)


def _run_player_action(argv: list[str]) -> int:
    """Run a standalone player action (config/default) with a clear error."""
    try:
        return player_main(argv)
    except RuntimeError as exc:
        error(str(exc))
        return 1


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    # Internal player modes must bypass normal parsing.
    if argv[:1] and argv[0] in ("--_yt-dlp", "--_play"):
        return player_main(argv)

    try:
        config = Config()

        # Built-in commands that do not load extension code.
        globals_preview, rest_preview = _extract_globals(argv)
        if globals_preview.show_version:
            _print_version()
            return 0
        if globals_preview.default_player is not None:
            return _run_player_action(["--default-player", globals_preview.default_player])
        if globals_preview.show_player_config:
            return _run_player_action(["--show-config"])
        if rest_preview and rest_preview[0] == "extensions":
            from .extensions.manager import cli_main as extensions_cli_main
            resolved = _resolve_extensions_dirs(config, globals_preview.extensions_dir)
            primary = resolved[0] if resolved else (config.core.extensions_dir or Path("."))
            return extensions_cli_main(
                rest_preview[1:],
                primary,
                config.config_path,
            )
        if rest_preview and rest_preview[0] == "self":
            from .self_cmd import cli_main as self_cli_main
            return self_cli_main(rest_preview[1:])

        roots = [] if globals_preview.no_extensions else _resolve_extensions_dirs(
            config, globals_preview.extensions_dir
        )
        load_result = load_extensions(roots)

        # --help with no command: print custom help including dynamic commands.
        if ("--help" in argv or "-h" in argv):
            # if command-specific help, let command parser handle later
            tokens = [a for a in rest_preview if not a.startswith("-")]
            cmd = tokens[0] if tokens else None
            if cmd in ("extensions", "self"):
                pass  # handled above / by command itself
            elif cmd == "explore":
                _explore_parser().print_help()
                return 0
            elif cmd is None or load_result.registry.resolve(cmd) is None:
                from .cli import build_global_parser
                commands = [(spec.name, spec.help, spec.aliases) for spec in load_result.registry.commands.values()]
                parser = build_global_parser(commands)
                parser.print_help()
                if not load_result.extensions:
                    resolved = ", ".join(str(p) for p in (load_result.roots or [])) or "(none)"
                    warn(f"No extensions loaded. Configure extensions_dirs/extensions_dir or use --extensions-dir. Resolved: {resolved}")
                return 0

        # Global search is the default when a search is present and no command was named.
        if _is_explore_invocation(rest_preview, load_result.registry):
            explore_argv = rest_preview[1:] if rest_preview and rest_preview[0] == "explore" else rest_preview
            parser = _explore_parser()
            try:
                explore_args = parser.parse_args(explore_argv)
            except SystemExit as exc:
                return int(exc.code) if isinstance(exc.code, int) else 2
            return asyncio.run(_run_explore(config, load_result, globals_preview, explore_args))

        ns, globals_, command, command_argv = parse_argv(argv, load_result.registry)

        if globals_.list_extensions or ns.list_extensions:
            _print_extensions(load_result)
            return 0
        if globals_.extension_info or ns.extension_info:
            return _print_extension_info(load_result, globals_.extension_info or ns.extension_info)

        if command is None:
            # No command. Show help.
            from .cli import build_global_parser
            commands = [(spec.name, spec.help, spec.aliases) for spec in load_result.registry.commands.values()]
            parser = build_global_parser(commands)
            parser.print_help()
            return 2

        parser, spec = _build_command_parser(load_result.registry, command)
        if parser is None or spec is None:
            error(f"Unknown command: {command}")
            return 2
        try:
            cmd_args = parser.parse_args(command_argv)
        except SystemExit as exc:
            return int(exc.code) if isinstance(exc.code, int) else 2

        # command-level play/download override
        download = not globals_.play
        if getattr(cmd_args, "play", False):
            download = False
        if getattr(cmd_args, "download", False):
            download = True
        if globals_.play and globals_.download:
            error("--play and --download cannot be used together.")
            return 2

        print_url = globals_.print_url or getattr(cmd_args, "print_url", False)
        return asyncio.run(
            _run_command(config, load_result.registry, load_result.modules, spec, cmd_args, download,
                         print_url=print_url, player=globals_.player, ask=globals_.ask)
        )

    except KeyboardInterrupt:
        warn("Interrupted.")
        return 130
    except SelectionCancelled as exc:
        warn(str(exc) or "Selection cancelled.")
        return 130
    except (EigaError, ValueError) as exc:
        error(str(exc))
        return 1
