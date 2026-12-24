from django.core.management.base import BaseCommand

from apps.outreach.rules import forget


class Command(BaseCommand):
    help = "Someone asked to be removed: deletes their address or site from every account, for good."

    def add_arguments(self, parser):
        parser.add_argument("address_or_site")

    def handle(self, *args, **options):
        self.stdout.write(f"{forget(options['address_or_site'])} removed, and blocked from coming back")
