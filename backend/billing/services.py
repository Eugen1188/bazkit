import logging
import uuid

from django.conf import settings
from django.core.mail import EmailMessage
from django.db import IntegrityError, transaction
from django.utils import timezone

from . import revenuecat, stripe_api
from .models import BillingAccount, BillingEvent, CancellationRequest

logger = logging.getLogger(__name__)

# Abos, die bazkit selbst über das Web verkauft und daher selbst kündigen kann.
WEB_STORES = {"rc_billing", "stripe", "paddle"}
APP_STORES = {"app_store", "mac_app_store", "play_store"}

# Ereignisse, nach denen die Freischaltung aus dem Ereignis selbst übernommen
# wird, falls der geheime API-Key (noch) nicht eingerichtet ist.
GRANTING_EVENTS = {
    "INITIAL_PURCHASE",
    "RENEWAL",
    "UNCANCELLATION",
    "PRODUCT_CHANGE",
    "SUBSCRIPTION_EXTENDED",
    "TEMPORARY_ENTITLEMENT_GRANT",
    "REFUND_REVERSED",
    "CANCELLATION",
    "BILLING_ISSUE",
    "SUBSCRIPTION_PAUSED",
}
IGNORED_EVENTS = {
    "TEST",
    "EXPERIMENT_ENROLLMENT",
    "EXPERIMENT_EXPOSURE",
    "VIRTUAL_CURRENCY_TRANSACTION",
    "INVOICE_ISSUANCE",
    "PRICE_INCREASE_CONSENT_REQUIRED",
    "PRICE_INCREASE_CONSENT_APPROVED",
}


def checkout_provider():
    """Welcher Kaufweg im Web angeboten wird."""
    if stripe_api.configured():
        return "stripe"
    if settings.REVENUECAT_WEB_API_KEY:
        return "revenuecat"
    return ""


def billing_configured():
    return bool(checkout_provider())


def get_account(user):
    account, _created = BillingAccount.objects.get_or_create(user=user)
    return account


def _environment_allowed(environment):
    if (environment or "").lower() == "sandbox":
        return settings.REVENUECAT_ACCEPT_SANDBOX
    return True


def _parse_customer_id(value):
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError, AttributeError):
        return None


def accounts_for_ids(ids):
    customer_ids = {parsed for parsed in (_parse_customer_id(v) for v in ids) if parsed}
    if not customer_ids:
        return []
    return list(BillingAccount.objects.filter(customer_id__in=customer_ids).select_related("user"))


# ------------------------------------------------------------------
# Abgleich mit RevenueCat
# ------------------------------------------------------------------

def sync_account(account):
    """Fragt RevenueCat nach dem aktuellen Stand und speichert ihn.

    RevenueCat empfiehlt genau das: nach jedem Webhook den Kunden neu laden,
    statt für jedes Ereignis eigene Regeln zu bauen.
    """
    subscriptions = revenuecat.list_customer_subscriptions(account.customer_id)
    entitlement = settings.REVENUECAT_ENTITLEMENT
    best = None
    best_end = None
    for subscription in subscriptions:
        if not subscription.get("gives_access"):
            continue
        if not _environment_allowed(subscription.get("environment")):
            continue
        keys = revenuecat.subscription_entitlement_keys(subscription)
        if keys and entitlement not in keys:
            continue
        ends_at = revenuecat.ms_to_datetime(
            subscription.get("current_period_ends_at") or subscription.get("ends_at")
        )
        if ends_at is None:
            continue
        if best_end is None or ends_at > best_end:
            best, best_end = subscription, ends_at

    if best is None:
        account.clear_subscription()
    else:
        account.premium_until = best_end
        account.will_renew = best.get("auto_renewal_status") == "will_renew"
        account.store = (best.get("store") or "")[:30]
        account.subscription_id = (best.get("id") or "")[:120]
        account.product_id = (best.get("product_id") or "")[:120]
        account.environment = (best.get("environment") or "")[:20]
    account.synced_at = timezone.now()
    account.save()
    return account


def _apply_event_without_api(account, event):
    """Notlösung, solange kein geheimer API-Key hinterlegt ist."""
    event_type = event.get("type")
    entitlement_ids = event.get("entitlement_ids") or []
    if entitlement_ids and settings.REVENUECAT_ENTITLEMENT not in entitlement_ids:
        return
    expires = revenuecat.ms_to_datetime(event.get("expiration_at_ms"))

    if event_type == "EXPIRATION":
        account.premium_until = min(expires, timezone.now()) if expires else timezone.now()
        account.will_renew = False
    elif event_type in GRANTING_EVENTS and expires:
        account.premium_until = expires
        if event_type == "CANCELLATION":
            account.will_renew = False
        elif event_type in {"INITIAL_PURCHASE", "RENEWAL", "UNCANCELLATION"}:
            account.will_renew = True
    else:
        return

    account.store = (event.get("store") or account.store or "").lower()[:30]
    account.product_id = (event.get("product_id") or account.product_id or "")[:120]
    account.environment = (event.get("environment") or "").lower()[:20]
    account.synced_at = timezone.now()
    account.save()


def process_webhook(payload):
    """Verarbeitet eine Webhook-Nachricht. Gibt einen kurzen Status zurück."""
    event = payload.get("event") if isinstance(payload, dict) else None
    if not isinstance(event, dict) or not event.get("type"):
        return "invalid"

    event_id = str(event.get("id") or "")[:120] or f"no-id-{uuid.uuid4()}"
    event_type = str(event.get("type"))[:60]
    environment = str(event.get("environment") or "")[:20]

    try:
        with transaction.atomic():
            record = BillingEvent.objects.create(
                event_id=event_id,
                event_type=event_type,
                app_user_id=str(event.get("app_user_id") or "")[:120],
                environment=environment,
                payload=payload,
            )
    except IntegrityError:
        # RevenueCat stellt dieselbe Nachricht erneut zu, wenn wir zu langsam
        # waren. Sie wurde bereits angenommen.
        return "duplicate"

    def finish(result):
        record.processed_at = timezone.now()
        record.result = result[:255]
        record.save(update_fields=["processed_at", "result"])
        return result

    if event_type in IGNORED_EVENTS:
        return finish("ignored")
    if not _environment_allowed(environment):
        return finish("sandbox_ignored")

    ids = [event.get("app_user_id"), event.get("original_app_user_id")]
    ids += list(event.get("aliases") or [])
    ids += list(event.get("transferred_to") or [])
    ids += list(event.get("transferred_from") or [])
    accounts = accounts_for_ids(ids)
    if not accounts:
        return finish("unknown_customer")

    if revenuecat.api_configured():
        try:
            for account in accounts:
                sync_account(account)
        except revenuecat.RevenueCatError as exc:
            logger.warning("RevenueCat-Abgleich fehlgeschlagen: %s", exc)
            # Fehler melden, damit RevenueCat die Nachricht später erneut schickt.
            record.delete()
            raise
        return finish(f"synced:{len(accounts)}")

    if event_type == "TRANSFER":
        losing = {
            parsed for parsed in (_parse_customer_id(v) for v in event.get("transferred_from") or [])
            if parsed
        }
        for account in accounts:
            if account.customer_id in losing:
                account.clear_subscription()
                account.save()
        return finish("transfer_without_api")

    for account in accounts:
        _apply_event_without_api(account, event)
    return finish("applied_from_event")


# ------------------------------------------------------------------
# Kündigung
# ------------------------------------------------------------------

def cancel_web_subscription(account):
    """Kündigt ein über das Web abgeschlossenes Abo zum Ende der Laufzeit.

    Gibt (status, effective_at, detail) zurück.
    """
    if not account.has_active_subscription():
        if account.stripe_customer_id and stripe_api.configured():
            try:
                sync_stripe_customer(account)
            except stripe_api.StripeError as exc:
                raise revenuecat.RevenueCatError(str(exc)) from exc
        elif revenuecat.api_configured():
            sync_account(account)
        if not account.has_active_subscription():
            return CancellationRequest.STATUS_NO_SUBSCRIPTION, None, ""

    if account.store in APP_STORES:
        return (
            CancellationRequest.STATUS_STORE,
            account.premium_until,
            "Abo läuft über App Store/Google Play und muss dort gekündigt werden.",
        )

    if account.store == "stripe":
        if not stripe_api.configured() or not account.subscription_id:
            return CancellationRequest.STATUS_MANUAL, account.premium_until, "Stripe nicht eingerichtet"
        try:
            stripe_api.cancel_at_period_end(account.subscription_id)
        except stripe_api.StripeError as exc:
            raise revenuecat.RevenueCatError(str(exc)) from exc
        account.will_renew = False
        account.save(update_fields=["will_renew", "updated_at"])
        return CancellationRequest.STATUS_CANCELLED, account.premium_until, ""

    if not revenuecat.api_configured() or not account.subscription_id:
        return CancellationRequest.STATUS_MANUAL, account.premium_until, "API nicht eingerichtet"

    revenuecat.cancel_subscription(account.subscription_id)
    account.will_renew = False
    account.save(update_fields=["will_renew", "updated_at"])
    return CancellationRequest.STATUS_CANCELLED, account.premium_until, ""


def _format_date(value):
    if not value:
        return ""
    return timezone.localtime(value).strftime("%d.%m.%Y")


def send_cancellation_confirmation(request_obj):
    """Bestätigung an den Kunden (Pflicht nach § 312k Abs. 4 BGB) und Kopie
    an bazkit."""
    received = timezone.localtime(request_obj.created_at).strftime("%d.%m.%Y um %H:%M Uhr")
    lines = [
        f"Hallo {request_obj.name},",
        "",
        f"wir haben deine Kündigung für bazkit Premium am {received} erhalten.",
        "",
        f"Art der Kündigung: {request_obj.get_cancellation_type_display()}",
    ]
    if request_obj.status == CancellationRequest.STATUS_CANCELLED:
        lines.append(
            f"Dein Abo endet am {_format_date(request_obj.effective_at)}. Bis dahin kannst du "
            "Premium weiter nutzen. Es wird nichts mehr abgebucht."
        )
        if "year" in (request_obj.detail or ""):
            lines.append(
                "Hat sich dein Jahresabo bereits über das erste Jahr hinaus verlängert, endet "
                "es spätestens einen Monat nach Eingang dieser Kündigung. Den bereits bezahlten "
                "Betrag für die Zeit danach erstatten wir dir anteilig."
            )
    elif request_obj.status == CancellationRequest.STATUS_STORE:
        lines.append(
            "Dein Abo wurde über den App Store bzw. Google Play abgeschlossen. Diese Abos "
            "verwalten Apple bzw. Google; bitte kündige es dort in den Abo-Einstellungen "
            "deines Geräts."
        )
    elif request_obj.status == CancellationRequest.STATUS_NO_SUBSCRIPTION:
        lines.append(
            "Zu dieser E-Mail-Adresse haben wir kein laufendes Abo gefunden. Falls du ein Abo "
            "unter einer anderen Adresse hast, antworte bitte auf diese E-Mail."
        )
    else:
        lines.append(
            "Wir bearbeiten deine Kündigung und bestätigen dir das Vertragsende in Kürze."
        )
    lines += ["", "Viele Grüße", "bazkit"]

    try:
        EmailMessage(
            subject="Bestätigung deiner Kündigung – bazkit Premium",
            body="\n".join(lines),
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[request_obj.email],
            bcc=[settings.CONTACT_EMAIL] if settings.CONTACT_EMAIL else None,
            reply_to=[settings.CONTACT_EMAIL] if settings.CONTACT_EMAIL else None,
        ).send(fail_silently=False)
        return True
    except Exception:
        logger.exception(
            "Kündigungsbestätigung konnte nicht gesendet werden",
            extra={"monitoring_source": "email"},
        )
        return False


def handle_cancellation(*, name, email, cancellation_type, reason, user=None):
    from django.contrib.auth import get_user_model

    if user is None:
        user = get_user_model().objects.filter(email__iexact=email).first()

    status = CancellationRequest.STATUS_NO_SUBSCRIPTION
    effective_at = None
    detail = ""
    if user is not None:
        try:
            status, effective_at, detail = cancel_web_subscription(get_account(user))
        except revenuecat.RevenueCatError as exc:
            logger.warning("Automatische Kündigung fehlgeschlagen: %s", exc)
            status, detail = CancellationRequest.STATUS_MANUAL, str(exc)[:255]

    if user is not None and status == CancellationRequest.STATUS_CANCELLED:
        product_id = getattr(getattr(user, "billing_account", None), "product_id", "") or ""
        if "year" in product_id.lower():
            detail = (
                "yearly: Falls bereits über das 1. Jahr verlängert, Vertragsende = Eingang + "
                "1 Monat und Rest anteilig in Stripe erstatten (§ 309 Nr. 9 BGB)."
            )

    request_obj = CancellationRequest.objects.create(
        user=user,
        name=name,
        email=email,
        cancellation_type=cancellation_type,
        reason=reason,
        status=status,
        effective_at=effective_at,
        detail=detail,
    )
    send_cancellation_confirmation(request_obj)
    return request_obj


# ------------------------------------------------------------------
# Widerruf (§ 356a BGB)
# ------------------------------------------------------------------

WITHDRAWAL_CONTRACTS = {
    "premium_monthly": "bazkit Premium – Monatsabo",
    "premium_yearly": "bazkit Premium – Jahresabo",
    "premium": "bazkit Premium (Laufzeit nicht angegeben)",
}


def send_withdrawal_confirmation(request_obj):
    """Eingangsbestätigung nach § 356a Abs. 3 BGB: Inhalt der Erklärung sowie
    Datum und Uhrzeit des Eingangs, auf einem dauerhaften Datenträger."""
    received = timezone.localtime(request_obj.created_at).strftime("%d.%m.%Y um %H:%M:%S Uhr")
    lines = [
        f"Hallo {request_obj.name},",
        "",
        f"wir haben deinen Widerruf am {received} erhalten.",
        "",
        "Inhalt deiner Widerrufserklärung:",
        f"- Name: {request_obj.name}",
        f"- Vertrag: {request_obj.contract}",
        f"- E-Mail-Adresse für diese Bestätigung: {request_obj.email}",
        "- Erklärung: Hiermit widerrufe ich den genannten Vertrag.",
        "",
        "Wir erstatten dir alle erhaltenen Zahlungen unverzüglich, spätestens binnen "
        "14 Tagen, über dasselbe Zahlungsmittel. Hast du verlangt, dass wir schon "
        "während der Widerrufsfrist mit der Leistung beginnen, ziehen wir einen "
        "anteiligen Betrag für die bis heute genutzte Zeit ab.",
    ]
    if request_obj.status == CancellationRequest.STATUS_STORE:
        lines += [
            "",
            "Dein Abo wurde über den App Store bzw. Google Play abgeschlossen. Den Widerruf "
            "bzw. die Erstattung musst du dort beantragen (Apple: reportaproblem.apple.com, "
            "Google: im Google Play Store unter Zahlungen und Abos).",
        ]
    elif request_obj.status == CancellationRequest.STATUS_NO_SUBSCRIPTION:
        lines += [
            "",
            "Zu dieser E-Mail-Adresse haben wir kein laufendes Abo gefunden. Wir prüfen deinen "
            "Widerruf und melden uns, falls wir weitere Angaben brauchen.",
        ]
    lines += ["", "Viele Grüße", "bazkit"]

    try:
        EmailMessage(
            subject="Eingangsbestätigung deines Widerrufs – bazkit Premium",
            body="\n".join(lines),
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[request_obj.email],
            bcc=[settings.CONTACT_EMAIL] if settings.CONTACT_EMAIL else None,
            reply_to=[settings.CONTACT_EMAIL] if settings.CONTACT_EMAIL else None,
        ).send(fail_silently=False)
        return True
    except Exception:
        logger.exception(
            "Widerrufsbestätigung konnte nicht gesendet werden",
            extra={"monitoring_source": "email"},
        )
        return False


def handle_withdrawal(*, name, email, contract_key, user=None):
    """Nimmt einen Widerruf an. Die Verlängerung des Web-Abos wird sofort
    beendet; die Erstattung (ggf. anteilig) erfolgt manuell in Stripe, deshalb
    steht der Widerruf danach immer im Admin zur Bearbeitung."""
    from django.contrib.auth import get_user_model

    if user is None:
        user = get_user_model().objects.filter(email__iexact=email).first()

    status = CancellationRequest.STATUS_NO_SUBSCRIPTION
    effective_at = None
    detail = "Widerruf: Zahlung in Stripe erstatten (ggf. anteilig) und Zugang beenden."
    if user is not None:
        try:
            status, effective_at, _ = cancel_web_subscription(get_account(user))
        except revenuecat.RevenueCatError as exc:
            logger.warning("Abo bei Widerruf nicht kündbar: %s", exc)
            status = CancellationRequest.STATUS_MANUAL
        if status == CancellationRequest.STATUS_CANCELLED:
            # Kündigung allein reicht beim Widerruf nicht: die Erstattung fehlt noch.
            status = CancellationRequest.STATUS_MANUAL

    request_obj = CancellationRequest.objects.create(
        user=user,
        kind=CancellationRequest.KIND_WITHDRAWAL,
        name=name,
        email=email,
        contract=WITHDRAWAL_CONTRACTS.get(contract_key, WITHDRAWAL_CONTRACTS["premium"]),
        cancellation_type="",
        status=status,
        effective_at=effective_at,
        detail=detail,
    )
    send_withdrawal_confirmation(request_obj)
    return request_obj



# ------------------------------------------------------------------
# Freischalt-Codes
# ------------------------------------------------------------------

class PromoCodeError(Exception):
    pass


def active_promo_until(user, now=None):
    from .models import PromoRedemption

    now = now or timezone.now()
    redemption = (
        PromoRedemption.objects.filter(user=user, premium_until__gt=now)
        .order_by("-premium_until")
        .only("premium_until")
        .first()
    )
    return redemption.premium_until if redemption else None


def redeem_promo_code(user, raw_code):
    from datetime import timedelta

    from .models import PromoCode, PromoRedemption

    code = PromoCode.normalize(raw_code)
    if not code:
        raise PromoCodeError("Bitte gib einen Code ein.")

    with transaction.atomic():
        promo = PromoCode.objects.select_for_update().filter(code=code, active=True).first()
        now = timezone.now()
        if promo is None or (promo.valid_until and promo.valid_until < now):
            raise PromoCodeError("Dieser Code ist ungültig oder abgelaufen.")
        if PromoRedemption.objects.filter(promo_code=promo, user=user).exists():
            raise PromoCodeError("Diesen Code hast du bereits eingelöst.")
        if promo.max_redemptions is not None and promo.redemptions.count() >= promo.max_redemptions:
            raise PromoCodeError("Dieser Code wurde bereits zu oft eingelöst.")

        start = max(now, active_promo_until(user, now) or now)
        redemption = PromoRedemption.objects.create(
            promo_code=promo,
            user=user,
            premium_until=start + timedelta(days=promo.duration_days),
        )
    return redemption



# ------------------------------------------------------------------
# Eigener Stripe-Checkout
# ------------------------------------------------------------------

STRIPE_ACCESS_STATUSES = {"active", "trialing", "past_due"}


def apply_stripe_subscription(account, subscription):
    """Übernimmt den Zustand eines Stripe-Abos in das Abo-Konto."""
    status = subscription.get("status")
    period_end = stripe_api.subscription_period_end(subscription)
    customer = subscription.get("customer")
    if isinstance(customer, dict):
        customer = customer.get("id")
    if customer and not account.stripe_customer_id:
        account.stripe_customer_id = str(customer)[:80]

    if status in STRIPE_ACCESS_STATUSES and period_end:
        account.premium_until = period_end
        account.will_renew = not subscription.get("cancel_at_period_end") and not subscription.get("cancel_at")
    elif account.subscription_id in ("", subscription.get("id")):
        # Beendet, unbezahlt oder nie abgeschlossen: Zugang endet sofort.
        account.premium_until = None
        account.will_renew = False
    else:
        account.synced_at = timezone.now()
        account.save()
        return account

    account.store = "stripe"
    account.subscription_id = str(subscription.get("id") or "")[:120]
    account.product_id = stripe_api.plan_for_price(stripe_api.subscription_price_id(subscription))
    account.environment = "production" if subscription.get("livemode") else "sandbox"
    account.synced_at = timezone.now()
    account.save()
    return account


def sync_stripe_customer(account):
    """Lädt alle Abos des Kunden und übernimmt das mit dem spätesten Ende."""
    subscriptions = stripe_api.list_customer_subscriptions(account.stripe_customer_id)
    best = None
    for subscription in subscriptions:
        if subscription.get("status") not in STRIPE_ACCESS_STATUSES:
            continue
        end = stripe_api.subscription_period_end(subscription)
        if best is None or (end and end > stripe_api.subscription_period_end(best)):
            best = subscription
    if best is not None:
        return apply_stripe_subscription(account, best)
    if account.store == "stripe":
        account.premium_until = None
        account.will_renew = False
        account.synced_at = timezone.now()
        account.save()
    return account


def sync_checkout_session(account, session_id):
    session = stripe_api.retrieve_checkout_session(session_id)
    if str(session.get("client_reference_id") or "") != account.app_user_id:
        raise stripe_api.StripeError("Dieser Bezahlvorgang gehört zu einem anderen Konto.")
    customer = session.get("customer")
    if customer:
        account.stripe_customer_id = str(customer)[:80]
        account.save(update_fields=["stripe_customer_id", "updated_at"])
    subscription_id = session.get("subscription")
    if subscription_id:
        apply_stripe_subscription(account, stripe_api.retrieve_subscription(subscription_id))
    return account


def start_stripe_checkout(user, plan):
    account = get_account(user)
    session = stripe_api.create_checkout_session(
        plan=plan,
        customer_ref=account.app_user_id,
        email=user.email,
        customer_id=account.stripe_customer_id,
    )
    return session.get("url")


def _account_for_stripe_object(obj):
    metadata = obj.get("metadata") or {}
    reference = metadata.get("bazkit_customer") or obj.get("client_reference_id")
    accounts = accounts_for_ids([reference]) if reference else []
    if accounts:
        return accounts[0]
    customer = obj.get("customer")
    if isinstance(customer, dict):
        customer = customer.get("id")
    if customer:
        return BillingAccount.objects.filter(stripe_customer_id=customer).first()
    return None


def process_stripe_webhook(event):
    event_id = str(event.get("id") or "")[:120]
    event_type = str(event.get("type") or "")[:60]
    obj = (event.get("data") or {}).get("object") or {}
    if not event_id or not event_type:
        return "invalid"

    try:
        with transaction.atomic():
            record = BillingEvent.objects.create(
                event_id=f"stripe:{event_id}",
                event_type=event_type,
                app_user_id=str((obj.get("metadata") or {}).get("bazkit_customer") or "")[:120],
                environment="production" if event.get("livemode") else "sandbox",
                payload=event,
            )
    except IntegrityError:
        return "duplicate"

    def finish(result):
        record.processed_at = timezone.now()
        record.result = result[:255]
        record.save(update_fields=["processed_at", "result"])
        return result

    # Ein Test-Ereignis darf nie ein echtes Konto freischalten und umgekehrt.
    if bool(event.get("livemode")) != stripe_api.live_mode():
        return finish("mode_mismatch_ignored")

    try:
        if event_type == "checkout.session.completed":
            account = _account_for_stripe_object(obj)
            if account is None:
                return finish("unknown_customer")
            if obj.get("customer"):
                account.stripe_customer_id = str(obj["customer"])[:80]
                account.save(update_fields=["stripe_customer_id", "updated_at"])
            if obj.get("subscription"):
                apply_stripe_subscription(account, stripe_api.retrieve_subscription(obj["subscription"]))
            return finish("synced")

        if event_type.startswith("customer.subscription."):
            account = _account_for_stripe_object(obj)
            if account is None:
                return finish("unknown_customer")
            apply_stripe_subscription(account, obj)
            return finish("synced")

        if event_type in {"invoice.paid", "invoice.payment_failed"}:
            customer = obj.get("customer")
            account = BillingAccount.objects.filter(stripe_customer_id=customer).first() if customer else None
            if account is None:
                return finish("unknown_customer")
            sync_stripe_customer(account)
            return finish("synced")
    except stripe_api.StripeError:
        record.delete()
        raise

    return finish("ignored")
