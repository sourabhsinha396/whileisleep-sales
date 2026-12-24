"""What an agent asks about companies it chose itself: who works there, whether someone already wrote to them, and
whether an address exists. The agent decides who to write to."""

import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

from django.conf import settings
from django.core.cache import cache
from django.db.models import Max, Q
from django.utils import timezone
from ninja.errors import HttpError

from apps.accounts import keys, usage
from apps.accounts.models import User
from apps.workspaces.models import Workspace
from config.web import domain_of

from . import finder, icypeas, linkedin
from .leads import NOT_THEIRS, person_of
from .models import DoNotContact, Outcome, Person, QueueItem
from .rules import may_contact

# People we show for each company, and how many companies one credit pays for. Each person costs us $0.0002.
SHOWN, FOR_ONE_CREDIT = 5, 5
COMPANIES_A_DAY = 100
AT_ONCE = 4
# How long we remember who we showed: the first email has to say that Icypeas had their details, and we save those.
REMEMBERED = 60 * 60 * 24 * 90
KEPT = ("role", "about", "country", "linkedin", "headline", "bio", "company_size")
# Enough to choose by, with up to 50 people in an answer.
BIO = 300


def credits_for(companies: int) -> int:
    return -(-companies // FOR_ONE_CREDIT) * usage.price("companies")


def plain(text: str) -> str:
    return re.sub(r"[\W_]", "", text.lower())


def works_there(row: dict, domain: str, company: str) -> bool:
    """Whether this company is the one asked for. People also give a page on Calendly or Typeform as their website."""
    site = str(row.get("lastCompanyWebsite") or "")
    host = domain_of(site)
    if host != domain and not host.endswith(f".{domain}"):
        return False
    theirs, asked = plain(str(row.get("lastCompanyName") or "")), plain(company)
    if theirs and asked and (asked in theirs or theirs in asked):
        return True
    return host == domain and urlparse(site if "://" in site else f"https://{site}").path in ("", "/")


def look_at(domain: str, company: str, titles: list[str], key: str = "") -> list[dict]:
    query = {"currentCompanyWebsite": {"include": [domain]}, "currentJobTitle": {"include": titles}}
    # By name too, or a company whose customers use its address drowns in them.
    for extra in ({"currentCompanyName": {"include": [company]}}, {}):
        rows = [r for r in icypeas.people(query | extra, SHOWN, key) if works_there(r, domain, company)]
        if people := [person for row in rows if (person := person_of(row))]:
            return people
    return []


def remembered(workspace: Workspace, domain: str, name: str) -> str:
    # Names have spaces and letters that a cache key can't hold.
    return f"shown:{workspace.pk}:{domain}:{plain(name).encode().hex()[:120]}"


def came_from_us(workspace: Workspace, domain: str, name: str) -> dict | None:
    """What we know of someone we showed the agent, and None when we didn't."""
    known = cache.get(remembered(workspace, domain, name)) if name else None
    # Until 2026-12-24 we only kept their profile page.
    return {"linkedin": known} if isinstance(known, str) else known


def people_at(workspace: Workspace, companies: list[tuple[str, str]], titles: list[str]) -> list[dict]:
    """For each (website, company name), up to 5 people with one of these job titles. Nobody is added to the queue."""
    user = workspace.owner
    if not keys.full(user, keys.S.ICYPEAS):
        raise HttpError(
            400,
            "Looking up people at a company is part of the paid plans, or free with their own Icypeas key, which they "
            "add in Settings under Keys. Without either, save_people with the website still looks for an address "
            "the company publishes.",
        )
    key = keys.own(user, keys.S.ICYPEAS)
    if not icypeas.available(key):
        raise HttpError(400, "Finding people isn't available right now.")
    asked = []
    for website, company in companies:
        domain = domain_of(website)
        asked.append((website, "" if domain in NOT_THEIRS else domain, company.strip()))
    # Someone they may not write to isn't worth a search.
    search = {d: c for _, d, c in asked if d and may_contact(workspace, "", d)}
    today = f"companies:{user.id}:{timezone.now():%Y-%m-%d}"
    cache.add(today, 0, 60 * 60 * 25)
    most = usage.a_day(user, COMPANIES_A_DAY)
    if search and cache.incr(today, len(search)) > most:
        cache.decr(today, len(search))
        raise HttpError(429, f"You can look up people at {most} companies a day. Come back tomorrow.")
    amount = credits_for(len(search))
    if amount and not usage.spend(user, usage.Kind.EMAILS, amount):
        raise HttpError(400, usage.too_few(user, amount))

    def look(domain: str):
        try:
            return look_at(domain, search[domain], titles, key), ""
        except icypeas.IcypeasError as error:
            return [], str(error)

    found, kept = {}, 0
    try:
        with ThreadPoolExecutor(AT_ONCE) as pool:
            found = dict(zip(search, pool.map(look, search), strict=True))
        kept = credits_for(sum(bool(people) for people, _ in found.values()))
    finally:
        # Only companies where we found someone count.
        if amount > kept:
            usage.give_back(user, usage.Kind.EMAILS, amount - kept)
    answers = []
    for website, domain, company in asked:
        people, note = found.get(domain, ([], ""))
        for person in people:
            kept = {key: person[key] for key in KEPT if person[key]}
            cache.set(remembered(workspace, domain, person["name"]), kept, REMEMBERED)
        if not domain:
            note = "That isn't a company's own website."
        elif domain not in found:
            note = "They asked not to be contacted, or they're on the do-not-contact list."
        elif not people and not note:
            note = "We know nobody there with those job titles. Try others, or look at their team page."
        shown = [
            {key: p[key] for key in ("name", "role", "country", "linkedin", "headline", "company_size")}
            | {"bio": p["bio"][:BIO]}
            for p in people
        ]
        answers.append({"website": website, "company": company, "people": shown, "note": note})
    return answers


WRITTEN_TO = [QueueItem.Status.SENT, QueueItem.Status.REPLIED, QueueItem.Status.NOT_INTERESTED]


def history(workspaces: list[Workspace], domain: str) -> list[dict]:
    """Everyone at this company who is in one of these products' queues, the last written to first."""
    A = Outcome.Action
    wrote = Q(outcomes__action__in=[A.SENT, A.FOLLOWED_UP, A.CONNECTED, A.MESSAGED])
    items = (
        QueueItem.objects.filter(workspace__in=workspaces, person__domain=domain)
        .select_related("person", "workspace")
        .annotate(sent_at=Max("outcomes__created_at", filter=wrote))
        .order_by("-id")
    )
    rows = [
        {
            "product": item.workspace.name,
            "id": item.id,
            "name": item.person.name,
            "role": item.person.role,
            "status": item.status,
            "on_linkedin": linkedin.was_reached(item),
            "last_written": item.sent_at if item.status in WRITTEN_TO or linkedin.was_reached(item) else None,
        }  # fmt: skip
        for item in items
    ]
    return sorted(rows, key=lambda row: row["last_written"] is None)[:10]


def check(workspace: Workspace, workspaces: list[Workspace], website: str, email: str) -> dict:
    """What we know before someone writes to a company or an address. Free, and changes nothing."""
    email = email.strip().lower()
    domain = domain_of(website or email.split("@")[-1])
    if not domain:
        raise HttpError(400, "Give a website like theirsite.com, or an email address.")
    before = history(workspaces, domain)
    statuses = {row["status"] for row in before}
    # Another product's "no" is a reason to stop and think. Only this product's own list forbids it.
    said_no = DoNotContact.objects.filter(workspace__in=workspaces, value__in=[v for v in (domain, email) if v])
    if not may_contact(workspace, email, domain):
        advice, why = "no", "They asked not to be contacted, or they're on the do-not-contact list."
    elif QueueItem.Status.REPLIED in statuses:
        advice, why = "ask first", "Someone there has answered before. Continue that conversation instead."
    elif statuses & set(WRITTEN_TO) or any(row["on_linkedin"] for row in before):
        advice, why = "ask first", "Someone there was already written to."
    elif said_no.exists():
        advice, why = "ask first", "Someone there said no, to this product or another one."
    elif before:
        advice, why = "yes", "They're in the list already, and nobody has written to them. Use that id."
    else:
        advice, why = "yes", "Nobody has written to them from here."
    return {"website": domain, **({"email": email} if email else {}), "write": advice, "why": why, "before": before}


# What Reoon says, in words an agent can act on. Anything else doesn't exist.
VERDICTS = {
    "safe": "exists", "valid": "exists", "role_account": "shared inbox",
    "catch_all": "can't tell", "unknown": "can't tell", "inbox_full": "can't tell",
}  # fmt: skip


def address(user: User, workspace: Workspace, email: str) -> str:
    """Whether an address exists: exists, doesn't exist, shared inbox, can't tell or not checked."""
    known = [Person.EmailStatus.PUBLISHED, Person.EmailStatus.CHECKED]
    if workspace.items.filter(person__email__iexact=email, person__email_status__in=known).exists():
        return "exists"
    if not finder.receives_mail(email.split("@")[-1]):
        return "doesn't exist"
    price = usage.price("check")
    reoon = keys.S.REOON
    key = keys.own(user, reoon) or (settings.REOON_API_KEY if user.paid else "")
    if not key or not usage.spend(user, usage.Kind.EMAILS, price, reoon):
        return "not checked"
    try:
        verdict = finder.reoon("verify", key, email=email, mode="power").get("status")
    except finder.ReoonError:
        usage.give_back(user, usage.Kind.EMAILS, price, reoon)
        return "not checked"
    return VERDICTS.get(verdict, "doesn't exist")
