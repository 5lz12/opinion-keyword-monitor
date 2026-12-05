"""Optional Grok summary via the xAI OpenAI-compatible API.

The API key is read only from the environment (``GROK_API_KEY``).
It is never hardcoded, never written to output files and never
logged.  Any failure degrades to ``None`` — the caller renders the
report without an LLM digest instead of failing the run.
"""

from __future__ import annotations

import os

import requests

ENDPOINT = "https://api.x.ai/v1/chat/completions"
DEFAULT_MODEL = "grok-4"
TIMEOUT = 30


class GrokClient:
    def __init__(self, api_key: str | None = None,
                 model: str | None = None) -> None:
        self.api_key = api_key if api_key is not None else os.environ.get("GROK_API_KEY", "")
        self.model = model or os.environ.get("GROK_MODEL", DEFAULT_MODEL)

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def draft_digest(self, hot_terms: list[str], matches, date: str) -> str | None:
        """Ask Grok for a short Chinese digest of today's hot keywords.

        ``matches`` is a list of ItemMatch; only titles are sent, never
        full article bodies.  Returns None on any error.
        """
        if not self.enabled:
            return None
        lines = [f"- {m.item.title}" for m in matches[:12]]
        prompt = (
            f"今天是 {date}。以下舆情关键词命中了热点：{', '.join(hot_terms)}。\n"
            "相关文章标题如下：\n" + "\n".join(lines) +
            "\n请用中文写一段不超过 150 字的舆情简述，只概括标题反映的动向，不要编造标题之外的事实。"
        )
        try:
            response = requests.post(
                ENDPOINT,
                headers={"Authorization": f"Bearer {self.api_key}",
                         "Content-Type": "application/json"},
                json={"model": self.model,
                      "messages": [{"role": "user", "content": prompt}]},
                timeout=TIMEOUT,
            )
        except requests.RequestException:
            return None
        if response.status_code != 200:
            return None
        try:
            data = response.json()
            return data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, TypeError, ValueError):
            return None
