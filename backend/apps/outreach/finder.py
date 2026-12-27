"""Finds a contact address on a company's own website.

Published addresses first. When there's none for the person, or else the founder, their likely ones are checked with
Reoon. On our key that only uses the free credits that come back every day.
"""

import logging
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

import httpx

from apps.accounts import keys
from config import web

from .models import GuessTally, Person

PAGE_WORDS = re.compile(r"contact|about|team|privacy|terms|legal|imprint|impressum|founder|company", re.I)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
JUNK_EMAIL = re.compile(r"\.(png|jpe?g|gif|svg|webp|js|css)$|example\.|sentry|wixpress|@2x|no-?reply", re.I)
SHARED_INBOXES = {
    "hello", "hi", "info", "contact", "support", "help", "team", "admin", "sales", "privacy", "legal", "security",
    "billing", "hey", "office", "mail", "feedback", "press", "careers", "jobs", "enquiries", "inquiries",
}  # fmt: skip
TITLE_WORDS = {"founder", "co-founder", "cofounder", "ceo", "cto", "maker", "creator", "owner", "engineer", "developer"}
NOT_NAMES = {"The", "Our", "We", "This", "Built", "Made", "Founder", "Co", "Hi", "Hey", "Team", "About", "And"}
NOT_PEOPLE = re.compile(
    r"\b(labs?|technolog(y|ies)|ventures?|inc|llc|ltd|gmbh|studios?|software|systems?|solutions?|group|company|media|"
    r"digital|capital|partners|agency|india|usa|germany|london|the|and|with|for)\b",
    re.I,
)
NAME = r"([A-Z][a-zA-Z'\-]+(?: [A-Z][a-zA-Z'\-]+){0,2})"
NAME_PATTERNS = [
    re.compile(r"(?:[Bb]uilt|[Mm]ade|[Cc]reated|[Ff]ounded|[Ss]tarted) by " + NAME),
    re.compile(NAME + r",? (?:[Cc]o-?)?[Ff]ounder"),
    re.compile(r"(?:[Cc]o-?)?[Ff]ounder[,:]? " + NAME),
    re.compile(r"(?:I'm|I am) " + NAME),
]
MAX_PAGES = 8
log = logging.getLogger(__name__)
REOON = "https://emailverifier.reoon.com/api/v1"


@dataclass
class Found:
    name: str = ""
    email: str = ""
    status: str = ""
    source_url: str = ""
    title: str = ""
    about: str = ""
    note: str = ""
    readable: bool = True
    guesses: list[str] = field(default_factory=list)


def meta(html: str) -> tuple[str, str]:
    """The page's own title and description."""

    def first(*patterns):
        for pattern in patterns:
            if match := re.search(pattern, html, re.I | re.S):
                return web.text_of(match.group(1)).replace("&amp;", "&").replace("&#39;", "'").replace("&quot;", '"')
        return ""

    return (
        first(r"<title[^>]*>(.*?)</title>"),
        first(
            r'<meta[^>]+name="description"[^>]+content="([^"]*)"',
            r'<meta[^>]+content="([^"]*)"[^>]+name="description"',
            r'<meta[^>]+property="og:description"[^>]+content="([^"]*)"',
        ),
    )


def emails_in(html: str) -> set[str]:
    found = set(EMAIL.findall(html)) | set(re.findall(r"mailto:([^\"'?>\s\\]+)", html))
    return {e.lower().strip(".") for e in found if EMAIL.fullmatch(e) and not JUNK_EMAIL.search(e)}


def is_name(text: str, domain: str) -> bool:
    """A wrong name in a greeting is worse than none, so anything that might be a company, place or acronym is out."""
    words = text.split()
    return (
        1 <= len(words) <= 4
        and not NOT_PEOPLE.search(text)
        and all(re.fullmatch(r"[^\W\d_][\w'’.-]*", w) and w[1:] == w[1:].lower() or "-" in w or "'" in w for w in words)
        and not any(len(w) > 2 and w.lower() in domain for w in words)
    )


def names_in(html: str) -> list[str]:
    names = re.findall(r'"founder"\s*:\s*\{[^}]*"name"\s*:\s*"([^"]+)"', html)
    text = web.text_of(html)
    for pattern in NAME_PATTERNS:
        for match in pattern.finditer(text):
            words = [w for w in match.group(1).split() if w.lower().strip(",") not in TITLE_WORDS]
            while words and words[0] in NOT_NAMES:
                words.pop(0)
            if words:
                names.append(" ".join(words))
    return names


def is_personal(email: str) -> bool:
    return email.split("@")[0] not in SHARED_INBOXES


def unidecoded(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def is_theirs(email: str, name: str) -> bool:
    """Whether an address on a site belongs to this person, and not to somebody else there."""
    parts = [part for part in re.split(r"[^a-z]+", unidecoded(name)) if len(part) > 2]
    return any(part in email.split("@")[0] for part in parts)


def receives_mail(domain: str) -> bool:
    """An address at a domain without a mail server would bounce, which hurts the sender."""
    try:
        with web.client(timeout=15) as http:
            data = http.get("https://dns.google/resolve", params={"name": domain, "type": "MX"}).json()
    except (httpx.HTTPError, ValueError):
        return False
    return any(answer.get("data", "").rstrip(".") not in ("", "0") for answer in data.get("Answer") or [])


def likely_addresses(name: str, domain: str) -> list[str]:
    parts = re.sub(r"[^a-z ]", "", unidecoded(name)).split()
    if not parts:
        return []
    return [f"{parts[0]}@{domain}", *([f"{parts[0]}.{parts[-1]}@{domain}"] if len(parts) > 1 else [])]


class ReoonError(Exception):
    """The message is safe to show."""


def reoon(path: str, key: str, **params) -> dict:
    theirs = isinstance(key, keys.OwnKey)
    try:
        if path == "verify":
            keys.count(key)
    except keys.LimitReached as reached:
        raise ReoonError(str(reached)) from None
    try:
        with web.client(timeout=60) as http:
            response = http.get(f"{REOON}/{path}/", params={"key": key, **params})
        data = response.json()
    except (httpx.HTTPError, ValueError) as error:
        raise ReoonError("We couldn't check the address. Try again in a minute.") from error
    if not isinstance(data, dict) or data.get("status") == "error" or response.status_code >= 400:
        if theirs:
            raise ReoonError("Reoon refused your key, or it has no credits left. Check it in Settings, under Keys.")
        log.error("Reoon refused our key: %s", response.status_code)
        raise ReoonError("We can't check addresses right now. Try again later.")
    return data


def daily_credits(key: str) -> int:
    try:
        return int(reoon("check-account-balance", key).get("remaining_daily_credits") or 0)
    except (TypeError, ValueError):
        return 0


def check_guesses(found: Found, key: str) -> None:
    """Sets an address that Reoon confirms, and notes why not when there's none."""
    checks = 0
    try:
        for guess in found.guesses:
            # On their own key, the limit they chose is what counts.
            if not isinstance(key, keys.OwnKey) and daily_credits(key) <= 0:
                found.note = "We've checked enough addresses for today. Try again tomorrow."
                return
            checks += 1
            verdict = reoon("verify", key, email=guess, mode="power").get("status")
            if verdict in ("safe", "valid"):
                found.email, found.status = guess, Person.EmailStatus.CHECKED
                return
            if verdict in ("catch_all", "unknown"):
                # The domain accepts anything, so checking more guesses would tell us nothing.
                found.note = f"{guess} is likely, but their mail server won't confirm it."
                return
        found.note = "None of the likely addresses exist."
    finally:
        # To find out whether this is cheaper than going straight to Icypeas.
        GuessTally.add(checks, found.status == Person.EmailStatus.CHECKED)


def find(domain: str, reoon_key: str = "", read: Callable = web.read, person: str = "") -> Found:
    """`person` is the name of who to look for. Without one, whoever the site names."""
    home = read(f"https://{domain}")
    if home is None or not home.ok:
        return Found(readable=False, note="We couldn't open this website.")
    title, about = meta(home.html)
    found = Found(title=title, about=about)

    links = {urljoin(home.url, link) for link in re.findall(r"""href=["']([^"'#]+)""", home.html)}
    pages = sorted(u for u in links if web.domain_of(u) == domain and PAGE_WORDS.search(urlparse(u).path))
    for path in ("/about", "/contact", "/privacy", "/terms"):
        if not any(urlparse(p).path.rstrip("/") == path for p in pages):
            pages.append(f"https://{domain}{path}")

    emails, names = dict.fromkeys(sorted(emails_in(home.html)), home.url), names_in(home.html)
    for url in pages[:MAX_PAGES]:
        page = read(url)
        if page and page.ok:
            for email in sorted(emails_in(page.html)):
                emails.setdefault(email, page.url)
            names += names_in(page.html)

    names = [name for name in names if is_name(name, domain)]
    found.name = max(names[:3], key=lambda name: len(name.split()), default="")
    # A gmail address on a company's site is often someone else's.
    at_domain = [e for e in emails if e.split("@")[1] == domain or e.split("@")[1].endswith("." + domain)]
    if person:
        # A colleague's would have the wrong name in the greeting.
        at_domain = [e for e in at_domain if not is_personal(e) or is_theirs(e, person)]
    at_domain.sort(key=lambda e: not is_personal(e))
    if not receives_mail(domain):
        found.note = "This domain doesn't receive email."
        return found
    if at_domain:
        found.email, found.source_url = at_domain[0], emails[at_domain[0]]
        found.status = Person.EmailStatus.PUBLISHED
        if is_personal(found.email):
            return found

    found.guesses = likely_addresses(person or found.name, domain)
    published = (found.email, found.status)
    if found.guesses and reoon_key:
        try:
            check_guesses(found, reoon_key)
        except ReoonError as error:
            found.note = str(error)
    elif not found.email:
        found.note = "" if found.guesses else "No address or founder's name on their site."
    if not found.email:
        found.email, found.status = published
    return found
