from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from users.entitlements import user_has_premium

from . import revenuecat
from .models import BillingAccount, BillingEvent, CancellationRequest

User = get_user_model()

WEBHOOK_SECRET = "test-webhook-secret"


def ms(dt):
    return int(dt.timestamp() * 1000)


def webhook_event(account, event_type="INITIAL_PURCHASE", *, event_id="evt-1", days=30, **extra):
    event = {
        "id": event_id,
        "type": event_type,
        "app_user_id": str(account.customer_id),
        "original_app_user_id": str(account.customer_id),
        "aliases": [str(account.customer_id)],
        "entitlement_ids": ["bazkit_premium"],
        "expiration_at_ms": ms(timezone.now() + timedelta(days=days)),
        "environment": "PRODUCTION",
        "store": "RC_BILLING",
        "product_id": "monthly",
    }
    event.update(extra)
    return {"api_version": "1.0", "event": event}


def rc_subscription(**overrides):
    data = {
        "id": "sub_123",
        "gives_access": True,
        "environment": "production",
        "store": "rc_billing",
        "product_id": "monthly",
        "auto_renewal_status": "will_renew",
        "current_period_ends_at": ms(timezone.now() + timedelta(days=30)),
        "entitlements": {"items": [{"lookup_key": "bazkit_premium", "id": "entl1"}]},
    }
    data.update(overrides)
    return data


@override_settings(
    PREMIUM_ENFORCEMENT_ENABLED=True,
    REVENUECAT_WEBHOOK_AUTH=WEBHOOK_SECRET,
    REVENUECAT_ENTITLEMENT="bazkit_premium",
    REVENUECAT_SECRET_API_KEY="",
    REVENUECAT_PROJECT_ID="",
    REVENUECAT_WEB_API_KEY="rcb_public",
    REVENUECAT_ACCEPT_SANDBOX=False,
    AUTH_THROTTLES_ENABLED=False,
)
class RevenueCatWebhookTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="eva", email="eva@example.com", password="secret-pass-123"
        )
        self.account = BillingAccount.objects.create(user=self.user)
        self.url = reverse("billing-revenuecat-webhook")

    def post(self, payload, auth=f"Bearer {WEBHOOK_SECRET}"):
        headers = {"HTTP_AUTHORIZATION": auth} if auth is not None else {}
        return self.client.post(self.url, payload, format="json", **headers)

    def test_rejects_missing_or_wrong_secret(self):
        self.assertEqual(self.post(webhook_event(self.account), auth=None).status_code, 401)
        self.assertEqual(self.post(webhook_event(self.account), auth="Bearer nope").status_code, 401)
        self.assertFalse(user_has_premium(self.user))

    @override_settings(REVENUECAT_WEBHOOK_AUTH="")
    def test_disabled_without_configured_secret(self):
        self.assertEqual(self.post(webhook_event(self.account)).status_code, 503)

    def test_purchase_grants_premium_until_expiration(self):
        response = self.post(webhook_event(self.account))
        self.assertEqual(response.status_code, 200)
        self.account.refresh_from_db()
        self.assertTrue(self.account.has_active_subscription())
        self.assertTrue(self.account.will_renew)
        self.assertEqual(self.account.store, "rc_billing")
        self.assertTrue(user_has_premium(self.user))

    def test_duplicate_delivery_is_ignored(self):
        self.post(webhook_event(self.account))
        response = self.post(webhook_event(self.account))
        self.assertEqual(response.json()["result"], "duplicate")
        self.assertEqual(BillingEvent.objects.count(), 1)

    def test_cancellation_keeps_access_until_period_end(self):
        self.post(webhook_event(self.account))
        self.post(webhook_event(self.account, "CANCELLATION", event_id="evt-2"))
        self.account.refresh_from_db()
        self.assertFalse(self.account.will_renew)
        self.assertTrue(user_has_premium(self.user))

    def test_expiration_removes_access(self):
        self.post(webhook_event(self.account))
        self.post(webhook_event(self.account, "EXPIRATION", event_id="evt-2", days=-1))
        self.assertFalse(user_has_premium(self.user))

    def test_other_entitlement_is_ignored(self):
        self.post(webhook_event(self.account, entitlement_ids=["something_else"]))
        self.assertFalse(user_has_premium(self.user))

    def test_sandbox_purchase_ignored_unless_allowed(self):
        self.post(webhook_event(self.account, environment="SANDBOX"))
        self.assertFalse(user_has_premium(self.user))
        with override_settings(REVENUECAT_ACCEPT_SANDBOX=True):
            self.post(webhook_event(self.account, environment="SANDBOX", event_id="evt-2"))
            self.assertTrue(user_has_premium(self.user))

    def test_old_sandbox_subscriptions_stop_counting_once_live(self):
        self.account.premium_until = timezone.now() + timedelta(days=20)
        self.account.environment = "sandbox"
        self.account.store = "stripe"
        self.account.save()
        test_mode = {
            "STRIPE_SECRET_KEY": "rk_test_x",
            "STRIPE_PRICE_MONTHLY": "price_m",
            "STRIPE_PRICE_YEARLY": "price_y",
        }
        with override_settings(**test_mode):
            self.assertTrue(user_has_premium(self.user))
        with override_settings(**{**test_mode, "STRIPE_SECRET_KEY": "rk_live_x"}):
            self.assertFalse(user_has_premium(self.user))

        self.account.store = "rc_billing"
        self.account.save()
        with override_settings(REVENUECAT_ACCEPT_SANDBOX=False):
            self.assertFalse(user_has_premium(self.user))
        with override_settings(REVENUECAT_ACCEPT_SANDBOX=True):
            self.assertTrue(user_has_premium(self.user))

    def test_unknown_customer_is_acknowledged(self):
        payload = webhook_event(self.account, app_user_id="not-a-uuid", original_app_user_id="x", aliases=[])
        response = self.post(payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["result"], "unknown_customer")

    def test_invalid_payload(self):
        self.assertEqual(self.post({"foo": "bar"}).status_code, 400)

    @override_settings(REVENUECAT_SECRET_API_KEY="sk_test", REVENUECAT_PROJECT_ID="proj1")
    def test_with_api_key_state_is_loaded_from_revenuecat(self):
        with patch.object(revenuecat, "list_customer_subscriptions", return_value=[rc_subscription()]) as mocked:
            response = self.post(webhook_event(self.account, entitlement_ids=None))
        self.assertEqual(response.json()["result"], "synced:1")
        mocked.assert_called_once_with(self.account.customer_id)
        self.account.refresh_from_db()
        self.assertEqual(self.account.subscription_id, "sub_123")
        self.assertTrue(user_has_premium(self.user))

    @override_settings(REVENUECAT_SECRET_API_KEY="sk_test", REVENUECAT_PROJECT_ID="proj1")
    def test_api_failure_asks_revenuecat_to_retry(self):
        with patch.object(
            revenuecat, "list_customer_subscriptions", side_effect=revenuecat.RevenueCatError("down")
        ):
            response = self.post(webhook_event(self.account))
        self.assertEqual(response.status_code, 503)
        # Beim erneuten Zustellen darf die Nachricht nicht als Duplikat gelten.
        self.assertFalse(BillingEvent.objects.exists())

    @override_settings(REVENUECAT_SECRET_API_KEY="sk_test", REVENUECAT_PROJECT_ID="proj1")
    def test_sync_ignores_expired_and_foreign_subscriptions(self):
        subs = [
            rc_subscription(id="old", gives_access=False),
            rc_subscription(id="other", entitlements={"items": [{"lookup_key": "other"}]}),
        ]
        with patch.object(revenuecat, "list_customer_subscriptions", return_value=subs):
            self.post(webhook_event(self.account))
        self.assertFalse(user_has_premium(self.user))


@override_settings(
    PREMIUM_ENFORCEMENT_ENABLED=True,
    REVENUECAT_WEB_API_KEY="rcb_public",
    REVENUECAT_SECRET_API_KEY="sk_test",
    REVENUECAT_PROJECT_ID="proj1",
    AUTH_THROTTLES_ENABLED=False,
    CONTACT_EMAIL="kontakt@example.com",
)
class BillingEndpointTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="max", email="max@example.com", password="secret-pass-123"
        )

    def test_status_requires_login_and_exposes_only_public_key(self):
        self.assertEqual(self.client.get(reverse("billing-status")).status_code, 401)
        self.client.force_authenticate(self.user)
        data = self.client.get(reverse("billing-status")).json()
        self.assertFalse(data["premium"])
        self.assertEqual(data["revenuecat"]["web_api_key"], "rcb_public")
        self.assertEqual(
            data["revenuecat"]["app_user_id"],
            str(BillingAccount.objects.get(user=self.user).customer_id),
        )
        self.assertNotIn("sk_test", str(data))

    def test_sync_after_purchase(self):
        self.client.force_authenticate(self.user)
        with patch.object(revenuecat, "list_customer_subscriptions", return_value=[rc_subscription()]):
            data = self.client.post(reverse("billing-sync")).json()
        self.assertTrue(data["premium"])
        self.assertTrue(data["subscription"]["managed_on_web"])

    def test_logged_in_cancellation_cancels_web_subscription(self):
        account = BillingAccount.objects.create(
            user=self.user,
            premium_until=timezone.now() + timedelta(days=10),
            store="rc_billing",
            subscription_id="sub_123",
            will_renew=True,
        )
        self.client.force_authenticate(self.user)
        with patch.object(revenuecat, "cancel_subscription", return_value={}) as cancel:
            response = self.client.post(
                reverse("billing-cancellation"),
                {"name": "Max", "email": "attacker@example.com", "cancellation_type": "ordinary"},
                format="json",
            )
        self.assertEqual(response.status_code, 201)
        cancel.assert_called_once_with("sub_123")
        request_obj = CancellationRequest.objects.get()
        self.assertEqual(request_obj.status, CancellationRequest.STATUS_CANCELLED)
        # Bestätigung geht an die Kontoadresse, nicht an eine eingetippte.
        self.assertEqual(request_obj.email, "max@example.com")
        self.assertEqual(mail.outbox[0].to, ["max@example.com"])
        account.refresh_from_db()
        self.assertFalse(account.will_renew)
        self.assertTrue(user_has_premium(self.user))

    def test_logged_in_cancellation_without_email_field(self):
        BillingAccount.objects.create(
            user=self.user,
            premium_until=timezone.now() + timedelta(days=10),
            store="rc_billing",
            subscription_id="sub_123",
            will_renew=True,
        )
        self.client.force_authenticate(self.user)
        with patch.object(revenuecat, "cancel_subscription", return_value={}):
            response = self.client.post(
                reverse("billing-cancellation"),
                {"name": "Max", "email": "", "cancellation_type": "ordinary"},
                format="json",
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(CancellationRequest.objects.get().email, "max@example.com")

    def test_anonymous_cancellation_requires_email(self):
        response = self.client.post(
            reverse("billing-cancellation"), {"name": "Niemand", "email": ""}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_anonymous_cancellation_gives_same_answer_for_unknown_email(self):
        response = self.client.post(
            reverse("billing-cancellation"),
            {"name": "Niemand", "email": "nobody@example.com"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            CancellationRequest.objects.get().status, CancellationRequest.STATUS_NO_SUBSCRIPTION
        )
        self.assertEqual(len(mail.outbox), 1)

    def test_app_store_subscription_must_be_cancelled_in_store(self):
        BillingAccount.objects.create(
            user=self.user,
            premium_until=timezone.now() + timedelta(days=10),
            store="app_store",
            subscription_id="sub_ios",
        )
        with patch.object(revenuecat, "cancel_subscription") as cancel:
            self.client.post(
                reverse("billing-cancellation"),
                {"name": "Max", "email": "MAX@example.com"},
                format="json",
            )
        cancel.assert_not_called()
        self.assertEqual(CancellationRequest.objects.get().status, CancellationRequest.STATUS_STORE)
        self.assertIn("App Store", mail.outbox[0].body)

    def test_account_deletion_cancels_running_web_subscription(self):
        BillingAccount.objects.create(
            user=self.user,
            premium_until=timezone.now() + timedelta(days=10),
            store="rc_billing",
            subscription_id="sub_123",
            will_renew=True,
        )
        self.client.force_authenticate(self.user)
        with patch.object(revenuecat, "cancel_subscription", return_value={}) as cancel:
            response = self.client.delete(reverse("me"))
        self.assertEqual(response.status_code, 204)
        cancel.assert_called_once_with("sub_123")
        self.assertFalse(User.objects.filter(pk=self.user.pk).exists())

    def test_manual_premium_flag_still_works(self):
        from users.models import UserSettings

        UserSettings.objects.update_or_create(user=self.user, defaults={"premium_active": True})
        self.assertTrue(user_has_premium(self.user))


@override_settings(
    REVENUECAT_SECRET_API_KEY="sk_test",
    REVENUECAT_PROJECT_ID="proj1",
    AUTH_THROTTLES_ENABLED=False,
    CONTACT_EMAIL="kontakt@example.com",
)
class WithdrawalTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="lena", email="lena@example.com", password="secret-pass-123"
        )

    def test_anonymous_withdrawal_sends_confirmation_with_content_and_time(self):
        BillingAccount.objects.create(
            user=self.user,
            premium_until=timezone.now() + timedelta(days=20),
            store="rc_billing",
            subscription_id="sub_9",
            will_renew=True,
        )
        with patch.object(revenuecat, "cancel_subscription", return_value={}) as cancel:
            response = self.client.post(
                reverse("billing-withdrawal"),
                {"name": "Lena Test", "email": "LENA@example.com", "contract": "premium_monthly"},
                format="json",
            )
        self.assertEqual(response.status_code, 201)
        cancel.assert_called_once_with("sub_9")
        request_obj = CancellationRequest.objects.get()
        self.assertEqual(request_obj.kind, CancellationRequest.KIND_WITHDRAWAL)
        # Erstattung ist immer Handarbeit.
        self.assertEqual(request_obj.status, CancellationRequest.STATUS_MANUAL)
        body = mail.outbox[0].body
        self.assertIn("Monatsabo", body)
        self.assertIn("Uhr", body)
        self.assertIn("widerrufe", body)

    def test_withdrawal_does_not_ask_for_a_reason(self):
        response = self.client.post(
            reverse("billing-withdrawal"),
            {"name": "X", "email": "x@example.com", "reason": "egal"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(CancellationRequest.objects.get().reason, "")

    def test_withdrawal_requires_email_without_login(self):
        response = self.client.post(reverse("billing-withdrawal"), {"name": "X"}, format="json")
        self.assertEqual(response.status_code, 400)


@override_settings(PREMIUM_ENFORCEMENT_ENABLED=True, AUTH_THROTTLES_ENABLED=False)
class PromoCodeTests(TestCase):
    def setUp(self):
        from .models import PromoCode

        self.client = APIClient()
        self.user = User.objects.create_user(
            username="tom", email="tom@example.com", password="secret-pass-123"
        )
        self.client.force_authenticate(self.user)
        self.promo = PromoCode.objects.create(code="bazkit-test", duration_days=90, max_redemptions=2)

    def redeem(self, code="BAZKIT-TEST"):
        return self.client.post(reverse("billing-redeem"), {"code": code}, format="json")

    def test_code_is_normalized_and_grants_premium(self):
        self.assertEqual(self.promo.code, "BAZKIT-TEST")
        self.assertFalse(user_has_premium(self.user))
        response = self.redeem(" bazkit-test ")
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.json()["premium"])
        self.assertIsNotNone(response.json()["promo"]["premium_until"])
        self.assertTrue(user_has_premium(self.user))

    def test_code_once_per_user(self):
        self.redeem()
        response = self.redeem()
        self.assertEqual(response.status_code, 400)
        self.assertIn("bereits", response.json()["code"][0])

    def test_max_redemptions(self):
        for index in range(2):
            other = User.objects.create_user(
                username=f"u{index}", email=f"u{index}@example.com", password="secret-pass-123"
            )
            self.client.force_authenticate(other)
            self.assertEqual(self.redeem().status_code, 201)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.redeem().status_code, 400)

    def test_unknown_inactive_and_expired_codes(self):
        from .models import PromoCode

        self.assertEqual(self.redeem("NOPE").status_code, 400)
        PromoCode.objects.create(code="OLD", valid_until=timezone.now() - timedelta(days=1))
        self.assertEqual(self.redeem("OLD").status_code, 400)
        PromoCode.objects.create(code="OFF", active=False)
        self.assertEqual(self.redeem("OFF").status_code, 400)

    def test_premium_ends_after_duration(self):
        from .models import PromoRedemption

        self.redeem()
        PromoRedemption.objects.update(premium_until=timezone.now() - timedelta(minutes=1))
        self.assertFalse(user_has_premium(self.user))

    def test_second_code_extends(self):
        from .models import PromoCode, PromoRedemption

        PromoCode.objects.create(code="CREATOR", duration_days=30)
        self.redeem()
        self.redeem("CREATOR")
        latest = PromoRedemption.objects.order_by("-premium_until").first()
        self.assertGreater(latest.premium_until, timezone.now() + timedelta(days=115))


class PromoCodeCommandTests(TestCase):
    def test_create_list_disable(self):
        from io import StringIO

        from django.core.management import call_command

        from .models import PromoCode

        out = StringIO()
        call_command("promo_codes", "create", "bazkit-test", "--days", "90", "--max", "20", stdout=out)
        promo = PromoCode.objects.get()
        self.assertEqual((promo.code, promo.duration_days, promo.max_redemptions), ("BAZKIT-TEST", 90, 20))
        call_command("promo_codes", "list", stdout=out)
        self.assertIn("0/20 eingelöst", out.getvalue())
        call_command("promo_codes", "disable", "BAZKIT-TEST", stdout=out)
        promo.refresh_from_db()
        self.assertFalse(promo.active)


STRIPE_SETTINGS = dict(
    PREMIUM_ENFORCEMENT_ENABLED=True,
    STRIPE_SECRET_KEY="rk_test_abc",
    STRIPE_WEBHOOK_SECRET="whsec_test",
    STRIPE_PRICE_MONTHLY="price_month",
    STRIPE_PRICE_YEARLY="price_year",
    REVENUECAT_WEB_API_KEY="",
    AUTH_THROTTLES_ENABLED=False,
    FRONTEND_URL="https://bazkit.de",
)


def stripe_subscription(account, **overrides):
    data = {
        "id": "sub_s1",
        "object": "subscription",
        "status": "active",
        "customer": "cus_1",
        "livemode": False,
        "cancel_at_period_end": False,
        "metadata": {"bazkit_customer": str(account.customer_id)},
        "items": {"data": [{
            "price": {"id": "price_month"},
            "current_period_end": int((timezone.now() + timedelta(days=30)).timestamp()),
        }]},
    }
    data.update(overrides)
    return data


@override_settings(**STRIPE_SETTINGS)
class StripeCheckoutTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="pia", email="pia@example.com", password="secret-pass-123"
        )
        self.account = BillingAccount.objects.create(user=self.user)

    def signed_post(self, event, secret="whsec_test"):
        import hashlib
        import hmac
        import json
        import time

        body = json.dumps(event).encode()
        stamp = int(time.time())
        signature = hmac.new(secret.encode(), f"{stamp}.".encode() + body, hashlib.sha256).hexdigest()
        return self.client.post(
            reverse("billing-stripe-webhook"),
            data=body,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE=f"t={stamp},v1={signature}",
        )

    def test_status_reports_stripe_checkout(self):
        self.client.force_authenticate(self.user)
        data = self.client.get(reverse("billing-status")).json()
        self.assertEqual(data["checkout"], "stripe")
        self.assertTrue(data["billing_available"])

    def test_checkout_session_contains_customer_reference(self):
        from . import stripe_api

        self.client.force_authenticate(self.user)
        with patch.object(stripe_api, "_request", return_value={"url": "https://checkout.stripe.com/x"}) as req:
            response = self.client.post(reverse("billing-checkout"), {"plan": "yearly"}, format="json")
        self.assertEqual(response.json()["url"], "https://checkout.stripe.com/x")
        data = req.call_args[0][2]
        self.assertEqual(data["mode"], "subscription")
        self.assertEqual(data["line_items[0][price]"], "price_year")
        self.assertEqual(data["client_reference_id"], str(self.account.customer_id))
        self.assertEqual(data["customer_email"], "pia@example.com")
        self.assertIn("session_id={CHECKOUT_SESSION_ID}", data["success_url"])

    def test_rejects_unknown_plan_and_existing_subscription(self):
        self.client.force_authenticate(self.user)
        self.assertEqual(
            self.client.post(reverse("billing-checkout"), {"plan": "x"}, format="json").status_code, 400
        )
        self.account.premium_until = timezone.now() + timedelta(days=3)
        self.account.save()
        self.assertEqual(
            self.client.post(reverse("billing-checkout"), {"plan": "monthly"}, format="json").status_code,
            409,
        )

    def test_webhook_requires_valid_signature(self):
        event = {"id": "evt_1", "type": "customer.subscription.created", "livemode": False,
                 "data": {"object": stripe_subscription(self.account)}}
        self.assertEqual(self.signed_post(event, secret="whsec_wrong").status_code, 400)
        self.assertFalse(user_has_premium(self.user))

    def test_subscription_webhook_grants_premium(self):
        event = {"id": "evt_1", "type": "customer.subscription.created", "livemode": False,
                 "data": {"object": stripe_subscription(self.account)}}
        response = self.signed_post(event)
        self.assertEqual(response.json()["result"], "synced")
        self.account.refresh_from_db()
        self.assertEqual(self.account.store, "stripe")
        self.assertEqual(self.account.product_id, "monthly")
        self.assertEqual(self.account.stripe_customer_id, "cus_1")
        self.assertTrue(user_has_premium(self.user))
        self.assertEqual(self.signed_post(event).json()["result"], "duplicate")

    def test_live_event_with_test_key_is_ignored(self):
        event = {"id": "evt_2", "type": "customer.subscription.created", "livemode": True,
                 "data": {"object": stripe_subscription(self.account, livemode=True)}}
        self.assertEqual(self.signed_post(event).json()["result"], "mode_mismatch_ignored")
        self.assertFalse(user_has_premium(self.user))

    def test_deleted_subscription_removes_access(self):
        self.signed_post({"id": "evt_1", "type": "customer.subscription.created", "livemode": False,
                          "data": {"object": stripe_subscription(self.account)}})
        self.signed_post({"id": "evt_3", "type": "customer.subscription.deleted", "livemode": False,
                          "data": {"object": stripe_subscription(self.account, status="canceled")}})
        self.assertFalse(user_has_premium(self.user))

    def test_cancel_sets_cancel_at_period_end(self):
        from . import stripe_api

        self.signed_post({"id": "evt_1", "type": "customer.subscription.created", "livemode": False,
                          "data": {"object": stripe_subscription(self.account)}})
        self.client.force_authenticate(self.user)
        with patch.object(stripe_api, "_request", return_value={}) as req:
            response = self.client.post(
                reverse("billing-cancellation"), {"name": "Pia"}, format="json"
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(req.call_args[0][1], "subscriptions/sub_s1")
        self.assertEqual(req.call_args[0][2], {"cancel_at_period_end": "true"})
        self.assertEqual(CancellationRequest.objects.get().status, CancellationRequest.STATUS_CANCELLED)
        self.assertTrue(user_has_premium(self.user))

    def test_sync_after_redirect_checks_owner(self):
        from . import stripe_api

        self.client.force_authenticate(self.user)
        session = {"client_reference_id": "someone-else", "customer": "cus_x", "subscription": "sub_x"}
        with patch.object(stripe_api, "retrieve_checkout_session", return_value=session):
            response = self.client.post(reverse("billing-sync"), {"session_id": "cs_1"}, format="json")
        self.assertEqual(response.status_code, 503)
        self.assertFalse(user_has_premium(self.user))

        session["client_reference_id"] = str(self.account.customer_id)
        with patch.object(stripe_api, "retrieve_checkout_session", return_value=session), \
             patch.object(stripe_api, "retrieve_subscription", return_value=stripe_subscription(self.account, id="sub_x")):
            data = self.client.post(reverse("billing-sync"), {"session_id": "cs_1"}, format="json").json()
        self.assertTrue(data["premium"])

    def test_portal_link(self):
        from . import stripe_api

        self.account.store = "stripe"
        self.account.stripe_customer_id = "cus_1"
        self.account.save()
        self.client.force_authenticate(self.user)
        with patch.object(stripe_api, "_request", return_value={"url": "https://billing.stripe.com/p"}):
            data = self.client.post(reverse("billing-manage-url")).json()
        self.assertEqual(data["url"], "https://billing.stripe.com/p")
