from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Mapping

from ..api.errors import ExtensionError
from ..api.types import SEARCH_SUPPORTS, SEARCH_YEAR_MODES, SearchProvider

# Names owned by core. Extensions must not register these.
RESERVED_COMMANDS = frozenset({"extensions", "explore"})

_PROVIDER_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


@dataclass(frozen=True)
class CommandSpec:
    name: str
    help: str
    configure: Callable[[Any], None]
    handler: Callable[..., Awaitable[Any]]
    aliases: tuple[str, ...] = ()
    description: str = ""
    extension_id: str = ""


class ExtensionRegistry:
    def __init__(self) -> None:
        self.commands: dict[str, CommandSpec] = {}
        self.aliases: dict[str, str] = {}
        self.by_extension: dict[str, list[CommandSpec]] = {}
        self.manifests: dict[str, Any] = {}
        # Explore providers are a separate namespace from commands: an
        # extension can expose both without a name clash.
        self.search_providers: dict[str, SearchProvider] = {}
        self.search_providers_by_extension: dict[str, list[SearchProvider]] = {}

    def add_command(self, *, name: str, help: str, configure, handler,
                    aliases: tuple[str, ...] | list[str] = (), description: str = "") -> None:
        ext_id = getattr(self, "_current_extension_id", "")
        names = (name, *aliases)
        for item in names:
            if not item or not item.replace("-", "").replace("_", "").isalnum():
                raise ExtensionError(f"Invalid command name {item!r}")
            if item in RESERVED_COMMANDS:
                raise ExtensionError(f"Command name {item!r} is reserved by core")
            if item in self.commands or item in self.aliases:
                raise ExtensionError(f"Command conflict: {item!r} is already registered")
        spec = CommandSpec(name=name, help=help, configure=configure, handler=handler,
                           aliases=tuple(aliases), description=description, extension_id=ext_id)
        self.commands[name] = spec
        self.by_extension.setdefault(ext_id, []).append(spec)
        for alias in aliases:
            self.aliases[alias] = name

    def add_search_provider(self, id: str,
                            search: Callable[..., Awaitable[list]],
                            supports: tuple[str, ...] | list[str] = ("query",),
                            year_mode: str = "none",
                            aggregate: bool = False,
                            resolve: Callable[..., Awaitable[Any]] | None = None,
                            defaults: Mapping[str, Any] | None = None) -> SearchProvider:
        """Register an optional, non-interactive search provider.

        ``id`` is the extension id. Registration is idempotent only in the
        sense that a duplicate id is rejected, mirroring ``add_command``.
        Capability flags are declared by the extension; core never branches on
        a source name.
        """
        if not isinstance(id, str) or not _PROVIDER_ID_RE.fullmatch(id):
            raise ExtensionError(f"Invalid search provider id {id!r}")
        if not callable(search):
            raise ExtensionError(f"Search provider {id!r} has a non-callable search")
        if resolve is not None and not callable(resolve):
            raise ExtensionError(f"Search provider {id!r} has a non-callable resolve hook")
        if isinstance(supports, str):
            raise ExtensionError(f"Search provider {id!r} supports must be a sequence")
        normalized_supports: list[str] = []
        for flag in supports:
            if not isinstance(flag, str) or flag not in SEARCH_SUPPORTS:
                raise ExtensionError(
                    f"Search provider {id!r} has unsupported capability {flag!r}"
                )
            if flag not in normalized_supports:
                normalized_supports.append(flag)
        if not normalized_supports:
            normalized_supports = ["query"]
        if year_mode not in SEARCH_YEAR_MODES:
            raise ExtensionError(
                f"Search provider {id!r} has invalid year_mode {year_mode!r}"
            )
        if defaults is not None and not isinstance(defaults, Mapping):
            raise ExtensionError(f"Search provider {id!r} defaults must be a mapping")
        if id in self.search_providers:
            raise ExtensionError(f"Search provider conflict: {id!r} is already registered")

        ext_id = getattr(self, "_current_extension_id", "") or id
        provider = SearchProvider(
            id=id,
            search=search,
            supports=tuple(normalized_supports),
            year_mode=year_mode,
            aggregate=bool(aggregate),
            resolve=resolve,
            defaults=dict(defaults or {}),
            extension_id=ext_id,
        )
        self.search_providers[id] = provider
        self.search_providers_by_extension.setdefault(ext_id, []).append(provider)
        return provider

    def resolve(self, name: str) -> CommandSpec | None:
        if name in self.commands:
            return self.commands[name]
        real = self.aliases.get(name)
        return self.commands.get(real) if real else None
