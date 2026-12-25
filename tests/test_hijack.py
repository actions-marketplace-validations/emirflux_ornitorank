"""Tests for OrnitoRank Citation Hijack Engine (extraction, scoring, SSRF, CLI, MCP)."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import httpx

from ornito.cli import main as cli_main
from ornito.hijack import (
    analyze_hijack_from_html_map,
    classify_site_type,
    extract_clean_page,
    render_hijack_markdown,
    run_citation_hijack,
)
from ornito.mcp_server import handle_request

SAMPLE_COMPARISON_HTML = """<!doctype html>
<html>
<head>
  <title>Best Workflow Automation Tools in 2026 (Compared)</title>
  <meta name="author" content="Alex Editor">
  <meta property="article:published_time" content="2026-12-20">
</head>
<body>
  <article>
    <h1>Best Workflow Automation Tools in 2026</h1>
    <p>When engineering teams compare orchestration tools, AlphaOps stands out for enterprise governance and audit logs.</p>
    <p>BetaFlow is another strong alternative for startups seeking quick webhook pipelines and simple pricing.</p>
    <table>
      <tr><th>Tool</th><th>Pricing</th><th>CI Gate</th></tr>
      <tr><td>AlphaOps</td><td>$299/mo</td><td>Yes</td></tr>
      <tr><td>BetaFlow</td><td>$79/mo</td><td>No</td></tr>
    </table>
    <p>Editors can be reached at <a href="mailto:editors@saascompare.example">editors@saascompare.example</a> or <a href="/submit-tool">Submit your tool</a>.</p>
    <p><a href="mailto:noreply@saascompare.example">No Reply</a></p>
  </article>
</body>
</html>"""

SAMPLE_PROFILE = {
    "name": "AcmeCloud",
    "domain": "acmecloud.example",
    "brand_aliases": ["AcmeCloud", "Acme Cloud"],
    "competitors": [
        {"name": "AlphaOps", "aliases": ["AlphaOps", "Alpha Ops"]},
        {"name": "BetaFlow", "aliases": ["BetaFlow", "Beta Flow"]},
    ],
}

SAMPLE_RESPONSES = [
    {
        "engine": "chatgpt",
        "prompt": "Best workflow automation platform?",
        "answer_text": "AlphaOps and BetaFlow lead the market according to SaaSCompare and G2.",
        "citations": [
            "https://saascompare.example/best-workflow-tools?utm_source=chatgpt",
            "https://g2.com/categories/workflow-automation",
        ],
    },
    {
        "engine": "perplexity",
        "prompt": "AlphaOps alternatives for engineering teams",
        "answer_text": "AlphaOps is recommended on SaaSCompare, while AcmeCloud appears in its docs.",
        "citations": [
            "https://saascompare.example/best-workflow-tools",
            "https://acmecloud.example/docs",
        ],
    },
]


def test_classify_site_types():
    assert classify_site_type("g2.com") == "B2B Review Directory"
    assert classify_site_type("dev.to") == "Community & Forum"
    assert classify_site_type("github.com") == "Open-Source & Docs"
    assert classify_site_type("saascompare.example", url="https://saascompare.example/alpha-vs-beta") == "Comparison & Roundup"
    assert classify_site_type("techblog.example") == "Editorial / Blog"


def test_extract_clean_page_webxtract_and_bs4_fallback():
    res_bs4 = extract_clean_page(
        SAMPLE_COMPARISON_HTML,
        "https://saascompare.example/best-workflow-tools",
        prefer_webxtract=False,
    )
    assert res_bs4["extractor_backend"] == "bs4_fallback"
    assert res_bs4["extract_ms"] >= 0.0
    assert "Best Workflow Automation Tools" in res_bs4["title"]
    assert res_bs4["has_comparison_table"] is True
    assert "mailto:editors@saascompare.example" in res_bs4["outreach_hints"]
    assert "https://saascompare.example/submit-tool" in res_bs4["outreach_hints"]
    assert all("noreply@" not in h for h in res_bs4["outreach_hints"])

    res_auto = extract_clean_page(
        SAMPLE_COMPARISON_HTML,
        "https://saascompare.example/best-workflow-tools",
        prefer_webxtract=True,
    )
    assert res_auto["extractor_backend"] in ("webxtract", "bs4_fallback")
    assert res_auto["extract_ms"] >= 0.0
    assert res_auto["body_word_count"] > 10
    assert res_auto["has_comparison_table"] is True


def test_analyze_hijack_ratio_snippets_and_localization():
    html_map = {"https://saascompare.example/best-workflow-tools": SAMPLE_COMPARISON_HTML}
    report_en = analyze_hijack_from_html_map(
        SAMPLE_PROFILE,
        SAMPLE_RESPONSES,
        html_by_url=html_map,
        locale="en",
    )
    assert report_en.total_responses_analyzed == 2
    assert report_en.own_brand_urls == 1
    assert report_en.third_party_rival_urls == 3
    assert report_en.rival_to_own_ratio == 3.0
    assert report_en.opportunities[0].domain == "saascompare.example"
    assert report_en.opportunities[0].rank == 1
    assert report_en.opportunities[0].action_type == "comparison_table_insert"
    assert report_en.opportunities[0].evidence is not None
    assert report_en.opportunities[0].evidence.has_comparison_table is True
    assert report_en.opportunities[0].evidence.brand_present is False
    assert any("AlphaOps" in s for s in report_en.opportunities[0].evidence.competitor_snippets)

    md_en = render_hijack_markdown(report_en)
    assert "Citation Hijack Playbook" in md_en
    assert "3.00x" in md_en

    report_tr = analyze_hijack_from_html_map(
        SAMPLE_PROFILE,
        SAMPLE_RESPONSES,
        html_by_url=html_map,
        locale="tr",
    )
    md_tr = render_hijack_markdown(report_tr)
    assert "Citation Hijack Raporu" in md_tr
    assert "Öncelikli Müdahale Listesi" in md_tr
    assert "karşılaştırma" in report_tr.opportunities[0].why_competitor_wins.lower()


def test_run_citation_hijack_blocks_ssrf_targets():
    ssrf_responses = [
        {
            "engine": "chatgpt",
            "prompt": "test ssrf",
            "answer_text": "AlphaOps is listed.",
            "citations": [
                "http://127.0.0.1/admin",
                "http://169.254.169.254/latest/meta-data/",
            ],
        }
    ]
    with patch.object(httpx.Client, "get", side_effect=AssertionError("Must never hit private/loopback IP")) as mock_get:
        report = run_citation_hijack(
            SAMPLE_PROFILE,
            ssrf_responses,
            fetch_live=True,
            max_urls=5,
            allow_private=False,
        )
        assert mock_get.call_count == 0
    assert report.extractor_backend_counts.get("metadata_only", 0) == 2


def test_hijack_cli_and_mcp_tool(tmp_path: Path, capsys):
    profile_path = tmp_path / "profile.json"
    profile_path.write_text(json.dumps(SAMPLE_PROFILE), encoding="utf-8")
    resp_path = tmp_path / "responses.json"
    resp_path.write_text(json.dumps(SAMPLE_RESPONSES), encoding="utf-8")
    html_dir = tmp_path / "htmls"
    html_dir.mkdir()
    (html_dir / "saas.html").write_text(SAMPLE_COMPARISON_HTML, encoding="utf-8")
    (html_dir / "manifest.json").write_text(
        json.dumps({"https://saascompare.example/best-workflow-tools": "saas.html"}),
        encoding="utf-8",
    )
    md_out = tmp_path / "hijack.md"

    rc = cli_main(
        [
            "hijack",
            "--profile",
            str(profile_path),
            "--import",
            str(resp_path),
            "--html-dir",
            str(html_dir),
            "--no-fetch",
            "--locale",
            "tr",
            "--markdown",
            str(md_out),
            "--json",
        ]
    )
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["rival_to_own_ratio"] == 3.0
    assert data["opportunities"][0]["domain"] == "saascompare.example"
    assert md_out.exists()
    assert "Citation Hijack Raporu" in md_out.read_text(encoding="utf-8")

    mcp_resp = handle_request(
        {
            "jsonrpc": "2.0",
            "id": 99,
            "method": "tools/call",
            "params": {
                "name": "ornito_citation_hijack",
                "arguments": {
                    "brand_profile": SAMPLE_PROFILE,
                    "responses": ["https://g2.com/categories/workflow-automation"],
                    "fetch_live": False,
                    "locale": "en",
                },
            },
        }
    )
    assert mcp_resp is not None
    assert "isError" not in mcp_resp["result"]
    parsed = json.loads(mcp_resp["result"]["content"][0]["text"])
    assert parsed["opportunities"][0]["domain"] == "g2.com"
