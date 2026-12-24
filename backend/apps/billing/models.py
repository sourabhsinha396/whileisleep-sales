from django.conf import settings
from django.db import models

from apps.accounts.models import User


class Checkout(models.Model):
    """A payment page we opened for someone. It's how we find their payment, wherever they went after paying."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="checkouts")
    session_id = models.CharField(max_length=100, unique=True)
    done = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.session_id


class Subscription(models.Model):
    """A copy of a subscription at Dodo, which decides."""

    class Status(models.TextChoices):
        PENDING = "pending"
        ACTIVE = "active"
        ON_HOLD = "on_hold"
        PAST_DUE = "past_due"
        PAUSED = "paused"
        CANCELLED = "cancelled"
        FAILED = "failed"
        EXPIRED = "expired"

    # They still have it, though it may need a new card.
    OPEN = [Status.ACTIVE, Status.ON_HOLD, Status.PAST_DUE, Status.PAUSED]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="subscriptions")
    provider_id = models.CharField(max_length=100, unique=True)
    customer_id = models.CharField(max_length=100)
    plan = models.CharField(max_length=10, choices=User.Plan, default=User.Plan.STARTER)
    # The plan it changes to at the next payment. Empty when it stays.
    next_plan = models.CharField(max_length=10, choices=User.Plan, blank=True)
    # When they asked to move up, until that payment went through or failed. Indian banks take a day or two.
    moving_up_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status)
    # When it renews, or ends if they cancelled.
    next_billing_at = models.DateTimeField()
    cancels = models.BooleanField(default=False)
    checked_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.provider_id} {self.status}"
