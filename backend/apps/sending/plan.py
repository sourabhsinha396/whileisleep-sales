"""When each email goes out. It should look like a person working through a list, because mail providers block accounts
that suddenly send many emails, or send them like clockwork."""

import random
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db.models.functions import TruncDate
from django.utils import timezone

from .models import Mailbox, Send

# A new account starts with this many a day, and may send this many more after each day it was used.
FIRST_DAY = {True: 3, False: 5}
STEP = 2
MAX_DAILY = {True: 20, False: 40}
# Never closer together than this, whatever the plan says.
MIN_GAP = timedelta(minutes=6)
# On autopilot, time to take an email back.
HOLD = timedelta(hours=1)
# A day this far ahead means something is wrong.
DAYS_AHEAD = 60

SHARED_HOSTS = {
    "gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "yahoo.com", "icloud.com", "proton.me",
    "protonmail.com", "aol.com", "gmx.com", "gmx.de", "zoho.com",
}  # fmt: skip


def zone(mailbox: Mailbox) -> ZoneInfo:
    return ZoneInfo(mailbox.timezone)


def used_days(sender: str, tz: ZoneInfo, before: date) -> int:
    days = Send.objects.filter(sender=sender, status=Send.Status.SENT).annotate(day=TruncDate("sent_at", tzinfo=tz))
    return days.filter(day__lt=before).values("day").distinct().count()


def allowance(mailbox: Mailbox, day: date) -> int:
    """How many may go out that day. It grows with use, and no two days are quite the same."""
    grown = FIRST_DAY[mailbox.personal] + STEP * used_days(mailbox.email, zone(mailbox), day)
    most = min(mailbox.daily_limit, grown)
    # The same answer all day long.
    return max(1, round(most * random.Random(f"{mailbox.email}:{day}").uniform(0.75, 1)))


def window(mailbox: Mailbox, day: date) -> tuple[datetime, datetime]:
    """That day's working hours, starting and ending a little differently each day."""
    tz, rng = zone(mailbox), random.Random(f"{mailbox.email}:{day}:hours")
    start = datetime.combine(day, time(mailbox.from_hour), tz) + timedelta(minutes=rng.uniform(2, 25))
    end = datetime.combine(day, time.min, tz) + timedelta(hours=mailbox.to_hour, minutes=-rng.uniform(2, 25))
    return start, end


def works(mailbox: Mailbox, day: date) -> bool:
    return mailbox.weekends or day.weekday() < 5


def is_open(mailbox: Mailbox, now: datetime) -> bool:
    day = now.astimezone(zone(mailbox)).date()
    start, end = window(mailbox, day)
    return works(mailbox, day) and start <= now <= end


def host_of(address: str) -> str:
    """'' where neighbours have nothing to do with each other."""
    host = address.split("@")[-1].lower()
    return "" if host in SHARED_HOSTS else host


def taken(mailbox: Mailbox, day: date, besides: int | None = None) -> list[Send]:
    """What went out, or will, from this account that day, in any product."""
    start = datetime.combine(day, time.min, zone(mailbox))
    end = start + timedelta(days=1)
    rows = Send.objects.filter(sender=mailbox.email).exclude(pk=besides).select_related("item__person")
    sent = rows.filter(status=Send.Status.SENT, sent_at__gte=start, sent_at__lt=end)
    coming = rows.filter(status__in=[Send.Status.PLANNED, Send.Status.SENDING], send_at__gte=start, send_at__lt=end)
    return [*sent, *coming]


def moment(send: Send) -> datetime:
    return send.sent_at or send.send_at


def choose(mailbox: Mailbox, send: Send, earliest: datetime | None = None) -> datetime:
    """A time for this email: in working hours, on a day with room, and at an uneven distance from the others."""
    earliest = max(earliest or timezone.now(), timezone.now(), mailbox.rest_until or timezone.now())
    host = host_of(send.item.person.email)
    day = earliest.astimezone(zone(mailbox)).date()
    for _ in range(DAYS_AHEAD):
        start, end = window(mailbox, day)
        start = max(start, earliest)
        others = taken(mailbox, day, send.pk)
        room = allowance(mailbox, day) - len(others)
        # Two people at one company compare notes, and so does their mail server.
        neighbour = host and any(host_of(o.item.person.email) == host for o in others)
        if works(mailbox, day) and room > 0 and not neighbour and start < end:
            if found := slot(start, end, sorted(moment(o) for o in others), room):
                return found
        day += timedelta(days=1)
    raise ValueError("No day has room for this email.")


def slot(start: datetime, end: datetime, others: list[datetime], room: int) -> datetime | None:
    """After the last one, by about its share of what is left of the day, but never evenly."""
    after = max([start, *(other + MIN_GAP for other in others if other + MIN_GAP > start)])
    left = end - after
    if left <= timedelta(0):
        # The end of the day is taken. Perhaps there's a gap earlier on.
        edges = [start - MIN_GAP, *(o for o in others if o > start - MIN_GAP), end + MIN_GAP]
        gaps = [(a + MIN_GAP, b - MIN_GAP) for a, b in zip(edges, edges[1:], strict=False) if b - a > 2 * MIN_GAP]
        if not gaps:
            return None
        low, high = max(gaps, key=lambda gap: gap[1] - gap[0])
        return low + (high - low) * random.random()
    share = left / room
    first = not [o for o in others if o >= start]
    # The first may go soon. The others keep their distance.
    wait = share * (random.uniform(0.02, 0.5) if first else random.uniform(0.35, 1))
    return after + min(wait, left)
