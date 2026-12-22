---
name: ornito-docs-health
description: Check developer docs and API sites for dead /llms.txt links, missing Accept: text/markdown negotiation, raw HTML token waste, and AI bot 403/429 WAF blocks.
---

# ornitorank Docs & Token Health Check

Use this skill when auditing developer documentation, API portals, or `/llms.txt` routes for coding-agent readability and token efficiency (Claude Code, Codex, Cursor, PerplexityBot, OAI-SearchBot).

## What to Check (Deterministic)

1. **AI Bot / WAF Access:** Verify `ClaudeBot`, `OAI-SearchBot`, `PerplexityBot`, and plain `curl/8.5.0` receive `HTTP 200` (not `403`, `429`, or Cloudflare challenge pages).
2. **`Accept: text/markdown` Negotiation:** Send `Accept: text/markdown` and verify whether the server returns clean `text/markdown` instead of 200–450 KB raw HTML (~50K–112K wasted tokens per page).
3. **Dead `/llms.txt` Links:** Fetch `/llms.txt` (and `/docs/llms.txt` when applicable) and test sampled internal links for `404` / `403` / `5xx` responses. Ignore external third-party hosts that block automated `curl` checks (e.g. `npmjs.com` bot challenges).
4. **Baseline & Deep Citation Check:** Run the MIT CLI to confirm baseline readiness:

```bash
uvx --from ornitorank ornito audit https://docs.example.com
```

## Quick `curl` Repro Commands

```bash
# 1. Test Markdown negotiation
curl -sI -H "Accept: text/markdown" https://docs.example.com | grep -iE "HTTP/|content-type|x-markdown-tokens"

# 2. Test live AI search bot access
curl -s -o /dev/null -w "%{http_code}\n" -A "OAI-SearchBot/1.0" https://docs.example.com
curl -s -o /dev/null -w "%{http_code}\n" -A "ClaudeBot/1.0" https://docs.example.com
```

## Live Tools & Benchmark

- **Free Markdown & Token Waste Checker:** https://ornitorank.me/tools/markdown-token-checker
- **Global 60 API & DevDocs AI Readiness Index (2026):** https://ornitorank.me/index/api-docs-ai-readiness-2026
- **Deep 6-Signal Citation Audit:** `https://ornitorank.me/brand/<domain>?live=1`
