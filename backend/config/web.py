"""Reads public web pages, and calls the few outside APIs we use. Tests swap `transport`."""

import re
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse

import httpx

from . import outbound

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; SalesBot/1.0)", "Accept": "text/html,*/*;q=0.5"}
MAX_BYTES = 1_500_000
MAX_REDIRECTS = 4

transport: httpx.BaseTransport | None = None


@dataclass
class Page:
    url: str
    status: int
    html: str

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300


def client(timeout: float = 30) -> httpx.Client:
    """For APIs at addresses we chose. Pages at addresses people typed go through `read`."""
    return httpx.Client(transport=transport, timeout=timeout)


def read(url: str, kinds: tuple[str, ...] = ("html", "text")) -> Page | None:
    """A page on the public internet, or None. Every redirect is checked like the first address."""
    try:
        for _ in range(MAX_REDIRECTS + 1):
            target, headers, extensions = outbound.prepare(url, HEADERS)
            with (
                httpx.Client(transport=transport, timeout=15, verify=outbound.tls()) as http,
                http.stream("GET", target, headers=headers, extensions=extensions) as response,
            ):
                if response.is_redirect:
                    url = urljoin(url, response.headers["location"])
                    continue
                kind = response.headers.get("content-type", "")
                if kind and not any(k in kind for k in kinds):
                    return Page(url, response.status_code, "")
                body = b""
                for chunk in response.iter_bytes():
                    body += chunk
                    if len(body) >= MAX_BYTES:
                        break
                return Page(url, response.status_code, body.decode(response.charset_encoding or "utf-8", "replace"))
    except (outbound.BlockedAddress, httpx.HTTPError, httpx.InvalidURL, ValueError, LookupError):
        pass
    return None


def text_of(html: str) -> str:
    html = re.sub(r"(?is)<(script|style|noscript|svg)\b.*?</\1>", " ", html)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def domain_of(url: str) -> str:
    """'https://www.Shop.com/x' -> 'shop.com'. '' when it isn't a website address."""
    url = url.strip()
    if "://" not in url:
        url = "https://" + url
    try:
        host = (urlparse(url).hostname or "").lower().removeprefix("www.")
    except ValueError:
        return ""
    return host if re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z][a-z0-9-]+", host) else ""
