"""Best-effort public HTML fetch + JD-ish extraction (robots.txt aware).

Built for human-reviewed imports — extraction may be incomplete behind JS-heavy sites or login walls.
"""

from __future__ import annotations

import asyncio
import ipaddress
import json as json_stdlib
import re
from dataclasses import dataclass
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup

from app.config import settings


FETCH_USER_AGENT = settings.job_fetch_user_agent.strip() or "ApplyFirstBot/1.0"


@dataclass
class FetchOutcome:
    title: str
    company: str | None
    description: str
    resolved_url: str
    warnings: list[str]


def _normalize_allowlist(raw: str) -> list[str]:
    return [p.strip().lower() for p in raw.split(",") if p.strip()]


def _host_allowed(hostname: str) -> tuple[bool, str | None]:
    """Returns (ok, reason). Empty allowlist => allow (still subject to block rules)."""
    host_l = hostname.lower().strip(".")
    allow = _normalize_allowlist(settings.job_fetch_domain_allowlist)
    if not allow:
        return True, None
    for suffix in allow:
        if host_l == suffix or host_l.endswith("." + suffix):
            return True, None
    return False, "Host not on JOB_FETCH_DOMAIN_ALLOWLIST"


def _host_blocked(hostname: str) -> tuple[bool, str | None]:
    host_l = hostname.strip().lower()
    block = _normalize_allowlist(settings.job_fetch_domain_blocklist)
    for suffix in block:
        if host_l == suffix or host_l.endswith("." + suffix):
            return True, f"Blocked domain ({suffix})"
    try:
        addr = ipaddress.ip_address(host_l)
        if addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_reserved:
            return True, "Blocked IP range"
    except ValueError:
        pass
    return False, None


async def _robots_allows(url: str) -> tuple[bool, str | None]:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False, "Only http(s) URLs"
    base = f"{parsed.scheme}://{parsed.netloc}"
    robots_url = f"{base}/robots.txt"

    def _check() -> tuple[bool, str | None]:
        rp = RobotFileParser()
        rp.set_url(robots_url)
        try:
            rp.read()
        except Exception:
            return True, None
        if not rp.can_fetch(FETCH_USER_AGENT, url):
            return False, "robots.txt disallows this fetch"
        return True, None

    return await asyncio.to_thread(_check)


async def fetch_html(url: str) -> tuple[str, str, list[str]]:
    """Returns html, final_url after redirects, warnings."""
    warnings: list[str] = []
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("URL must be http or https")
    hostname = parsed.hostname
    if not hostname:
        raise ValueError("Invalid URL")

    blocked, breason = _host_blocked(hostname)
    if blocked:
        raise PermissionError(breason or "Host blocked")

    ok_allow, allow_reason = _host_allowed(hostname)
    if not ok_allow:
        raise PermissionError(allow_reason or "Host not allowed")

    robots_ok, robots_reason = await _robots_allows(url)
    if not robots_ok:
        if settings.job_fetch_enforce_robots:
            raise PermissionError(robots_reason or "Blocked by robots.txt")
        warnings.append(
            "robots.txt disallowed this fetch for configured user-agent, but import proceeded due to JOB_FETCH_ENFORCE_ROBOTS=false."
        )

    max_bytes = max(32_768, settings.job_fetch_max_bytes)
    timeout = httpx.Timeout(settings.job_fetch_timeout_seconds)

    async with httpx.AsyncClient(
        headers={"User-Agent": FETCH_USER_AGENT, "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8"},
        follow_redirects=True,
        timeout=timeout,
    ) as client:
        async with client.stream("GET", url) as resp:
            final_url = str(resp.url)
            if resp.status_code == 401 or resp.status_code == 403:
                raise PermissionError(f"HTTP {resp.status_code} (login wall or forbidden)")
            if resp.status_code >= 400:
                raise RuntimeError(f"HTTP {resp.status_code}")

            chunks: list[bytes] = []
            total = 0
            enc: str | None = resp.encoding
            async for chunk in resp.aiter_bytes():
                total += len(chunk)
                if total > max_bytes:
                    warnings.append("Response truncated — maximum download size reached.")
                    break
                chunks.append(chunk)

    raw = b"".join(chunks)
    try:
        text = raw.decode(enc or "utf-8", errors="replace")
    except Exception:
        text = raw.decode("utf-8", errors="replace")

    return text, final_url, warnings


def _clean_ws(t: str) -> str:
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def _extract_json_ld_company(soup: BeautifulSoup) -> str | None:
    for script in soup.find_all("script", type=lambda x: x and "ld+json" in x.lower()):
        raw = script.string or script.get_text() or ""
        raw = raw.strip()
        if not raw:
            continue
        try:
            data = json_stdlib.loads(raw)
        except json_stdlib.JSONDecodeError:
            continue
        candidates = data if isinstance(data, list) else [data]
        for obj in candidates:
            if not isinstance(obj, dict):
                continue
            org = obj.get("hiringOrganization") or obj.get("publisher")
            if isinstance(org, dict):
                name = org.get("name")
                if isinstance(name, str) and name.strip():
                    return name.strip()
            if obj.get("@type") == "Organization":
                name = obj.get("name")
                if isinstance(name, str) and name.strip():
                    return name.strip()
    return None


def _extract_json_ld_description(soup: BeautifulSoup) -> str | None:
    for script in soup.find_all("script", type=lambda x: x and "ld+json" in x.lower()):
        raw = script.string or script.get_text() or ""
        raw = raw.strip()
        if not raw:
            continue
        try:
            data = json_stdlib.loads(raw)
        except json_stdlib.JSONDecodeError:
            continue
        candidates = data if isinstance(data, list) else [data]
        for obj in candidates:
            if not isinstance(obj, dict):
                continue
            if obj.get("@type") in {"JobPosting", "Posting"}:
                desc = obj.get("description")
                if isinstance(desc, str) and desc.strip():
                    return _clean_ws(desc)
    return None


def extract_job_fields(html: str, page_url: str) -> FetchOutcome:
    soup = BeautifulSoup(html, "html.parser")
    warnings: list[str] = []

    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    title = None
    og_title = soup.find("meta", attrs={"property": "og:title"})
    if og_title and og_title.get("content"):
        title = _clean_ws(str(og_title["content"]))
    if not title and soup.title and soup.title.string:
        title = _clean_ws(soup.title.string)
    title = title or "Untitled posting"

    company = None
    og_site = soup.find("meta", attrs={"property": "og:site_name"})
    if og_site and og_site.get("content"):
        company = _clean_ws(str(og_site["content"]))
    if not company:
        company = _extract_json_ld_company(soup)

    description = ""
    og_desc = soup.find("meta", attrs={"property": "og:description"})
    if og_desc and og_desc.get("content"):
        description = _clean_ws(str(og_desc["content"]))
    if len(description) < 120:
        jsonld_desc = _extract_json_ld_description(soup)
        if jsonld_desc:
            description = jsonld_desc
    if len(description) < 80:
        article = soup.find("article")
        main = soup.find("main")
        root = article or main or soup.body
        if root:
            description = _clean_ws(root.get_text(" ", strip=True))
    if len(description) < 80:
        description = _clean_ws(soup.body.get_text(" ", strip=True)) if soup.body else description

    if len(description) < 30:
        warnings.append("Very little text extracted — page may require JavaScript or a login.")
        description = (
            description + "\n\n[Imported listing — add the full job description manually if this preview is incomplete.]"
        ).strip()

    if len(description) > 120_000:
        description = description[:120_000] + "\n…"
        warnings.append("Description trimmed for storage.")

    return FetchOutcome(title=title, company=company, description=description, resolved_url=page_url, warnings=warnings)


async def preview_job_from_url(url: str) -> FetchOutcome:
    html, final_url, w_fetch = await fetch_html(url.strip())
    extracted = extract_job_fields(html, final_url)
    extracted.warnings = w_fetch + extracted.warnings
    return extracted
