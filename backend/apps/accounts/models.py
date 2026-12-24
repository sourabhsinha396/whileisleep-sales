from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models

from config.fields import EncryptedTextField


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **fields):
        user = self.model(email=email.strip().lower(), **fields)
        user.set_password(password)
        user.save()
        return user

    def create_superuser(self, email, password=None, **fields):
        return self.create_user(email, password, is_staff=True, is_superuser=True, **fields)


class User(AbstractUser):
    class Plan(models.TextChoices):
        STARTER = "starter", "Starter"
        PRO = "pro", "Pro"

    username = None
    first_name = None
    last_name = None
    email = models.EmailField(unique=True)
    name = models.CharField(max_length=120, blank=True)
    # Follows their subscription, see apps.billing. Can also be set by hand in the admin.
    paid = models.BooleanField(default=False)
    # Which one, while they pay.
    plan = models.CharField(max_length=10, choices=Plan, default=Plan.STARTER)
    email_confirmed_at = models.DateTimeField(null=True, blank=True)
    # The one email we write for each account.
    first_email_at = models.DateTimeField(null=True, blank=True)

    # When we filled their first product with videos and Reddit posts, at our cost.
    welcomed_at = models.DateTimeField(null=True, blank=True)
    # When the free plan's one search for people was used.
    leads_at = models.DateTimeField(null=True, blank=True)
    # When the free plan's one look on X was used.
    x_free_at = models.DateTimeField(null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()

    def __str__(self):
        return self.email

    @property
    def is_pro(self) -> bool:
        return self.paid and self.plan == self.Plan.PRO


class ApiKey(models.Model):
    """Someone's own key for a service we use, see `keys`. With it, that service takes none of their credits."""

    class Service(models.TextChoices):
        ICYPEAS = "icypeas", "Icypeas"
        REOON = "reoon", "Reoon"
        YOUTUBE = "youtube", "Google Cloud"
        APIFY = "apify", "Apify"
        X = "x", "X"
        OPENROUTER = "openrouter", "OpenRouter"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="api_keys")
    service = models.CharField(max_length=20, choices=Service)
    value = EncryptedTextField()
    ending = models.CharField(max_length=4)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "service"], name="one_key_per_service")]

    def __str__(self):
        return f"{self.service} {self.user_id}"


class Usage(models.Model):
    """The credits an account used in a month, by what they went on."""

    class Kind(models.TextChoices):
        X = "x", "X searches"
        YOUTUBE = "youtube", "YouTube searches"
        REDDIT = "reddit", "Reddit searches"
        EMAILS = "emails", "People and their emails"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="usage")
    kind = models.CharField(max_length=10, choices=Kind)
    # Its first day.
    month = models.DateField()
    used = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "kind", "month"], name="one_usage_per_month")]

    def __str__(self):
        return f"{self.kind} {self.month:%Y-%m} {self.user_id}"
