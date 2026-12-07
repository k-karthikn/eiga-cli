"""Stable public SDK for eiga-cli extensions."""

from ..version import API_VERSION
from .errors import (ApiMismatchError, EigaError, ExtensionError, ManifestError,
                     NoResultsError, ScrapeError, SelectionCancelled)
from .types import (Link, MediaRequest, Page, RequestOptions, SearchProvider,
                    SearchResult, SEARCH_SUPPORTS, SEARCH_YEAR_MODES)
from .prompts import (Prompts, add_search_args, choose_link,
                      choose_search_result, confirm, select, text)
from .cache import CatalogueCache
from .fetch import Scraper
from .crawl import CrawlSpec, ChoiceWalkSpec, collect_catalogue, walk_choices
from .matching import compact_text, match_score, matches, normalize_text
from .resolve import ResolveSpec, resolve_all, resolve_chain
from .remote import fetch_remote_json
from .source import ChoiceSelectors, LatestSelectors

__all__ = [
    "API_VERSION",
    "ApiMismatchError", "EigaError", "ExtensionError", "ManifestError",
    "NoResultsError", "ScrapeError", "SelectionCancelled",
    "Link", "MediaRequest", "Page", "RequestOptions",
    "SearchProvider", "SearchResult", "SEARCH_SUPPORTS", "SEARCH_YEAR_MODES",
    "Prompts", "add_search_args", "choose_link", "choose_search_result",
    "confirm", "select", "text",
    "CatalogueCache", "Scraper",
    "CrawlSpec", "ChoiceWalkSpec", "collect_catalogue", "walk_choices",
    "compact_text", "match_score", "matches", "normalize_text",
    "ResolveSpec", "resolve_all", "resolve_chain",
    "fetch_remote_json", "ChoiceSelectors", "LatestSelectors",
]
