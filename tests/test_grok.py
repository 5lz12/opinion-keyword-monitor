"""Tests for grok.py: the optional Grok digest client (mocked only)."""

from unittest import mock

import requests

from opinion_keyword_monitor.grok import GrokClient
from opinion_keyword_monitor.models import FeedItem, ItemMatch


def _matches():
    item = FeedItem(title="Grok 4 is fast", link="https://example.com/1",
                    source="Test")
    return [ItemMatch(item=item, keywords=("Grok",), score=9)]


def _ok_response():
    response = mock.Mock()
    response.status_code = 200
    response.json.return_value = {
        "choices": [{"message": {"content": "今日 Grok 热度上升。"}}]}
    return response


def test_disabled_without_key(monkeypatch):
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    assert GrokClient(api_key="").enabled is False
    assert GrokClient(api_key="").draft_digest(["Grok"], _matches(), "2026-12-05") is None


def test_draft_digest_success_mocked():
    with mock.patch("opinion_keyword_monitor.grok.requests.post",
                    return_value=_ok_response()) as post:
        result = GrokClient(api_key="test-key").draft_digest(
            ["Grok"], _matches(), "2026-12-05")
    assert result == "今日 Grok 热度上升。"
    assert post.call_args[0][0] == "https://api.x.ai/v1/chat/completions"


def test_draft_digest_http_error_returns_none():
    bad = mock.Mock()
    bad.status_code = 401
    with mock.patch("opinion_keyword_monitor.grok.requests.post",
                    return_value=bad):
        assert GrokClient(api_key="bad-key").draft_digest(
            ["Grok"], _matches(), "2026-12-05") is None


def test_draft_digest_request_exception_returns_none():
    with mock.patch("opinion_keyword_monitor.grok.requests.post",
                    side_effect=requests.ConnectionError("down")):
        assert GrokClient(api_key="test-key").draft_digest(
            ["Grok"], _matches(), "2026-12-05") is None


def test_draft_digest_bad_json_returns_none():
    weird = mock.Mock()
    weird.status_code = 200
    weird.json.return_value = {"unexpected": True}
    with mock.patch("opinion_keyword_monitor.grok.requests.post",
                    return_value=weird):
        assert GrokClient(api_key="test-key").draft_digest(
            ["Grok"], _matches(), "2026-12-05") is None
