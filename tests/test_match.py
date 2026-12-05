"""Tests for match.py: matching, scoring, dedupe, hot flags."""

from opinion_keyword_monitor.match import dedupe, match_all, match_item, tally
from opinion_keyword_monitor.models import FeedItem, KeywordSpec


def _specs():
    return [
        KeywordSpec(term="Claude Code", weight=3, alert_threshold=2,
                    aliases=("Claude",)),
        KeywordSpec(term="Grok", weight=3, alert_threshold=3,
                    aliases=("xAI",)),
        KeywordSpec(term="免费算力", weight=2, alert_threshold=2,
                    aliases=("free tier",)),
        KeywordSpec(term="AI coding", weight=2, alert_threshold=4,
                    aliases=("coding agent",)),
    ]


def _item(title, summary="", link="https://example.com/x"):
    return FeedItem(title=title, link=link, summary=summary, source="Test")


def test_english_case_insensitive():
    match = match_item(_item("CLAUDE CODE update"), _specs())
    assert match is not None
    assert "Claude Code" in match.keywords


def test_chinese_substring():
    match = match_item(_item("今日免费算力盘点"), _specs())
    assert match is not None
    assert "免费算力" in match.keywords


def test_title_scores_more_than_summary():
    title_match = match_item(_item("Grok launches"), _specs())
    summary_match = match_item(_item("Other news", summary="Grok launches"), _specs())
    assert title_match.score == 9  # 3 * 3
    assert summary_match.score == 3  # 3 * 1
    assert title_match.score > summary_match.score


def test_alias_counts_for_term():
    match = match_item(_item("xAI releases a new model"), _specs())
    assert match is not None
    assert "Grok" in match.keywords
    assert "xAI" not in match.keywords  # aliases roll up to the main term


def test_no_match_returns_none():
    assert match_item(_item("Local weather forecast"), _specs()) is None


def test_dedupe_by_link():
    items = [_item("A", link="https://example.com/1"),
             _item("B", link="https://example.com/1"),
             _item("C", link="https://example.com/2")]
    assert len(dedupe(items)) == 2


def test_dedupe_by_title_casefold():
    items = [_item("Grok News", link="https://example.com/1"),
             _item("grok news", link="https://example.com/2")]
    assert len(dedupe(items)) == 1


def test_match_all_sorted_by_score_then_title():
    items = [_item("AI coding tools", summary="coding agent tips"),
             _item("Grok launches today"),
             _item("Nothing here")]
    matches = match_all(items, _specs())
    assert len(matches) == 2
    assert matches[0].score >= matches[1].score


def test_tally_hot_at_threshold():
    items = [_item("Claude Code v1"), _item("Claude Code v2")]
    stats = tally(match_all(items, _specs()), _specs())
    claude = next(s for s in stats if s.term == "Claude Code")
    assert claude.hits == 2
    assert claude.hot is True  # threshold is 2


def test_tally_not_hot_below_threshold():
    items = [_item("Grok launches")]
    stats = tally(match_all(items, _specs()), _specs())
    grok = next(s for s in stats if s.term == "Grok")
    assert grok.hits == 1
    assert grok.hot is False  # threshold is 3
