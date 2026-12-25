"""Dodo Payments: checkouts, subscriptions and the page where customers manage theirs.

Dodo is the merchant of record: it takes the card, works out tax and sends invoices. No card detail reaches us.
Docs: https://docs.dodopayments.com/api-reference/introduction
"""

import httpx
from django.conf import settings

from config import web


class DodoError(Exception):
    pass


class DodoRefused(DodoError):
    """It answered, and said no."""


def call(method: str, path: str, **kwargs) -> dict:
    try:
        with web.client(timeout=20) as http:
            response = http.request(
                method,
                settings.DODO_BASE_URL + path,
                headers={"Authorization": f"Bearer {settings.DODO_API_KEY}"},
                **kwargs,
            )
        body = {} if response.status_code == 204 else response.json()
    except (httpx.HTTPError, ValueError) as error:
        raise DodoError(f"{method} {path}: {type(error).__name__}") from error
    if response.status_code >= 400 or not isinstance(body, dict):
        message = body.get("message") if isinstance(body, dict) else ""
        error = DodoRefused if response.status_code < 500 else DodoError
        raise error(f"{method} {path}: {response.status_code} {message or ''}")
    return body


def create_checkout(product_id: str, customer: dict, return_url: str, cancel_url: str) -> tuple[str, str]:
    """The id and address of a payment page for one subscription."""
    data = call(
        "POST",
        "/checkouts",
        json={
            "product_cart": [{"product_id": product_id, "quantity": 1}],
            "customer": customer,
            "return_url": return_url,
            "cancel_url": cancel_url,
            # Otherwise Dodo joins the checkout to whoever has that email. Ours may be unconfirmed, so paying with
            # someone else's would open that person's invoices and cards.
            "feature_flags": {"always_create_new_customer": "customer_id" not in customer},
        },
    )
    if not (data.get("session_id") and data.get("checkout_url")):
        raise DodoError("POST /checkouts: no address")
    return data["session_id"], data["checkout_url"]


def paid_subscription(session_id: str) -> str:
    """The subscription that was paid for on this payment page. '' while no payment went through."""
    session = call("GET", f"/checkouts/{session_id}")
    if session.get("payment_status") != "succeeded" or not session.get("payment_id"):
        return ""
    payment = call("GET", f"/payments/{session['payment_id']}")
    return (payment.get("status") == "succeeded" and payment.get("subscription_id")) or ""


def subscription(subscription_id: str) -> dict:
    return call("GET", f"/subscriptions/{subscription_id}")


def portal_link(customer_id: str, return_url: str) -> str:
    """Where the customer changes their card, reads invoices and cancels. It works for a short time."""
    data = call("POST", f"/customers/{customer_id}/customer-portal/session", params={"return_url": return_url})
    if not data.get("link"):
        raise DodoError("POST customer-portal: no link")
    return data["link"]
