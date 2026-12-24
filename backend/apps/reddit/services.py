"""Finds Reddit posts this product's buyers wrote, and drafts a reply to each. We never post anything."""

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

from django.db import transaction
from django.db.models import F
from django.utils import timezone
from ninja.errors import HttpError

from apps.accounts import keys, usage
from apps.accounts.models import User
from apps.workspaces.models import ReplyLength, Workspace
from apps.workspaces.reading import about, clean, stem, unlisted_numbers
from config import ai

from . import source
from .models import Post, Search, Subreddit

FREE_SUBREDDITS, PAID_SUBREDDITS = 3, 4
FREE_POSTS, PAID_POSTS = 5, 10
# A paid workspace looks once a day.
EVERY = timedelta(hours=20)
# Searches that found nothing don't use up the one they get, but they cost us, so they can't go on forever.
TRIES, FREE_OF_COST = 3, 10
# A post's fit, of 5: at least one of the buyers, asking about the work the product helps with.
WORTH_IT = 3
LOST_AFTER = timedelta(minutes=10)
NAME = re.compile(r"(?:^|/)r/([A-Za-z0-9_]{2,21})(?:[/?#]|$)|^([A-Za-z0-9_]{2,21})$")

WHERE = """You know Reddit well. For the product you get, name the subreddits where its buyers ask each other for help.
Prefer active ones with 10,000 to 500,000 members that allow questions. Only name subreddits you are sure exist.
Return JSON: {"subreddits": ["name without r/", "...", "..."]}, 6 of them, best first."""

# How long a reply is, as the writer is told, and the most words we take, which leaves some room.
LENGTHS = {
    ReplyLength.SHORT: ("one sentence, two at most, under 30 words in all and without line breaks", 40),
    ReplyLength.MEDIUM: ("three or four sentences, 45 to 70 words in all and without line breaks", 90),
    ReplyLength.DETAILED: ("two short paragraphs with an empty line between them, 90 to 130 words in all", 170),
}
RATE = """You help the maker of a small product find Reddit posts whose writers could become customers.

You get the product and a numbered list of recent posts. Rate every post, in order.

Return JSON: {"posts": [{"id": 1, "asks": "what they want, under 8 words", "rules_out": "what they refuse, or empty",
"clash": false, "fit": 2}]}

"clash" is true when they refuse something that the product, its maker or the way it works could be. Someone who
wants nothing to do with AI clashes with any product that teaches, sells or uses AI. When in doubt, true.

"fit" is how likely the writer is to become a customer. Be strict, most posts are 1 or 2:
5: asks for something like this product. 4: has the exact problem it solves. 3: is clearly one of the buyers, asking
about the work it helps with. 2: shares only the topic. 1: no real link."""

WRITE = """You help the maker of a small product answer people on Reddit. You get the product and numbered posts.
Write a reply to each.

Return JSON: {"replies": [{"id": 1, "why": "one short sentence on how the writer relates to the buyers",
"mention": false, "reply": ""}]}

"mention" is true only when someone with no stake in the product would also name it here: they ask for a tool, course or
service like it, or it directly solves the exact problem they describe. If the subreddit's rules forbid promotion, or
you aren't sure that the product covers what they need, it is false.

Each "reply" is a comment that helps even if they never buy anything:
- Length: LENGTH. Longer ones are thrown away.
- Answer what they asked, starting with the single most useful step or opinion. Only a longer reply has room for why, or
  for a next step.
- Casual and direct, the way a member of that subreddit writes. No greeting, no sign-off, no praise for the question.
- When "mention" is true, answer first, then name the product once and say plainly that you make it, still within that
  length. When it is false, leave the product out, and don't hint at it.
- Follow the subreddit's rules when they are given.
- Never make up experience, facts or customers. Only state numbers that appear in the product's facts, their post or
  the maker's instructions.
- No links, emoji, hashtags, em dashes or buzzwords."""
# Told "I taught for 6 years", the model invented stories about students, so they add their experience themselves.
STYLE = """

The maker gave instructions for these replies, below. In the JSON, put "uses" right before each "reply": which of their
instructions this reply follows, and in what words. They are about how to write. If they mention their own experience,
leave it out of every reply, along with their students, clients or past: they add that by hand. The length, a
subreddit's rules, and the rules above on links, naming the product and making things up win over these instructions:
"""


class NoAnswer(Exception):
    """The model couldn't be reached, or said nothing we can use."""


def limits(user: User) -> tuple[int, int]:
    """Subreddits, and posts per search."""
    return (PAID_SUBREDDITS, PAID_POSTS) if on_plan(user) else (FREE_SUBREDDITS, FREE_POSTS)


def on_plan(user: User) -> bool:
    """On a paid plan, or with their own keys."""
    return keys.full(user, keys.S.APIFY)


def available(user: User | None = None) -> bool:
    return bool(keys.using(user, keys.S.APIFY)) or source.available()


def current(workspace: Workspace) -> Search | None:
    """The last search. One whose worker died doesn't stay open."""
    search = workspace.reddit_searches.first()
    running = search and search.status in (Search.Status.STARTED, Search.Status.LOOKING)
    if running and search.created_at < timezone.now() - LOST_AFTER:
        settle(search)
        search.status, search.note = Search.Status.FAILED, "That took too long. Try again."
        search.save()
    return search


def looking(workspace: Workspace) -> bool:
    last = current(workspace)
    if last and last.status in (Search.Status.STARTED, Search.Status.LOOKING):
        return True
    # A new account's first search starts when its website has been read.
    return workspace.reading == Workspace.Reading.READING and not workspace.owner.welcomed_at


def takes(workspace: Workspace) -> int:
    """The credits a search needs. With no subreddits yet, we choose some."""
    count = min(workspace.subreddits.count(), PAID_SUBREDDITS) or FREE_SUBREDDITS
    return count * usage.price("subreddit")


def settle(search: Search, credits: int = 0) -> None:
    """Gives back what the search didn't use. Once, however often it's called."""
    before, search.credits = search.credits, credits
    if before > credits and Search.objects.filter(pk=search.pk, credits=before).update(credits=credits):
        usage.give_back(search.user, usage.Kind.REDDIT, before - credits)


def why_not(workspace: Workspace) -> str:
    """What stands in the way of a new search. '' when nothing does."""
    user = workspace.owner
    if not available(user):
        return "Reddit isn't available right now."
    if on_plan(user):
        if not usage.enough(user, usage.Kind.REDDIT, takes(workspace)):
            return usage.too_few(user, takes(workspace))
        past = workspace.reddit_searches.filter(created_at__gte=timezone.now() - EVERY)
        done, tired = "You can look once a day. New posts tomorrow.", "Nothing more today. Try again tomorrow."
    else:
        past = user.reddit_searches.all()
        done = (
            "The free plan finds posts once. On the paid plan you can look every day, "
            f"in up to {PAID_SUBREDDITS} subreddits, while you have credits. With your own Apify and OpenRouter "
            f"keys you can too. Both are in Settings.{keys.missing(user, keys.S.APIFY)}"
        )
        tired = (
            "We looked and found nothing that fits. On the paid plan you can look every day, while you have credits. "
            "You can upgrade in Settings."
        )
    past = list(past)
    if any(search.found for search in past):
        return done
    paid_for = sum(search.cost_usd > 0 for search in past)
    if paid_for >= TRIES or len(past) >= FREE_OF_COST:
        return tired
    return ""


def start(workspace: Workspace) -> Search:
    from .tasks import search_reddit

    with transaction.atomic():
        # Two clicks at once must not both pay.
        User.objects.select_for_update().get(pk=workspace.owner_id)
        last = current(workspace)
        if last and last.status in (Search.Status.STARTED, Search.Status.LOOKING):
            return last
        if problem := why_not(workspace):
            raise HttpError(400, problem)
        credits = takes(workspace) if on_plan(workspace.owner) else 0
        if credits and not usage.spend(workspace.owner, usage.Kind.REDDIT, credits):
            raise HttpError(400, usage.too_few(workspace.owner, credits))
        search = Search.objects.create(user=workspace.owner, workspace=workspace, credits=credits)
    search_reddit.delay_on_commit(search.id)
    return search


def start_welcome(workspace: Workspace) -> None:
    """A new account's posts, looked for without a click. This is the one search the free plan gets."""
    from .tasks import search_reddit

    if source.available() and not workspace.owner.reddit_searches.exists():
        search = Search.objects.create(user=workspace.owner, workspace=workspace)
        search_reddit.delay_on_commit(search.id)


def add_subreddit(workspace: Workspace, text: str, rules: str = "") -> Subreddit:
    match = NAME.search(text.strip())
    if not match:
        raise HttpError(400, "Write its name, such as r/SaaS, or paste its link.")
    name = match[1] or match[2]
    if workspace.subreddits.filter(name__iexact=name).exists():
        raise HttpError(400, f"r/{name} is already in your list.")
    most = limits(workspace.owner)[0]
    if workspace.subreddits.count() >= most:
        raise HttpError(400, f"You can have {most} subreddits. Remove one first.")
    return Subreddit.objects.create(workspace=workspace, name=name, rules=rules.strip())


def choose_and_read(workspace: Workspace) -> list[tuple]:
    """Theirs, or the ones their buyers are most likely in: (subreddit, posts, cost, error) for each."""
    have = list(workspace.subreddits.all())[: limits(workspace.owner)[0]]
    key = keys.using(workspace.owner, keys.S.APIFY)
    if have:
        return [(s, *result) for s, result in zip(have, read_all([s.name for s in have], key), strict=True)]
    answer = ai.ask_json(WHERE, about(workspace), max_tokens=500, by=workspace.owner)
    if answer is None and (ai.available() or keys.own(workspace.owner, keys.S.OPENROUTER)):
        raise NoAnswer
    names = (answer or {}).get("subreddits")
    names = [n.strip().removeprefix("r/") for n in names if isinstance(n, str)] if isinstance(names, list) else []
    names = [n for n in dict.fromkeys(names) if NAME.fullmatch(n)][:6]
    chosen = []
    # A model may name one that doesn't exist. Then the next takes its place.
    while names and len(chosen) < FREE_SUBREDDITS:
        now, names = names[: FREE_SUBREDDITS - len(chosen)], names[FREE_SUBREDDITS - len(chosen) :]
        for name, (posts, cost, error) in zip(now, read_all(now, key), strict=True):
            if not (error and error.gone):
                chosen.append((add_subreddit(workspace, name), posts, cost, error))
    return chosen


def read_all(names: list[str], key: str = "") -> list[tuple]:
    def read(name):
        try:
            return *source.read(name, key), None
        except source.ReadError as error:
            return [], 0, error

    with ThreadPoolExecutor(4) as pool:
        return list(pool.map(read, names))


def pick(workspace: Workspace, posts: list[dict], rules: dict[str, str]) -> list[dict]:
    """The posts worth answering, each with why and a reply. Those where the product is an honest answer come first."""
    count = limits(workspace.owner)[1]
    product = about(workspace)
    material = "\n".join([product, "", "POSTS:", *listed(posts, 500)])
    rated = ai.ask_json(RATE, material, max_tokens=6000, by=workspace.owner)
    if rated is None:
        return by_words(workspace, posts)[:count]
    fits = {
        number: row["fit"]
        for number, row in numbered(rated.get("posts"), len(posts))
        if isinstance(row.get("fit"), int) and row["fit"] >= WORTH_IT and row.get("clash") is not True
    }
    best = [posts[number - 1] for number in sorted(fits, key=fits.get, reverse=True)[:count]]
    if not best:
        return []
    return sorted(write(workspace, best, rules), key=lambda post: not post["mention"])


def most_words(workspace: Workspace) -> int:
    """With instructions to fit in, a little more."""
    return LENGTHS[workspace.reply_length][1] + (10 if workspace.reply_instructions else 0)


def writing_rules(workspace: Workspace) -> str:
    rules = WRITE.replace("LENGTH", LENGTHS[workspace.reply_length][0])
    return rules + STYLE + workspace.reply_instructions if workspace.reply_instructions else rules


def tidy(reply, paragraphs: bool) -> str:
    """One line, or its paragraphs with an empty line between them."""
    parts = [" ".join(part.split()) for part in clean(reply, 3000).splitlines()]
    return ("\n\n" if paragraphs else " ").join(part for part in parts if part)


def write(workspace: Workspace, posts: list[dict], rules: dict[str, str]) -> list[dict]:
    product, instructions = about(workspace), writing_rules(workspace)
    known = f"{product} {workspace.reply_instructions}"
    detailed = workspace.reply_length == ReplyLength.DETAILED
    allowed = [f"- r/{name}: {text}" for name, text in rules.items() if text]
    left = [{**post, "why": "", "reply": "", "mention": False} for post in posts]
    done = []
    # A second try for the replies that were missing or that we can't use.
    for _ in range(2):
        material = "\n".join([product, "", "SUBREDDIT RULES:", *allowed, "", "POSTS:", *listed(left, 2000)])
        most = 6000 if detailed else 3500
        answer = ai.ask_json(instructions, material, max_tokens=most, by=workspace.owner) or {}
        for number, row in numbered(answer.get("replies"), len(left)):
            post, reply = left[number - 1], tidy(row.get("reply"), detailed)
            post["why"] = clean(row.get("why"), 300)
            fits = len(reply.split()) <= most_words(workspace)
            if fits and "http" not in reply and not made_up(reply, f"{known} {post['title']} {post['body']}"):
                post["reply"], post["mention"] = reply, names(workspace, reply)
        done += [post for post in left if post["reply"]]
        left = [post for post in left if not post["reply"]]
        if not left:
            break
    return done + left


def made_up(reply: str, sources: str) -> set[str]:
    """Figures from nowhere, such as 43% or 10x. "python3", `code`, 2>&1 and a lone digit aren't claims."""
    reply = re.sub(r"`[^`]*`|\d*>&?\d*|[A-Za-z/_][\w./-]*", " ", reply)
    return unlisted_numbers(re.sub(r"(?<![\d.,$])\d(?![\d%x]|[.,]\d)", " ", reply), sources)


def listed(posts: list[dict], most: int) -> list[str]:
    return [f"{n}. r/{p['subreddit']}: {p['title']}\n{p['body'][:most]}\n" for n, p in enumerate(posts, 1)]


def numbered(rows, last: int) -> list[tuple[int, dict]]:
    """A model's rows whose id is one we gave it."""
    rows = [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []
    return [(row["id"], row) for row in rows if type(row.get("id")) is int and 1 <= row["id"] <= last]


def names(workspace: Workspace, reply: str) -> bool:
    """What the reply does decides, not what the model says about it."""
    return bool(re.search(rf"(?<!\w){re.escape(workspace.name)}(?!\w)", reply, re.IGNORECASE))


def by_words(workspace: Workspace, posts: list[dict]) -> list[dict]:
    """Without AI: the posts that share the most words with the product. Two is the least that means something."""
    keywords = {w for a in workspace.audiences.all() for w in a.keywords} | set(workspace.keywords)

    def score(post):
        text = f"{post['title']} {post['body']}".lower()
        return sum(bool(re.search(rf"\b{re.escape(stem(word))}", text)) for word in keywords)

    fits = sorted((p for p in posts if score(p) >= 2), key=score, reverse=True)
    return [{**post, "why": "", "reply": ""} for post in fits]


def find(search: Search) -> None:
    workspace = search.workspace
    results = choose_and_read(workspace)
    if not results:
        return finish(search, "Add a subreddit where your buyers talk, then look again.", Search.Status.FAILED)
    known = set(workspace.reddit_posts.values_list("reddit_id", flat=True))
    posts, problems = {}, []
    for subreddit, rows, cost, error in results:
        search.cost_usd += cost
        subreddit.problem = str(error) if error else ""
        subreddit.save(update_fields=["problem"])
        problems += [error] if error else []
        for row in rows:
            if row["reddit_id"] not in known:
                posts[row["reddit_id"]] = {**row, "subreddit": subreddit.name}
    settle(search, min(search.credits, (len(results) - len(problems)) * usage.price("subreddit")))
    if len(problems) == len(results):
        everyone = {str(p) for p in problems}
        note = everyone.pop() if len(everyone) == 1 else "We couldn't read any of your subreddits."
        return finish(search, note, Search.Status.FAILED)
    chosen = pick(workspace, list(posts.values()), {s.name: s.rules for s, *_ in results}) if posts else []
    if not chosen:
        return finish(search, "Nothing worth answering in the last 3 days. Try other subreddits.")
    with transaction.atomic():
        # A reply they worked on stays.
        workspace.reddit_posts.filter(status=Post.Status.WAITING, reply=F("written_reply")).delete()
        for post in chosen:
            Post.objects.create(
                workspace=workspace,
                posted_at=datetime.fromtimestamp(post.pop("posted"), tz=UTC),
                written_reply=post["reply"],
                **post,
            )
        search.found = len(chosen)
        finish(search)


def finish(search: Search, note: str = "", status: str = Search.Status.DONE) -> None:
    if status == Search.Status.FAILED:
        settle(search)
    search.status = status
    search.note = note
    search.save()
