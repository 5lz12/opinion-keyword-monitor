"""Keyword matching, dedupe and hot-keyword detection.

Rules (deterministic, no randomness):
- English terms match case-insensitively (``casefold``).
- Chinese terms match as plain substrings.
- A hit in the title scores ``weight * 3``; a hit in the summary
  scores ``weight * 1``.  Aliases count as hits for the same keyword.
- Items are deduplicated by link first, then by casefolded title.
- A keyword is hot when its daily hit count reaches its threshold.
"""

from __future__ import annotations

from .models import FeedItem, ItemMatch, KeywordSpec


def _fold(text: str) -> str:
    return text.casefold()


def _contains(haystack: str, needle: str) -> bool:
    return _fold(needle) in _fold(haystack)


def match_item(item: FeedItem, specs: list[KeywordSpec]) -> ItemMatch | None:
    """Score one item against all keyword specs. None when no hit."""
    title = item.title or ""
    summary = item.summary or ""
    matched: list[str] = []
    score = 0
    for spec in specs:
        terms = [spec.term, *spec.aliases]
        title_hit = any(_contains(title, term) for term in terms)
        summary_hit = any(_contains(summary, term) for term in terms)
        if title_hit:
            matched.append(spec.term)
            score += spec.weight * 3
        elif summary_hit:
            matched.append(spec.term)
            score += spec.weight * 1
    if not matched:
        return None
    return ItemMatch(item=item, keywords=tuple(matched), score=score)


def dedupe(items: list[FeedItem]) -> list[FeedItem]:
    """Drop repeats: same link wins first, then same folded title."""
    seen_links: set[str] = set()
    seen_titles: set[str] = set()
    kept: list[FeedItem] = []
    for item in items:
        link_key = item.link.strip()
        title_key = _fold(item.title.strip())
        if link_key in seen_links or title_key in seen_titles:
            continue
        seen_links.add(link_key)
        seen_titles.add(title_key)
        kept.append(item)
    return kept


def match_all(items: list[FeedItem], specs: list[KeywordSpec]) -> list[ItemMatch]:
    """Match every item; results sorted by score desc, then title asc."""
    matches = [m for item in items if (m := match_item(item, specs)) is not None]
    matches.sort(key=lambda m: (-m.score, _fold(m.item.title)))
    return matches


def tally(matches: list[ItemMatch], specs: list[KeywordSpec]):
    """Per-keyword hit counts, hot flags and up to 5 top links each."""
    from .models import KeywordStat

    counts: dict[str, int] = {spec.term: 0 for spec in specs}
    links: dict[str, list[str]] = {spec.term: [] for spec in specs}
    for match in matches:
        for term in match.keywords:
            counts[term] += 1
            if len(links[term]) < 5:
                links[term].append(match.item.link)
    stats: list[KeywordStat] = []
    for spec in specs:
        hits = counts[spec.term]
        stats.append(KeywordStat(term=spec.term, hits=hits,
                                 hot=hits >= spec.alert_threshold,
                                 top_links=links[spec.term]))
    stats.sort(key=lambda s: (-s.hits, _fold(s.term)))
    return stats
