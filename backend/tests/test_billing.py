import json
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.billing.models import Checkout, Subscription
from apps.billing.tasks import check_payments

DODO = "https://test.dodopayments.com"


class FakeDodo:
    def __init__(self, web):
        self.web, self.sent, self.made = web, [], 0
        web.add(f"{DODO}/checkouts", self.checkout)
        web.add(f"{DODO}/customers/cus_1/customer-portal/session", json={"link": "https://dodo.test/portal"})

    def checkout(self, request):
        self.sent.append(json.loads(request.content))
        self.made += 1
        self.session(f"cks_{self.made}", None)
        return json.dumps({"session_id": f"cks_{self.made}", "checkout_url": f"https://dodo.test/{self.made}"})

    def session(self, session_id, status):
        payment = f"pay_{session_id}" if status else None
        self.web.add(f"{DODO}/checkouts/{session_id}", json={"payment_status": status, "payment_id": payment})

    def pay(self, session_id="cks_1", subscription_id="sub_1", **changes):
        self.session(session_id, "succeeded")
        payment = {"status": "succeeded", "subscription_id": subscription_id}
        self.web.add(f"{DODO}/payments/pay_{session_id}", json=payment)
        self.subscription(subscription_id, **changes)

    def subscription(self, subscription_id="sub_1", **changes):
        data = {
            "product_id": "pdt_1", "status": "active", "customer": {"customer_id": "cus_1"},
            "next_billing_date": (timezone.now() + timedelta(days=30)).isoformat(),
            "cancel_at_next_billing_date": False, **changes,
        }  # fmt: skip
        self.web.add(f"{DODO}/subscriptions/{subscription_id}", json=data)


@pytest.fixture
def dodo(fake_web, settings):
    settings.DODO_BASE_URL, settings.DODO_API_KEY, settings.DODO_PRODUCT_ID = DODO, "k", "pdt_1"
    return FakeDodo(fake_web)


@pytest.fixture
def path(workspace):
    return f"/workspaces/{workspace.key}/plan"


@pytest.fixture
def plan(api):
    return lambda: api("POST", "/plan/refresh")[1]


def test_paying_turns_the_plan_on_when_they_return(api, path, plan, dodo, user, workspace):
    assert api("POST", f"{path}/checkout") == (200, {"url": "https://dodo.test/1"})
    (asked,) = dodo.sent
    assert asked["product_cart"] == [{"product_id": "pdt_1", "quantity": 1}]
    assert asked["return_url"] == f"https://sales.test/w/{workspace.key}/paid"
    assert asked["feature_flags"]["always_create_new_customer"] is True
    # Coming back without having paid gives nothing.
    assert plan()["paid"] is False
    dodo.pay()
    page = plan()
    assert (page["paid"], page["status"], page["cancels"]) == (True, "active", False)
    assert api("GET", "/me")[1]["paid"] is True
    # Never twice.
    assert api("POST", f"{path}/checkout")[0] == 400 and dodo.made == 1
    assert api("POST", f"{path}/manage") == (200, {"url": "https://dodo.test/portal"})


@pytest.mark.parametrize("status", ["processing", "failed", "requires_customer_action"])
def test_only_a_payment_that_succeeded_counts(api, path, plan, dodo, status):
    api("POST", f"{path}/checkout")
    dodo.pay()
    dodo.session("cks_1", status)
    assert plan()["paid"] is False


@pytest.mark.parametrize("changes", [{"product_id": "pdt_other"}, {"status": "pending"}])
def test_another_product_or_one_not_running_yet_gives_nothing(api, path, plan, dodo, changes):
    api("POST", f"{path}/checkout")
    dodo.pay(**changes)
    assert plan()["paid"] is False and not Subscription.objects.exists()
    # It's looked at again.
    dodo.pay()
    assert plan()["paid"] is True


def test_a_payment_counts_for_who_opened_the_page(api, path, stranger, dodo, user):
    api("POST", f"{path}/checkout")
    dodo.pay()
    assert stranger("POST", "/plan/refresh")[1]["paid"] is False
    assert stranger("POST", f"{path}/checkout")[0] == 404
    assert api("POST", "/plan/refresh")[1]["paid"] is True


def test_who_closed_the_tab_gets_it_too_and_cannot_pay_twice(api, path, dodo, user):
    api("POST", f"{path}/checkout")
    dodo.pay()
    assert api("POST", f"{path}/checkout")[0] == 400 and dodo.made == 1
    user.refresh_from_db()
    assert user.paid


def test_the_job_finds_payments_and_ends_plans(api, path, dodo, user, fake_web):
    check_payments()
    assert not fake_web.called("dodopayments")
    api("POST", f"{path}/checkout")
    dodo.pay()
    check_payments()
    user.refresh_from_db()
    assert user.paid
    # Nothing to ask until the next payment is due.
    before = len(fake_web.calls)
    check_payments()
    assert len(fake_web.calls) == before
    Subscription.objects.update(next_billing_at=timezone.now() - timedelta(hours=1))
    dodo.subscription(status="cancelled")
    check_payments()
    user.refresh_from_db()
    assert not user.paid


def test_cancelling_keeps_it_until_the_end_and_they_can_come_back(api, path, plan, dodo):
    api("POST", f"{path}/checkout")
    dodo.pay()
    plan()
    dodo.subscription(cancel_at_next_billing_date=True)
    page = plan()
    assert page["paid"] and page["cancels"]
    dodo.subscription(status="cancelled")
    assert plan()["paid"] is False
    assert api("POST", f"{path}/checkout")[0] == 200
    assert dodo.sent[-1]["customer"] == {"customer_id": "cus_1"}


def test_a_failed_renewal_needs_a_new_card_not_a_second_plan(api, path, plan, dodo):
    api("POST", f"{path}/checkout")
    dodo.pay()
    plan()
    dodo.subscription(status="on_hold")
    page = plan()
    assert (page["paid"], page["status"]) == (False, "on_hold")
    assert api("POST", f"{path}/checkout")[0] == 400
    assert api("POST", f"{path}/manage")[0] == 200


def test_when_dodo_is_down_nobody_loses_the_plan(api, path, plan, dodo, fake_web):
    api("POST", f"{path}/checkout")
    dodo.pay()
    plan()
    fake_web.add(f"{DODO}/subscriptions/sub_1", "oops", status=500)
    assert plan()["paid"] is True


def test_paid_by_hand_stays_and_without_a_key_nothing_is_sold(api, path, plan, user):
    assert plan()["available"] is False
    assert api("POST", f"{path}/checkout")[0] == 400
    user.paid = True
    user.save()
    check_payments()
    assert plan()["paid"] is True and not Checkout.objects.exists()
