"""OrnitoRank Citation Hijack Engine."""
from __future__ import annotations

from .engine import (
    analyze_hijack_from_html_map,
    load_hijack_inputs,
    render_hijack_markdown,
    run_citation_hijack,
)
from .extractor import classify_site_type, extract_clean_page
from .models import ExtractedPageEvidence, HijackOpportunity, HijackReport

__all__ = [
    "ExtractedPageEvidence",
    "HijackOpportunity",
    "HijackReport",
    "analyze_hijack_from_html_map",
    "classify_site_type",
    "extract_clean_page",
    "load_hijack_inputs",
    "render_hijack_markdown",
    "run_citation_hijack",
]
