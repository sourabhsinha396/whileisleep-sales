"""Finds people who match a product's buyers, by name and company. Their email is looked for on request."""

import re
import time
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.utils import timezone
from ninja.errors import HttpError

from apps.accounts import keys, usage
from apps.accounts.models import User
from apps.workspaces.models import Audience, Workspace
from apps.workspaces.reading import about, clean, clean_countries, clean_size
from config import ai
from config.web import domain_of

from . import icypeas
from .models import Person, QueueItem
from .rules import may_contact

S = QueueItem.Status

# How many we look at, and how many of those they get.
READ, KEEP = 25, 10
# A new account gets this many, each with an address if we find one. About one address in three is found, so we look
# at more people, ask for several at once, and give each search less time than someone who clicked would.
WELCOME, WELCOME_READ, WELCOME_CHOSEN, WELCOME_AT_ONCE, WELCOME_LOOKS = 3, 40, 15, 6, 8
# With fewer matches than this, the search is made wider.
FEW = 15
MOST_EXCLUDED = 200
# A search takes about 15 seconds. After this long, its worker died or never got it.
LOST_AFTER = 2 * 60
# Not a company's own site, so not a domain anybody there gets email at.
NOT_THEIRS = {
    "linkedin.com", "facebook.com", "instagram.com", "x.com", "twitter.com", "youtube.com", "tiktok.com", "linktr.ee",
    "google.com", "sites.google.com", "github.com", "medium.com", "etsy.com", "amazon.com", "wa.me",
}  # fmt: skip

PLAN = """You plan a search in a database of people and the companies they work at, to find those worth a cold email
about a product.

You get the product and its numbered audiences, with how many people were already found for each. Return JSON:
{"audience": 2, "titles": ["..."], "keywords": ["..."], "countries": ["US"], "min": 1, "max": 200}

- audience: where one email to someone at work is most likely to lead to a sale. They buy it for the company they work
  at or for their own business, and can say yes to it. Using it, or being interested, isn't enough. Of those that
  qualify, prefer one with few people found. null if none qualifies, because everyone buys it for their private life or
  their own career: then email is the wrong way to reach them.
- titles: 3 to 8 job titles of whoever can say yes to paying for this at such a company, which may be someone else than
  the audience's role. In a small company that is the owner or founder. Specific enough not to match other professions.
- keywords: 2 to 6 short phrases such companies use to say what they are. What they are, never the problem they have
  and never this product. If you name countries, also use their languages, here and in titles.
- countries: two-letter codes, only if the product is clearly sold in just those countries. Else an empty list.
- min and max: how many people work there, for companies that would buy this."""

CHOOSE = """You help a small company choose who to write to. You get its product, one of its audiences and a numbered
list of people at other companies. Choose up to COUNT, best first. Each must pass both:
1. The company would plausibly buy this product, for what the list says it does. A competitor wouldn't.
2. This person, going by their job title, could say yes to it or is directly responsible for the work it helps with.
Leave out anyone you doubt, even if that leaves few or none.

Return JSON: {"picks": [{"id": 3, "reason": "what they do that makes this useful to them, under 20 words"}]}
Write the reason to the person who will email them. Don't repeat the name or job title.
Only say what the list says about them. Never make anything up."""

WRITE = """You write first cold emails for a small company, to people who could buy its product. You get the product,
its facts, who signs, and numbered people with why each one fits.

Return JSON: {"emails": [{"id": 1, "subject": "", "body": "", "follow_up": ""}]}

- Subject: under 7 words, about them, no clickbait.
- Body: under 90 words, plain text. The first sentence is about their company or work, not the product. Name one real
  problem and the one thing this product does about it. End with one question that is easy to answer.
- Start with "Hi" and their first name. End with the sender's name on its own line.
- follow_up: under 40 words, adds one new thing, no guilt, and doesn't say that it follows up or checks back.
- Keep to the tone, and to what must never be said.
- Never make up facts about them or the product, and never say you read their profile. Only state numbers found in the
  material.
- No em dashes, exclamation marks, buzzwords, links or postal address."""
WRITTEN = (("subject", 300), ("body", 4000), ("follow_up", 2000))

NOBODY = (
    "The people you sell to don't seem to buy this at work, so cold email probably isn't the way to reach them. "
    "If a kind of company would buy it, add that on the Product page."
)
NOBODY_NEW = "Nobody new fits. Try describing who you sell to differently, on the Product page."
# One that finds nobody is free for them, but not for us.
SEARCHES_A_DAY = 10


def why_not(workspace: Workspace) -> str:
    """What stands in the way of another search. '' when nothing does."""
    user = workspace.owner
    if not icypeas.available(keys.own(user, keys.S.ICYPEAS)):
        return "Finding people isn't available right now."
    if not workspace.audiences.exists():
        return "Add who you sell to on the Product page first."
    if on_plan(user):
        amount = usage.price("people")
        return "" if usage.enough(user, usage.Kind.EMAILS, amount) else usage.too_few(user, amount)
    if user.leads_at:
        return (
            "The free plan finds people once. The paid plan finds more whenever you ask, and so do your own Icypeas "
            "and OpenRouter keys. Both are in Settings."
        )
    return ""


def on_plan(user: User) -> bool:
    """Whether they may search whenever they ask. We choose people with AI, so their own keys need one for that too."""
    return keys.full(user, keys.S.ICYPEAS, ai=True)


def looking(workspace: Workspace) -> bool:
    search = cache.get(f"finding-people:{workspace.pk}")
    if search and time.time() - search["at"] > LOST_AFTER:
        ended(workspace, 0, "That took too long. Try again.")
        return False
    return bool(search)


def ended(workspace: Workspace, found: int, note: str) -> None:
    """Gives a search that found nobody back. Once, even if a lost one turns out to be alive."""
    search = cache.get(f"finding-people:{workspace.pk}")
    if not cache.delete(f"finding-people:{workspace.pk}"):
        return
    cache.set(f"people-note:{workspace.pk}", note, 60 * 60)
    if found:
        return
    if search and search["spent"]:
        usage.give_back(workspace.owner, usage.Kind.EMAILS, usage.price("people"))
    else:
        User.objects.filter(pk=workspace.owner_id).update(leads_at=None)
        workspace.owner.leads_at = None


def claim(user: User) -> bool:
    """The free plan's one search. Two at once must not both get it."""
    return bool(User.objects.filter(pk=user.pk, leads_at=None).update(leads_at=timezone.now()))


def start(workspace: Workspace, audience_id: int | None = None) -> None:
    """Their click, or their agent's. Without an audience, we choose the most promising."""
    from .tasks import find_people

    if looking(workspace):
        return
    if problem := why_not(workspace):
        raise HttpError(400, problem)
    if audience_id and not workspace.audiences.filter(pk=audience_id).exists():
        raise HttpError(400, "There's no audience with that id in this product.")
    user = workspace.owner
    spent = on_plan(user)
    if not (usage.spend(user, usage.Kind.EMAILS, usage.price("people")) if spent else claim(user)):
        raise HttpError(400, why_not(workspace) or "You're already looking.")
    cache.set(f"finding-people:{workspace.pk}", {"at": time.time(), "spent": spent}, 60 * 60 * 24)
    cache.delete(f"people-note:{workspace.pk}")
    find_people.delay_on_commit(workspace.pk, audience_id)


def welcome(workspace: Workspace) -> int:
    """A new account's first people, with their address and a draft each, on any plan, at our cost."""
    if not icypeas.available() or not workspace.audiences.exists() or not claim(workspace.owner):
        return 0
    found = 0
    try:
        found, note = welcome_people(workspace)
        cache.set(f"people-note:{workspace.pk}", note, 60 * 60 * 24)
    except icypeas.IcypeasError:
        pass
    if not found:
        # They can try once more, after saying who they sell to.
        User.objects.filter(pk=workspace.owner_id).update(leads_at=None)
    return found


def words(value, most: int) -> list[str]:
    rows = value if isinstance(value, list) else []
    return list(dict.fromkeys(clean(row, 60) for row in rows if isinstance(row, str) and row.strip()))[:most]


def plan(workspace: Workspace, audience: Audience | None = None) -> tuple[Audience | None, dict]:
    """Whom to look for, and the search. No audience when none of them is worth an email."""
    audiences = (
        [audience] if audience else list(workspace.audiences.annotate(have=Count("items")).order_by("have", "id"))
    )
    if not audience:
        audiences = [a for a in audiences if a.for_work]
    if not audiences:
        return None, {}
    listed = "\n".join([
        about(workspace), f"SELLS IN: {workspace.where or 'unknown'}", "", "AUDIENCES:",
        *(f"{a.id}. {described(a)} Already found: {getattr(a, 'have', 0)}." for a in audiences),
        *(["", "They chose this audience themselves, so use it."] if audience else []),
    ])  # fmt: skip
    answer = ai.ask_json(PLAN, listed, max_tokens=2000, model=settings.PLANNING_MODEL, by=workspace.owner)
    if answer and not audience:
        if "audience" in answer and answer["audience"] is None:
            return None, {}
        audience = next((a for a in audiences if a.id == answer.get("audience")), None)
    answer, audience = answer or {}, audience or audiences[0]
    # Without AI, the audience's own words.
    titles = words(answer.get("titles"), 8) or words([audience.role], 1) or ["Owner", "Founder", "CEO"]
    keywords = words(answer.get("keywords"), 6) or words(audience.keywords, 4) or words([audience.name], 1)
    query = {"currentJobTitle": {"include": titles}, "currentCompany.keyword": {"include": keywords}}
    # What they told us beats what the model thinks.
    low, high = audience.size_min, audience.size_max
    if not (low or high):
        low, high = clean_size(answer.get("min"), answer.get("max"))
    if size := {sign: n for sign, n in ((">=", low), ("<=", high)) if n}:
        query["currentCompany.headcount"] = size
    if countries := audience.countries or clean_countries(answer.get("countries")):
        # Where the company is. The plain "location" also finds "de" in "Ile-de-France".
        query["currentCompany.location"] = {"include": countries}
    known = {*workspace.items.order_by("-id").values_list("person__domain", flat=True)[:MOST_EXCLUDED]}
    if known:
        query["currentCompanyWebsite"] = {"exclude": sorted(known)}
    return audience, query


def described(audience: Audience) -> str:
    return (
        f"{audience.name}. Role: {audience.role or 'unknown'}. Problem: {audience.problem or 'unknown'} "
        f"Not a fit: {audience.not_fit or 'unknown'}. Countries: {', '.join(audience.countries) or 'not said'}."
    )


def size_text(low: int | None, high: int | None) -> str:
    if low and high:
        return f"{low} to {high} people"
    return f"{low} people or more" if low else f"up to {high} people"


def summary(audience: Audience, query: dict) -> str:
    """What we looked for, so that they can tell whether it's right."""
    size = query.get("currentCompany.headcount")
    where = query.get("currentCompany.location")
    return (
        f"For {audience.name}, we looked for {', '.join(query['currentJobTitle']['include'][:3])} at companies that "
        f"say {' or '.join(query['currentCompany.keyword']['include'][:2])}"
        + (f", {size_text(size.get('>='), size.get('<='))}" if size else "")
        + (f", in {', '.join(where['include'])}" if where else "")
        + "."
    )


def person_of(row: dict) -> dict | None:
    """What we keep of someone. None without a full name."""
    text = {key: clean(value, 1000) for key, value in row.items() if isinstance(value, str)}
    # "Hon, P.Eng., CSM" is Hon.
    first, last = (
        re.sub(r"[^\w\s.'’-]", "", text.get(key, "").split(",")[0]).strip() for key in ("firstname", "lastname")
    )
    if not last.isupper():
        last = re.sub(r"(?<=\S)(\s+([A-Z]{2,5}|\w+\.\w+\.?))+$", "", last)
    # Some only show "Ann B.", and nobody finds an address with that.
    if not first or len(last.strip(".")) < 2:
        return None
    domain = domain_of(text.get("lastCompanyWebsite", "")) if text.get("lastCompanyWebsite") else ""
    profile = text.get("profileUrl", "")
    on_linkedin = profile.startswith("https://") and f".{domain_of(profile)}".endswith(".linkedin.com")
    role, headline = text.get("lastJobTitle", "")[:160], text.get("headline", "")[:300]
    # -1 when they don't know.
    size = row.get("lastCompanySize")
    return {
        "name": f"{first} {last}"[:160], "role": role, "domain": domain,
        "company": (text.get("lastCompanyName") or domain)[:200],
        "about": (text.get("lastCompanyDescription") or text.get("lastCompanyIndustry", ""))[:600],
        "country": text.get("address", "").split(",")[-1].strip()[:80],
        "linkedin": profile[:500] if on_linkedin else "",
        "headline": "" if headline == role else headline, "bio": text.get("description", ""),
        "company_size": size if isinstance(size, int) and size > 0 else None,
    }  # fmt: skip


def usable(workspace: Workspace, rows: list[dict]) -> list[dict]:
    """One person for each company we could write to, with what we keep of them."""
    seen = {workspace.website, *workspace.items.values_list("person__domain", flat=True)}
    people = []
    for row in rows:
        person = person_of(row)
        domain = person["domain"] if person else ""
        if not domain or domain in seen or domain in NOT_THEIRS or not may_contact(workspace, "", domain):
            continue
        seen.add(domain)
        people.append(person)
    return people


def choose(workspace: Workspace, audience: Audience, people: list[dict], keep: int = KEEP) -> list[tuple[dict, str]]:
    listed = [
        f"{number}. {p['role'] or 'role unknown'} at {p['company']}, {p['country'] or 'country unknown'}: "
        f"{p['about'][:300]}"
        for number, p in enumerate(people, 1)
    ]
    answer = ai.ask_json(
        CHOOSE.replace("COUNT", str(keep)),
        "\n".join([about(workspace), "", f"AUDIENCE: {described(audience)}", "", "PEOPLE:", *listed]),
        max_tokens=1200,
        by=workspace.owner,
    )
    if answer is None:
        return [(person, "") for person in people[:keep]]
    picks, chosen = answer.get("picks"), {}
    for pick in picks if isinstance(picks, list) else []:
        number = pick.get("id") if isinstance(pick, dict) else None
        if type(number) is int and 1 <= number <= len(people):
            chosen.setdefault(number, (people[number - 1], clean(pick.get("reason"), 400)))
    return list(chosen.values())[:keep]


def allowed_today(workspace: Workspace, ours: bool = True) -> bool:
    """`ours`: on our key, where all accounts together also have a limit."""
    today = f"{timezone.now():%Y-%m-%d}"
    for name, most in (
        (f"people-searches:{workspace.owner_id}:{today}", usage.a_day(workspace.owner, SEARCHES_A_DAY)),
        *([(f"people-searches:{today}", settings.PEOPLE_SEARCHES_PER_DAY)] if ours else []),
    ):
        cache.add(name, 0, 60 * 60 * 25)
        if cache.incr(name) > most:
            return False
    return True


def search(
    workspace: Workspace, audience: Audience | None = None, read: int = READ, keep: int = KEEP, key: str = ""
) -> tuple[Audience | None, str, list[tuple[dict, str]]]:
    """People who could say yes, best first, each with the reason. Also what to tell the person about the search.
    With `key` it runs on their own Icypeas account."""
    if not allowed_today(workspace, ours=not key):
        raise icypeas.IcypeasError("That's all the people we can look for today. Try again tomorrow.")
    audience, query = plan(workspace, audience)
    if audience is None:
        return None, NOBODY, []
    # Counting is free, so we only pay for a search that has something to choose from.
    # The countries stay, and a size they chose: people they can't sell to are worse than few people.
    chosen = audience.size_min or audience.size_max
    if not chosen and "currentCompany.headcount" in query and icypeas.count(query, key) < FEW:
        del query["currentCompany.headcount"]
    people = usable(workspace, icypeas.people(query, read, key))
    return audience, summary(audience, query), choose(workspace, audience, people, keep) if people else []


def save(workspace: Workspace, audience: Audience, person: dict, reason: str, place: int, **item) -> QueueItem | None:
    """None when they have this person already."""
    try:
        with transaction.atomic():
            saved = Person.objects.create(workspace=workspace, from_icypeas=True, **person)
            return QueueItem.objects.create(
                workspace=workspace, person=saved, audience=audience, reason=reason, score=90 - place, **item
            )
    except IntegrityError:
        return None


def find(workspace: Workspace, audience: Audience | None = None) -> tuple[int, str]:
    """Adds people who could say yes, without their address. Returns how many, and what to tell the person."""
    audience, looked_for, chosen = search(workspace, audience, key=keys.own(workspace.owner, keys.S.ICYPEAS))
    if audience is None:
        return 0, looked_for
    saved = [
        save(workspace, audience, person, reason, place, status=S.LEAD) for place, (person, reason) in enumerate(chosen)
    ]
    added = sum(item is not None for item in saved)
    return added, looked_for if added else f"{looked_for} {NOBODY_NEW}"


def addresses(workspace: Workspace, chosen: list[tuple[dict, str]]) -> list[tuple[dict, str, str, bool]]:
    """The first few whose own address we find, in the order they fit. Without enough of those, others fill up."""

    def look(row):
        first, _, last = row[0]["name"].partition(" ")
        try:
            return icypeas.email_of(first, last, row[0]["domain"], WELCOME_LOOKS)
        except icypeas.IcypeasError:
            return "", False

    found, missed, left = [], [], list(chosen)
    # An address we find costs us about a cent, so we stop asking once there are enough.
    while left and len(found) < WELCOME:
        batch, left = left[:WELCOME_AT_ONCE], left[WELCOME_AT_ONCE:]
        with ThreadPoolExecutor(len(batch)) as pool:
            answers = list(pool.map(look, batch))
        for (person, reason), (email, sure) in zip(batch, answers, strict=True):
            if email and may_contact(workspace, email, person["domain"]):
                found.append((person, reason, email, sure))
            elif not email:
                missed.append((person, reason, "", False))
    return [*found, *missed][:WELCOME]


def welcome_people(workspace: Workspace) -> tuple[int, str]:
    audience, looked_for, chosen = search(workspace, read=WELCOME_READ, keep=WELCOME_CHOSEN)
    if audience is None:
        return 0, looked_for
    items = []
    for place, (person, reason, email, sure) in enumerate(addresses(workspace, chosen)):
        status = Person.EmailStatus.CHECKED if sure else Person.EmailStatus.GUESS
        known = {"email": email, "email_status": status if email else "", "checked_at": timezone.now()}
        note = "" if email else f"We couldn't find an address for {person['name']}."
        item = save(
            workspace, audience, person | known, reason, place, status=S.WAITING if email else S.NO_EMAIL, note=note
        )
        items += [item] if item else []
    write_first(workspace, [item for item in items if item.person.email])
    return len(items), looked_for if items else f"{looked_for} {NOBODY_NEW}"


def write_first(workspace: Workspace, items: list[QueueItem]) -> None:
    """A draft for each, in one go. One that we can't use is left for them to write."""
    if not items:
        return
    lines = [about(workspace), f"SENDER: {workspace.sender_name or workspace.name}", "", "PEOPLE:"]
    for number, item in enumerate(items, 1):
        person = item.person
        role = person.role or "role unknown"
        lines.append(f"{number}. {person.name}, {role} at {person.company}: {person.about}")
        lines += [
            f"   {label}: {text}" for label, text in (("Headline", person.headline), ("Why", item.reason)) if text
        ]
    source = "\n".join(lines)
    emails = (ai.ask_json(WRITE, source, max_tokens=2500, by=workspace.owner) or {}).get("emails")
    for email in emails if isinstance(emails, list) else []:
        number = email.get("id") if isinstance(email, dict) else None
        if type(number) is not int or not 1 <= number <= len(items):
            continue
        item = items[number - 1]
        subject, body, again = (clean(email.get(key), most) for key, most in WRITTEN)
        made_up = set(re.findall(r"\d+", f"{subject} {body} {again}")) - set(re.findall(r"\d+", source))
        if not subject or not body or made_up or item.body:
            continue
        item.subject, item.body, item.follow_up = subject, body, again
        item.written_subject, item.written_body, item.written_follow_up = subject, body, again
        item.save()
