"""Initialize safe, repeatable local development data."""

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from visa_app.models import Company, PublicFormLink


class Command(BaseCommand):
    help = "Seed local reference data and create the default agency link."

    def add_arguments(self, parser):
        parser.add_argument("--company-slug", default="default-agency")
        parser.add_argument("--optional", action="store_true")

    @transaction.atomic
    def handle(self, *args, **options):
        company_slug = options["company_slug"]
        call_command(
            "seed_all",
            company_slug=company_slug,
            optional=options["optional"],
        )

        company = Company.objects.get(slug=company_slug)
        link = company.default_public_link
        if link is None:
            link = PublicFormLink.objects.filter(
                company=company, title="Default", is_active=True
            ).first()
            if link is None:
                link = PublicFormLink.objects.create(
                    company=company, title="Default", is_active=True
                )
            Company.objects.filter(pk=company.pk).update(default_public_link=link)

        self.stdout.write(
            self.style.SUCCESS(
                f"Local data ready: /apply/{company.slug}/ and /f/{link.token}/"
            )
        )
