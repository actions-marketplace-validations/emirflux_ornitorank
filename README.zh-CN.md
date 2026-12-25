<div align="center">

<p><a href="README.md">English</a> · <strong>简体中文</strong> · <a href="https://github.com/emirflux/open-geo-benchmarks">Open GEO Benchmarks</a></p>

<a href="https://ornitorank.me">
  <img alt="OrnitoRank — AI Search Intelligence" src="https://raw.githubusercontent.com/emirflux/ornitorank/main/assets/ornitorank-logo-light.png" width="260" />
</a>

### 开源 GEO 修复编译器与 Citation Hijack（竞争引用劫持）引擎

**找出 ChatGPT、Perplexity、Claude 与 Google AI 为何引用竞争对手而非你的网站 —— MIT 开源 CLI、GitHub Action CI 门禁、Next.js/Shopify/WordPress/ikas 零幻觉补丁与 10 工具 MCP 服务。**

基于 **10,344 个域名**（**4,573 个** HTTP 200 可达）的真实实测：**53.1%** 缺少核心 Entity JSON-LD，仅 **24.1%** 发布了 `/llms.txt` —— 包括 **Linear (82)**、**GitHub (82)**、**PostHog (70)**、**Databricks (70)** 与 **Vimeo (36)**。

[![PyPI](https://img.shields.io/pypi/v/ornitorank?color=6d38f5)](https://pypi.org/project/ornitorank/)
[![License: MIT](https://img.shields.io/badge/License-MIT-6d38f5.svg)](LICENSE)
[![MCP 10 Tools](https://img.shields.io/badge/MCP-10%20Tools%20(stdio)-10B981.svg)](server.json)
[![10.3K Benchmark](https://img.shields.io/badge/Audited-10%2C344%20Domains-0284c7.svg)](benchmarks/state-of-ai-search-2026/REPORT.md)

</div>

---

## 10 秒快速体验

```bash
# 1. 审计任意线上 URL（无需安装，直接用 uvx 运行）
uvx --from ornitorank ornito audit https://ornitorank.me

# 2. 为 Next.js / Shopify / WordPress / ikas 生成零幻觉 JSON-LD 与 robots 修复文件
uvx --from ornitorank ornito fix examples/sample_product.html --framework nextjs

# 3. 识别来自 ChatGPT / Perplexity / Claude 的真实人类引荐流量
uvx --from ornitorank ornito telemetry referral "https://chatgpt.com/?q=best+geo+tool"

# 4. Citation Hijack：挖掘推动竞争对手的第三方引用页面并生成可执行行动清单
ornito hijack --profile examples/example_brand_profile.json --import examples/example_visibility_responses.json --no-fetch --markdown hijack-plan.md
```

## 核心亮点

- **区分搜索爬虫与训练爬虫**：精准区分 `OAI-SearchBot` 与 `GPTBot`、`Claude-SearchBot` 与 `ClaudeBot`，防止误封搜索流量。
- **零幻觉 JSON-LD 编译器**：绝不捏造缺失的价格、GTIN、库存或评价（标记为 `TRULY_MISSING`），支持 Next.js / Shopify / WordPress / ikas。
- **Citation Hijack 引擎（新增）**：可选集成极速本地 `webxtract` 提取器（`pip install "ornitorank[fast]"`），在毫秒级解析第三方测评/对比表格并提取竞争对手证据片段与外联线索。
- **10 工具 stdio MCP 服务**：直接接入 Claude Code、Cursor、Codex 与 Antigravity，内建 SSRF 防护（默认禁止内网/回环 IP）。
- **可复现公开基准**：请参阅配套仓库 **[open-geo-benchmarks](https://github.com/emirflux/open-geo-benchmarks)**（GEO 引擎客观对比 + 全球 Top 100 与土耳其 Top 50 品牌实测）。

## 知名品牌 AI 就绪度快照（真实抓取）

| 品牌 | 域名 | 评分 | Entity JSON-LD | `/llms.txt` | 主要缺口 |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Stripe** | `stripe.com` | **100** | 有 | 有 | — |
| **Vercel** | `vercel.com` | **100** | 有 | 有 | — |
| **Supabase** | `supabase.com` | **100** | 有 | 有 | — |
| **Linear** | `linear.app` | **82** | **无** | 有 | `MISSING_ENTITY_SCHEMA` |
| **GitHub** | `github.com` | **82** | **无** | 有 | `MISSING_ENTITY_SCHEMA` |
| **AthenaHQ** | `athenahq.ai` | **82** | **无** | 有 | `MISSING_ENTITY_SCHEMA` |
| **PostHog** | `posthog.com` | **70** | **无** | 有 | `MISSING_ENTITY_SCHEMA`, `MISSING_TITLE`, `MISSING_CANONICAL` |
| **Databricks** | `databricks.com` | **70** | **无** | 有 | `MISSING_ENTITY_SCHEMA`, `MISSING_TITLE`, `MISSING_CANONICAL` |
| **Vimeo** | `vimeo.com` | **36** | **无** | 有 | `META_NOINDEX`, `MISSING_ENTITY_SCHEMA` |

## 许可证与链接

- **官网与在线审计：** [ornitorank.me](https://ornitorank.me)
- **开源协议：** [MIT License](LICENSE)
- **引用：** [CITATION.cff](CITATION.cff)
