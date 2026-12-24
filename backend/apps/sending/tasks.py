import logging
import random
import uuid
from datetime import timedelta

from celery import shared_task
from django.db import transaction
from django.utils import timezone
from ninja.errors import HttpError

from apps.outreach.models import QueueItem
from apps.outreach.services import record_outcome

from . import google, plan, services
from .models import Mailbox, Send

log = logging.getLogger(__name__)
St = Send.Status
# An email that was handed over this long ago without an answer was lost with its worker.
LOST = timedelta(minutes=15)
UNSURE = "We can't tell whether this went out. Look in your Sent folder."


@shared_task
def send_due():
    """Every minute. Costs nothing: no AI and no paid service. At most one email for each account."""
    now = timezone.now()
    Send.objects.filter(status=St.SENDING, started_at__lte=now - LOST).update(status=St.FAILED, note=UNSURE)
    due = Send.objects.filter(status=St.PLANNED, send_at__lte=now)
    for sender in set(due.values_list("sender", flat=True)):
        send_next.delay(sender)


@shared_task
def send_next(sender: str):
    claimed = claim(sender)
    if claimed is None:
        return
    send, mailbox = claimed
    try:
        raw, thread = services.message_of(send, mailbox)
        send.thread_id = google.send(mailbox.refresh_token, raw, thread)
    except google.NotConnected:
        put_back(send)
        stop(sender, "Google no longer lets us send from this account. Connect it again.")
    except google.SlowDown:
        # Google counts over 24 hours.
        until = timezone.now() + timedelta(hours=random.uniform(24, 30))
        Mailbox.objects.filter(email=sender).update(rest_until=until)
        replan(send, until)
    except google.NotReached:
        replan(send, timezone.now() + timedelta(minutes=random.uniform(10, 40)))
    except (google.Refused, ValueError):
        finish(send, St.FAILED, "Google refused to send this email. Check the address.")
    except google.Unsure:
        # Sending it again could mean that they get it twice.
        finish(send, St.FAILED, UNSURE)
    else:
        send.sent_at = timezone.now()
        finish(send, St.SENT)
        try:
            record_outcome(send.item.workspace, send.item_id, services.outcome_of(send))
        except HttpError:
            # They marked it themselves in the same moment.
            log.info("Send %s was recorded already.", send.pk)


def claim(sender: str) -> tuple[Send, Mailbox] | None:
    """The next email, once everything is checked again: much can change between planning and sending."""
    now = timezone.now()
    with transaction.atomic():
        services.lock(sender)
        if Send.objects.filter(sender=sender, status=St.SENDING).exists():
            return None
        due = Send.objects.select_for_update(of=("self",)).filter(sender=sender, status=St.PLANNED, send_at__lte=now)
        for send in due.select_related("item__person", "item__workspace__owner"):
            mailbox = services.mailbox_of(send.item.workspace)
            if mailbox is None or mailbox.email != sender:
                finish(send, St.CANCELLED, "The email account was disconnected.")
                continue
            if mailbox.paused:
                continue
            if problem := no_longer(send, now):
                finish(send, St.CANCELLED, problem)
                continue
            day = now.astimezone(plan.zone(mailbox)).date()
            last = Send.objects.filter(sender=sender, status=St.SENT).order_by("-sent_at").first()
            sent = sum(other.status == St.SENT for other in plan.taken(mailbox, day, send.pk))
            if (
                not plan.is_open(mailbox, now)
                or (mailbox.rest_until and mailbox.rest_until > now)
                or sent >= plan.allowance(mailbox, day)
                or (last and now - last.sent_at < plan.MIN_GAP)
            ):
                # Late, because we were down or they paused. Spread again, never all at once.
                try:
                    send.send_at = plan.choose(mailbox, send, now + timedelta(minutes=1))
                except ValueError as error:
                    finish(send, St.FAILED, str(error))
                else:
                    send.save(update_fields=["send_at"])
                continue
            send.status, send.started_at = St.SENDING, now
            send.message_id = f"<{uuid.uuid4().hex}@{sender.split('@')[-1]}>"
            send.save(update_fields=["status", "started_at", "message_id"])
            return send, mailbox
    return None


def no_longer(send: Send, now) -> str:
    """Why this shouldn't go out any more. '' when it should."""
    item = send.item
    if not item.workspace.owner.paid:
        return services.PAID_ONLY
    if send.kind == Send.Kind.FIRST and item.status != QueueItem.Status.WAITING:
        return "You marked this one yourself."
    if send.kind == Send.Kind.FOLLOW_UP:
        if item.status != QueueItem.Status.SENT or not item.follow_up_at:
            return "They answered, or you stopped following up."
        if not send.no_answer_at or now - send.no_answer_at > services.CHECK_LASTS:
            return "Nobody checked for an answer lately. Schedule it again after looking."
    try:
        services.check_may_send(item)
        # Once more, in case the rules got stricter since it was planned.
        services.check_words(item, send.kind)
    except HttpError as error:
        return str(error)
    return ""


def finish(send: Send, status: str, note: str = "") -> None:
    send.status, send.note = status, note[:300]
    send.save(update_fields=["status", "note", "sent_at", "thread_id"])


def put_back(send: Send) -> None:
    send.status, send.started_at = St.PLANNED, None
    send.save(update_fields=["status", "started_at"])


def replan(send: Send, earliest) -> None:
    with transaction.atomic():
        services.lock(send.sender)
        if mailbox := services.mailbox_of(send.item.workspace):
            send.send_at = plan.choose(mailbox, send, earliest)
        send.status, send.started_at = St.PLANNED, None
        send.save(update_fields=["status", "started_at", "send_at"])


def stop(sender: str, problem: str) -> None:
    Mailbox.objects.filter(email=sender).update(paused=True, problem=problem)
