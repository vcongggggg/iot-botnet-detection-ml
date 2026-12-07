# -*- coding: utf-8 -*-
"""
Shared SSRF validator & non-redirecting URL opener for IoT NIDS live demo components.
Blocks userinfo, non-HTTP(S) schemes, non-LAN/public targets, unspecified, reserved,
multicast, link-local addresses, unvalidated DNS hostnames, and HTTP redirects.
"""

import ipaddress
import socket
import urllib.error
import urllib.request
from urllib.parse import urlparse


def _check_ip_allowed(ip_obj) -> None:
    """Validate that an IP object (or IPv4-mapped IPv6) is safe loopback/private LAN."""
    ip = getattr(ip_obj, "ipv4_mapped", None) or ip_obj
    if (
        ip.is_unspecified
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_link_local
        or not (ip.is_loopback or ip.is_private)
    ):
        raise ValueError(f"Disallowed target IP address: {ip_obj}")


def validate_target_url(url: str, default_url: str = "", literal_only: bool = False) -> str:
    """
    Validate target Guardian/NIDS base or inspect_flow URL against SSRF.
    When literal_only=True, only 'localhost' or IP literals are permitted.
    Always resolves default_host / allowed hostnames via DNS and verifies every IP.
    """
    raw = (url or "").strip()
    parsed = urlparse(raw)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Invalid target URL scheme or host")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Disallowed userinfo in target URL")
    try:
        _ = parsed.port
    except ValueError as exc:
        raise ValueError(f"Invalid port in target URL: {exc}") from exc

    host = parsed.hostname.strip().lower()
    default_host = (urlparse((default_url or "").strip()).hostname or "").strip().lower()

    try:
        ip = ipaddress.ip_address(host)
        _check_ip_allowed(ip)
        return raw.rstrip("/")
    except ValueError as exc:
        if "Disallowed target IP address" in str(exc):
            raise

    # Non-IP hostname
    if literal_only and host != "localhost":
        raise ValueError(f"Bridge only allows localhost or literal IP, got host: {host}")

    if not literal_only and host not in ("localhost", default_host):
        raise ValueError(f"Disallowed non-literal target host: {host}")

    if host == "localhost":
        return raw.rstrip("/")

    # Resolve DNS for default_host and validate every resolved IP
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except OSError as exc:
        raise ValueError(f"Cannot resolve target host '{host}': {exc}") from exc
    if not infos:
        raise ValueError(f"No DNS results for target host '{host}'")

    for info in infos:
        sock_ip = info[4][0].split("%")[0]
        try:
            _check_ip_allowed(ipaddress.ip_address(sock_ip))
        except ValueError as exc:
            raise ValueError(f"Resolved IP disallowed for host '{host}': {sock_ip}") from exc

    return raw.rstrip("/")


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Prevent HTTP 3xx redirects to internal metadata or external SSRF endpoints."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(
            req.full_url,
            code,
            f"HTTP redirect disabled for SSRF safety ({newurl})",
            headers,
            fp,
        )


def safe_urlopen(req, timeout: float = 3.0, default_url: str = "", literal_only: bool = False):
    """Validate Request.full_url and perform HTTP call without following redirects or host proxy."""
    url = req.full_url if isinstance(req, urllib.request.Request) else str(req)
    validate_target_url(url, default_url=default_url, literal_only=literal_only)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirectHandler())
    return opener.open(req, timeout=timeout)
