"""Die Einkaufsliste eines Kontos ("Hauptliste").

Früher gab es eine eigene, nicht teilbare Einkaufsliste neben den gespeicherten
Listen. Jetzt ist die Einkaufsliste eine ganz normale Liste, die nur als
Hauptliste markiert ist. Dadurch lässt sie sich teilen wie jede andere Liste.
"""

from django.db import transaction

from .models import PrimaryList, SavedList, SavedListMembership

DEFAULT_TITLE = "Einkaufsliste"


def can_use_as_primary(saved_list, user):
    """Nur Listen, in denen man selbst etwas eintragen darf."""
    if saved_list.is_community_snapshot:
        return False
    if saved_list.user_id == user.id:
        return True
    return SavedListMembership.objects.filter(
        saved_list=saved_list, user=user, role=SavedListMembership.EDITOR,
    ).exists()


@transaction.atomic
def get_primary_list(user):
    """Gibt die Hauptliste zurück und legt sie bei Bedarf an.

    Ist die gewählte Liste nicht mehr nutzbar (gelöscht, verlassen, nur noch
    Leserecht), fällt das Konto auf seine eigene Einkaufsliste zurück.
    """
    choice = (
        PrimaryList.objects.select_for_update()
        .select_related("saved_list")
        .filter(user=user)
        .first()
    )
    if choice and can_use_as_primary(choice.saved_list, user):
        return choice.saved_list

    own = (
        SavedList.objects.filter(user=user, title=DEFAULT_TITLE, is_community_snapshot=False)
        .order_by("created_at")
        .first()
    ) or SavedList.objects.create(user=user, title=DEFAULT_TITLE)

    if choice:
        choice.saved_list = own
        choice.save(update_fields=["saved_list", "updated_at"])
    else:
        PrimaryList.objects.create(user=user, saved_list=own)
    return own


def primary_list_id(user):
    choice = PrimaryList.objects.filter(user=user).values_list("saved_list_id", flat=True).first()
    return choice


@transaction.atomic
def set_primary_list(user, saved_list):
    PrimaryList.objects.update_or_create(user=user, defaults={"saved_list": saved_list})
    return saved_list
