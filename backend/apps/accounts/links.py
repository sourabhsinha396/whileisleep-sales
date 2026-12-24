"""The links we email. Each works for one account, for a while."""

from django.contrib.auth.tokens import default_token_generator
from django.core import signing

from .models import User

CONFIRM_SALT = "accounts.confirm-email"
CONFIRM_DAYS = 7


def confirm_token(user: User) -> str:
    # With the address in it, so a link sent to an old one confirms nothing.
    return signing.dumps([user.pk, user.email], salt=CONFIRM_SALT)


def user_to_confirm(token: str) -> User | None:
    try:
        pk, email = signing.loads(token, salt=CONFIRM_SALT, max_age=60 * 60 * 24 * CONFIRM_DAYS)
    except signing.BadSignature:
        return None
    return User.objects.filter(pk=pk, email=email, is_active=True).first()


def reset_token(user: User) -> str:
    return f"{user.pk}-{default_token_generator.make_token(user)}"


def user_to_reset(token: str) -> User | None:
    """Django's own token, which stops working once it's used, or after they log in."""
    pk, _, rest = token.partition("-")
    user = User.objects.filter(pk=int(pk), is_active=True).first() if pk.isascii() and pk.isdigit() else None
    return user if user and default_token_generator.check_token(user, rest) else None
