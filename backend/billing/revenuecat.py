"""Kleiner Client für die RevenueCat REST API v2.

Es werden nur die drei Aufrufe benutzt, die bazkit braucht:
Abos eines Kunden lesen, ein Web-Abo kündigen und einen einmaligen Link zur
Abo-Verwaltung holen.
"""

from datetime import datetime, timezone as dt_timezone
from urllib.parse import quote

import requests
from django.conf import settings

API_BASE_URL = "https://api.revenuecat.com/v2"


class RevenueCatError(Exception):
    pass


class RevenueCatNotConfigured(RevenueCatError):
    pass


def api_configured():
    return bool(settings.REVENUECAT_SECRET_API_KEY and settings.REVENUECAT_PROJECT_ID)


def _project_url(path):
    if not api_configured():
        raise RevenueCatNotConfigured("RevenueCat API ist nicht eingerichtet.")
    project = quote(settings.REVENUECAT_PROJECT_ID, safe="")
    return f"{API_BASE_URL}/projects/{project}/{path.lstrip('/')}"


def _request(method, path, **kwargs):
    url = _project_url(path)
    try:
        response = requests.request(
            method,
            url,
            headers={
                "Authorization": f"Bearer {settings.REVENUECAT_SECRET_API_KEY}",
                "Accept": "application/json",
            },
            timeout=settings.REVENUECAT_API_TIMEOUT_SECONDS,
            **kwargs,
        )
    except requests.RequestException as exc:
        raise RevenueCatError(f"RevenueCat nicht erreichbar: {exc.__class__.__name__}") from exc

    if response.status_code == 404:
        return None
    if response.status_code >= 400:
        raise RevenueCatError(f"RevenueCat antwortete mit HTTP {response.status_code}")
    try:
        return response.json()
    except ValueError as exc:
        raise RevenueCatError("RevenueCat lieferte keine gültige Antwort") from exc


def list_customer_subscriptions(customer_id):
    """Alle Abos eines Kunden (mehrere Seiten werden zusammengefasst)."""
    customer = quote(str(customer_id), safe="")
    path = f"customers/{customer}/subscriptions"
    items = []
    params = {"limit": 50}
    for _page in range(10):
        data = _request("GET", path, params=params)
        if data is None:
            return items
        items.extend(data.get("items") or [])
        next_page = data.get("next_page")
        if not next_page:
            break
        params = {"limit": 50, "starting_after": items[-1].get("id")} if items else None
        if params is None:
            break
    return items


def cancel_subscription(subscription_id):
    subscription = quote(str(subscription_id), safe="")
    return _request("POST", f"subscriptions/{subscription}/actions/cancel")


def authenticated_management_url(subscription_id):
    subscription = quote(str(subscription_id), safe="")
    data = _request("GET", f"subscriptions/{subscription}/authenticated_management_url")
    if not data:
        return None
    return data.get("management_url")


def ms_to_datetime(value):
    if value in (None, ""):
        return None
    try:
        return datetime.fromtimestamp(int(value) / 1000, tz=dt_timezone.utc)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def subscription_entitlement_keys(subscription):
    entitlements = subscription.get("entitlements") or {}
    if isinstance(entitlements, dict):
        entitlements = entitlements.get("items") or []
    keys = set()
    for entitlement in entitlements:
        if isinstance(entitlement, dict):
            for field in ("lookup_key", "id"):
                if entitlement.get(field):
                    keys.add(str(entitlement[field]))
        elif entitlement:
            keys.add(str(entitlement))
    return keys
