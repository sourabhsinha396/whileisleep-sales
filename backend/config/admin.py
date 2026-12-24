"""Puts every table in the admin, where everything can be edited. A new model shows up by itself.

An app only needs its own admin.py when a table wants something different, as accounts does.
"""

from django import forms
from django.apps import apps
from django.contrib import admin
from django.contrib.admin.views.main import ORDER_VAR, SEARCH_VAR, ChangeList
from django.contrib.admin.widgets import AutocompleteSelect
from django.contrib.auth.models import Group
from django.db import models

from .fields import EncryptedTextField

# In the address, before a column's name. Django would take the bare name as a filter of its own.
COLUMN = "c-"


class ListField(forms.JSONField):
    """Django counts an empty list as nothing filled in, and would refuse to save it."""

    def __init__(self, **kwargs):
        super().__init__(**{**kwargs, "required": False})

    def clean(self, value):
        value = super().clean(value)
        return [] if value is None else value


class RowForm(forms.ModelForm):
    def clean(self):
        super().clean()
        # A secret left empty stays as it was.
        for field in self._meta.model._meta.fields:
            if isinstance(field, EncryptedTextField) and not self.cleaned_data.get(field.name):
                self.cleaned_data.pop(field.name, None)
        return self.cleaned_data


def is_menu(field) -> bool:
    return bool(field.choices) or isinstance(field, models.BooleanField)


def column_input(field, site):
    """What to look for in one column."""
    attrs = {"form": "columns", "aria-label": field.verbose_name}
    if field.is_relation:
        return field.formfield(required=False, widget=AutocompleteSelect(field, site, attrs=attrs))
    if is_menu(field):
        choices = field.choices or [("True", "Yes"), ("False", "No")]
        return forms.ChoiceField(choices=[("", "All"), *choices], required=False, widget=forms.Select(attrs))
    if isinstance(field, models.DateField):
        return forms.DateField(required=False, widget=forms.DateInput({**attrs, "type": "date"}, format="%Y-%m-%d"))
    # Text and numbers alike: whatever contains it.
    return forms.CharField(required=False, widget=forms.TextInput(attrs))


def column_lookup(field) -> str:
    if isinstance(field, models.DateTimeField):
        return f"{field.name}__date"
    if field.is_relation or is_menu(field) or isinstance(field, models.DateField):
        return field.name
    return f"{field.name}__icontains"


class TableList(ChangeList):
    """A list whose first row has an input for each column."""

    def get_filters_params(self, params=None):
        return {k: v for k, v in super().get_filters_params(params).items() if not k.startswith(COLUMN)}

    def get_queryset(self, request, *args, **kwargs):
        fields = [f for f in self.opts.concrete_fields if f.name in self.list_display]
        self.columns = forms.Form(request.GET)
        for field in fields:
            self.columns.fields[COLUMN + field.name] = column_input(field, self.model_admin.admin_site)
        if not self.columns.is_valid():
            # Only an address edited by hand gets here. The inputs can't show what isn't valid.
            wrong = self.columns.errors
            self.columns.data = {k: v for k, v in request.GET.items() if k not in wrong}
            self.columns.full_clean()
        found = {}
        for field in fields:
            value = self.columns.cleaned_data.get(COLUMN + field.name)
            if value not in (None, ""):
                found[column_lookup(field)] = value
        return super().get_queryset(request, *args, **kwargs).filter(**found)

    def column_cells(self):
        return [self.columns[COLUMN + n] if COLUMN + n in self.columns.fields else "" for n in self.list_display]

    def kept(self):
        """What the row of inputs must not lose: the search, the order, and being a popup."""
        return [(k, v) for k, v in self.params.items() if k in (SEARCH_VAR, ORDER_VAR) or k.startswith("_")]


class ColumnInputs:
    """Gives any ModelAdmin the row of inputs."""

    def get_changelist(self, request, **kwargs):
        return TableList

    @property
    def media(self):
        return super().media + AutocompleteSelect(None, self.admin_site).media


class TableAdmin(ColumnInputs, admin.ModelAdmin):
    form = RowForm

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if isinstance(db_field, EncryptedTextField):
            return forms.CharField(
                required=False,
                widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
                help_text="Not shown. Leave it empty to keep the one we have.",
            )
        if isinstance(db_field, models.JSONField) and db_field.default is list:
            kwargs["form_class"] = ListField
        return super().formfield_for_dbfield(db_field, request, **kwargs)


def options(model) -> dict:
    fields = model._meta.concrete_fields
    links = [field for field in fields if field.is_relation]
    texts = [f for f in fields if isinstance(f, (models.CharField, models.TextField)) and not f.choices]
    search = [f.name for f in texts if not isinstance(f, EncryptedTextField)]
    for link in links:
        names = {f.name for f in link.related_model._meta.concrete_fields}
        search += [f"{link.name}__{name}" for name in ("email", "name") if name in names]
    return {
        # Long texts are on the row's own page.
        "list_display": [f.name for f in fields if not isinstance(f, (models.TextField, models.JSONField))],
        "list_select_related": [link.name for link in links],
        "search_fields": search,
        "ordering": model._meta.ordering or ["-pk"],
        "autocomplete_fields": [link.name for link in [*links, *model._meta.many_to_many]],
        # Django sets these itself and can't put them in a form.
        "readonly_fields": [f.name for f in fields if not f.editable and not f.primary_key],
    }


def register_all():
    # Django brings its own. Ours has the row of inputs too.
    admin.site.unregister(Group)
    for model in apps.get_models():
        if not admin.site.is_registered(model):
            admin.site.register(model, TableAdmin, **options(model))
