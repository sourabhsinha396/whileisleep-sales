from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.billing import dodo

# Marks our products in a Dodo account that may sell others. The first was made before there were two.
PLANS = {
    "DODO_PRODUCT_ID": ({"app": "whileisleep-sales"}, "whileisleep sales", "PLAN_PRICE_CENTS", "CREDITS_PER_MONTH", ""),
    "DODO_PRO_PRODUCT_ID": (
        {"app": "whileisleep-sales-pro"}, "whileisleep sales Pro", "PRO_PRICE_CENTS", "PRO_CREDITS_PER_MONTH",
        " And a 3D video for every day, planned with you.",
    ),
}  # fmt: skip


class Command(BaseCommand):
    help = "Finds the paid plans in the Dodo account and prints the lines for .env. --create makes missing ones."

    def add_arguments(self, parser):
        parser.add_argument("--create", action="store_true")
        parser.add_argument("--brand", default="", help="The Dodo brand customers see, brnd_...")

    def handle(self, *args, create, brand, **options):
        if not settings.DODO_API_KEY:
            raise CommandError("Set DODO_API_KEY in .env first.")
        self.stdout.write("Test mode" if "//test." in settings.DODO_BASE_URL else "LIVE mode")
        try:
            found = dodo.call("GET", "/products", params={"page_size": 100}).get("items") or []
            for line, plan in PLANS.items():
                mark = plan[0].items()
                product_id = next((p["product_id"] for p in found if (p.get("metadata") or {}).items() >= mark), "")
                if not product_id and create:
                    product_id = dodo.call("POST", "/products", json=self.product(brand, *plan))["product_id"]
                if not product_id:
                    raise CommandError(f"{plan[1]} isn't there yet. Run it again with --create.")
                self.stdout.write(f"{line}={product_id}")
        except dodo.DodoError as error:
            raise CommandError(str(error)) from error

    def product(self, brand: str, mark: dict, name: str, price: str, credits: str, more: str) -> dict:
        return {
            "name": name,
            "description": f"{getattr(settings, credits)} credits a month for people, emails, YouTube, X and Reddit."
            + more,
            "tax_category": "saas",
            "metadata": mark,
            "brand_id": brand or None,
            "price": {
                "type": "recurring_price", "currency": "USD", "price": getattr(settings, price), "discount": 0,
                "purchasing_power_parity": False, "tax_inclusive": False,
                "payment_frequency_count": 1, "payment_frequency_interval": "Month",
                # How long it renews for in all. As long as one payment, it would end after the first.
                "subscription_period_count": 20, "subscription_period_interval": "Year",
            },
        }  # fmt: skip
