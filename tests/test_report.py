"""Tests for report.py: watch assembly and rendering."""

from opinion_keyword_monitor.models import FeedItem, KeywordSpec
from opinion_keyword_monitor.report import build_watch, render_html, render_markdown


def _specs():
    return [
        KeywordSpec(term="Grok", weight=3, alert_threshold=1, aliases=("xAI",)),
        KeywordSpec(term="Gemini", weight=3, alert_threshold=5, aliases=()),
    ]


def _watch():
    items = [
        FeedItem(title="Grok 4 is fast", link="https://example.com/1",
                 summary="xAI ships Grok 4.", source="Test"),
        FeedItem(title="Gemini 4 Neon", link="https://example.com/2",
                 summary="Google ships Gemini.", source="Test"),
        FeedItem(title="Grok 4 is fast", link="https://example.com/1",
                 summary="duplicate.", source="Test"),
    ]
    return build_watch("2026-12-05", items, _specs(), {})


def test_build_watch_counts():
    watch = _watch()
    assert watch.fetched == 3
    assert watch.kept == 2  # duplicate link+title removed
    assert len(watch.matches) == 2


def test_markdown_contains_hot_section_and_table():
    md = render_markdown(_watch())
    assert "# 舆情关键词监测 · 2026-12-05" in md
    assert "🔥 今日热点关键词" in md
    assert "| Grok | 1 | 🔥 热点 |" in md
    assert "| Gemini | 1 | 平稳 |" in md


def test_markdown_no_llm_label_when_no_digest():
    md = render_markdown(_watch())
    assert "无 LLM 摘录模式（未配置 Grok API Key）" in md


def test_markdown_with_digest():
    watch = _watch()
    watch.llm_digest = "今日 Grok 相关文章较多。"
    md = render_markdown(watch)
    assert "今日 Grok 相关文章较多。" in md
    assert "无 LLM 摘录模式" not in md


def test_html_escapes_title():
    items = [FeedItem(title="<script>alert(1)</script>", link="https://example.com/9",
                      summary="Grok news", source="Test")]
    watch = build_watch("2026-12-05", items, _specs(), {})
    out = render_html(watch)
    assert "<script>" not in out
    assert "&lt;script&gt;" in out


def test_deterministic_ordering():
    assert render_markdown(_watch()) == render_markdown(_watch())
    assert render_html(_watch()) == render_html(_watch())
