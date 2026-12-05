"""Tests for fetch.py: RSS/Atom parsing and fetch error handling."""

from unittest import mock

import pytest
import requests

from opinion_keyword_monitor.fetch import clean_text, fetch_feed, parse_feed

RSS = """<?xml version="1.0"?>
<rss version="2.0"><channel>
<title>Example News</title>
<item><title>Gemini 4 Neon is out</title>
<link>https://example.com/a</link>
<description>Google releases a new Gemini model.</description>
<pubDate>Fri, 05 Dec 2026 10:00:00 GMT</pubDate></item>
<item><title>Local weather</title>
<link>https://example.com/b</link>
<description>Rain tomorrow.</description></item>
<item><title>No link here</title>
<description>Missing link, must be skipped.</description></item>
</channel></rss>"""

ATOM = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
<title>Example Atom</title>
<entry><title>Claude Code gets faster</title>
<link href="https://example.com/c"/>
<summary>Anthropic ships a speed update.</summary>
<published>2026-12-05T08:00:00Z</published></entry>
</feed>"""


def test_parse_rss_items():
    items = parse_feed(RSS, "Example News")
    assert len(items) == 2
    assert items[0].title == "Gemini 4 Neon is out"
    assert items[0].link == "https://example.com/a"
    assert items[0].source == "Example News"
    assert items[0].published == "2026-12-05"


def test_parse_atom_entries():
    items = parse_feed(ATOM, "Example Atom")
    assert len(items) == 1
    assert items[0].title == "Claude Code gets faster"
    assert items[0].link == "https://example.com/c"


def test_parse_skips_items_without_link_or_title():
    items = parse_feed(RSS, "Example News")
    assert all(i.title and i.link for i in items)
    assert "No link here" not in [i.title for i in items]


def test_parse_bad_xml_raises():
    with pytest.raises(Exception):
        parse_feed("<rss><unclosed>", "Bad")


def test_clean_text_strips_tags_and_emails():
    assert clean_text("<p>Hello <b>world</b></p>") == "Hello world"
    assert "someone@example.com" not in clean_text("mail someone@example.com here")
    assert clean_text("  a   b  ") == "a b"


def _mock_response(status=200, text=""):
    response = mock.Mock()
    response.status_code = status
    response.text = text
    return response


def test_fetch_success_mocked():
    with mock.patch("opinion_keyword_monitor.fetch.requests.get",
                    return_value=_mock_response(200, RSS)):
        items, error = fetch_feed("https://example.com/feed", "Example")
    assert error == ""
    assert len(items) == 2


def test_fetch_http_error():
    with mock.patch("opinion_keyword_monitor.fetch.requests.get",
                    return_value=_mock_response(404, "")):
        items, error = fetch_feed("https://example.com/feed", "Example")
    assert items == []
    assert "404" in error


def test_fetch_request_exception():
    with mock.patch("opinion_keyword_monitor.fetch.requests.get",
                    side_effect=requests.ConnectionError("down")):
        items, error = fetch_feed("https://example.com/feed", "Example")
    assert items == []
    assert error


def test_fetch_unparsable():
    with mock.patch("opinion_keyword_monitor.fetch.requests.get",
                    return_value=_mock_response(200, "not xml at all <")):
        items, error = fetch_feed("https://example.com/feed", "Example")
    assert items == []
    assert "unparsable" in error


def test_max_items_cap():
    many = "<?xml version='1.0'?><rss version='2.0'><channel>" + "".join(
        f"<item><title>Item {i}</title><link>https://example.com/{i}</link></item>"
        for i in range(10)
    ) + "</channel></rss>"
    assert len(parse_feed(many, "Many", max_items=3)) == 3
