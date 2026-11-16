"""Audit which country+category+visa_type+profile combos are missing documents.

Usage:
    python manage.py audit_checklists
    python manage.py audit_checklists --verbose
"""

from django.core.management.base import BaseCommand

from visa_app.models import (
    ApplicantProfile,
    Country,
    VisaCategory,
    VisaType,
)
from visa_app.views import _get_requirements


class Command(BaseCommand):
    help = (
        "Report every country/category/visa_type/profile combo with an empty checklist."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--verbose",
            action="store_true",
            help="Also list combos that DO have documents.",
        )

    def handle(self, *args, **options):
        verbose = options["verbose"]

        countries = Country.objects.filter(is_active=True).order_by(
            "sort_order", "name"
        )
        categories = VisaCategory.objects.filter(is_active=True)
        profiles = ApplicantProfile.objects.filter(is_active=True)
        visas = VisaType.objects.filter(is_active=True).select_related(
            "country", "category"
        )

        total, empty, full = 0, 0, 0
        empty_by_country = {}

        for country in countries:
            for category in categories:
                cat_visas = visas.filter(country=country, category=category)
                if not cat_visas.exists():
                    continue
                for visa_type in cat_visas:
                    for profile in profiles:
                        total += 1
                        reqs = _get_requirements(country, category, visa_type, profile)
                        count = reqs.count()
                        if count == 0:
                            empty += 1
                            empty_by_country.setdefault(country.name, []).append(
                                f"{category.name} / {visa_type.name} / {profile.name}"
                            )
                        else:
                            full += 1
                            if verbose:
                                self.stdout.write(
                                    f"  ✓ {country.name} / {category.name} / "
                                    f"{visa_type.name} / {profile.name}: {count} docs"
                                )

        # Summary
        self.stdout.write("")
        self.stdout.write(
            self.style.MIGRATE_HEADING("═════════════════════════════════════")
        )
        self.stdout.write(self.style.MIGRATE_HEADING(" Checklist Audit Results"))
        self.stdout.write(
            self.style.MIGRATE_HEADING("═════════════════════════════════════")
        )
        self.stdout.write(f"  Total combinations : {total}")
        self.stdout.write(f"  With documents     : {full}")
        self.stdout.write(f"  Empty              : {empty}")

        if empty == 0:
            self.stdout.write("")
            self.stdout.write(self.style.SUCCESS("✓ All combinations have documents."))
            return

        self.stdout.write("")
        self.stdout.write(self.style.WARNING("Empty combinations by country:"))
        for country_name, combos in empty_by_country.items():
            self.stdout.write(f"\n  {country_name} ({len(combos)} empty):")
            for combo in combos[:5]:
                self.stdout.write(f"    • {combo}")
            if len(combos) > 5:
                self.stdout.write(f"    ... and {len(combos) - 5} more")

        self.stdout.write("")
        self.stdout.write(
            self.style.WARNING("Fix: run  python manage.py seed_demo --reset")
        )
