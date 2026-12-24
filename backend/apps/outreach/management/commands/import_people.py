import csv

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand
from django.core.validators import validate_email

from apps.outreach.models import Person
from apps.outreach.rules import removed
from config.web import domain_of


class Command(BaseCommand):
    help = (
        "Adds people that every account can be shown, from a CSV with the columns name, role, company, website, about, "
        "country, email, source_url. Only addresses their company publishes."
    )

    def add_arguments(self, parser):
        parser.add_argument("file")

    def handle(self, *args, **options):
        added = skipped = 0
        with open(options["file"], encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                row = {key: (value or "").strip() for key, value in row.items() if key}
                domain, email = domain_of(row.get("website", "")), row.get("email", "").lower()
                try:
                    validate_email(email)
                except ValidationError:
                    domain = ""
                if not domain or not row.get("source_url") or removed(domain, email):
                    skipped += 1
                    continue
                Person.objects.update_or_create(
                    workspace=None,
                    domain=domain,
                    defaults={
                        "name": row.get("name", "")[:160],
                        "role": row.get("role", "")[:160],
                        "company": row.get("company", "")[:200] or domain,
                        "about": row.get("about", "")[:600],
                        "country": row.get("country", "")[:80],
                        "email": email,
                        "email_status": Person.EmailStatus.PUBLISHED,
                        "source_url": row["source_url"][:500],
                    },
                )
                added += 1
        self.stdout.write(f"{added} people saved, {skipped} rows skipped")
