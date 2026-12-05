"""Assemble a DailyWatch and render it as Markdown and HTML.

Ordering is deterministic: keywords by hits desc then term asc;
matched items by score desc then title asc (already applied by
``match.match_all``).  All user-controlled text is HTML-escaped in
the HTML rendering.
"""

from __future__ import annotations

import html

from .match import dedupe, match_all, tally
from .models import DailyWatch, FeedItem, KeywordSpec


def build_watch(date: str, fetched_items: list[FeedItem],
                specs: list[KeywordSpec],
                source_errors: dict[str, str],
                llm_digest: str | None = None,
                llm_mode: str = "no-llm") -> DailyWatch:
    kept = dedupe(fetched_items)
    matches = match_all(kept, specs)
    stats = tally(matches, specs)
    return DailyWatch(date=date, fetched=len(fetched_items), kept=len(kept),
                      source_errors=dict(source_errors), stats=stats,
                      matches=matches, llm_digest=llm_digest, llm_mode=llm_mode)


def render_markdown(watch: DailyWatch) -> str:
    lines = [f"# 舆情关键词监测 · {watch.date}", ""]
    hot = [s.term for s in watch.stats if s.hot]
    if hot:
        lines.append("## 🔥 今日热点关键词")
        lines.append("")
        for term in hot:
            stat = next(s for s in watch.stats if s.term == term)
            lines.append(f"- **{term}**：{stat.hits} 次命中（阈值已触发）")
        lines.append("")
    else:
        lines.append("## 今日热点关键词")
        lines.append("")
        lines.append("今日无关键词达到预警阈值。")
        lines.append("")
    lines.append("## 各关键词命中统计")
    lines.append("")
    lines.append("| 关键词 | 命中 | 状态 |")
    lines.append("| --- | ---: | --- |")
    for stat in watch.stats:
        state = "🔥 热点" if stat.hot else "平稳"
        lines.append(f"| {stat.term} | {stat.hits} | {state} |")
    lines.append("")
    if watch.llm_digest:
        lines.append("## Grok 舆情简述")
        lines.append("")
        lines.append(watch.llm_digest)
        lines.append("")
    else:
        lines.append("## Grok 舆情简述")
        lines.append("")
        lines.append("无 LLM 摘录模式（未配置 Grok API Key）。")
        lines.append("")
    lines.append("## 命中的文章")
    lines.append("")
    if not watch.matches:
        lines.append("今日没有文章命中任何关键词。")
        lines.append("")
    for match in watch.matches:
        item = match.item
        keywords = "、".join(match.keywords)
        lines.append(f"- [{item.title}]({item.link})（{item.source}，命中：{keywords}，得分 {match.score}）")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(
        f"统计：共抓取 {watch.fetched} 条，去重后 {watch.kept} 条，"
        f"命中 {len(watch.matches)} 条。"
    )
    if watch.source_errors:
        lines.append("")
        lines.append("抓取失败的来源：")
        for name, error in sorted(watch.source_errors.items()):
            lines.append(f"- {name}：{error}")
    lines.append("")
    return "\n".join(lines)


def render_html(watch: DailyWatch) -> str:
    esc = html.escape
    hot = [s.term for s in watch.stats if s.hot]
    rows = "".join(
        f"<tr><td>{esc(s.term)}</td><td>{s.hits}</td>"
        f"<td>{'🔥 热点' if s.hot else '平稳'}</td></tr>"
        for s in watch.stats
    )
    items = "".join(
        f'<li><a href="{esc(m.item.link)}">{esc(m.item.title)}</a> '
        f"（{esc(m.item.source)}，命中：{esc('、'.join(m.keywords))}，"
        f"得分 {m.score}）</li>"
        for m in watch.matches
    ) or "<li>今日没有文章命中任何关键词。</li>"
    digest = (f"<p>{esc(watch.llm_digest)}</p>" if watch.llm_digest
              else "<p>无 LLM 摘录模式（未配置 Grok API Key）。</p>")
    hot_block = (f"<p>🔥 今日热点：{esc('、'.join(hot))}</p>" if hot
                 else "<p>今日无关键词达到预警阈值。</p>")
    errors = ""
    if watch.source_errors:
        errors = "<h2>抓取失败的来源</h2><ul>" + "".join(
            f"<li>{esc(name)}：{esc(err)}</li>"
            for name, err in sorted(watch.source_errors.items())
        ) + "</ul>"
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>舆情关键词监测 · {esc(watch.date)}</title></head>
<body>
<h1>舆情关键词监测 · {esc(watch.date)}</h1>
{hot_block}
<h2>各关键词命中统计</h2>
<table border="1"><tr><th>关键词</th><th>命中</th><th>状态</th></tr>{rows}</table>
<h2>Grok 舆情简述</h2>
{digest}
<h2>命中的文章</h2>
<ul>{items}</ul>
<p>统计：共抓取 {watch.fetched} 条，去重后 {watch.kept} 条，命中 {len(watch.matches)} 条。</p>
{errors}
</body>
</html>
"""
