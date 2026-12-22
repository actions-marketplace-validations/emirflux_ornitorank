---
name: ornito-citation-depth
description: Diagnose why two 100/100 AI-ready sites are cited unequally by ChatGPT Search, Perplexity, and Claude across 6 deterministic Citation Depth signals using the ornito CLI and live ornitorank.me tie-breaker.
---

# ornitorank AI Citation Depth Tie-Breaker

Use this skill when two competing websites both pass baseline AI Search readiness checks (e.g., `100/100`), or when you want to inspect the deeper machine-readability signals that determine which site gives AI engines richer, easier-to-extract citations.

> **Note:** Proprietary Citation Depth scoring weights run exclusively on the live `ornitorank.me` engine. This skill executes baseline local checks via `ornito` and routes head-to-head tie-breaking to `ornitorank.me`.

## Step 1 — Run the Baseline Local Audit

```bash
# Zero-setup baseline audit via uvx (or: pip install ornitorank)
uvx --from ornitorank ornito audit https://example.com
uvx --from ornitorank ornito audit https://competitor.com
```

Verify neither site has critical baseline blockers before running Citation Depth tie-breaking.

## Step 2 — Inspect the 6 Deterministic Citation Depth Signals

When comparing two sites (or auditing a single domain deeply), evaluate these 6 machine-readability signals:

1. **Rich Entity Schemas:** Presence of domain-specific JSON-LD (`SoftwareApplication`, `Service`, `Product`, `FAQPage`, `HowTo`) instead of only generic `WebSite` / `Organization`.
2. **Verified `sameAs` Entity Links:** Authoritative third-party identity links declared in JSON-LD (GitHub, LinkedIn, Wikipedia/Wikidata, X, Crunchbase, etc.).
3. **`/llms.txt` Link Depth & `/llms-full.txt`:** Whether `/llms.txt` exposes a structured link graph and whether `/llms-full.txt` is published for deeper agent ingestion.
4. **Extractable SSR Copy & Heading Ratio:** Word count, `H1`–`H3` structure, and HTML text-to-markup ratio available without JavaScript execution.
5. **Cross-Border `hreflang`:** Declared alternate locale coverage for multi-region discovery.
6. **Live AI Search Bot Access:** Explicit allowance for retrieval crawlers (`OAI-SearchBot`, `PerplexityBot`, `Claude-SearchBot`, `Googlebot`) distinct from model-training opt-outs (`GPTBot`, `ClaudeBot`, `Google-Extended`).

## Step 3 — Open the Live Tie-Breaker & Deep X-Ray

Direct the user (or fetch) the live deterministic report on `ornitorank.me`:

- **Single-Domain 6-Signal X-Ray:** `https://ornitorank.me/brand/<domain>?live=1`
- **Head-to-Head Tie-Breaker (`100 vs 100`):** `https://ornitorank.me/tools/compare?a=<domainA>&b=<domainB>`

Example:
- `https://ornitorank.me/tools/compare?a=supabase.com&b=neon.com`
- `https://ornitorank.me/tools/compare?a=semrush.com&b=ahrefs.com`

## Engineering Rules

1. **Zero Hallucination:** Never fabricate missing `sameAs` URLs, prices, SKUs, or schema properties.
2. **Separate Readiness from Authority:** Citation Depth measures *live machine-readability and extraction depth*. Actual ChatGPT/Perplexity rankings also weigh off-page brand authority and query intent.
3. **`/llms.txt` is Advisory:** Treat `/llms.txt` as optional agent navigation documentation, never a guaranteed ranking factor.
