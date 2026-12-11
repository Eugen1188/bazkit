from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Gibt einem Konto Zugriff auf die Verwaltung in bazkit (oder nimmt ihn mit --remove)."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("--remove", action="store_true")

    def handle(self, *args, email, remove, **options):
        user = get_user_model().objects.filter(email__iexact=email.strip()).first()
        if user is None:
            raise CommandError(f"Kein Konto mit der E-Mail {email} gefunden.")
        user.is_staff = not remove
        user.save(update_fields=["is_staff"])
        state = "hat jetzt keinen" if remove else "hat jetzt"
        self.stdout.write(self.style.SUCCESS(f"{user.email} {state} Zugriff auf die Verwaltung."))
