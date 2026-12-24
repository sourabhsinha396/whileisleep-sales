from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm

from config.admin import ColumnInputs

from .models import User


class LowercaseEmail:
    """People sign in with their address in lowercase, see UserManager."""

    def clean_email(self):
        return self.cleaned_data["email"].lower()


class ChangeForm(LowercaseEmail, UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"


class AddForm(LowercaseEmail, AdminUserCreationForm):
    class Meta:
        model = User
        fields = ["email"]


@admin.register(User)
class UserAdmin(ColumnInputs, DjangoUserAdmin):
    """Django's own, for its page to set a password."""

    form = ChangeForm
    add_form = AddForm
    list_display = ["email", "name", "paid", "plan", "is_active", "is_staff", "date_joined", "last_login"]
    list_filter = []
    filter_horizontal = []
    autocomplete_fields = ["groups", "user_permissions"]
    search_fields = ["email", "name"]
    ordering = ["-date_joined"]
    fieldsets = [
        (None, {"fields": ["email", "name", "password", "paid", "plan"]}),
        (
            "Dates",
            {
                "fields": [
                    "email_confirmed_at", "first_email_at", "welcomed_at", "leads_at", "x_free_at", "last_login",
                    "date_joined",
                ]
            },
        ),
        ("Access", {"fields": ["is_active", "is_staff", "is_superuser", "groups", "user_permissions"]}),
    ]  # fmt: skip
    add_fieldsets = [(None, {"fields": ["email", "usable_password", "password1", "password2"]})]
