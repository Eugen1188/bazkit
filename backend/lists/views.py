import logging
from decimal import Decimal
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core import signing
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from rest_framework import status

from rest_framework.permissions import (
    AllowAny,
    IsAuthenticated
)

from rest_framework.response import Response

from rest_framework.views import APIView


from recipes.models import Recipe
from products.pricing import scaled_price


from .models import (
    SavedList,
    SavedListInvitation,
    SavedListItem,
    SavedListMembership,
)


from .serializers import (
    SavedListSerializer,
    SavedListSummarySerializer,
    SavedListDetailSerializer,
    SavedListItemSerializer,
    SavedListInvitationSerializer,
    PrimaryListSerializer,
    PrimaryListItemSerializer,
)
from .serializers import access_role, display_name
from users.storage import get_avatar_url
from .consumers import REALTIME_TICKET_SALT
from .realtime import broadcast_saved_list_change
from .notifications import schedule_saved_list_notification
from .primary import can_use_as_primary, get_primary_list, primary_list_id, set_primary_list


logger = logging.getLogger(__name__)
User = get_user_model()


PRICE_SNAPSHOT_FIELDS = (
    "estimated_price", "price_source", "price_currency", "price_date",
    "price_store", "price_sample_count", "price_min", "price_max",
    "package_price", "package_quantity", "package_unit",
)


# ==========================================
# SAVED LISTS
# ==========================================


def accessible_saved_lists(user):
    return (
        SavedList.objects
        .filter(
            Q(user=user) | Q(memberships__user=user),
            is_community_snapshot=False,
        )
        .distinct()
    )


def can_edit_saved_list(saved_list, user):
    return access_role(saved_list, user) in {"owner", "editor"}


def touch_saved_list(saved_list_id, actor=None, action="updated", notify=False):
    SavedList.objects.filter(pk=saved_list_id).update(updated_at=timezone.now())
    broadcast_saved_list_change(saved_list_id, action=action, actor=actor)
    if notify:
        schedule_saved_list_notification(saved_list_id, actor, action)


class SavedListRealtimeTicketAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, list_id):
        if not accessible_saved_lists(request.user).filter(id=list_id).exists():
            return Response(
                {"detail": "Liste nicht gefunden."},
                status=status.HTTP_404_NOT_FOUND,
            )
        ticket = signing.dumps(
            {"user_id": request.user.id},
            salt=REALTIME_TICKET_SALT,
            compress=True,
        )
        return Response({"ticket": ticket, "expires_in": 60})


def saved_list_queryset(user):
    return (
        accessible_saved_lists(user)
        .select_related("user")
        .prefetch_related(
            "memberships__user",
            "items__product",
            "items__created_by",
            "items__checked_by",
        )
    )


class SavedListListCreateAPIView(
    APIView
):
    permission_classes = [
        IsAuthenticated
    ]

    def get(
        self,
        request
    ):
        saved_lists = (
            accessible_saved_lists(request.user)
            .select_related("user")
            .prefetch_related("memberships__user")
            .annotate(
                item_count=Count("items", distinct=True),
                checked_count=Count(
                    "items",
                    filter=Q(items__is_checked=True),
                    distinct=True,
                ),
            )
            .order_by(
                "-updated_at"
            )
        )

        primary_id = get_primary_list(request.user).id
        saved_lists = sorted(saved_lists, key=lambda entry: entry.id != primary_id)
        serializer = SavedListSummarySerializer(
            saved_lists,
            many=True,
            context={"request": request, "primary_list_id": primary_id},
        )

        return Response(
            serializer.data
        )


    def post(
        self,
        request
    ):
        serializer = SavedListSerializer(
            data=request.data,
            context={
                "request": request
            }
        )

        serializer.is_valid(
            raise_exception=True
        )

        saved_list = serializer.save()

        return Response(
            SavedListSerializer(
                saved_list,
                context={"request": request},
            ).data,
            status=status.HTTP_201_CREATED
        )


class SavedListDetailAPIView(
    APIView
):
    permission_classes = [
        IsAuthenticated
    ]


    def get_object(
        self,
        request,
        pk
    ):
        return saved_list_queryset(request.user).filter(id=pk).first()


    def get(
        self,
        request,
        pk
    ):
        saved_list = self.get_object(
            request,
            pk
        )

        if not saved_list:
            return Response(
                {
                    "detail":
                        "Liste nicht gefunden."
                },
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = (
            SavedListDetailSerializer(
                saved_list,
                context={"request": request, "primary_list_id": primary_list_id(request.user)},
            )
        )

        return Response(
            serializer.data
        )


    def put(
        self,
        request,
        pk
    ):
        saved_list = self.get_object(
            request,
            pk
        )

        if not saved_list:
            return Response(
                {
                    "detail":
                        "Liste nicht gefunden."
                },
                status=status.HTTP_404_NOT_FOUND
            )

        if not can_edit_saved_list(saved_list, request.user):
            return Response(
                {"detail": "Du darfst diese Liste nur ansehen."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = SavedListSerializer(
            saved_list,
            data=request.data,
            context={
                "request": request
            }
        )

        serializer.is_valid(
            raise_exception=True
        )

        updated_list = (
            serializer.save()
        )

        touch_saved_list(pk, request.user, "list.updated", notify=True)

        updated_list = saved_list_queryset(request.user).get(pk=updated_list.pk)

        return Response(
            SavedListSerializer(
                updated_list,
                context={"request": request},
            ).data,
            status=status.HTTP_200_OK
        )


    def delete(
        self,
        request,
        pk
    ):
        saved_list = self.get_object(
            request,
            pk
        )

        if not saved_list:
            return Response(
                {
                    "detail":
                        "Liste nicht gefunden."
                },
                status=status.HTTP_404_NOT_FOUND
            )

        if saved_list.user_id != request.user.id:
            return Response(
                {"detail": "Nur der Eigentümer kann die Liste löschen."},
                status=status.HTTP_403_FORBIDDEN,
            )

        broadcast_saved_list_change(pk, action="list.deleted", actor=request.user)
        saved_list.delete()

        return Response(
            status=status.HTTP_204_NO_CONTENT
        )


class SavedListItemDetailAPIView(
    APIView
):
    permission_classes = [
        IsAuthenticated
    ]


    def get_object(
        self,
        request,
        list_id,
        item_id
    ):
        saved_list = saved_list_queryset(request.user).filter(id=list_id).first()
        if not saved_list:
            return None
        return (
            SavedListItem.objects
            .select_related("saved_list", "product", "created_by", "checked_by")
            .filter(id=item_id, saved_list=saved_list)
            .first()
        )


    def put(
        self,
        request,
        list_id,
        item_id
    ):
        item = self.get_object(
            request,
            list_id,
            item_id
        )

        if not item:
            return Response(
                {
                    "detail":
                        "Produkt nicht gefunden."
                },
                status=status.HTTP_404_NOT_FOUND
            )

        if not can_edit_saved_list(item.saved_list, request.user):
            return Response(
                {"detail": "Du darfst diese Liste nur ansehen."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = (
            SavedListItemSerializer(
                item,
                data=request.data,
                partial=True
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        serializer.save()

        touch_saved_list(list_id, request.user, "item.updated", notify=True)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK
        )


    def delete(
        self,
        request,
        list_id,
        item_id
    ):
        item = self.get_object(
            request,
            list_id,
            item_id
        )

        if not item:
            return Response(
                {
                    "detail":
                        "Produkt nicht gefunden."
                },
                status=status.HTTP_404_NOT_FOUND
            )

        if not can_edit_saved_list(item.saved_list, request.user):
            return Response(
                {"detail": "Du darfst diese Liste nur ansehen."},
                status=status.HTTP_403_FORBIDDEN,
            )

        item.delete()

        touch_saved_list(list_id, request.user, "item.deleted", notify=True)

        return Response(
            status=status.HTTP_204_NO_CONTENT
        )


class SavedListItemToggleAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def patch(self, request, list_id, item_id):
        saved_list = saved_list_queryset(request.user).filter(id=list_id).first()
        if not saved_list:
            return Response(
                {"detail": "Liste nicht gefunden."},
                status=status.HTTP_404_NOT_FOUND,
            )
        if not can_edit_saved_list(saved_list, request.user):
            return Response(
                {"detail": "Du darfst diese Liste nur ansehen."},
                status=status.HTTP_403_FORBIDDEN,
            )

        item = (
            SavedListItem.objects.select_for_update()
            .filter(id=item_id, saved_list=saved_list)
            .first()
        )
        if not item:
            return Response(
                {"detail": "Produkt nicht gefunden."},
                status=status.HTTP_404_NOT_FOUND,
            )

        requested_state = request.data.get("is_checked", not item.is_checked)
        if not isinstance(requested_state, bool):
            return Response(
                {"is_checked": ["Der Wert muss wahr oder falsch sein."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        item.is_checked = requested_state
        item.checked_by = request.user if requested_state else None
        item.checked_at = timezone.now() if requested_state else None
        item.save(update_fields=["is_checked", "checked_by", "checked_at", "updated_at"])
        touch_saved_list(saved_list.id, request.user, "item.checked", notify=True)
        return Response(SavedListItemSerializer(item).data)


def collaboration_member(
    user,
    role,
    membership_id=None,
    joined_at=None,
    is_owner=False,
    include_email=True,
):
    return {
        "id": membership_id,
        "user_id": user.id,
        "display_name": display_name(user),
        "email": user.email if include_email else "",
        "avatar_url": get_avatar_url(user.avatar_key),
        "role": role,
        "is_owner": is_owner,
        "joined_at": joined_at,
    }


class SavedListCollaborationAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get_list(self, request, list_id):
        return saved_list_queryset(request.user).filter(id=list_id).first()

    def get(self, request, list_id):
        saved_list = self.get_list(request, list_id)
        if not saved_list:
            return Response(
                {"detail": "Liste nicht gefunden."},
                status=status.HTTP_404_NOT_FOUND,
            )

        members = [
            collaboration_member(
                saved_list.user,
                "owner",
                joined_at=saved_list.created_at,
                is_owner=True,
                include_email=saved_list.user_id == request.user.id,
            )
        ]
        members.extend(
            collaboration_member(
                membership.user,
                membership.role,
                membership_id=membership.id,
                joined_at=membership.joined_at,
                include_email=saved_list.user_id == request.user.id,
            )
            for membership in saved_list.memberships.all()
        )

        invitations = []
        if saved_list.user_id == request.user.id:
            pending = saved_list.invitations.filter(
                accepted_at__isnull=True,
                revoked_at__isnull=True,
                expires_at__gt=timezone.now(),
            ).order_by("-created_at")
            invitations = SavedListInvitationSerializer(
                pending,
                many=True,
                context={"frontend_url": settings.FRONTEND_URL},
            ).data

        addable_friends = []
        if saved_list.user_id == request.user.id:
            from friends.models import Friendship

            member_ids = {member["user_id"] for member in members}
            addable_friends = [
                {
                    "user_id": friend.id,
                    "display_name": display_name(friend),
                    "avatar_url": get_avatar_url(friend.avatar_key),
                }
                for friend in Friendship.friends_of(request.user).order_by("first_name", "username")
                if friend.id not in member_ids
            ]

        return Response({
            "members": members,
            "invitations": invitations,
            "can_manage": saved_list.user_id == request.user.id,
            "friends": addable_friends,
        })

    def post(self, request, list_id):
        saved_list = self.get_list(request, list_id)
        if not saved_list:
            return Response(
                {"detail": "Liste nicht gefunden."},
                status=status.HTTP_404_NOT_FOUND,
            )
        if saved_list.user_id != request.user.id:
            return Response(
                {"detail": "Nur der Eigentümer kann Personen einladen."},
                status=status.HTTP_403_FORBIDDEN,
            )

        recently_created = SavedListInvitation.objects.filter(
            invited_by=request.user,
            created_at__gte=timezone.now() - timedelta(minutes=10),
        ).count()
        if recently_created >= 10:
            return Response(
                {"detail": "Du hast gerade viele Einladungen erstellt. Bitte warte einige Minuten."},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        email = str(request.data.get("email", "")).strip().lower()
        role = str(request.data.get("role", SavedListMembership.EDITOR)).strip()
        if role not in {SavedListMembership.EDITOR, SavedListMembership.VIEWER}:
            return Response(
                {"role": ["Bitte wähle eine gültige Berechtigung."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        friend_id = request.data.get("user_id")
        if friend_id not in (None, ""):
            return self.add_friend(request, saved_list, friend_id, role)
        if email:
            try:
                validate_email(email)
            except ValidationError:
                return Response(
                    {"email": ["Bitte gib eine gültige E-Mail-Adresse ein."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if email.casefold() == request.user.email.casefold():
                return Response(
                    {"email": ["Du bist bereits Eigentümer dieser Liste."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            invited_user = User.objects.filter(email__iexact=email).first()
            if invited_user and saved_list.memberships.filter(user=invited_user).exists():
                return Response(
                    {"email": ["Diese Person arbeitet bereits an der Liste mit."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            saved_list.invitations.filter(
                email__iexact=email,
                accepted_at__isnull=True,
                revoked_at__isnull=True,
            ).update(revoked_at=timezone.now())

        active_invitation_count = saved_list.invitations.filter(
            accepted_at__isnull=True,
            revoked_at__isnull=True,
            expires_at__gt=timezone.now(),
        ).count()
        if saved_list.memberships.count() + active_invitation_count >= 25:
            return Response(
                {"detail": "Eine Liste kann mit höchstens 25 weiteren Personen geteilt werden."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        invitation = SavedListInvitation.objects.create(
            saved_list=saved_list,
            invited_by=request.user,
            email=email,
            role=role,
        )
        invite_url = f"{settings.FRONTEND_URL.rstrip('/')}/invite/{invitation.token}"
        email_sent = False
        if email:
            try:
                permission = "bearbeiten und Produkte abhaken" if role == "editor" else "ansehen"
                send_mail(
                    f"Einladung zur bazkit-Liste „{saved_list.title}“",
                    (
                        f"{display_name(request.user)} hat dich zur Einkaufsliste „{saved_list.title}“ eingeladen.\n\n"
                        f"Du darfst die Liste {permission}.\n\n"
                        f"Einladung annehmen: {invite_url}\n\n"
                        "Der Link ist sieben Tage gültig."
                    ),
                    None,
                    [email],
                    fail_silently=False,
                )
                email_sent = True
            except Exception:
                logger.exception(
                    "Saved list invitation email could not be sent",
                    extra={"monitoring_source": "email"},
                )

        payload = SavedListInvitationSerializer(
            invitation,
            context={"frontend_url": settings.FRONTEND_URL},
        ).data
        payload["email_sent"] = email_sent
        touch_saved_list(saved_list.id, request.user, "invitation.created")
        return Response(payload, status=status.HTTP_201_CREATED)


    def add_friend(self, request, saved_list, friend_id, role):
        """Freunde ohne Einladungslink direkt zur Liste hinzufügen."""
        from friends.models import Friendship

        try:
            friend = User.objects.filter(pk=int(friend_id), is_active=True).first()
        except (TypeError, ValueError):
            friend = None
        if friend is None or not Friendship.are_friends(request.user, friend):
            return Response(
                {"detail": "Nur bestätigte Freunde können direkt hinzugefügt werden."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if saved_list.memberships.count() >= 25:
            return Response(
                {"detail": "Eine Liste kann mit höchstens 25 weiteren Personen geteilt werden."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        membership, created = SavedListMembership.objects.get_or_create(
            saved_list=saved_list,
            user=friend,
            defaults={"role": role},
        )
        if not created and membership.role != role:
            membership.role = role
            membership.save(update_fields=["role"])
        if created:
            try:
                list_url = f"{settings.FRONTEND_URL.rstrip('/')}/main/saved-list/{saved_list.id}"
                send_mail(
                    f"Du wurdest zur bazkit-Liste „{saved_list.title}“ hinzugefügt",
                    (
                        f"{display_name(request.user)} hat dich zur Einkaufsliste "
                        f"„{saved_list.title}“ hinzugefügt.\n\nZur Liste: {list_url}"
                    ),
                    None,
                    [friend.email],
                    fail_silently=True,
                )
            except Exception:
                logger.exception("Friend added email could not be sent", extra={"monitoring_source": "email"})
        touch_saved_list(saved_list.id, request.user, "member.added")
        return Response(
            collaboration_member(
                friend, membership.role, membership_id=membership.id, joined_at=membership.joined_at,
            ),
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class SavedListInvitationManageAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get_invitation(self, request, list_id, invitation_id):
        return SavedListInvitation.objects.filter(
            id=invitation_id,
            saved_list_id=list_id,
            saved_list__user=request.user,
        ).first()

    def patch(self, request, list_id, invitation_id):
        invitation = self.get_invitation(request, list_id, invitation_id)
        if not invitation:
            return Response({"detail": "Einladung nicht gefunden."}, status=404)
        if invitation.status != "pending":
            return Response({"detail": "Diese Einladung ist nicht mehr aktiv."}, status=409)
        role = str(request.data.get("role", ""))
        if role not in {SavedListMembership.EDITOR, SavedListMembership.VIEWER}:
            return Response({"role": ["Ungültige Berechtigung."]}, status=400)
        invitation.role = role
        invitation.save(update_fields=["role"])
        return Response(SavedListInvitationSerializer(
            invitation,
            context={"frontend_url": settings.FRONTEND_URL},
        ).data)

    def delete(self, request, list_id, invitation_id):
        invitation = self.get_invitation(request, list_id, invitation_id)
        if not invitation:
            return Response({"detail": "Einladung nicht gefunden."}, status=404)
        invitation.revoked_at = timezone.now()
        invitation.save(update_fields=["revoked_at"])
        touch_saved_list(list_id, request.user, "invitation.revoked")
        return Response(status=status.HTTP_204_NO_CONTENT)


class SavedListMemberAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get_membership(self, request, list_id, membership_id):
        return SavedListMembership.objects.select_related("saved_list", "user").filter(
            id=membership_id,
            saved_list_id=list_id,
            saved_list__user=request.user,
        ).first()

    def patch(self, request, list_id, membership_id):
        membership = self.get_membership(request, list_id, membership_id)
        if not membership:
            return Response({"detail": "Mitglied nicht gefunden."}, status=404)
        role = str(request.data.get("role", ""))
        if role not in {SavedListMembership.EDITOR, SavedListMembership.VIEWER}:
            return Response({"role": ["Ungültige Berechtigung."]}, status=400)
        membership.role = role
        membership.save(update_fields=["role"])
        touch_saved_list(list_id, request.user, "member.updated")
        return Response(collaboration_member(
            membership.user,
            membership.role,
            membership_id=membership.id,
            joined_at=membership.joined_at,
        ))

    def delete(self, request, list_id, membership_id):
        membership = self.get_membership(request, list_id, membership_id)
        if not membership:
            return Response({"detail": "Mitglied nicht gefunden."}, status=404)
        membership.delete()
        touch_saved_list(list_id, request.user, "member.removed")
        return Response(status=status.HTTP_204_NO_CONTENT)


class SavedListLeaveAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, list_id):
        membership = SavedListMembership.objects.filter(
            saved_list_id=list_id,
            user=request.user,
        ).first()
        if not membership:
            return Response(
                {"detail": "Du bist kein Mitglied dieser Liste."},
                status=status.HTTP_404_NOT_FOUND,
            )
        membership.delete()
        touch_saved_list(list_id, request.user, "member.left")
        return Response(status=status.HTTP_204_NO_CONTENT)


def masked_email(email):
    if not email or "@" not in email:
        return ""
    local, domain = email.split("@", 1)
    visible = local[:2]
    return f"{visible}{'*' * max(2, len(local) - len(visible))}@{domain}"


class SavedListInvitationAPIView(APIView):
    permission_classes = [AllowAny]

    def get_permissions(self):
        return [IsAuthenticated()] if self.request.method == "POST" else [AllowAny()]

    def get_invitation(self, token):
        return (
            SavedListInvitation.objects
            .select_related("saved_list", "invited_by")
            .filter(token=token)
            .first()
        )

    def get(self, request, token):
        invitation = self.get_invitation(token)
        if not invitation:
            return Response({"detail": "Einladung nicht gefunden.", "status": "invalid"}, status=404)
        can_open = False
        if getattr(request.user, "is_authenticated", False):
            can_open = accessible_saved_lists(request.user).filter(
                id=invitation.saved_list_id,
            ).exists()
        return Response({
            "status": invitation.status,
            "list_id": invitation.saved_list_id,
            "list_title": invitation.saved_list.title,
            "inviter_name": display_name(invitation.invited_by),
            "role": invitation.role,
            "expires_at": invitation.expires_at,
            "email_required": bool(invitation.email),
            "invited_email": masked_email(invitation.email),
            "can_open": can_open,
        })

    @transaction.atomic
    def post(self, request, token):
        invitation = (
            SavedListInvitation.objects.select_for_update()
            .select_related("saved_list", "invited_by")
            .filter(token=token)
            .first()
        )
        if not invitation:
            return Response({"detail": "Einladung nicht gefunden."}, status=404)
        if invitation.status != "pending":
            return Response(
                {"detail": "Diese Einladung ist abgelaufen oder nicht mehr gültig."},
                status=status.HTTP_409_CONFLICT,
            )
        if invitation.email and invitation.email.casefold() != request.user.email.casefold():
            return Response(
                {"detail": "Diese Einladung wurde an eine andere E-Mail-Adresse gesendet."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if invitation.saved_list.user_id == request.user.id:
            return Response(
                {"detail": "Du bist bereits Eigentümer dieser Liste."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        existing_membership = SavedListMembership.objects.filter(
            saved_list=invitation.saved_list,
            user=request.user,
        ).first()
        if existing_membership is None and invitation.saved_list.memberships.count() >= 25:
            return Response(
                {"detail": "Diese Liste hat bereits die maximale Anzahl an Mitgliedern."},
                status=status.HTTP_409_CONFLICT,
            )

        membership, created = SavedListMembership.objects.get_or_create(
            saved_list=invitation.saved_list,
            user=request.user,
            defaults={"role": invitation.role},
        )
        if not created and membership.role != invitation.role:
            membership.role = invitation.role
            membership.save(update_fields=["role"])
        invitation.accepted_at = timezone.now()
        invitation.save(update_fields=["accepted_at"])
        touch_saved_list(invitation.saved_list_id, request.user, "member.joined")
        return Response({
            "message": "Du arbeitest jetzt an dieser Liste mit.",
            "list_id": invitation.saved_list_id,
            "role": membership.role,
        })


# ==========================================
# SHOPPING LIST
# ==========================================


def primary_list_response(request, saved_list, status_code=status.HTTP_200_OK):
    """Eine Liste im Format der Einkaufsansicht (Kategorien, Preise, Mitglieder)."""
    saved_list = (
        SavedList.objects
        .select_related("user")
        .prefetch_related("memberships", "items__product", "items__created_by", "items__checked_by")
        .get(pk=saved_list.pk)
    )
    context = {"request": request, "primary_list_id": primary_list_id(request.user)}
    return Response(PrimaryListSerializer(saved_list, context=context).data, status=status_code)


def resolve_list(request, list_id, write=False):
    """Ohne list_id: die Einkaufsliste des Kontos. Mit list_id: diese Liste,
    sofern man Zugriff hat (und zum Ändern Bearbeitungsrechte).

    Gibt (liste, fehlerantwort) zurück – genau eins von beiden ist gesetzt.
    """
    if list_id is None:
        return get_primary_list(request.user), None
    saved_list = accessible_saved_lists(request.user).filter(id=list_id).first()
    if saved_list is None:
        return None, Response({"detail": "Liste nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)
    if write and not can_edit_saved_list(saved_list, request.user):
        return None, Response(
            {"detail": "Du kannst diese Liste nur ansehen."},
            status=status.HTTP_403_FORBIDDEN,
        )
    return saved_list, None


def recipe_items(recipe, target_list, user, included_pantry_ids=None, factor=None):
    """Listeneinträge für alle Zutaten eines Rezepts (noch nicht gespeichert)."""
    items = []
    for ingredient in recipe.ingredients.all():
        if (
            included_pantry_ids is not None
            and ingredient.product is not None
            and ingredient.product.is_common_pantry
            and ingredient.product_id not in included_pantry_ids
        ):
            continue

        quantity = ingredient.quantity
        if factor is not None and quantity is not None:
            quantity = (quantity * factor).quantize(Decimal("0.01"))

        price_data = {field: getattr(ingredient, field) for field in PRICE_SNAPSHOT_FIELDS}
        if ingredient.package_price is not None:
            price_data["estimated_price"] = scaled_price(
                ingredient.package_price,
                ingredient.package_quantity,
                ingredient.package_unit,
                quantity,
                ingredient.unit,
                mode="purchase",
            )
            price_data["price_min"] = None
            price_data["price_max"] = None

        items.append(SavedListItem(
            saved_list=target_list,
            product=ingredient.product,
            name=ingredient.name,
            quantity=quantity,
            unit=ingredient.unit,
            note=ingredient.note,
            is_checked=False,
            created_by=user,
            **price_data,
        ))
    return items


def visible_recipe(user, recipe_id):
    """Eigene Rezepte und in der Community veröffentlichte Rezepte."""
    return (
        Recipe.objects.filter(id=recipe_id)
        .filter(Q(user=user) | Q(community_posts__isnull=False))
        .distinct()
        .prefetch_related("ingredients__product")
        .first()
    )


class ShoppingListAPIView(APIView):
    """Die Einkaufsliste ("Einkauf") = die Hauptliste des Kontos."""

    permission_classes = [IsAuthenticated]

    def get(self, request, list_id=None):
        saved_list, error = resolve_list(request, list_id)
        return error or primary_list_response(request, saved_list)

    @transaction.atomic
    def delete(self, request, list_id=None):
        saved_list, error = resolve_list(request, list_id, write=True)
        if error:
            return error
        saved_list.items.all().delete()
        touch_saved_list(saved_list.id, request.user, "items.cleared")
        return primary_list_response(request, saved_list)


class PrimaryListChoiceAPIView(APIView):
    """Welche Liste ist meine Einkaufsliste? Ändern geht nur mit Bearbeitungsrecht."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        saved_list = get_primary_list(request.user)
        return Response({"list_id": saved_list.id, "title": saved_list.title})

    def put(self, request):
        try:
            list_id = int(request.data.get("list_id"))
        except (TypeError, ValueError):
            return Response({"list_id": ["Bitte eine Liste auswählen."]}, status=status.HTTP_400_BAD_REQUEST)
        saved_list = accessible_saved_lists(request.user).filter(id=list_id).first()
        if saved_list is None:
            return Response({"detail": "Liste nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)
        if not can_use_as_primary(saved_list, request.user):
            return Response(
                {"detail": "Als Einkaufsliste geht nur eine Liste, in der du mitbearbeiten darfst."},
                status=status.HTTP_403_FORBIDDEN,
            )
        set_primary_list(request.user, saved_list)
        return Response({"list_id": saved_list.id, "title": saved_list.title})


class ShoppingListItemCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, list_id=None):
        saved_list, error = resolve_list(request, list_id, write=True)
        if error:
            return error
        serializer = PrimaryListItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = serializer.save(saved_list=saved_list, created_by=request.user)
        touch_saved_list(saved_list.id, request.user, "item.created", notify=True)
        return Response(PrimaryListItemSerializer(item).data, status=status.HTTP_201_CREATED)


class ShoppingListItemDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, request, item_id, list_id=None):
        saved_list, error = resolve_list(request, list_id, write=True)
        if error:
            return None, error
        return SavedListItem.objects.filter(id=item_id, saved_list=saved_list).first(), None

    def patch(self, request, item_id, list_id=None):
        item, error = self.get_object(request, item_id, list_id)
        if error:
            return error
        if not item:
            return Response({"detail": "Produkt nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)
        serializer = PrimaryListItemSerializer(item, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        extra = {}
        if "is_checked" in serializer.validated_data:
            checked = serializer.validated_data["is_checked"]
            extra = {
                "checked_by": request.user if checked else None,
                "checked_at": timezone.now() if checked else None,
            }
        serializer.save(**extra)
        action = "item.checked" if "is_checked" in serializer.validated_data else "item.updated"
        touch_saved_list(item.saved_list_id, request.user, action, notify=True)
        return Response(serializer.data)

    def delete(self, request, item_id, list_id=None):
        item, error = self.get_object(request, item_id, list_id)
        if error:
            return error
        if not item:
            return Response({"detail": "Produkt nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)
        list_id = item.saved_list_id
        item.delete()
        touch_saved_list(list_id, request.user, "item.deleted")
        return Response(status=status.HTTP_204_NO_CONTENT)


class AddSavedListToShoppingListAPIView(APIView):
    """Alle Einträge einer anderen Liste in die Einkaufsliste kopieren."""

    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, saved_list_id, list_id=None):
        source = (
            accessible_saved_lists(request.user)
            .filter(id=saved_list_id)
            .prefetch_related("items__product")
            .first()
        )
        if not source:
            return Response({"detail": "Gespeicherte Liste nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)

        target, error = resolve_list(request, list_id, write=True)
        if error:
            return error
        if source.id == target.id:
            return Response(
                {"detail": "Eine Liste kann nicht in sich selbst übernommen werden."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        SavedListItem.objects.bulk_create([
            SavedListItem(
                saved_list=target,
                product=item.product,
                name=item.name or (item.product.name if item.product else ""),
                quantity=item.quantity,
                unit=item.unit,
                note=item.note,
                is_checked=False,
                created_by=request.user,
                **{field: getattr(item, field) for field in PRICE_SNAPSHOT_FIELDS},
            )
            for item in source.items.all()
        ])
        touch_saved_list(target.id, request.user, "items.added", notify=True)
        return primary_list_response(request, target)


class AddRecipeToShoppingListAPIView(APIView):
    """Alle Zutaten eines Rezepts in die Einkaufsliste übernehmen."""

    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, recipe_id, list_id=None):
        recipe = visible_recipe(request.user, recipe_id)
        if not recipe:
            return Response({"detail": "Rezept nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)

        included_pantry_ids = request.data.get("included_pantry_product_ids")
        if included_pantry_ids is not None:
            if not isinstance(included_pantry_ids, list):
                return Response(
                    {"detail": "Die ausgewählten Vorratszutaten sind ungültig."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            try:
                included_pantry_ids = {int(value) for value in included_pantry_ids}
            except (TypeError, ValueError):
                return Response(
                    {"detail": "Die ausgewählten Vorratszutaten sind ungültig."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        target, error = resolve_list(request, list_id, write=True)
        if error:
            return error
        SavedListItem.objects.bulk_create(recipe_items(recipe, target, request.user, included_pantry_ids))
        touch_saved_list(target.id, request.user, "items.added", notify=True)
        return primary_list_response(request, target)


class AddRecipeToSavedListAPIView(APIView):
    """Alle Zutaten eines eigenen Rezepts in eine gespeicherte Liste übernehmen.

    Optional mit Portionszahl (Mengen werden umgerechnet) und ohne die Vorräte,
    die man meist zu Hause hat (Salz, Öl …). Gleiche Produkte mit gleicher Einheit,
    die noch nicht abgehakt sind, werden zusammengefasst.
    """

    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, list_id, recipe_id):
        saved_list = saved_list_queryset(request.user).filter(id=list_id).first()
        if not saved_list:
            return Response({"detail": "Liste nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)
        if not can_edit_saved_list(saved_list, request.user):
            return Response(
                {"detail": "Du darfst diese Liste nur ansehen."},
                status=status.HTTP_403_FORBIDDEN,
            )
        recipe = (
            # Eigene Rezepte und in der Community veröffentlichte Rezepte.
            Recipe.objects.filter(id=recipe_id)
            .filter(Q(user=request.user) | Q(community_posts__isnull=False))
            .distinct()
            .prefetch_related("ingredients__product")
            .first()
        )
        if not recipe:
            return Response({"detail": "Rezept nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)

        try:
            servings = int(request.data.get("servings") or recipe.servings or 1)
        except (TypeError, ValueError):
            servings = recipe.servings or 1
        servings = max(1, min(servings, 50))
        factor = Decimal(servings) / Decimal(max(recipe.servings or 1, 1))
        skip_pantry = bool(request.data.get("skip_pantry", False))

        open_items = {
            (item.product_id, (item.unit or "").lower()): item
            for item in saved_list.items.filter(is_checked=False, product__isnull=False)
        }
        added = 0
        merged = 0
        for ingredient in recipe.ingredients.all():
            if skip_pantry and ingredient.product is not None and ingredient.product.is_common_pantry:
                continue
            quantity = (ingredient.quantity * factor).quantize(Decimal("0.01")) if ingredient.quantity else ingredient.quantity
            key = (ingredient.product_id, (ingredient.unit or "").lower())
            existing = open_items.get(key) if ingredient.product_id else None
            if existing is not None and existing.quantity is not None and quantity is not None:
                existing.quantity = existing.quantity + quantity
                existing.save(update_fields=["quantity", "updated_at"])
                merged += 1
                continue
            price_data = {field: getattr(ingredient, field) for field in PRICE_SNAPSHOT_FIELDS}
            if ingredient.package_price is not None:
                price_data["estimated_price"] = scaled_price(
                    ingredient.package_price,
                    ingredient.package_quantity,
                    ingredient.package_unit,
                    quantity,
                    ingredient.unit,
                    mode="purchase",
                )
                price_data["price_min"] = None
                price_data["price_max"] = None
            item = SavedListItem.objects.create(
                saved_list=saved_list,
                product=ingredient.product,
                name=ingredient.name,
                quantity=quantity,
                unit=ingredient.unit,
                note=(f"für {recipe.name}"[:100] if not ingredient.note else ingredient.note),
                is_checked=False,
                created_by=request.user,
                **price_data,
            )
            if ingredient.product_id:
                open_items[key] = item
            added += 1

        touch_saved_list(saved_list.id, request.user, "items.added", notify=True)
        return Response(
            {"added": added, "merged": merged, "list_id": saved_list.id},
            status=status.HTTP_200_OK,
        )
