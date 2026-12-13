import ipaddress
import re
import socket
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from bs4 import BeautifulSoup

TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "ref",
    "source",
    "fbclid",
    "gclid",
    "gh_src",
}

BLOCKED_HOSTNAMES = {"localhost", "127.0.0.1", "0.0.0.0", "::1", "metadata.google.internal"}


class UnsafeURLError(ValueError):
    """Raised when a URL fails SSRF or scheme validation."""


def _is_forbidden_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_external_url(
    url: str,
    allowed_domains: set[str] | None = None,
    resolve_dns: bool = False,
) -> str:
    """Validate that an external URL is safe to store or fetch (SSRF protection)."""
    if not url or not isinstance(url, str):
        raise UnsafeURLError("URL must be a non-empty string.")

    parsed = urlparse(url.strip())
    if parsed.scheme.lower() not in {"http", "https"}:
        raise UnsafeURLError(f"Unsupported URL scheme: {parsed.scheme!r}")

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        raise UnsafeURLError("URL is missing a hostname.")

    if hostname in BLOCKED_HOSTNAMES or hostname.endswith((".local", ".internal", ".localhost")):
        raise UnsafeURLError(f"Forbidden internal hostname: {hostname}")

    if _is_forbidden_ip(hostname):
        raise UnsafeURLError(f"Forbidden IP address: {hostname}")

    if allowed_domains:
        normalized_allowed = {d.lower().lstrip(".") for d in allowed_domains}
        if not any(
            hostname == domain or hostname.endswith(f".{domain}")
            for domain in normalized_allowed
        ):
            raise UnsafeURLError(f"Domain {hostname!r} is not in the approved allowlist.")

    if resolve_dns:
        try:
            infos = socket.getaddrinfo(hostname, None)
            for info in infos:
                addr = info[4][0]
                if _is_forbidden_ip(addr):
                    raise UnsafeURLError(f"Hostname {hostname!r} resolves to forbidden IP {addr}")
        except socket.gaierror as exc:
            raise UnsafeURLError(f"Could not resolve hostname {hostname!r}: {exc}") from exc

    return url.strip()


def normalize_url(url: str) -> str:
    """Canonicalize URL by normalizing scheme/host and removing tracking parameters."""
    parsed = urlparse(url.strip())
    clean_query = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in TRACKING_PARAMS
    ]
    clean_query.sort(key=lambda pair: pair[0])
    path = parsed.path.rstrip("/") or "/"
    return urlunparse(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            path,
            "",
            urlencode(clean_query),
            "",
        )
    )


def clean_html_to_text(raw_html: str | None) -> str:
    """Strip unsafe tags and HTML markup into clean plain text."""
    if not raw_html:
        return ""
    soup = BeautifulSoup(raw_html, "html.parser")
    for tag in soup(["script", "style", "noscript", "iframe", "object", "embed"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def sanitize_untrusted_job_text(text: str, max_chars: int = 12000) -> str:
    """Remove control characters and bound length before passing untrusted job text to an LLM."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text or "")
    return cleaned[:max_chars].strip()
