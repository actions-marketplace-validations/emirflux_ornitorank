"""Pydantic v2 models for the OrnitoRank Citation Hijack Engine."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ExtractorBackend = Literal["webxtract", "bs4_fallback", "metadata_only"]
ActionType = Literal[
    "directory_listing",
    "comparison_table_insert",
    "editorial_pitch",
    "community_post",
    "open_source_or_docs",
    "pr_outreach",
]


class ExtractedPageEvidence(BaseModel):
    """Structured evidence extracted from a cited third-party web page."""

    url: str
    domain: str
    site_type: str
    extractor_backend: ExtractorBackend
    extract_ms: float = Field(ge=0.0)
    title: str = ""
    authors: list[str] = Field(default_factory=list)
    published_at: str | None = None
    body_word_count: int = Field(default=0, ge=0)
    has_comparison_table: bool = False
    brand_present: bool = False
    brand_mention_count: int = Field(default=0, ge=0)
    competitors_matched: list[str] = Field(default_factory=list)
    competitor_snippets: list[str] = Field(default_factory=list)
    outreach_hints: list[str] = Field(default_factory=list)


class HijackOpportunity(BaseModel):
    """Prioritized third-party citation opportunity where rivals beat the target brand."""

    rank: int = Field(ge=1)
    url: str
    domain: str
    site_type: str
    cited_count: int = Field(ge=1)
    engines: list[str] = Field(default_factory=list)
    prompts: list[str] = Field(default_factory=list)
    competitors_promoted: list[str] = Field(default_factory=list)
    why_competitor_wins: str
    action_type: ActionType
    recommended_action: str
    priority_score: int = Field(ge=0, le=100)
    evidence: ExtractedPageEvidence | None = None


class HijackReport(BaseModel):
    """Complete Citation Hijack report comparing own vs. rival third-party AI citations."""

    brand_name: str
    brand_domain: str
    locale: str = "en"
    total_responses_analyzed: int = Field(ge=0)
    total_cited_urls: int = Field(ge=0)
    own_brand_urls: int = Field(ge=0)
    third_party_rival_urls: int = Field(ge=0)
    rival_to_own_ratio: float | None = None
    extractor_backend_counts: dict[str, int] = Field(default_factory=dict)
    avg_extract_ms: float = Field(default=0.0, ge=0.0)
    top_third_party_domains: list[dict[str, Any]] = Field(default_factory=list)
    opportunities: list[HijackOpportunity] = Field(default_factory=list)
    generated_at: str
