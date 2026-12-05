"""Fetch and parse public RSS 2.0 / Atom feeds.

Only the standard library plus ``requests`` is used.  A feed that
fails, returns non-XML, or has no usable items is reported as an
error string — it never raises, so one dead source cannot kill a run.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

import requests

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

DEFAULT_TIMEOUT = 20
DEFAULT_MAX_ITEMS = 25
USER_AGENT = "opinion-keyword-monitor/0.1 (+public RSS reader)"


def clean_text(raw: str) -> str:
    """Strip HTML tags, drop e-mail-like tokens, collapse whitespace."""
    text = _TAG_RE.sub(" ", raw or "")
    text = _EMAIL_RE.sub("", text)
    return _WS_RE.sub(" ", text).strip()


def _text(element: ET.Element | None) -> str:
    if element is None or element.text is None:
        return ""
    return element.text.strip()


def _find_text(parent: ET.Element, tag: str) -> str:
    """Find a child by local tag name, ignoring namespaces."""
    for child in parent:
        if child.tag.rsplit("}", 1)[-1] == tag:
            return _text(child)
    return ""


def _find_link(parent: ET.Element) -> str:
    """Return the item link: RSS <link> text, or Atom <link href>."""
    for child in parent:
        local = child.tag.rsplit("}", 1)[-1]
        if local == "link":
            if child.text and child.text.strip():
                return child.text.strip()
            href = child.get("href", "")
            if href:
                return href.strip()
    return ""


def _normalise_date(raw: str) -> str:
    if not raw:
        return ""
    try:
        return parsedate_to_datetime(raw).date().isoformat()
    except (TypeError, ValueError, OverflowError):
        return raw.strip()[:10]


def parse_feed(xml_text: str, source: str, max_items: int = DEFAULT_MAX_ITEMS):
    """Parse RSS 2.0 or Atom XML into a list of FeedItem objects."""
    from .models import FeedItem

    root = ET.fromstring(xml_text)
    root_tag = root.tag.rsplit("}", 1)[-1]
    items: list[FeedItem] = []
    if root_tag == "feed":  # Atom
        entries = [child for child in root if child.tag.rsplit("}", 1)[-1] == "entry"]
    else:  # RSS: channel/item (also tolerates a bare list of items)
        channel = None
        for child in root:
            if child.tag.rsplit("}", 1)[-1] == "channel":
                channel = child
                break
        entries = [c for c in (channel if channel is not None else root)
                   if c.tag.rsplit("}", 1)[-1] == "item"]
    for entry in entries[:max_items]:
        title = clean_text(_find_text(entry, "title"))
        link = _find_link(entry)
        summary = clean_text(
            _find_text(entry, "description")
            or _find_text(entry, "summary")
            or _find_text(entry, "content")
        )
        published = _normalise_date(
            _find_text(entry, "pubDate") or _find_text(entry, "published")
            or _find_text(entry, "updated")
        )
        if title and link:
            items.append(FeedItem(title=title, link=link, summary=summary,
                                  published=published, source=source))
    return items


def fetch_feed(url: str, source: str, timeout: int = DEFAULT_TIMEOUT,
               max_items: int = DEFAULT_MAX_ITEMS):
    """Fetch one feed. Returns (items, error); error is "" on success."""
    try:
        response = requests.get(url, headers={"User-Agent": USER_AGENT},
                                timeout=timeout)
    except requests.RequestException as exc:
        return [], f"request failed: {exc}"
    if response.status_code != 200:
        return [], f"HTTP {response.status_code}"
    try:
        items = parse_feed(response.text, source, max_items=max_items)
    except ET.ParseError as exc:
        return [], f"unparsable XML: {exc}"
    if not items:
        return [], "feed returned no usable items"
    return items, ""
