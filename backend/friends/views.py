"""Freunde: Anfragen per E-Mail oder aus dem Community-Profil, annehmen, entfernen.

Datenschutz: Eine Anfrage per E-Mail verrät nicht, ob es ein Konto mit dieser
Adresse gibt. Freunde sehen voneinander nur Name und Profilbild.
"""

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from users.storage import get_avatar_url

from .models import Friendship
from .throttles import FriendRequestThrottle

MAX_FRIENDS = 200
EMAIL_ACK = (
    "Wenn es ein bazkit-Konto mit dieser E-Mail-Adresse gibt, hat es deine "
    "Anfrage erhalten."
)


def person(user):
    return {
        "id": user.id,
        "name": user.first_name or user.username,
        "avatar_url": get_avatar_url(user.avatar_key),
    }


def blocked(user_a, user_b):
    from community.models import CommunityBlock

    return CommunityBlock.objects.filter(
        Q(blocker=user_a, blocked=user_b) | Q(blocker=user_b, blocked=user_a)
    ).exists()


class FriendOverviewAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        rows = Friendship.objects.filter(Q(requester=user) | Q(addressee=user)).select_related(
            "requester", "addressee",
        )
        friends, incoming, outgoing = [], [], []
        for row in rows:
            other = row.other(user)
            if not other.is_active:
                continue
            entry = {"request_id": row.id, "user": person(other), "since": row.responded_at or row.created_at}
            if row.status == Friendship.ACCEPTED:
                friends.append(entry)
            elif row.addressee_id == user.id:
                incoming.append(entry)
            else:
                outgoing.append(entry)
        friends.sort(key=lambda item: item["user"]["name"].casefold())
        return Response({"friends": friends, "incoming": incoming, "outgoing": outgoing})


class FriendRequestCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [FriendRequestThrottle]

    @transaction.atomic
    def post(self, request):
        User = get_user_model()
        email = str(request.data.get("email") or "").strip().lower()
        user_id = request.data.get("user_id")
        target = None
        by_email = bool(email)

        if by_email:
            try:
                validate_email(email)
            except ValidationError:
                return Response({"email": ["Bitte gib eine gültige E-Mail-Adresse ein."]},
                                status=status.HTTP_400_BAD_REQUEST)
            if email == request.user.email.lower():
                return Response({"email": ["Das ist deine eigene E-Mail-Adresse."]},
                                status=status.HTTP_400_BAD_REQUEST)
            target = User.objects.filter(email__iexact=email, is_active=True).first()
        elif user_id is not None:
            try:
                target = User.objects.filter(pk=int(user_id), is_active=True).first()
            except (TypeError, ValueError):
                target = None
            if target is None or target.pk == request.user.pk:
                return Response({"detail": "Dieses Profil kann nicht hinzugefügt werden."},
                                status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response({"detail": "Bitte gib eine E-Mail-Adresse an."}, status=status.HTTP_400_BAD_REQUEST)

        def ack(state):
            if by_email:
                return Response({"detail": EMAIL_ACK, "state": "sent"}, status=status.HTTP_202_ACCEPTED)
            return Response({"state": state}, status=status.HTTP_201_CREATED)

        if target is None or blocked(request.user, target):
            return ack("sent")

        existing = Friendship.between(request.user, target)
        if existing:
            if existing.status == Friendship.ACCEPTED:
                return ack("friends")
            if existing.addressee_id == request.user.id:
                # Die andere Person hat schon gefragt: gegenseitig = befreundet.
                existing.status = Friendship.ACCEPTED
                existing.responded_at = timezone.now()
                existing.save(update_fields=["status", "responded_at"])
                return ack("friends")
            return ack("sent")

        if Friendship.friends_of(request.user).count() >= MAX_FRIENDS:
            return Response({"detail": "Du hast die maximale Anzahl an Freunden erreicht."},
                            status=status.HTTP_400_BAD_REQUEST)
        Friendship.objects.create(requester=request.user, addressee=target)
        return ack("sent")


class FriendRequestRespondAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, request_id, action):
        row = Friendship.objects.filter(
            pk=request_id, addressee=request.user, status=Friendship.PENDING,
        ).first()
        if row is None:
            return Response({"detail": "Anfrage nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)
        if action == "accept":
            row.status = Friendship.ACCEPTED
            row.responded_at = timezone.now()
            row.save(update_fields=["status", "responded_at"])
            return Response({"state": "friends", "user": person(row.requester)})
        row.delete()
        return Response({"state": "declined"})


class FriendDeleteAPIView(APIView):
    """Freundschaft beenden oder eigene Anfrage zurückziehen."""

    permission_classes = [IsAuthenticated]

    def delete(self, request, user_id):
        deleted, _ = Friendship.objects.filter(
            Q(requester=request.user, addressee_id=user_id) | Q(requester_id=user_id, addressee=request.user)
        ).delete()
        if not deleted:
            return Response({"detail": "Nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)
        return Response(status=status.HTTP_204_NO_CONTENT)


class FriendStatusAPIView(APIView):
    """Beziehung zu einem bestimmten Profil (für den Button im Community-Profil)."""

    permission_classes = [IsAuthenticated]

    def get(self, request, user_id):
        row = Friendship.objects.filter(
            Q(requester=request.user, addressee_id=user_id) | Q(requester_id=user_id, addressee=request.user)
        ).first()
        if row is None:
            state = "none"
        elif row.status == Friendship.ACCEPTED:
            state = "friends"
        elif row.requester_id == request.user.id:
            state = "outgoing"
        else:
            state = "incoming"
        return Response({"state": state, "request_id": row.id if row else None})
