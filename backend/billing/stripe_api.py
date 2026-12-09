"""Kleiner Stripe-Client ohne zusätzliche Bibliothek.

bazkit öffnet für Web-Käufe den Stripe-Checkout direkt. Nur so stehen auch
PayPal und weitere Zahlarten zur Verfügung, die das Bezahlfenster von
RevenueCat nicht anbietet.
"""

import hashlib
import hmac
import time
from datetime import datetime, timezone as dt_timezone

import requests
from django.conf import settings

API_BASE_URL = "https://api.stripe.com/v1"
SIGNATURE_TOLERANCE_SECONDS = 300


class StripeError(Exception):
    pass


def configured():
    return bool(
        settings.STRIPE_SECRET_KEY
        and settings.STRIPE_PRICE_MONTHLY
        and settings.STRIPE_PRICE_YEARLY
    )


def live_mode():
    """Mit einem Test-Schlüssel (sk_test_/rk_test_) läuft alles im Testmodus."""
    return "_live_" in settings.STRIPE_SECRET_KEY


def price_for_plan(plan):
    return {
        "monthly": settings.STRIPE_PRICE_MONTHLY,
        "yearly": settings.STRIPE_PRICE_YEARLY,
    }.get(plan)


def plan_for_price(price_id):
    if price_id and price_id == settings.STRIPE_PRICE_MONTHLY:
        return "monthly"
    if price_id and price_id == settings.STRIPE_PRICE_YEARLY:
        return "yearly"
    return ""


def _request(method, path, data=None):
    if not settings.STRIPE_SECRET_KEY:
        raise StripeError("Stripe ist nicht eingerichtet.")
    try:
        response = requests.request(
            method,
            f"{API_BASE_URL}/{path.lstrip('/')}",
            auth=(settings.STRIPE_SECRET_KEY, ""),
            data=data,
            timeout=settings.STRIPE_API_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        raise StripeError(f"Stripe nicht erreichbar: {exc.__class__.__name__}") from exc
    try:
        payload = response.json()
    except ValueError as exc:
        raise StripeError("Stripe lieferte keine gültige Antwort") from exc
    if response.status_code >= 400:
        message = (payload.get("error") or {}).get("message") or f"HTTP {response.status_code}"
        raise StripeError(f"Stripe: {message}")
    return payload


def create_checkout_session(*, plan, customer_ref, email, customer_id=""):
    price = price_for_plan(plan)
    if not price:
        raise StripeError("Unbekanntes Abo.")
    base = settings.FRONTEND_URL.rstrip("/")
    data = {
        "mode": "subscription",
        "line_items[0][price]": price,
        "line_items[0][quantity]": "1",
        "client_reference_id": customer_ref,
        "metadata[bazkit_customer]": customer_ref,
        "subscription_data[metadata][bazkit_customer]": customer_ref,
        "success_url": f"{base}/main/premium?checkout=success&session_id={{CHECKOUT_SESSION_ID}}",
        "cancel_url": f"{base}/main/premium?checkout=cancelled",
        "locale": "de",
        "billing_address_collection": "auto",
        "custom_text[submit][message]": (
            "Mit dem Klick schließt du ein kostenpflichtiges Abo für bazkit Premium ab. "
            "Gemäß § 19 UStG wird keine Umsatzsteuer berechnet."
        ),
    }
    if customer_id:
        data["customer"] = customer_id
    elif email:
        data["customer_email"] = email
    return _request("POST", "checkout/sessions", data)


def retrieve_checkout_session(session_id):
    return _request("GET", f"checkout/sessions/{session_id}")


def retrieve_subscription(subscription_id):
    return _request("GET", f"subscriptions/{subscription_id}")


def list_customer_subscriptions(customer_id):
    data = _request("GET", f"subscriptions?customer={customer_id}&status=all&limit=20")
    return data.get("data") or []


def cancel_at_period_end(subscription_id):
    return _request(
        "POST", f"subscriptions/{subscription_id}", {"cancel_at_period_end": "true"}
    )


def create_portal_session(customer_id):
    base = settings.FRONTEND_URL.rstrip("/")
    data = _request(
        "POST",
        "billing_portal/sessions",
        {"customer": customer_id, "return_url": f"{base}/main/premium", "locale": "de"},
    )
    return data.get("url")


def verify_webhook(payload: bytes, signature_header: str, secret: str, now=None):
    """Prüft die Stripe-Signatur (HMAC-SHA256 über "<zeitstempel>.<inhalt>")."""
    if not secret or not signature_header:
        return False
    parts = {}
    for item in signature_header.split(","):
        key, _, value = item.strip().partition("=")
        parts.setdefault(key, []).append(value)
    try:
        timestamp = int((parts.get("t") or ["0"])[0])
    except ValueError:
        return False
    if abs((now or time.time()) - timestamp) > SIGNATURE_TOLERANCE_SECONDS:
        return False
    signed = f"{timestamp}.".encode() + payload
    expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, candidate) for candidate in parts.get("v1", []))


def timestamp_to_datetime(value):
    if not value:
        return None
    try:
        return datetime.fromtimestamp(int(value), tz=dt_timezone.utc)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def subscription_period_end(subscription):
    """Seit neueren API-Versionen steht das Periodenende an den Positionen."""
    value = subscription.get("current_period_end")
    if not value:
        items = ((subscription.get("items") or {}).get("data")) or []
        ends = [item.get("current_period_end") for item in items if item.get("current_period_end")]
        value = max(ends) if ends else None
    return timestamp_to_datetime(value)


def subscription_price_id(subscription):
    items = ((subscription.get("items") or {}).get("data")) or []
    if not items:
        return ""
    return ((items[0].get("price") or {}).get("id")) or ""
