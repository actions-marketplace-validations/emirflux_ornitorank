"""Fast HTML extraction and third-party page classification for Citation Hijack."""
from __future__ import annotations

import re
import time
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

_REVIEW_DIRECTORIES = (
    "g2.com",
    "capterra.com",
    "trustpilot.com",
    "getapp.com",
    "softwareadvice.com",
    "producthunt.com",
    "f6s.com",
    "alternativeto.net",
    "sourceforge.net",
    "trustradius.com",
    "sikayetvar.com",
    "armut.com",
    "clutch.co",
)

_COMMUNITY_DOMAINS = (
    "dev.to",
    "reddit.com",
    "stackoverflow.com",
    "stackexchange.com",
    "medium.com",
    "eksisozluk.com",
    "news.ycombinator.com",
    "quora.com",
    "hashnode.dev",
    "substack.com",
    "youtube.com",
    "linkedin.com",
    "x.com",
    "twitter.com",
)

_OSS_DOCS_DOMAINS = (
    "github.com",
    "gitlab.com",
    "pypi.org",
    "npmjs.com",
    "huggingface.co",
    "crates.io",
    "readthedocs.io",
    "readthedocs.org",
    "aws.amazon.com",
)

_COMPARISON_KEYWORDS = (
    " vs ",
    " vs.",
    "-vs-",
    "/vs/",
    "versus",
    "alternatives",
    "alternative",
    "comparison",
    "compare",
    "best-",
    "/best-",
    "best ",
    "top ",
    "roundup",
    "review",
    "karşılaştırma",
    "alternatif",
    "en iyi",
    "en-iyi",
)

_COMPARISON_TABLE_HEADERS = (
    "feature",
    "price",
    "pricing",
    "plan",
    "rating",
    "score",
    "pros",
    "cons",
    "free tier",
    "platform",
    "ozellik",
    "özellik",
    "fiyat",
    "puan",
    "ücret",
)

_OUTREACH_PATH_KEYWORDS = (
    "/submit",
    "/contact",
    "/advertise",
    "/write-for-us",
    "/list-your",
    "/claim",
    "/add-product",
    "/iletisim",
    "/reklam",
)

_IGNORED_EMAIL_PREFIXES = (
    "noreply@",
    "no-reply@",
    "donotreply@",
    "privacy@",
    "dpo@",
    "legal@",
    "abuse@",
    "security@",
    "postmaster@",
    "support@example",
)


def _bare_domain(domain_or_url: str) -> str:
    raw = (domain_or_url or "").strip().lower()
    if "://" in raw:
        raw = urlparse(raw).hostname or raw
    raw = raw.split(":")[0]
    if raw.startswith("www."):
        raw = raw[4:]
    return raw


def _matches_domain(host: str, targets: tuple[str, ...]) -> bool:
    for t in targets:
        if host == t or host.endswith("." + t):
            return True
    return False


def classify_site_type(domain: str, url: str = "", title: str = "") -> str:
    """Classify a third-party cited page into an actionable GEO channel category."""
    host = _bare_domain(domain or url)
    combined = f"{url} {title}".lower()

    if _matches_domain(host, _REVIEW_DIRECTORIES):
        return "B2B Review Directory"
    if _matches_domain(host, _COMMUNITY_DOMAINS):
        return "Community & Forum"
    if _matches_domain(host, _OSS_DOCS_DOMAINS) or host.startswith("docs."):
        return "Open-Source & Docs"
    if any(kw in combined for kw in _COMPARISON_KEYWORDS):
        return "Comparison & Roundup"
    return "Editorial / Blog"


def _extract_tables_and_outreach(soup: BeautifulSoup, page_url: str) -> tuple[bool, list[str]]:
    has_comparison_table = False
    for table in soup.find_all("table"):
        rows = table.find_all("tr")
        if len(rows) < 2:
            continue
        header_cells = rows[0].find_all(["th", "td"])
        if len(header_cells) < 2:
            continue
        header_text = " ".join(c.get_text(" ", strip=True).lower() for c in header_cells)
        if len(header_cells) >= 3 or any(k in header_text for k in _COMPARISON_TABLE_HEADERS):
            has_comparison_table = True
            break
        if len(rows) >= 3:
            has_comparison_table = True
            break

    hints: list[str] = []
    seen: set[str] = set()

    def _add_hint(val: str) -> None:
        v = val.strip()
        if not v or v in seen or len(hints) >= 8:
            return
        seen.add(v)
        hints.append(v)

    for a in soup.find_all("a", href=True):
        href = str(a["href"]).strip()
        low = href.lower()
        if low.startswith("mailto:"):
            addr = href.split(":", 1)[1].split("?", 1)[0].strip().lower()
            if addr and "@" in addr and not any(addr.startswith(p) for p in _IGNORED_EMAIL_PREFIXES):
                _add_hint(f"mailto:{addr}")
            continue
        if any(kw in low for kw in _OUTREACH_PATH_KEYWORDS):
            resolved = urljoin(page_url, href) if page_url else href
            if resolved.startswith(("http://", "https://")):
                _add_hint(resolved)

    return has_comparison_table, hints


def _extract_with_bs4(soup: BeautifulSoup) -> dict[str, Any]:
    title = ""
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
    if not title:
        og_title = soup.find("meta", attrs={"property": "og:title"})
        if og_title and og_title.get("content"):
            title = str(og_title["content"]).strip()
    if not title:
        h1 = soup.find("h1")
        if h1:
            title = h1.get_text(" ", strip=True)

    authors: list[str] = []
    for attr in ({"name": "author"}, {"property": "article:author"}):
        tag = soup.find("meta", attrs=attr)
        if tag and tag.get("content"):
            val = str(tag["content"]).strip()
            if val and val not in authors:
                authors.append(val)

    published_at: str | None = None
    for attr in (
        {"property": "article:published_time"},
        {"name": "pubdate"},
        {"name": "date"},
    ):
        tag = soup.find("meta", attrs=attr)
        if tag and tag.get("content"):
            published_at = str(tag["content"]).strip()
            break
    if not published_at:
        time_tag = soup.find("time", attrs={"datetime": True})
        if time_tag and time_tag.get("datetime"):
            published_at = str(time_tag["datetime"]).strip()

    # Copy minimal clean content without mutating caller soup for hints
    clone = BeautifulSoup(str(soup), "html.parser")
    for noise in clone(["script", "style", "noscript", "svg", "nav", "footer"]):
        noise.decompose()
    container = clone.find("article") or clone.find("main") or clone.body or clone
    raw_text = container.get_text(" ", strip=True)
    body_text = re.sub(r"\s+", " ", raw_text).strip()
    return {
        "title": title,
        "authors": authors,
        "published_at": published_at,
        "body_text": body_text,
    }


def extract_clean_page(
    html: str,
    url: str,
    *,
    prefer_webxtract: bool = True,
) -> dict[str, Any]:
    """Extract clean article text, metadata, tables, and outreach hints from HTML.

    Uses the tiny GBDT ``webxtract`` extractor when installed and ``prefer_webxtract=True``,
    falling back seamlessly to BeautifulSoup when unavailable or on extraction error.
    """
    t0 = time.perf_counter()
    backend = "bs4_fallback"
    title = ""
    authors: list[str] = []
    published_at: str | None = None
    body_text = ""

    raw_html = html or ""
    if prefer_webxtract and raw_html.strip():
        try:
            import webxtract  # type: ignore[import-not-found]

            article = webxtract.extract(raw_html, url=url)
            title = str(getattr(article, "title", "") or "").strip()
            raw_authors = getattr(article, "authors", None) or []
            authors = [str(a).strip() for a in raw_authors if str(a).strip()]
            pub = getattr(article, "published_at", None)
            published_at = str(pub).strip() if pub else None
            body_text = str(getattr(article, "body_text", "") or "").strip()
            backend = "webxtract"
        except Exception:
            backend = "bs4_fallback"

    soup = BeautifulSoup(raw_html, "html.parser")
    has_comparison_table, outreach_hints = _extract_tables_and_outreach(soup, url)

    if backend != "webxtract":
        parsed = _extract_with_bs4(soup)
        title = parsed["title"]
        authors = parsed["authors"]
        published_at = parsed["published_at"]
        body_text = parsed["body_text"]
    elif not title:
        if soup.title and soup.title.string:
            title = soup.title.string.strip()

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    words = len(body_text.split()) if body_text else 0
    return {
        "extractor_backend": backend,
        "extract_ms": elapsed_ms,
        "title": title,
        "authors": authors,
        "published_at": published_at,
        "body_text": body_text,
        "body_word_count": words,
        "has_comparison_table": has_comparison_table,
        "outreach_hints": outreach_hints,
    }
