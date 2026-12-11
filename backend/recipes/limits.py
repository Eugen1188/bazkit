"""Schutz vor Missbrauch: Obergrenzen für Rezepte und Bilder pro Konto.

Bilder liegen im Cloudflare-R2-Speicher und kosten pro Gigabyte. Damit ein
einzelnes Konto nicht Tausende Bilder hochladen kann, gibt es

* eine Obergrenze für eigene Rezepte und für Rezepte mit Bild (Basis/Premium),
* Tageslimits für neue Rezepte und Bild-Uploads (siehe ``throttles.py``).

Die Grenzen sind großzügig für normale Nutzung und lassen sich über die
``.env`` anpassen.
"""

from django.conf import settings
from rest_framework import status
from rest_framework.response import Response

from users.entitlements import user_has_premium


LIMIT_REACHED_CODE = "limit_reached"


def _limits_for(user):
    if user_has_premium(user):
        return settings.RECIPE_LIMIT_PREMIUM, settings.RECIPE_IMAGE_LIMIT_PREMIUM
    return settings.RECIPE_LIMIT_BASIC, settings.RECIPE_IMAGE_LIMIT_BASIC


def own_recipes(user):
    from .models import Recipe

    return Recipe.objects.filter(user=user, is_community_snapshot=False)


def recipe_limit_reached(user):
    recipe_limit, _image_limit = _limits_for(user)
    return own_recipes(user).count() >= recipe_limit


def image_limit_reached(user, replacing=False):
    """``replacing``: Das Rezept hat schon ein Bild, das ersetzt wird."""
    if replacing:
        return False
    _recipe_limit, image_limit = _limits_for(user)
    return own_recipes(user).exclude(image_key="").count() >= image_limit


def limit_response(message):
    return Response(
        {"detail": message, "code": LIMIT_REACHED_CODE},
        status=status.HTTP_403_FORBIDDEN,
    )


RECIPE_LIMIT_MESSAGE = (
    "Du hast die maximale Anzahl an Rezepten erreicht. Lösche ältere Rezepte, "
    "um neue anzulegen."
)
IMAGE_LIMIT_MESSAGE = (
    "Du hast die maximale Anzahl an Rezeptbildern erreicht. Entferne Bilder "
    "von älteren Rezepten, um neue hochzuladen."
)
