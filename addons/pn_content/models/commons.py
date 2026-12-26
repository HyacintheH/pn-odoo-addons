"""Freely licensed photos of Wikimedia Commons, licence checked by code."""

import html
import re

import requests

from .http import USER_AGENT, ServiceError, call

API = "https://commons.wikimedia.org/w/api.php"
FREE = re.compile(r"^(cc0|public domain|pd\b|cc by \d)", re.IGNORECASE)
MIN_WIDTH = 1000
# Neither too tall nor too wide for a cover and a social post.
MIN_RATIO, MAX_RATIO = 0.8, 1.91
MAX_SIZE = 15 * 1024 * 1024
# Asks for CC0, CC BY or public domain files (structured data of Commons): without
# it, the first results are often all under a licence that is refused.
FREE_FILES = (
    " haswbstatement:P275=Q6938433|P275=Q20007257|P275=Q14947546"
    "|P275=Q19125117|P275=Q19113751|P6216=Q19652"
)
# Local landmark, tried when the searches of the article give nothing.
FALLBACK = "Château de Carrouges"


def _plain(meta, name):
    value = (meta.get(name) or {}).get("value") or ""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", str(value))).split())


def _usable(info):
    meta = info.get("extmetadata") or {}
    width, height = info.get("width") or 0, info.get("height") or 1
    return (
        info.get("mime") == "image/jpeg"
        and width >= MIN_WIDTH
        and MIN_RATIO <= width / height <= MAX_RATIO
        and FREE.match(_plain(meta, "LicenseShortName"))
    )


def _search(query):
    data = call(
        "GET",
        API,
        service="Wikimedia Commons",
        read_timeout=15,
        params={
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrsearch": query,
            "gsrnamespace": 6,
            "gsrlimit": 20,
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": 1600,
        },
    )
    pages = ((data.get("query") or {}).get("pages") or {}).values()
    return sorted(pages, key=lambda page: page.get("index", 0))


def find_photo(searches):
    """First usable photo: ``image``, ``credit``, ``page``. None without any.

    ``generic`` tells that it does not show the subject of the article.
    """
    files = "filemime:image/jpeg filew:>999"
    queries = [(f"{search} {files}{FREE_FILES}", False) for search in searches]
    # Not every file has structured data.
    queries += [(f"{search} {files}", False) for search in searches]
    queries.append((f"{FALLBACK} {files}{FREE_FILES}", True))
    for query, generic in queries:
        for page in _search(query):
            info = (page.get("imageinfo") or [{}])[0]
            if not _usable(info):
                continue
            meta = info["extmetadata"]
            author = _plain(meta, "Artist")[:120] or "Wikimedia Commons"
            licence = _plain(meta, "LicenseShortName")
            return {
                "image": _download(info.get("thumburl") or info["url"]),
                "credit": f"{author}, {licence}, via Wikimedia Commons",
                "page": info.get("descriptionurl"),
                "generic": generic,
            }
    return None


def _download(url):
    try:
        response = requests.get(
            url, headers={"User-Agent": USER_AGENT}, timeout=(10, 20), stream=True
        )
        response.raise_for_status()
        content = response.raw.read(MAX_SIZE + 1, decode_content=True)
    except requests.RequestException as exc:
        raise ServiceError("Wikimedia Commons: download failed") from exc
    if len(content) > MAX_SIZE:
        raise ServiceError("Wikimedia Commons: photo too large")
    return content
