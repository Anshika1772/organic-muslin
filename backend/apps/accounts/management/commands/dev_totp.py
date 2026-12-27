"""
DEV-ONLY management command to print the current RFC 6238 TOTP code & enrollment
details for a local admin account (refuses to run in production).
"""
import pyotp
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.models import AdminUser
from apps.core.crypto import decrypt_secret


class Command(BaseCommand):
    help = "Print current TOTP code and parameters for a local dev admin account (DEV ONLY)."

    def add_arguments(self, parser):
        parser.add_argument("email", nargs="?", default="owner@omd.local", help="Admin email (default: owner@omd.local)")

    def handle(self, *args, **options):
        if getattr(settings, "IS_PRODUCTION", False) or not getattr(settings, "DEMO_MODE", False) or not getattr(settings, "DEBUG", False):
            raise CommandError("Refusing to run dev_totp outside local development mode.")

        email = options["email"].strip().lower()
        admin = AdminUser.objects.filter(email__iexact=email).first()
        if not admin:
            raise CommandError(f"Admin user not found: {email}")

        now = timezone.now()
        secret = decrypt_secret(admin.mfa_secret_enc)
        totp = pyotp.TOTP(secret)
        period = int(totp.interval)
        remaining = period - (int(now.timestamp()) % period)

        self.stdout.write(self.style.WARNING("DEV-ONLY TOTP HELPER (Never use in production)"))
        self.stdout.write(f"Admin:             {admin.email} (mfa_enabled={admin.mfa_enabled}, status={admin.status})")
        self.stdout.write(f"Manual Secret:     {secret}")
        self.stdout.write(f"Parameters:        SHA1 / {totp.digits} digits / {period}s window")
        self.stdout.write(f"Server UTC Time:   {now.isoformat()}")
        self.stdout.write(f"Seconds Remaining: {remaining}s")
        self.stdout.write(self.style.SUCCESS(f"Current Code:      {totp.at(now)}"))
