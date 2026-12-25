"""Citation Hijack Engine — find why rivals win third-party AI citations and build action plans."""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any

import httpx

from ornito.security import SSRFError, safe_httpx_get
from ornito.visibility.engine import (
    _fold_lower,
    analyze_response,
    find_first_alias_index,
    normalize_url,
)

from .extractor import classify_site_type, extract_clean_page
from .models import ActionType, ExtractedPageEvidence, HijackOpportunity, HijackReport

_DEFAULT_USER_AGENT = "OrnitoBot/1.0 (+https://ornitorank.me/bot)"

_SITE_TYPE_WEIGHTS = {
    "B2B Review Directory": 22,
    "Comparison & Roundup": 24,
    "Community & Forum": 18,
    "Open-Source & Docs": 16,
    "Editorial / Blog": 12,
}


def _count_alias_mentions(text_low: str, aliases: list[str]) -> int:
    total = 0
    seen_spans: set[tuple[int, int]] = set()
    for alias in aliases:
        a = _fold_lower(alias.strip())
        if not a:
            continue
        pattern = r"(?<!\w)" + re.escape(a) + r"(?!\w)"
        for m in re.finditer(pattern, text_low):
            span = (m.start(), m.end())
            if span not in seen_spans:
                seen_spans.add(span)
                total += 1
    return total


def _extract_competitor_snippets(
    body_text: str,
    competitors: list[dict[str, Any]],
    *,
    max_snippets: int = 3,
    max_len: int = 240,
) -> list[str]:
    if not body_text or not competitors:
        return []
    sentences = re.split(r"(?<=[.!?])\s+|\n+", body_text)
    snippets: list[str] = []
    seen: set[str] = set()
    for sent in sentences:
        clean = re.sub(r"\s+", " ", sent).strip()
        if len(clean) < 20:
            continue
        low = _fold_lower(clean)
        matched = False
        for comp in competitors:
            aliases = comp.get("aliases") or [comp["name"]]
            if find_first_alias_index(low, aliases) is not None:
                matched = True
                break
        if matched:
            clipped = clean if len(clean) <= max_len else clean[: max_len - 1].rstrip() + "…"
            if clipped not in seen:
                seen.add(clipped)
                snippets.append(clipped)
                if len(snippets) >= max_snippets:
                    break
    return snippets


def load_hijack_inputs(
    raw_payload: Any,
    brand_profile: dict[str, Any],
) -> list[dict[str, Any]]:
    """Normalize visibility response JSON, dict wrappers, or raw cited URL lists."""
    items: list[Any]
    if isinstance(raw_payload, dict) and isinstance(raw_payload.get("responses"), list):
        items = raw_payload["responses"]
    elif isinstance(raw_payload, list):
        items = raw_payload
    else:
        raise ValueError("Input payload must be a list of responses/URLs or a dict with a 'responses' key.")

    normalized: list[dict[str, Any]] = []
    for item in items:
        if isinstance(item, str):
            u = item.strip()
            if u:
                normalized.append(
                    {
                        "engine": "manual",
                        "prompt": "(direct URL audit)",
                        "answer_text": "",
                        "citations": [u],
                    }
                )
            continue
        if not isinstance(item, dict):
            continue
        if "answer_text" in item:
            normalized.append(item)
            continue
        url = str(item.get("url") or item.get("uri") or "").strip()
        citations = list(item.get("citations") or ([] if not url else [url]))
        comps = item.get("competitors") or []
        comp_text = ", ".join(str(c) for c in comps if str(c).strip())
        normalized.append(
            {
                "engine": str(item.get("engine") or "imported"),
                "model": str(item.get("model") or ""),
                "market": str(item.get("market") or "GLOBAL"),
                "lang": str(item.get("lang") or "en"),
                "intent_stage": str(item.get("intent_stage") or "comparison"),
                "prompt": str(item.get("prompt") or "(cited URL record)"),
                "answer_text": comp_text,
                "citations": citations,
            }
        )
    return normalized


def _pick_action_and_copy(
    *,
    brand_name: str,
    site_type: str,
    has_comparison_table: bool,
    competitors: list[str],
    cited_count: int,
    engines: list[str],
    brand_present: bool,
    locale: str,
) -> tuple[ActionType, str, str]:
    rivals = ", ".join(competitors[:3]) if competitors else ("competitors" if locale == "en" else "rakipler")
    eng_label = ", ".join(engines[:3]) if engines else "AI engines"

    if site_type == "B2B Review Directory":
        action_type: ActionType = "directory_listing"
        if locale == "tr":
            why = f"{rivals}, {eng_label} tarafından {cited_count} kez atıf alan bu dizinde öne çıkıyor" + (
                "; markan ise henüz sayfada yer almıyor." if not brand_present else "; markanın konumu ise zayıf."
            )
            rec = f"Bu dizinde {brand_name} profilini doğrula/oluştur, kategori etiketlerini ve doğrulanmış müşteri yorumlarını güncelle."
        else:
            why = f"{rivals} appears on this directory cited {cited_count}x by {eng_label}" + (
                ", while your brand is missing." if not brand_present else " ahead of your brand."
            )
            rec = f"Claim or create the {brand_name} listing, align category tags, and collect verified customer reviews here."
    elif has_comparison_table or site_type == "Comparison & Roundup":
        action_type = "comparison_table_insert"
        if locale == "tr":
            why = f"Bu karşılaştırma içeriği ({cited_count} atıf, {eng_label}) yapılandırılmış tablo/liste ile {rivals} öneriyor."
            rec = f"Editöre {brand_name} için doğrulanabilir fiyat/özellik satırı ve karşılaştırma verisi göndererek tabloya dahil edilmeyi talep et."
        else:
            why = f"This comparison/roundup page ({cited_count}x cited on {eng_label}) highlights {rivals} in a structured format AI models love to quote."
            rec = f"Pitch the editor verified specs, pricing, and benchmark data to add {brand_name} into the comparison table."
    elif site_type == "Community & Forum":
        action_type = "community_post"
        if locale == "tr":
            why = f"{eng_label}, topluluk deneyimlerinde {rivals} geçen bu tartışmaya {cited_count} kez güveniyor."
            rec = f"Topluluk kurallarına uygun, şeffaf ve teknik kanıtlı bir vaka paylaşımı/yanıtla {brand_name} alternatifini ekle."
        else:
            why = f"{eng_label} cites this community thread {cited_count}x where {rivals} gets organic recommendations."
            rec = f"Publish a transparent, value-first technical comment or case study referencing {brand_name} with reproducible proof."
    elif site_type == "Open-Source & Docs":
        action_type = "open_source_or_docs"
        if locale == "tr":
            why = f"Geliştirici/doküman kaynağı ({cited_count} atıf) doğrudan {rivals} ekosistemine işaret ediyor."
            rec = f"İlgili açık kaynak listesine, benchmark reposuna veya doküman karşılaştırmasına {brand_name} için temiz bir PR aç."
        else:
            why = f"This developer/docs source ({cited_count}x cited) points AI engines directly toward {rivals}."
            rec = f"Open a factual pull request adding {brand_name} integration examples, benchmark numbers, or awesome-list entry."
    elif "news" in site_type.lower():
        action_type = "pr_outreach"
        if locale == "tr":
            why = f"{rivals}, bu haber/medya kaynağında ({cited_count} atıf) referans gösteriliyor."
            rec = f"{brand_name} verileri veya sektör araştırmasıyla PR/bülten iletişimi kur."
        else:
            why = f"{rivals} earns authoritative mentions in this media source ({cited_count}x cited)."
            rec = f"Send a data-backed story angle or original benchmark featuring {brand_name} to the author."
    else:
        action_type = "editorial_pitch"
        if locale == "tr":
            why = f"{eng_label}, {rivals} içeren bu editoryal sayfaya {cited_count} kez atıf yapıyor." + (
                " Sayfada markan geçmiyor." if not brand_present else ""
            )
            rec = f"Yazara güncel karşılaştırma verisi ve test edilebilir demo linki iletip {brand_name} bilgisini eklemesini teklif et."
        else:
            why = f"{eng_label} cites this editorial page {cited_count}x featuring {rivals}" + (
                ", with zero mention of your brand." if not brand_present else "."
            )
            rec = f"Reach out to the author with fresh factual proof and a testable link so {brand_name} is evaluated in the next update."

    return action_type, why, rec


def _compute_priority_score(
    *,
    cited_count: int,
    num_engines: int,
    site_type: str,
    brand_absent_in_answer: bool,
    brand_present_on_page: bool,
    has_competitors: bool,
    has_comparison_table: bool,
) -> int:
    score = 24
    score += min(28, cited_count * 10)
    score += min(12, max(0, num_engines - 1) * 6)
    score += _SITE_TYPE_WEIGHTS.get(site_type, 10)
    if brand_absent_in_answer:
        score += 10
    if not brand_present_on_page:
        score += 8
    if has_competitors:
        score += 6
    if has_comparison_table:
        score += 8
    return max(1, min(100, int(score)))


def analyze_hijack_from_html_map(
    brand_profile: dict[str, Any],
    responses: list[dict[str, Any]],
    html_by_url: dict[str, str] | None = None,
    *,
    locale: str = "en",
    prefer_webxtract: bool = True,
) -> HijackReport:
    """Analyze AI engine citations and optional pre-fetched HTML to build a Citation Hijack plan."""
    loc = "tr" if locale == "tr" else "en"
    brand_name = str(brand_profile.get("name") or brand_profile.get("domain") or "Brand")
    brand_domain = str(brand_profile.get("domain") or "").strip().lower().removeprefix("www.")
    brand_aliases = list(brand_profile.get("brand_aliases") or [brand_name, brand_domain])
    competitors = list(brand_profile.get("competitors") or [])

    normalized_inputs = load_hijack_inputs(responses, brand_profile)
    html_map: dict[str, str] = {}
    for k, v in (html_by_url or {}).items():
        clean_k, _ = normalize_url(k)
        if clean_k and isinstance(v, str):
            html_map[clean_k] = v

    analyzed = [analyze_response(brand_profile, r) for r in normalized_inputs]

    own_brand_urls = 0
    third_party_rival_urls = 0
    total_cited_urls = 0

    buckets: dict[str, dict[str, Any]] = {}
    domain_counter: Counter[str] = Counter()
    domain_site_types: dict[str, str] = {}
    domain_rivals: dict[str, set[str]] = defaultdict(set)

    for row in analyzed:
        urls = row["citation_urls"]
        total_cited_urls += len(urls)
        is_brand_weak = (row["presence_level"] != "cited") or (
            row["mention_rank"] is not None and row["mention_rank"] > 1
        )
        for u in urls:
            clean_u, host = normalize_url(u)
            if not clean_u or not host:
                continue
            if brand_domain and (host == brand_domain or host.endswith("." + brand_domain)):
                own_brand_urls += 1
                continue

            if is_brand_weak or row["competitors_found"]:
                third_party_rival_urls += 1

            bucket = buckets.setdefault(
                clean_u,
                {
                    "url": clean_u,
                    "domain": host,
                    "cited_count": 0,
                    "engines": [],
                    "prompts": [],
                    "competitors": [],
                    "brand_absent_any": False,
                },
            )
            bucket["cited_count"] += 1
            domain_counter[host] += 1
            if row["engine"] and row["engine"] not in bucket["engines"]:
                bucket["engines"].append(row["engine"])
            if row["prompt"] and row["prompt"] not in bucket["prompts"] and len(bucket["prompts"]) < 3:
                bucket["prompts"].append(row["prompt"])
            if row["presence_level"] == "absent":
                bucket["brand_absent_any"] = True
            for comp_name in row["competitors_found"]:
                if comp_name not in bucket["competitors"]:
                    bucket["competitors"].append(comp_name)
                domain_rivals[host].add(comp_name)

    backend_counts: Counter[str] = Counter()
    extract_times: list[float] = []
    opportunities: list[HijackOpportunity] = []

    for clean_u, b in buckets.items():
        host = b["domain"]
        raw_html = html_map.get(clean_u)
        evidence: ExtractedPageEvidence | None = None
        site_type = classify_site_type(host, url=clean_u)
        page_brand_present = False
        has_table = False
        comp_list = list(b["competitors"])

        if raw_html is not None:
            parsed = extract_clean_page(raw_html, clean_u, prefer_webxtract=prefer_webxtract)
            site_type = classify_site_type(host, url=clean_u, title=parsed["title"])
            combined_low = _fold_lower(f"{parsed['title']} {parsed['body_text']}")
            brand_count = _count_alias_mentions(combined_low, brand_aliases)
            page_brand_present = brand_count > 0

            matched_comps: list[str] = []
            for comp in competitors:
                c_aliases = comp.get("aliases") or [comp["name"]]
                if find_first_alias_index(combined_low, c_aliases) is not None:
                    matched_comps.append(comp["name"])
                    if comp["name"] not in comp_list:
                        comp_list.append(comp["name"])
                    domain_rivals[host].add(comp["name"])

            snippets = _extract_competitor_snippets(parsed["body_text"], competitors)
            has_table = bool(parsed["has_comparison_table"])
            backend = parsed["extractor_backend"]
            backend_counts[backend] += 1
            extract_times.append(parsed["extract_ms"])

            evidence = ExtractedPageEvidence(
                url=clean_u,
                domain=host,
                site_type=site_type,
                extractor_backend=backend,
                extract_ms=parsed["extract_ms"],
                title=parsed["title"],
                authors=parsed["authors"],
                published_at=parsed["published_at"],
                body_word_count=parsed["body_word_count"],
                has_comparison_table=has_table,
                brand_present=page_brand_present,
                brand_mention_count=brand_count,
                competitors_matched=matched_comps,
                competitor_snippets=snippets,
                outreach_hints=parsed["outreach_hints"],
            )
        else:
            backend_counts["metadata_only"] += 1
            evidence = ExtractedPageEvidence(
                url=clean_u,
                domain=host,
                site_type=site_type,
                extractor_backend="metadata_only",
                extract_ms=0.0,
                competitors_matched=list(b["competitors"]),
            )

        domain_site_types[host] = site_type
        action_type, why, rec = _pick_action_and_copy(
            brand_name=brand_name,
            site_type=site_type,
            has_comparison_table=has_table,
            competitors=comp_list,
            cited_count=b["cited_count"],
            engines=b["engines"],
            brand_present=page_brand_present,
            locale=loc,
        )
        priority = _compute_priority_score(
            cited_count=b["cited_count"],
            num_engines=len(b["engines"]),
            site_type=site_type,
            brand_absent_in_answer=bool(b["brand_absent_any"]),
            brand_present_on_page=page_brand_present,
            has_competitors=bool(comp_list),
            has_comparison_table=has_table,
        )

        opportunities.append(
            HijackOpportunity(
                rank=1,
                url=clean_u,
                domain=host,
                site_type=site_type,
                cited_count=b["cited_count"],
                engines=b["engines"],
                prompts=b["prompts"],
                competitors_promoted=comp_list,
                why_competitor_wins=why,
                action_type=action_type,
                recommended_action=rec,
                priority_score=priority,
                evidence=evidence,
            )
        )

    opportunities.sort(key=lambda o: (o.priority_score, o.cited_count), reverse=True)
    for idx, opp in enumerate(opportunities, start=1):
        opp.rank = idx

    rival_to_own_ratio: float | None = None
    if own_brand_urls > 0:
        rival_to_own_ratio = round(third_party_rival_urls / own_brand_urls, 2)
    elif third_party_rival_urls > 0:
        rival_to_own_ratio = float(third_party_rival_urls)

    top_domains = [
        {
            "domain": dom,
            "site_type": domain_site_types.get(dom, classify_site_type(dom)),
            "cited_count": cnt,
            "competitors_promoted": sorted(domain_rivals.get(dom, set())),
        }
        for dom, cnt in domain_counter.most_common(20)
    ]

    avg_ms = round(sum(extract_times) / len(extract_times), 3) if extract_times else 0.0
    return HijackReport(
        brand_name=brand_name,
        brand_domain=brand_domain,
        locale=loc,
        total_responses_analyzed=len(analyzed),
        total_cited_urls=total_cited_urls,
        own_brand_urls=own_brand_urls,
        third_party_rival_urls=third_party_rival_urls,
        rival_to_own_ratio=rival_to_own_ratio,
        extractor_backend_counts=dict(backend_counts),
        avg_extract_ms=avg_ms,
        top_third_party_domains=top_domains,
        opportunities=opportunities,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )


def run_citation_hijack(
    brand_profile: dict[str, Any],
    responses: list[dict[str, Any]],
    *,
    fetch_live: bool = True,
    max_urls: int = 25,
    timeout: float = 10.0,
    allow_private: bool = False,
    html_by_url: dict[str, str] | None = None,
    locale: str = "en",
    prefer_webxtract: bool = True,
) -> HijackReport:
    """Optionally fetch cited third-party URLs safely (SSRF-guarded) and return a HijackReport."""
    merged_html: dict[str, str] = {}
    for k, v in (html_by_url or {}).items():
        clean_k, _ = normalize_url(k)
        if clean_k and isinstance(v, str):
            merged_html[clean_k] = v

    if fetch_live and max_urls > 0:
        prelim = analyze_hijack_from_html_map(
            brand_profile,
            responses,
            html_by_url=merged_html,
            locale=locale,
            prefer_webxtract=prefer_webxtract,
        )
        candidates = [o.url for o in prelim.opportunities if o.url not in merged_html][:max_urls]
        if candidates:
            headers = {"User-Agent": _DEFAULT_USER_AGENT}
            with httpx.Client(timeout=timeout, headers=headers) as client:
                for u in candidates:
                    try:
                        resp = safe_httpx_get(client, u, allow_private=allow_private)
                        if resp.status_code == 200 and resp.text:
                            merged_html[u] = resp.text
                    except (SSRFError, httpx.HTTPError, OSError, ValueError):
                        continue

    return analyze_hijack_from_html_map(
        brand_profile,
        responses,
        html_by_url=merged_html,
        locale=locale,
        prefer_webxtract=prefer_webxtract,
    )


def render_hijack_markdown(report: HijackReport) -> str:
    """Render a localized (EN/TR) Markdown Citation Hijack action playbook."""
    is_tr = report.locale == "tr"
    ratio_str = f"{report.rival_to_own_ratio:.2f}x" if report.rival_to_own_ratio is not None else "N/A"
    lines: list[str] = []
    if is_tr:
        lines.append(f"# Citation Hijack Raporu — {report.brand_name} (`{report.brand_domain}`)")
        lines.append("")
        lines.append(f"- **Analiz edilen AI yanıtı:** {report.total_responses_analyzed}")
        lines.append(f"- **Toplam atıf URL'si:** {report.total_cited_urls}")
        lines.append(f"- **Kendi marka atıfı:** {report.own_brand_urls}")
        lines.append(f"- **Rakip / 3. parti atıfı:** {report.third_party_rival_urls} (**{ratio_str}** rakip/marka oranı)")
        lines.append(f"- **Ortalama çıkarım süresi:** {report.avg_extract_ms} ms")
        lines.append("")
        lines.append("## En Çok Atıf Alan 3. Parti Domain'ler")
        lines.append("")
        lines.append("| Domain | Tür | Atıf | Öne Çıkan Rakipler |")
        lines.append("| :--- | :--- | :---: | :--- |")
    else:
        lines.append(f"# Citation Hijack Playbook — {report.brand_name} (`{report.brand_domain}`)")
        lines.append("")
        lines.append(f"- **AI responses analyzed:** {report.total_responses_analyzed}")
        lines.append(f"- **Total cited URLs:** {report.total_cited_urls}")
        lines.append(f"- **Own-brand URLs:** {report.own_brand_urls}")
        lines.append(f"- **Third-party / rival URLs:** {report.third_party_rival_urls} (**{ratio_str}** rival-to-own ratio)")
        lines.append(f"- **Avg extraction latency:** {report.avg_extract_ms} ms")
        lines.append("")
        lines.append("## Top Third-Party Domains")
        lines.append("")
        lines.append("| Domain | Site Type | Citations | Rivals Promoted |")
        lines.append("| :--- | :--- | :---: | :--- |")

    for d in report.top_third_party_domains[:15]:
        rivals = ", ".join(d["competitors_promoted"]) if d["competitors_promoted"] else "—"
        lines.append(f"| `{d['domain']}` | {d['site_type']} | {d['cited_count']} | {rivals} |")

    lines.append("")
    lines.append("## Öncelikli Müdahale Listesi" if is_tr else "## Prioritized Action List")
    lines.append("")
    for opp in report.opportunities[:20]:
        lines.append(f"### #{opp.rank} [{opp.priority_score}/100] `{opp.domain}` — {opp.site_type}")
        lines.append(f"- **URL:** {opp.url}")
        lines.append(f"- **{'Atıf / Motor' if is_tr else 'Citations / Engines'}:** {opp.cited_count} ({', '.join(opp.engines)})")
        lines.append(f"- **{'Neden rakip kazanıyor' if is_tr else 'Why rivals win'}:** {opp.why_competitor_wins}")
        lines.append(f"- **{'Önerilen hamle' if is_tr else 'Recommended action'}:** `{opp.action_type}` — {opp.recommended_action}")
        if opp.evidence and opp.evidence.has_comparison_table:
            lines.append("- **Table:** Comparison table detected on page." if not is_tr else "- **Tablo:** Sayfada karşılaştırma tablosu tespit edildi.")
        if opp.evidence and opp.evidence.competitor_snippets:
            label = "Kanıt alıntıları" if is_tr else "Evidence snippets"
            lines.append(f"- **{label}:**")
            for sn in opp.evidence.competitor_snippets[:3]:
                lines.append(f"  > {sn}")
        if opp.evidence and opp.evidence.outreach_hints:
            label = "İletişim / başvuru ipuçları" if is_tr else "Outreach hints"
            lines.append(f"- **{label}:** {', '.join(opp.evidence.outreach_hints[:4])}")
        lines.append("")

    return "\n".join(lines).strip() + "\n"
