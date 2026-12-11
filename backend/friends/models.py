from django.conf import settings
from django.db import models
from django.db.models import Q


class Friendship(models.Model):
    """Eine Freundschaftsanfrage bzw. bestätigte Freundschaft zwischen zwei Konten.

    Es gibt pro Paar höchstens einen Eintrag, egal wer gefragt hat. Freunde kann
    man mit einem Klick zu gemeinsamen Listen hinzufügen.
    """

    PENDING = "pending"
    ACCEPTED = "accepted"
    STATUS_CHOICES = [(PENDING, "Angefragt"), (ACCEPTED, "Befreundet")]

    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="friend_requests_sent",
    )
    addressee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="friend_requests_received",
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["requester", "addressee"], name="unique_friend_request"),
            models.CheckConstraint(condition=~Q(requester=models.F("addressee")), name="no_self_friendship"),
        ]
        verbose_name = "Freundschaft"
        verbose_name_plural = "Freundschaften"

    def other(self, user):
        return self.addressee if self.requester_id == user.id else self.requester

    @classmethod
    def between(cls, user_a, user_b):
        return cls.objects.filter(
            Q(requester=user_a, addressee=user_b) | Q(requester=user_b, addressee=user_a)
        ).first()

    @classmethod
    def are_friends(cls, user_a, user_b):
        friendship = cls.between(user_a, user_b)
        return bool(friendship and friendship.status == cls.ACCEPTED)

    @classmethod
    def friends_of(cls, user):
        from django.contrib.auth import get_user_model

        accepted = cls.objects.filter(status=cls.ACCEPTED).filter(Q(requester=user) | Q(addressee=user))
        ids = {f.addressee_id if f.requester_id == user.id else f.requester_id for f in accepted}
        return get_user_model().objects.filter(id__in=ids, is_active=True)


class DirectMessage(models.Model):
    """Private Nachricht zwischen zwei befreundeten Konten."""

    MAX_LENGTH = 2000

    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="direct_messages_sent",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="direct_messages_received",
    )
    body = models.TextField(max_length=MAX_LENGTH)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["recipient", "read_at"], name="dm_unread_idx"),
            models.Index(fields=["sender", "recipient", "created_at"], name="dm_thread_idx"),
        ]
        verbose_name = "Nachricht"
        verbose_name_plural = "Nachrichten"

    @classmethod
    def thread(cls, user_a, user_b):
        return cls.objects.filter(
            Q(sender=user_a, recipient=user_b) | Q(sender=user_b, recipient=user_a)
        )
