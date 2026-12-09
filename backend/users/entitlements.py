"""Zentrale Stelle für die Frage: Hat dieser Nutzer Premium?

Solange ``PREMIUM_ENFORCEMENT_ENABLED`` aus ist (Startphase), gilt jedes Konto
als Premium. Erst wenn der Schalter in der ``.env`` aktiviert wird, greifen die
Einschränkungen für Basis-Konten. So kann der Code live gehen, ohne dass sich
für die Nutzer vorher etwas ändert.
"""

from datetime import timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response


# Kalorien bleiben kostenlos sichtbar; diese Werte sind Premium.
PREMIUM_NUTRITION_FIELDS = ("protein", "carbohydrates", "fat", "fiber")

PREMIUM_REQUIRED_CODE = "premium_required"
PLANNER_TIME_ZONE = ZoneInfo("Europe/Berlin")


def premium_enforcement_enabled():
    return bool(settings.PREMIUM_ENFORCEMENT_ENABLED)


def user_has_premium(user):
    if not premium_enforcement_enabled():
        return True
    if user is None or not getattr(user, "is_authenticated", False):
        return False

    from .models import UserSettings

    user_settings, _created = UserSettings.objects.get_or_create(user=user)
    # premium_active ist die manuelle Freischaltung im Admin (z. B. für
    # Tester), das Abo kommt über RevenueCat.
    if user_settings.premium_active:
        return True

    from billing.models import BillingAccount

    account = BillingAccount.objects.filter(user=user).only("premium_until").first()
    if account and account.has_active_subscription():
        return True

    from billing.services import active_promo_until

    return active_promo_until(user) is not None


def request_has_premium(request):
    """Ergebnis pro Anfrage zwischenspeichern, damit Listen mit vielen
    Rezepten nicht für jedes Rezept die Datenbank fragen."""
    if request is None:
        return True
    cached = getattr(request, "_bazkit_has_premium", None)
    if cached is None:
        cached = user_has_premium(getattr(request, "user", None))
        request._bazkit_has_premium = cached
    return cached


def lock_premium_nutrition(data, request):
    """Entfernt die Premium-Nährwerte aus einer Serializer-Ausgabe.

    ``nutrition_locked`` sagt dem Frontend, dass hier ein Schloss statt
    eines fehlenden Werts angezeigt werden soll.
    """
    locked = not request_has_premium(request)
    if locked:
        for field in PREMIUM_NUTRITION_FIELDS:
            if field in data:
                data[field] = None
    data["nutrition_locked"] = locked
    return data


def premium_required_response(feature, message):
    return Response(
        {
            "detail": message,
            "code": PREMIUM_REQUIRED_CODE,
            "feature": feature,
        },
        status=status.HTTP_403_FORBIDDEN,
    )


def current_week_bounds(today=None):
    # Der Server rechnet in UTC. Die Woche soll aber für deutsche Nutzer um
    # Mitternacht wechseln, nicht erst um 1 bzw. 2 Uhr.
    today = today or timezone.localdate(timezone=PLANNER_TIME_ZONE)
    start = today - timedelta(days=today.weekday())
    return start, start + timedelta(days=6)


def within_free_planner_window(start, end, today=None):
    """Basis-Konten planen nur die aktuelle Woche (Montag bis Sonntag)."""
    week_start, week_end = current_week_bounds(today)
    return week_start <= start and end <= week_end
