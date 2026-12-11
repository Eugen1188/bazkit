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

from .models import DirectMessage, Friendship
from .throttles import DirectMessageThrottle, FriendRequestThrottle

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


class NotificationCountAPIView(APIView):
    """Zahlen für das Abzeichen am Profilbild."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        incoming = Friendship.objects.filter(
            addressee=user, status=Friendship.PENDING, requester__is_active=True,
        ).count()
        unread = DirectMessage.objects.filter(
            recipient=user, read_at__isnull=True, sender__is_active=True,
        ).count()
        return Response({
            "friend_requests": incoming,
            "unread_messages": unread,
            "total": incoming + unread,
        })


def message_payload(message, user):
    return {
        "id": message.id,
        "body": message.body,
        "created_at": message.created_at,
        "mine": message.sender_id == user.id,
        "read": message.read_at is not None,
    }


class ConversationListAPIView(APIView):
    """Alle Freunde mit letzter Nachricht und Zahl ungelesener Nachrichten."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        conversations = []
        for friend in Friendship.friends_of(user):
            last = DirectMessage.thread(user, friend).order_by("-created_at", "-id").first()
            unread = DirectMessage.objects.filter(
                sender=friend, recipient=user, read_at__isnull=True,
            ).count()
            conversations.append({
                "user": person(friend),
                "last_message": message_payload(last, user) if last else None,
                "unread": unread,
            })
        conversations.sort(
            key=lambda item: item["last_message"]["created_at"].timestamp() if item["last_message"] else 0,
            reverse=True,
        )
        return Response(conversations)


class ConversationAPIView(APIView):
    """Verlauf mit einem Freund lesen (markiert als gelesen) und Nachrichten senden."""

    permission_classes = [IsAuthenticated]
    PAGE = 100

    def get_throttles(self):
        if self.request.method == "POST":
            return [DirectMessageThrottle()]
        return []

    def friend_or_error(self, request, user_id):
        friend = get_user_model().objects.filter(pk=user_id, is_active=True).first()
        if friend is None or not Friendship.are_friends(request.user, friend):
            return None, Response(
                {"detail": "Nachrichten gibt es nur zwischen Freunden."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if blocked(request.user, friend):
            return None, Response(
                {"detail": "Mit diesem Profil kannst du keine Nachrichten austauschen."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return friend, None

    def get(self, request, user_id):
        friend, error = self.friend_or_error(request, user_id)
        if error:
            return error
        thread = DirectMessage.thread(request.user, friend)
        after = request.query_params.get("after")
        if after:
            try:
                thread = thread.filter(id__gt=int(after))
            except (TypeError, ValueError):
                pass
        messages = list(thread.order_by("-created_at", "-id")[: self.PAGE])
        messages.reverse()
        DirectMessage.objects.filter(
            sender=friend, recipient=request.user, read_at__isnull=True,
        ).update(read_at=timezone.now())
        return Response({
            "user": person(friend),
            "messages": [message_payload(m, request.user) for m in messages],
        })

    def post(self, request, user_id):
        friend, error = self.friend_or_error(request, user_id)
        if error:
            return error
        body = str(request.data.get("body") or "").strip()
        if not body:
            return Response({"body": ["Die Nachricht ist leer."]}, status=status.HTTP_400_BAD_REQUEST)
        if len(body) > DirectMessage.MAX_LENGTH:
            return Response(
                {"body": [f"Höchstens {DirectMessage.MAX_LENGTH} Zeichen."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        message = DirectMessage.objects.create(sender=request.user, recipient=friend, body=body)
        return Response(message_payload(message, request.user), status=status.HTTP_201_CREATED)
