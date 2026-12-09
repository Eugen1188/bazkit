import hmac
import logging

from django.conf import settings
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from users.entitlements import premium_enforcement_enabled, user_has_premium

from . import revenuecat, services, stripe_api
from .serializers import CancellationRequestSerializer, WithdrawalRequestSerializer
from .throttles import BillingSyncThrottle, CancellationThrottle, PromoRedeemThrottle

logger = logging.getLogger(__name__)


def _throttles_enabled():
    return getattr(settings, "AUTH_THROTTLES_ENABLED", True)


def billing_status_payload(user):
    account = services.get_account(user)
    return {
        "billing_available": services.billing_configured(),
        "checkout": services.checkout_provider(),
        "enforcement_enabled": premium_enforcement_enabled(),
        "premium": user_has_premium(user),
        "manual_premium": bool(getattr(getattr(user, "settings", None), "premium_active", False)),
        "subscription": {
            "active": account.has_active_subscription(),
            "premium_until": account.premium_until,
            "will_renew": account.will_renew,
            "store": account.store,
            "product_id": account.product_id,
            "managed_on_web": account.store in services.WEB_STORES,
        },
        "revenuecat": {
            "web_api_key": settings.REVENUECAT_WEB_API_KEY,
            "app_user_id": account.app_user_id,
            "entitlement": settings.REVENUECAT_ENTITLEMENT,
        },
        "promo": {
            "premium_until": services.active_promo_until(user),
        },
        "prices": {
            "monthly": settings.BILLING_MONTHLY_PRICE_LABEL,
            "yearly": settings.BILLING_YEARLY_PRICE_LABEL,
        },
    }


class BillingStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(billing_status_payload(request.user))


class BillingSyncView(APIView):
    """Nach einem Kauf vom Frontend aufgerufen, damit Premium sofort aktiv ist
    und nicht erst, wenn der Webhook ankommt."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [BillingSyncThrottle]

    def get_throttles(self):
        return super().get_throttles() if _throttles_enabled() else []

    def post(self, request):
        account = services.get_account(request.user)
        session_id = str(request.data.get("session_id") or "")
        if stripe_api.configured() and (session_id or account.stripe_customer_id):
            try:
                if session_id:
                    services.sync_checkout_session(account, session_id)
                else:
                    services.sync_stripe_customer(account)
            except stripe_api.StripeError as exc:
                logger.warning("Stripe-Abgleich fehlgeschlagen: %s", exc)
                return Response(
                    {"detail": "Der Abo-Status konnte gerade nicht abgerufen werden."},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
        elif revenuecat.api_configured():
            try:
                services.sync_account(account)
            except revenuecat.RevenueCatError as exc:
                logger.warning("Abo-Abgleich fehlgeschlagen: %s", exc)
                return Response(
                    {"detail": "Der Abo-Status konnte gerade nicht abgerufen werden."},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
        return Response(billing_status_payload(request.user))


class StripeCheckoutView(APIView):
    """Startet den Stripe-Checkout und gibt die Adresse des Bezahlfensters zurück."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [BillingSyncThrottle]

    def get_throttles(self):
        return super().get_throttles() if _throttles_enabled() else []

    def post(self, request):
        plan = request.data.get("plan")
        if plan not in {"monthly", "yearly"}:
            return Response({"plan": ["Bitte wähle ein Abo."]}, status=status.HTTP_400_BAD_REQUEST)
        if not stripe_api.configured():
            return Response(
                {"detail": "Der Kauf ist gerade nicht verfügbar."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        account = services.get_account(request.user)
        if account.has_active_subscription():
            return Response(
                {"detail": "Du hast bereits ein laufendes Abo."},
                status=status.HTTP_409_CONFLICT,
            )
        try:
            url = services.start_stripe_checkout(request.user, plan)
        except stripe_api.StripeError as exc:
            logger.warning("Stripe-Checkout fehlgeschlagen: %s", exc)
            url = None
        if not url:
            return Response(
                {"detail": "Das Bezahlfenster konnte nicht geöffnet werden."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({"url": url})


class StripeWebhookView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        if not settings.STRIPE_WEBHOOK_SECRET:
            return Response(status=status.HTTP_503_SERVICE_UNAVAILABLE)
        payload = request.body
        signature = request.headers.get("Stripe-Signature", "")
        if not stripe_api.verify_webhook(payload, signature, settings.STRIPE_WEBHOOK_SECRET):
            return Response(status=status.HTTP_400_BAD_REQUEST)
        try:
            import json

            event = json.loads(payload.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return Response(status=status.HTTP_400_BAD_REQUEST)
        try:
            result = services.process_stripe_webhook(event)
        except stripe_api.StripeError:
            return Response(status=status.HTTP_503_SERVICE_UNAVAILABLE)
        if result == "invalid":
            return Response(status=status.HTTP_400_BAD_REQUEST)
        return Response({"result": result})


class PromoRedeemView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [PromoRedeemThrottle]

    def get_throttles(self):
        return super().get_throttles() if _throttles_enabled() else []

    def post(self, request):
        try:
            services.redeem_promo_code(request.user, request.data.get("code", ""))
        except services.PromoCodeError as exc:
            return Response({"code": [str(exc)]}, status=status.HTTP_400_BAD_REQUEST)
        return Response(billing_status_payload(request.user), status=status.HTTP_201_CREATED)


class BillingManageUrlView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        account = services.get_account(request.user)
        if account.store == "stripe" and account.stripe_customer_id:
            try:
                url = stripe_api.create_portal_session(account.stripe_customer_id)
            except stripe_api.StripeError as exc:
                logger.warning("Stripe-Kundenportal fehlgeschlagen: %s", exc)
                url = None
            if not url:
                return Response(
                    {"detail": "Die Abo-Verwaltung ist gerade nicht verfügbar."},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
            return Response({"url": url})
        if not account.subscription_id or account.store not in services.WEB_STORES:
            return Response(
                {"detail": "Für dieses Konto gibt es kein Web-Abo zum Verwalten."},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            url = revenuecat.authenticated_management_url(account.subscription_id)
        except revenuecat.RevenueCatError as exc:
            logger.warning("Verwaltungslink fehlgeschlagen: %s", exc)
            url = None
        if not url:
            return Response(
                {"detail": "Der Verwaltungslink ist gerade nicht verfügbar."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        # Einmal-Link: nicht speichern, nur direkt weitergeben.
        return Response({"url": url})


class CancellationView(APIView):
    """Kündigungsbutton nach § 312k BGB. Auch ohne Anmeldung erreichbar."""

    permission_classes = []
    throttle_classes = [CancellationThrottle]

    def get_throttles(self):
        return super().get_throttles() if _throttles_enabled() else []

    def post(self, request):
        serializer = CancellationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = request.user if getattr(request.user, "is_authenticated", False) else None
        email = user.email if user is not None else data.get("email", "")
        if not email:
            return Response(
                {"email": ["Bitte gib die E-Mail-Adresse deines bazkit-Kontos an."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        services.handle_cancellation(
            name=data["name"],
            email=email,
            cancellation_type=data["cancellation_type"],
            reason=data.get("reason", ""),
            user=user,
        )
        # Bewusst immer dieselbe Antwort: Wer nicht angemeldet ist, soll nicht
        # herausfinden können, ob zu einer Adresse ein Konto existiert.
        return Response(
            {
                "message": (
                    "Deine Kündigung ist eingegangen. Die Bestätigung mit Datum und "
                    "Uhrzeit haben wir an deine E-Mail-Adresse geschickt."
                ),
            },
            status=status.HTTP_201_CREATED,
        )


class WithdrawalView(APIView):
    """Widerrufsfunktion nach § 356a BGB („Vertrag widerrufen“). Auch ohne
    Anmeldung erreichbar."""

    permission_classes = []
    throttle_classes = [CancellationThrottle]

    def get_throttles(self):
        return super().get_throttles() if _throttles_enabled() else []

    def post(self, request):
        serializer = WithdrawalRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = request.user if getattr(request.user, "is_authenticated", False) else None
        email = user.email if user is not None else data.get("email", "")
        if not email:
            return Response(
                {"email": ["Bitte gib die E-Mail-Adresse für die Eingangsbestätigung an."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        request_obj = services.handle_withdrawal(
            name=data["name"], email=email, contract_key=data["contract"], user=user
        )
        return Response(
            {
                "message": (
                    "Dein Widerruf ist eingegangen. Die Eingangsbestätigung mit Datum und "
                    "Uhrzeit haben wir an deine E-Mail-Adresse geschickt."
                ),
                "received_at": request_obj.created_at,
            },
            status=status.HTTP_201_CREATED,
        )


class RevenueCatWebhookView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        expected = settings.REVENUECAT_WEBHOOK_AUTH
        if not expected:
            return Response(
                {"detail": "Webhook ist nicht eingerichtet."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        received = request.headers.get("Authorization", "")
        candidates = {expected, f"Bearer {expected}"}
        if not any(hmac.compare_digest(received, candidate) for candidate in candidates):
            return Response(status=status.HTTP_401_UNAUTHORIZED)

        try:
            result = services.process_webhook(request.data)
        except revenuecat.RevenueCatError:
            return Response(
                {"detail": "Vorübergehend nicht verarbeitbar."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if result == "invalid":
            return Response({"detail": "Ungültige Nachricht."}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"result": result})
