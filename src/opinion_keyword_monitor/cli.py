"""Command line entry point.

Usage:
    python -m opinion_keyword_monitor --dry-run --date 2026-12-05
    python -m opinion_keyword_monitor --date 2026-12-05 --out-dir docs

``--dry-run`` forces no-LLM mode even if a key is present, and labels
the output accordingly.  Without ``--dry-run`` the Grok digest is
attempted only when GROK_API_KEY is set in the environment.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import os
import sys
from pathlib import Path

import yaml

from .fetch import fetch_feed
from .grok import GrokClient
from .models import KeywordSpec
from .report import build_watch, render_html, render_markdown


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def load_keywords(path: Path) -> list[KeywordSpec]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    specs = []
    for entry in data.get("keywords", []):
        specs.append(KeywordSpec(
            term=str(entry["term"]),
            weight=int(entry.get("weight", 1)),
            alert_threshold=int(entry.get("alert_threshold", 3)),
            aliases=tuple(str(a) for a in entry.get("aliases", [])),
        ))
    return specs


def load_sources(path: Path) -> list[dict]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    sources = []
    for entry in data.get("sources", []):
        sources.append({
            "name": str(entry["name"]),
            "url": str(entry["url"]),
            "max_items": int(entry.get("max_items", 25)),
        })
    return sources


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="舆情关键词监测")
    parser.add_argument("--date", default=_dt.date.today().isoformat(),
                        help="报告日期，格式 YYYY-MM-DD（默认今天）")
    parser.add_argument("--dry-run", action="store_true",
                        help="不调用 Grok，输出标注为无 LLM 模式")
    parser.add_argument("--out-dir", default="docs",
                        help="报告输出目录（默认 docs）")
    parser.add_argument("--config-dir", default=None,
                        help="配置文件目录（默认 <仓库>/config）")
    args = parser.parse_args(argv)

    root = _repo_root()
    config_dir = Path(args.config_dir) if args.config_dir else root / "config"
    specs = load_keywords(config_dir / "keywords.yaml")
    sources = load_sources(config_dir / "sources.yaml")

    fetched: list = []
    errors: dict[str, str] = {}
    for source in sources:
        items, error = fetch_feed(source["url"], source["name"],
                                  max_items=source["max_items"])
        if error:
            errors[source["name"]] = error
            print(f"[warn] {source['name']}: {error}", file=sys.stderr)
        else:
            print(f"[ok] {source['name']}: {len(items)} items")
        fetched.extend(items)

    llm_digest = None
    llm_mode = "no-llm"
    if not args.dry_run:
        client = GrokClient()
        if client.enabled:
            llm_mode = "grok"
    watch = build_watch(args.date, fetched, specs, errors,
                        llm_digest=None, llm_mode=llm_mode)
    if llm_mode == "grok":
        hot_terms = [s.term for s in watch.stats if s.hot]
        digest = GrokClient().draft_digest(hot_terms, watch.matches, args.date)
        if digest:
            watch.llm_digest = digest
        else:
            print("[warn] Grok digest failed, continuing without it",
                  file=sys.stderr)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"report-{args.date}.md").write_text(
        render_markdown(watch), encoding="utf-8")
    (out_dir / "index.html").write_text(
        render_html(watch), encoding="utf-8")
    mode_label = ("无 LLM 摘录模式（未配置 Grok API Key）"
                  if watch.llm_digest is None else "Grok 摘要模式")
    print(f"date={args.date} fetched={watch.fetched} kept={watch.kept} "
          f"matched={len(watch.matches)} hot={[s.term for s in watch.stats if s.hot]} "
          f"mode={mode_label}")
    print(f"wrote {out_dir / ('report-' + args.date + '.md')} "
          f"and {out_dir / 'index.html'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
