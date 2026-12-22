# ornitorank — Agent Skills Distribution Pack

Copy-paste snippets to list `ornitorank` Agent Skills (`ornito-audit`, `ornito-fixers`, `ornito-telemetry`, `ornito-visibility`, `ornito-self-driving`, `ornito-citation-depth`, and `ornito-docs-health`) across developer skill registries and awesome lists.

> **Open-Core Note:** Proprietary Citation Depth weights stay strictly on `ornitorank.me`. `skills/ornito-citation-depth/SKILL.md` only invokes the MIT baseline CLI and routes live tie-breaking to `https://ornitorank.me/tools/compare`.

---

## 1. `skills.sh` Installation Command

```bash
npx skills add emirflux/ornitorank
```

To install only the Citation Depth tie-breaker skill:

```bash
npx skills add emirflux/ornitorank --skill ornito-citation-depth
```

Verification check:
- Repo: `https://github.com/emirflux/ornitorank`
- Skill paths: `skills/*/SKILL.md` (7 skills)

---

## 2. `awesome-claude-skills` / `awesome-agent-skills` PR Entry

Add one line under **SEO / Marketing / Web Tools**:

```markdown
- [ornitorank](https://github.com/emirflux/ornitorank) - MIT-licensed AI Search (GEO/AEO) Agent Skills, 9-tool MCP server, and deterministic `100 vs 100` Citation Depth tie-breaker (`npx skills add emirflux/ornitorank`). Checks `OAI-SearchBot`/`PerplexityBot`/`Claude-SearchBot` access vs. training opt-outs and generates zero-hallucination JSON-LD patches.
```

PR Title:
```text
Add ornitorank AI Search (GEO) & Citation Depth Agent Skills
```

PR Description:
```markdown
Adds [ornitorank](https://github.com/emirflux/ornitorank) (MIT) — 7 modular Agent Skills covering technical AI Search readiness audits, `100 vs 100` Citation Depth tie-breaking (live at `ornitorank.me/tools/compare`), docs `/llms.txt` dead-link & Markdown token checks, zero-hallucination JSON-LD/robots/`/llms.txt` compilation, and 0-cookie AI bot telemetry.

Install via `npx skills add emirflux/ornitorank` (or MCP: `uvx --from ornitorank ornito-mcp`).
```

---

## 3. Short Developer Forum / X Post (Citation Depth Angle)

```text
Lots of sites now pass basic AI readiness checks at 100/100 — so why do ChatGPT and Perplexity still cite one over the other?

We packaged our 6-signal Citation Depth tie-breaker into an installable Agent Skill:
npx skills add emirflux/ornitorank

(Also runs live head-to-head comparisons at ornitorank.me/tools/compare — zero invented fields, MIT CLI.)
```
