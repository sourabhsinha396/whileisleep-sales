from celery import shared_task
from django.conf import settings

from config.mail import Mail, NotSent, send

from .links import CONFIRM_DAYS, confirm_token, reset_token
from .models import User

RETRY = {"autoretry_for": (NotSent,), "retry_backoff": 30, "max_retries": 5}


@shared_task(**RETRY)
def send_confirmation(user_id: int):
    user = User.objects.filter(pk=user_id, email_confirmed_at=None, is_active=True).first()
    if user is None:
        return
    send(
        Mail(
            to=user.email,
            subject="Confirm your email",
            lines=["Please confirm that this is your email address."],
            button=("Confirm my email", f"{settings.SITE_URL}/confirm-email?token={confirm_token(user)}"),
            note=f"The link works for {CONFIRM_DAYS} days. If you didn't sign up, ignore this email.",
        )
    )


@shared_task(**RETRY)
def send_reset(email: str):
    """Looked up here, so the page answers the same, as fast, whether or not there is an account."""
    user = User.objects.filter(email=email, is_active=True).first()
    if user is None:
        return
    send(
        Mail(
            to=user.email,
            subject="Choose a new password",
            lines=["Someone asked for a new password for your account. If it was you, choose one here."],
            button=("Choose a new password", f"{settings.SITE_URL}/reset-password?token={reset_token(user)}"),
            note="The link works for an hour. If it wasn't you, ignore this email. Your password stays the same.",
        )
    )
