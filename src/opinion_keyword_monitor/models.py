"""Data containers for the opinion keyword monitor.

Everything here is a plain value object: no I/O, no network, no
randomness.  Sorting and ordering rules live in ``report.py``.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class FeedItem:
    """One entry pulled from a public RSS/Atom feed."""

    title: str
    link: str
    summary: str = ""
    published: str = ""
    source: str = ""


@dataclass(frozen=True)
class KeywordSpec:
    """One keyword the user wants watched.

    ``weight`` multiplies the score of a hit, ``alert_threshold`` is the
    number of hits in one day that marks the keyword as hot.
    """

    term: str
    weight: int = 1
    alert_threshold: int = 3
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class ItemMatch:
    """A feed item together with the keywords it matched and its score."""

    item: FeedItem
    keywords: tuple[str, ...]
    score: int


@dataclass
class KeywordStat:
    """Per-keyword daily tally."""

    term: str
    hits: int = 0
    hot: bool = False
    top_links: list[str] = field(default_factory=list)


@dataclass
class DailyWatch:
    """Everything one daily run produces, before rendering."""

    date: str
    fetched: int
    kept: int
    source_errors: dict[str, str]
    stats: list[KeywordStat]
    matches: list[ItemMatch]
    llm_digest: str | None = None
    llm_mode: str = "no-llm"
