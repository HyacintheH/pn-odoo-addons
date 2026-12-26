"""Reads the official pages. Only https pages of the configured sites are fetched."""

from urllib.parse import urldefrag, urljoin, urlsplit

import requests
from lxml import etree, html

from .http import USER_AGENT, ServiceError

TIMEOUT = (5, 15)
MAX_BYTES = 2_000_000
MAX_REDIRECTS = 3
MAX_LINKS = 80
MAX_TEXT = 10_000


def host(url):
    """Host of an https URL, without ``www.``; empty when it is not one."""
    try:
        parts = urlsplit(str(url))
        name = parts.hostname or ""
    except ValueError:
        return ""
    return name.removeprefix("www.") if parts.scheme == "https" else ""


def fetch(url, allowed):
    """Final address and HTML of a page. A redirect cannot leave the allowed sites."""
    for _redirect in range(MAX_REDIRECTS + 1):
        if host(url) not in allowed:
            raise ServiceError("outside the sources")
        try:
            with requests.get(
                url,
                headers={"User-Agent": USER_AGENT},
                timeout=TIMEOUT,
                allow_redirects=False,
                stream=True,
            ) as response:
                if response.is_redirect:
                    url = urljoin(url, response.headers["location"])
                    continue
                if not response.ok:
                    raise ServiceError(f"HTTP {response.status_code}")
                body = b""
                for chunk in response.iter_content(65536):
                    body += chunk
                    if len(body) > MAX_BYTES:
                        break
                return url, body
        except requests.RequestException as exc:
            raise ServiceError(type(exc).__name__) from exc
    raise ServiceError("too many redirects")


def _parse(body):
    try:
        return html.fromstring(body)
    except (etree.ParserError, ValueError) as exc:
        raise ServiceError("unreadable page") from exc


def links(body, base, allowed):
    """Links of a page to the allowed sites: address and label."""
    found = {}
    for anchor in _parse(body).iter("a"):
        try:
            url = urldefrag(urljoin(base, (anchor.get("href") or "").strip())).url
        except ValueError:
            continue
        if host(url) not in allowed or url.rstrip("/") == base.rstrip("/"):
            continue
        label = " ".join(anchor.text_content().split()) or anchor.get("title") or ""
        if len(label) > len(found.get(url, "")):
            found[url] = label[:150]
        else:
            found.setdefault(url, "")
    return list(found.items())[:MAX_LINKS]


def text(body):
    """Visible text of a page, without menus and scripts."""
    tree = _parse(body)
    etree.strip_elements(
        tree, "script", "style", "noscript", "nav", "footer", "svg", with_tail=False
    )
    return " ".join(" ".join(tree.itertext()).split())[:MAX_TEXT]
