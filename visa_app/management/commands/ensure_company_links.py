"""
Ensure every Company has a default PublicFormLink.
Idempotent — safe to run any time.

Usage:
    python3 manage.py ensure_company_links
    python3 manage.py ensure_company_links --dry-run
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from visa_app.models import Company, PublicFormLink


class Command(BaseCommand):
    help = "Create default PublicFormLink for companies missing one."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    @transaction.atomic
    def handle(self, *args, **options):
        dry = options["dry_run"]
        created = 0
        skipped = 0

        for company in Company.objects.all():
            if company.default_public_link_id:
                skipped += 1
                continue

            if dry:
                self.stdout.write(
                    f"  [DRY] would create link for {company.slug} ({company.name})"
                )
                created += 1
                continue

            link = PublicFormLink.objects.create(
                company=company,
                title="Default",
                is_active=True,
            )
            Company.objects.filter(pk=company.pk).update(default_public_link=link)
            self.stdout.write(
                self.style.SUCCESS(f"  ✓ {company.slug} → /f/{link.token}/")
            )
            created += 1

        self.stdout.write("")
        if dry:
            self.stdout.write(self.style.WARNING(
                f"[DRY RUN] {created} would be created, {skipped} already had links"
            ))
        else:
            self.stdout.write(self.style.SUCCESS(
                f"Done. {created} created, {skipped} skipped."
            ))
