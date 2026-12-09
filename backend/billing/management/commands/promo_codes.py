from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from billing.models import PromoCode


class Command(BaseCommand):
    help = (
        "Freischalt-Codes verwalten.\n"
        "  promo_codes list\n"
        "  promo_codes create BAZKIT-TEST --days 90 --max 20 [--valid-days 60] [--label Tester]\n"
        "  promo_codes disable BAZKIT-TEST"
    )

    def add_arguments(self, parser):
        sub = parser.add_subparsers(dest="action", required=True)
        sub.add_parser("list", help="Alle Codes mit Nutzung anzeigen")

        create = sub.add_parser("create", help="Neuen Code anlegen")
        create.add_argument("code")
        create.add_argument("--days", type=int, default=90, help="Premium-Dauer in Tagen")
        create.add_argument("--max", type=int, default=None, help="Maximale Einlösungen")
        create.add_argument(
            "--valid-days", type=int, default=None, help="Code nur so viele Tage einlösbar"
        )
        create.add_argument("--label", default="", help="Interne Notiz")

        disable = sub.add_parser("disable", help="Code deaktivieren")
        disable.add_argument("code")

    def handle(self, *args, **options):
        action = options["action"]
        if action == "list":
            return self._list()
        if action == "create":
            return self._create(options)
        if action == "disable":
            return self._disable(options["code"])
        return None

    def _list(self):
        codes = PromoCode.objects.all()
        if not codes:
            self.stdout.write("Noch keine Codes angelegt.")
            return
        for promo in codes:
            used = promo.redemptions.count()
            limit = promo.max_redemptions if promo.max_redemptions is not None else "∞"
            valid = (
                timezone.localtime(promo.valid_until).strftime("%d.%m.%Y")
                if promo.valid_until else "unbegrenzt"
            )
            state = "aktiv" if promo.active else "deaktiviert"
            self.stdout.write(
                f"{promo.code:<20} {used}/{limit} eingelöst, {promo.duration_days} Tage Premium, "
                f"einlösbar bis {valid}, {state}  {promo.label}"
            )

    def _create(self, options):
        code = PromoCode.normalize(options["code"])
        if not code:
            raise CommandError("Bitte einen Code angeben.")
        if PromoCode.objects.filter(code=code).exists():
            raise CommandError(f"Den Code {code} gibt es schon.")
        if options["days"] <= 0:
            raise CommandError("--days muss größer als 0 sein.")
        valid_until = None
        if options["valid_days"]:
            valid_until = timezone.now() + timedelta(days=options["valid_days"])
        promo = PromoCode.objects.create(
            code=code,
            duration_days=options["days"],
            max_redemptions=options["max"],
            valid_until=valid_until,
            label=options["label"],
        )
        self.stdout.write(self.style.SUCCESS(
            f"Code {promo.code} angelegt: {promo.duration_days} Tage Premium, "
            f"max. {promo.max_redemptions or 'unbegrenzt'} Einlösungen."
        ))

    def _disable(self, raw_code):
        code = PromoCode.normalize(raw_code)
        updated = PromoCode.objects.filter(code=code).update(active=False)
        if not updated:
            raise CommandError(f"Code {code} nicht gefunden.")
        self.stdout.write(self.style.SUCCESS(f"Code {code} deaktiviert."))
