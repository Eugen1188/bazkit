from rest_framework import serializers

from .models import CancellationRequest


class CancellationRequestSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, trim_whitespace=True)
    # Angemeldete Nutzer kündigen ihr eigenes Konto; die Adresse kommt dann
    # aus dem Konto. Ohne Anmeldung ist sie Pflicht (siehe View).
    email = serializers.EmailField(max_length=254, required=False, allow_blank=True)
    cancellation_type = serializers.ChoiceField(
        choices=[choice for choice, _label in CancellationRequest.TYPE_CHOICES],
        default=CancellationRequest.TYPE_ORDINARY,
    )
    reason = serializers.CharField(max_length=2000, required=False, allow_blank=True)


class WithdrawalRequestSerializer(serializers.Serializer):
    """Nur die nach § 356a Abs. 2 BGB zulässigen Angaben; kein Grund."""

    name = serializers.CharField(max_length=150, trim_whitespace=True)
    email = serializers.EmailField(max_length=254, required=False, allow_blank=True)
    contract = serializers.ChoiceField(
        choices=["premium_monthly", "premium_yearly", "premium"], default="premium"
    )
