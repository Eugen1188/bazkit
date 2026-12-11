import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class BillingAccount(models.Model):
    """Abo-Zustand eines Kontos, so wie RevenueCat ihn zuletzt gemeldet hat.

    `customer_id` ist die ID, unter der das Konto bei RevenueCat geführt
    wird. Es ist bewusst eine zufällige UUID statt der Datenbank-ID, damit
    niemand fremde Kundennummern erraten kann.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="billing_account",
    )
    customer_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    stripe_customer_id = models.CharField(max_length=80, blank=True, db_index=True)
    premium_until = models.DateTimeField(null=True, blank=True)
    will_renew = models.BooleanField(null=True, blank=True)
    store = models.CharField(max_length=30, blank=True)
    subscription_id = models.CharField(max_length=120, blank=True)
    product_id = models.CharField(max_length=120, blank=True)
    environment = models.CharField(max_length=20, blank=True)
    synced_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Abo-Konto"
        verbose_name_plural = "Abo-Konten"

    def __str__(self):
        return f"{self.user} ({self.customer_id})"

    @property
    def app_user_id(self):
        return str(self.customer_id)

    def has_active_subscription(self, now=None):
        if self.premium_until is None:
            return False
        if not self.environment_counts():
            return False
        return self.premium_until > (now or timezone.now())

    def environment_counts(self):
        """Test-Abos zählen nur, solange der Server selbst im Testmodus läuft.

        Sonst würden Testkäufe aus der Sandbox nach dem Umstieg auf echte
        Zahlungen weiter Premium freischalten.
        """
        if (self.environment or "").lower() != "sandbox":
            return True
        if self.store == "stripe":
            from . import stripe_api

            return stripe_api.configured() and not stripe_api.live_mode()
        return bool(settings.REVENUECAT_ACCEPT_SANDBOX)

    def clear_subscription(self):
        self.premium_until = None
        self.will_renew = None
        self.store = ""
        self.subscription_id = ""
        self.product_id = ""
        self.environment = ""


class BillingEvent(models.Model):
    """Jede Webhook-Nachricht von RevenueCat, damit doppelte Zustellungen
    erkannt werden und man im Admin nachvollziehen kann, was passiert ist."""

    event_id = models.CharField(max_length=120, unique=True)
    event_type = models.CharField(max_length=60)
    app_user_id = models.CharField(max_length=120, blank=True)
    environment = models.CharField(max_length=20, blank=True)
    payload = models.JSONField(default=dict)
    received_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    result = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-received_at"]
        verbose_name = "Abo-Ereignis"
        verbose_name_plural = "Abo-Ereignisse"

    def __str__(self):
        return f"{self.event_type} {self.app_user_id}"


class CancellationRequest(models.Model):
    """Kündigung (§ 312k BGB) oder Widerruf (§ 356a BGB) über die Schaltflächen
    „Verträge hier kündigen“ bzw. „Vertrag widerrufen“."""

    KIND_CANCELLATION = "cancellation"
    KIND_WITHDRAWAL = "withdrawal"
    KIND_CHOICES = [
        (KIND_CANCELLATION, "Kündigung"),
        (KIND_WITHDRAWAL, "Widerruf"),
    ]

    TYPE_ORDINARY = "ordinary"
    TYPE_EXTRAORDINARY = "extraordinary"
    TYPE_CHOICES = [
        (TYPE_ORDINARY, "Ordentliche Kündigung"),
        (TYPE_EXTRAORDINARY, "Außerordentliche Kündigung"),
    ]

    STATUS_CANCELLED = "cancelled"
    STATUS_NO_SUBSCRIPTION = "no_subscription"
    STATUS_STORE = "store"
    STATUS_MANUAL = "manual"
    STATUS_CHOICES = [
        (STATUS_CANCELLED, "Automatisch gekündigt"),
        (STATUS_NO_SUBSCRIPTION, "Kein laufendes Abo gefunden"),
        (STATUS_STORE, "Abo läuft über App Store / Google Play"),
        (STATUS_MANUAL, "Manuell prüfen"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="cancellation_requests",
    )
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default=KIND_CANCELLATION)
    contract = models.CharField(max_length=120, blank=True)
    name = models.CharField(max_length=150)
    email = models.EmailField()
    cancellation_type = models.CharField(
        max_length=20, choices=TYPE_CHOICES, default=TYPE_ORDINARY, blank=True
    )
    reason = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_MANUAL)
    effective_at = models.DateTimeField(null=True, blank=True)
    detail = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Kündigung/Widerruf"
        verbose_name_plural = "Kündigungen und Widerrufe"

    def __str__(self):
        return f"{self.get_kind_display()}: {self.email} ({self.get_status_display()})"


class PromoCode(models.Model):
    """Freischalt-Code für kostenloses, befristetes Premium – für Tester und
    später für Creator-Aktionen („KOCHMITANNA“)."""

    code = models.CharField(max_length=40, unique=True)
    label = models.CharField(
        max_length=120, blank=True, help_text="Interne Notiz, z. B. Tester-Runde oder Creator-Name."
    )
    duration_days = models.PositiveIntegerField(default=90)
    max_redemptions = models.PositiveIntegerField(
        null=True, blank=True, help_text="Leer = unbegrenzt."
    )
    valid_until = models.DateTimeField(
        null=True, blank=True, help_text="Bis wann der Code eingelöst werden kann. Leer = unbegrenzt."
    )
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Freischalt-Code"
        verbose_name_plural = "Freischalt-Codes"

    def __str__(self):
        return self.code

    @staticmethod
    def normalize(value):
        return "".join(str(value or "").split()).upper()

    def save(self, *args, **kwargs):
        self.code = self.normalize(self.code)
        super().save(*args, **kwargs)


class PromoRedemption(models.Model):
    promo_code = models.ForeignKey(PromoCode, on_delete=models.PROTECT, related_name="redemptions")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="promo_redemptions"
    )
    redeemed_at = models.DateTimeField(auto_now_add=True)
    premium_until = models.DateTimeField()

    class Meta:
        ordering = ["-redeemed_at"]
        constraints = [
            models.UniqueConstraint(fields=["promo_code", "user"], name="unique_promo_per_user"),
        ]
        verbose_name = "Eingelöster Code"
        verbose_name_plural = "Eingelöste Codes"

    def __str__(self):
        return f"{self.promo_code} – {self.user}"
