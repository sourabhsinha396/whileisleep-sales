"""Turns a website into a first version of the product page."""

import re
from urllib.parse import urljoin, urlparse

from apps.outreach.finder import meta
from config import ai, web

from .models import Audience, Fact, Workspace

INSTRUCTIONS = """You read a company's website and describe what it sells, so that it can write to likely buyers.

Return JSON:
{"name": "the product's name",
 "about": "what it does and for whom, 2 or 3 plain sentences",
 "where": "countries it sells to, or Worldwide if the site doesn't say",
 "competitors": "named on the site, comma separated, or empty",
 "video_topics": ["5 short searches a buyer would type into YouTube about their problem, without the product's name"],
 "keywords": ["8 to 12 single words for the kinds of company that would buy this"],
 "audiences": [{"name": "a buyer group, such as Engineering managers hiring developers",
   "problem": "the problem they have", "offer": "what this product does about it",
   "role": "the job title of whoever can say yes to paying for it", "not_fit": "who looks similar but wouldn't buy",
   "keywords": ["6 to 10 single words found on such a company's website"],
   "for_work": true, "countries": ["GB"], "size_min": 1, "size_max": 50}],
 "facts": [{"kind": "pricing|capability|proof|process", "text": "one fact"}]}

- for_work: true if they pay for it for their company or their own business, false if for their private life or career.
- countries: two-letter codes, only where the site says it sells or clearly only serves. Else an empty list.
- size_min and size_max: how many people work at such a company, or null if any size fits.

3 or 4 audiences, the likeliest first. At most 10 facts, only what the site says, with numbers copied exactly.
Plain words, sentence case, no marketing language, no em dashes."""

PAGE_WORDS = re.compile(r"about|pricing|features|how-it-works|customers|faq|product", re.I)
STOPWORDS = set(
    "about after also and any are best but can for free from get has have help helps how into its just made make makes "
    "more most new not one our out over that the their them they this tool tools use using way what when where which "
    "who will with without you your home page website online easy fast simple all app platform software".split()
)


def words(text: str, limit: int = 12) -> list[str]:
    """The distinct meaningful words, in order."""
    found = [w for w in re.findall(r"[a-z][a-z-]{2,}", text.lower()) if w not in STOPWORDS]
    return list(dict.fromkeys(found))[:limit]


def clean(value, limit: int) -> str:
    return value.replace("—", ", ").strip()[:limit] if isinstance(value, str) else ""


def stem(word: str) -> str:
    """What the singular and plural start with: agencies and agency, shops and shop."""
    if len(word) > 5 and word.endswith("ies"):
        return word[:-3]
    if len(word) > 4 and word.endswith("y"):
        return word[:-1]
    return word[:-1] if len(word) > 4 and word.endswith("s") and not word.endswith("ss") else word


def unlisted_numbers(text: str, sources: str) -> set[str]:
    return set(re.findall(r"\d+", text)) - set(re.findall(r"\d+", sources))


def clean_words(value) -> list[str]:
    items = value if isinstance(value, list) else []
    return list(dict.fromkeys(w.strip().lower()[:40] for w in items if isinstance(w, str) and w.strip()))[:12]


def clean_countries(value) -> list[str]:
    codes = [c.strip().upper() for c in value if isinstance(c, str)] if isinstance(value, list) else []
    codes = ["GB" if c == "UK" else c for c in codes]
    return list(dict.fromkeys(c for c in codes if re.fullmatch("[A-Z]{2}", c)))[:80]


def clean_size(low, high) -> tuple[int | None, int | None]:
    low, high = (n if type(n) is int and 1 <= n <= 1_000_000 else None for n in (low, high))
    return (None, None) if low and high and low > high else (low, high)


def site_text(home: web.Page) -> str:
    parts = [web.text_of(home.html)[:5000]]
    domain = web.domain_of(home.url)
    links = {urljoin(home.url, link).split("?")[0] for link in re.findall(r"""href=["']([^"'#]+)""", home.html)}
    picks = [u for u in links if web.domain_of(u) == domain and PAGE_WORDS.search(urlparse(u).path)]
    for url in sorted(picks, key=lambda u: (len(u), u))[:3]:
        page = web.read(url)
        if page and page.ok:
            parts.append(f"[{urlparse(url).path}] {web.text_of(page.html)[:2500]}")
    return "\n\n".join(parts)


def about(workspace: Workspace) -> str:
    """The product, as we tell it to a model."""
    lines = [f"PRODUCT: {workspace.name}", workspace.about, "", "BUYERS:"]
    lines += [f"- {a.name}. Problem: {a.problem}" for a in workspace.audiences.all()]
    lines += ["", "FACTS:"] + [f"- {fact.text}" for fact in workspace.facts.all()]
    lines += ["", f"TONE: {workspace.tone or 'plain'}", f"NEVER SAY: {workspace.never_say or 'nothing special'}"]
    return "\n".join(lines)


def read_website(workspace: Workspace) -> bool:
    """Fills in the workspace. False when the site can't be read."""
    home = web.read(f"https://{workspace.website}")
    if home is None or not home.ok or not (text := site_text(home)).strip():
        return False
    title, description = meta(home.html)
    page = f"Website: {workspace.website}\nTitle: {title}\n\n{text}"
    answer = ai.ask_json(INSTRUCTIONS, page, by=workspace.owner) or {}

    workspace.name = clean(answer.get("name"), 120) or workspace.name
    workspace.about = clean(answer.get("about"), 2000) or description or title
    workspace.where = clean(answer.get("where"), 300)
    workspace.competitors = clean(answer.get("competitors"), 300)
    workspace.keywords = clean_words(answer.get("keywords")) or words(f"{title} {description}")
    topics = answer.get("video_topics")
    workspace.video_topics = [clean(t, 100) for t in topics if clean(t, 100)][:6] if isinstance(topics, list) else []
    workspace.save()

    for item in (answer.get("audiences") or [])[:4]:
        if isinstance(item, dict) and clean(item.get("name"), 160):
            size_min, size_max = clean_size(item.get("size_min"), item.get("size_max"))
            Audience.objects.create(
                workspace=workspace,
                name=clean(item["name"], 160),
                problem=clean(item.get("problem"), 500),
                offer=clean(item.get("offer"), 500),
                role=clean(item.get("role"), 160),
                not_fit=clean(item.get("not_fit"), 500),
                keywords=clean_words(item.get("keywords")),
                countries=clean_countries(item.get("countries")),
                size_min=size_min,
                size_max=size_max,
                for_work=item.get("for_work") is not False,
            )
    for item in (answer.get("facts") or [])[:10]:
        if isinstance(item, dict) and item.get("kind") in Fact.Kind.values and clean(item.get("text"), 500):
            Fact.objects.create(
                workspace=workspace, kind=item["kind"], text=clean(item["text"], 500), origin=Fact.Origin.WEBSITE
            )
    return True
