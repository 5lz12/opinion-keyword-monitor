# 舆情关键词监测 · opinion-keyword-monitor

> English summary: a public-opinion keyword monitor. It fetches public RSS/Atom feeds, matches articles against a user-configured keyword list (case-insensitive English, substring Chinese), counts hits per keyword, flags hot keywords when they reach a configured threshold, and writes a daily Markdown report plus a static HTML index. An optional Grok digest is produced only when `GROK_API_KEY` is set; without it the report runs in no-LLM mode. Deterministic output — no randomness.

Built with Grok.

[![Daily watch](https://github.com/5lz12/opinion-keyword-monitor/actions/workflows/daily.yml/badge.svg)](https://github.com/5lz12/opinion-keyword-monitor/actions/workflows/daily.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## 它是干什么的

你关心哪几个词，就在 `config/keywords.yaml` 里列出来（比如 Claude Code、Grok、Gemini、免费算力）。程序每天去公开 RSS 源抓文章，标题命中算高分、摘要命中算低分，按链接和标题去重，统计每个词当天命中了几次，达到阈值就标为热点，最后生成一份 Markdown 报告和一份静态 HTML 索引。

和“每日简报”类工具的区别：这里不做选题打分、不做摘要排序，核心是**按词计数 + 阈值预警**——哪个词今天突然热了，一眼就能看到。

## 快速开始

```bash
git clone https://github.com/5lz12/opinion-keyword-monitor.git
cd opinion-keyword-monitor
pip install -r requirements.txt
pip install -e . --no-deps
python -m opinion_keyword_monitor --dry-run --date 2026-12-05
```

输出在 `docs/report-2026-12-05.md` 和 `docs/index.html`。

想让报告带上 Grok 写的舆情简述：

```bash
export GROK_API_KEY=<redacted>
python -m opinion_keyword_monitor --date 2026-12-05
```

不设 key 也能正常跑，报告会标注“无 LLM 摘录模式（未配置 Grok API Key）”。Key 只从环境变量读，绝不写进代码、配置或输出文件。

## 配置

### `config/keywords.yaml`

```yaml
keywords:
  - term: "Grok"
    weight: 3
    alert_threshold: 3
    aliases: ["xAI", "Grok 4"]
```

- `term`：主词；`aliases`：同义词/相关词，命中算在主词上
- `weight`：命中权重；`alert_threshold`：单日命中数达到即标为热点
- 英文不区分大小写，中文按子串匹配

### `config/sources.yaml`

| 来源 | 地址 | 备注 |
| --- | --- | --- |
| GitHub Blog AI & ML | https://github.blog/ai-and-ml/feed/ | 2026-12-05 实测返回 RSS |
| OpenAI News | https://openai.com/news/rss.xml | 2026-12-05 实测返回 RSS；该源带全量存档，程序只取前 25 条 |
| Google DeepMind | https://deepmind.google/blog/rss.xml | 2026-12-05 实测返回 RSS |
| Ars Technica AI | https://arstechnica.com/ai/feed/ | 2026-12-05 本机实测返回 RSS，共 20 条 |

说明：

- VentureBeat 未列入：2026-12-05 浏览器核查时它返回过正常 RSS，但本机连续两次直接抓取均返回 HTTP 429（被限流），故按“未验证通过”处理，不收录。以后如恢复可重新核实后再加。
- Anthropic 未列入：它不提供官方 RSS（常见地址均 404），第三方镜像源不可靠，故不收录。
- 全部来源均为公开 RSS/Atom，不含任何登录态或付费内容。

## 匹配与计分规则

- 标题命中：`weight × 3`；摘要命中：`weight × 1`；同一关键词在同一篇文章里只计一次，标题优先
- 去重：先按链接，再按标题（不区分大小写）
- 热点：单日命中数 `>= alert_threshold` 即标为 🔥
- 排序固定：关键词按命中数降序、同数按词名升序；文章按得分降序、同分按标题升序；无随机、无时间依赖的排序

## 每天自动跑

`.github/workflows/daily.yml` 每天 01:30 UTC 跑一次：装依赖、安装本包（含 pytest）→ 跑测试 → 生成当天报告 → 提交回 `docs/`。Grok 摘要只在仓库里配置了 `GROK_API_KEY` secret 时才启用，没配就按无 LLM 模式跑。生成的报告文件没有被 `.gitignore` 忽略，可以正常提交。

## 隐私说明

- 不含任何客户数据、真实姓名、电话、邮箱、地址
- 不含任何 API Key、密码、Token；Key 只从环境变量读
- 抓取到的文章摘要在入库前会去掉邮箱样式的文本，避免作者联系方式混进报告

## 目录结构

```text
config/
  keywords.yaml        监测关键词、权重、预警阈值
  sources.yaml         公开 RSS/Atom 来源
src/opinion_keyword_monitor/
  cli.py               命令行入口
  fetch.py             RSS/Atom 抓取与解析
  match.py             关键词匹配、去重、热点判定
  report.py            报告组装与 Markdown/HTML 渲染
  grok.py              可选的 Grok 摘要客户端
  models.py            数据结构
tests/                 单元测试
docs/sample/           2026-12-05 的实测样例报告
.github/workflows/daily.yml
```

## License

MIT，见 [LICENSE](LICENSE)。
