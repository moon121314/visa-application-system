from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from visa_app.models import (
    ApplicantProfile,
    Country,
    DocumentRequirement,
    DocumentType,
)


ALL = ("student", "business-owner", "employee")
BUSINESS = ("business-owner",)
BUSINESS_EMPLOYEE = ("business-owner", "employee")
STUDENT = ("student",)
EMPLOYEE = ("employee",)

# Each entry: document type slug, title, group, applicable profiles.
DOCS = {
    "original-passport": (
        "Original Passport", "identity", ALL
    ),
    "passport-photograph": (
        "Photo (matte paper)", "identity", ALL
    ),
    "national-id-copy": (
        "NID Copy", "identity", ALL
    ),
    "trade-license": (
        "Trade License", "business", BUSINESS
    ),
    "company-letterhead": (
        "Company Pad", "business", BUSINESS
    ),
    "visiting-card": (
        "Visiting Card", "business", BUSINESS
    ),
    "personal-bank-statement": (
        "Bank Statement", "financial", BUSINESS_EMPLOYEE
    ),
    "bank-solvency-certificate": (
        "Bank Solvency", "financial", BUSINESS
    ),
    "student-id-card": (
        "Student ID Card", "education", STUDENT
    ),
    "noc-letter": (
        "NOC Letter", "employment", EMPLOYEE
    ),
    "salary-certificate": (
        "Salary Certificate", "employment", EMPLOYEE
    ),
    "tin-certificate": (
        "TIN Certificate", "financial", BUSINESS
    ),
    "income-tax-return": (
        "Income Tax Certificate", "financial", BUSINESS
    ),
    "personal-information": (
        "Personal Information", "identity", ALL
    ),
    "confirmed-air-ticket": (
        "Confirmed Air Ticket", "travel", ALL
    ),
}

FOUR_COUNTRY_DOCS = (
    "original-passport",
    "passport-photograph",
    "trade-license",
    "company-letterhead",
    "visiting-card",
    "personal-bank-statement",
    "bank-solvency-certificate",
    "student-id-card",
    "noc-letter",
    "salary-certificate",
    "tin-certificate",
    "income-tax-return",
)

CHINA_DOCS = (
    "original-passport",
    "passport-photograph",
    "trade-license",
    "company-letterhead",
    "visiting-card",
    "personal-bank-statement",
    "bank-solvency-certificate",
    "tin-certificate",
    "income-tax-return",
    "national-id-copy",
    "student-id-card",
    "salary-certificate",
    "personal-information",
    "noc-letter",
    "confirmed-air-ticket",
)

COUNTRY_DATA = {
    "china": ("China", "CN", "East Asia", CHINA_DOCS),
    "malaysia": ("Malaysia", "MY", "Southeast Asia", FOUR_COUNTRY_DOCS),
    "singapore": ("Singapore", "SG", "Southeast Asia", FOUR_COUNTRY_DOCS),
    "thailand": ("Thailand", "TH", "Southeast Asia", FOUR_COUNTRY_DOCS),
    "indonesia": ("Indonesia", "ID", "Southeast Asia", FOUR_COUNTRY_DOCS),
}


class Command(BaseCommand):
    help = (
        "Preview or create shared global visa checklist requirements. "
        "Preview is the default; use --apply to write."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Create missing global records. Existing records are never updated.",
        )

    def handle(self, *args, **options):
        apply_changes = options["apply"]

        profiles = {
            profile.slug: profile
            for profile in ApplicantProfile.objects.filter(
                slug__in=ALL,
                is_active=True,
            )
        }

        missing_profiles = set(ALL) - set(profiles)
        if missing_profiles:
            raise CommandError(
                "Missing active applicant profiles: "
                + ", ".join(sorted(missing_profiles))
            )

        self.stdout.write(
            self.style.WARNING(
                "MODE: APPLY - database writes enabled"
                if apply_changes
                else "MODE: PREVIEW ONLY - database will not be changed"
            )
        )

        if apply_changes:
            with transaction.atomic():
                self._process(profiles, True)
        else:
            self._process(profiles, False)

    def _process(self, profiles, apply_changes):
        countries = {}

        for slug, (name, iso, region, _) in COUNTRY_DATA.items():
            country = Country.objects.filter(slug=slug).first()

            if country:
                countries[slug] = country
                self.stdout.write(f"COUNTRY EXISTS: {name}")
            elif apply_changes:
                country = Country.objects.create(
                    name=name,
                    slug=slug,
                    iso_code=iso,
                    region=region,
                    is_active=True,
                )
                countries[slug] = country
                self.stdout.write(self.style.SUCCESS(
                    f"COUNTRY CREATED: {name}"
                ))
            else:
                self.stdout.write(self.style.WARNING(
                    f"WOULD CREATE COUNTRY: {name} ({slug})"
                ))

        required_slugs = set(DOCS)
        document_types = {
            item.slug: item
            for item in DocumentType.objects.filter(
                slug__in=required_slugs
            )
        }

        for slug in sorted(required_slugs):
            if slug in document_types:
                self.stdout.write(f"DOCUMENT TYPE EXISTS: {slug}")
                continue

            title, group, _ = DOCS[slug]

            if apply_changes:
                item = DocumentType.objects.create(
                    slug=slug,
                    name=title,
                    document_group=group,
                    is_active=True,
                )
                document_types[slug] = item
                self.stdout.write(self.style.SUCCESS(
                    f"DOCUMENT TYPE CREATED: {slug}"
                ))
            else:
                self.stdout.write(self.style.WARNING(
                    f"WOULD CREATE DOCUMENT TYPE: {slug} ({title})"
                ))

        if not apply_changes:
            self._preview_requirements(countries, document_types)
            return

        # TIN and Income Tax are also required for Business Owners
        # in every other active country, as previously confirmed.
        country_docs = {}

        for country_slug, (_, _, _, doc_slugs) in COUNTRY_DATA.items():
            country_docs[country_slug] = list(doc_slugs)

        for country in Country.objects.filter(is_active=True):
            country_docs.setdefault(country.slug, [])
            country_docs[country.slug].extend(
                ["tin-certificate", "income-tax-return"]
            )

        created = 0
        skipped = 0

        for country_slug, doc_slugs in country_docs.items():
            country = countries.get(country_slug)

            if country is None:
                country = Country.objects.get(slug=country_slug)
                countries[country_slug] = country

            # Preserve order while removing repeated slugs.
            doc_slugs = list(dict.fromkeys(doc_slugs))

            for position, doc_slug in enumerate(doc_slugs, start=1):
                doc_type = document_types.get(doc_slug)

                if doc_type is None:
                    doc_type = DocumentType.objects.get(slug=doc_slug)
                    document_types[doc_slug] = doc_type

                existing = DocumentRequirement.objects.filter(
                    company__isnull=True,
                    country=country,
                    visa_type__isnull=True,
                    category__isnull=True,
                    document_type=doc_type,
                ).first()

                if existing:
                    skipped += 1
                    self.stdout.write(
                        f"SKIP EXISTING GLOBAL: {country.name} / {doc_slug}"
                    )
                    continue

                title, _, profile_slugs = DOCS[doc_slug]

                requirement = DocumentRequirement.objects.create(
                    company=None,
                    country=country,
                    visa_type=None,
                    category=None,
                    document_type=doc_type,
                    title=title,
                    description="",
                    is_required=True,
                    requirement_type="mandatory",
                    sort_order=position * 10,
                    is_active=True,
                    visible_to_client=True,
                )
                requirement.required_for_profiles.set(
                    [profiles[slug] for slug in profile_slugs]
                )

                created += 1
                self.stdout.write(self.style.SUCCESS(
                    f"CREATED GLOBAL: {country.name} / {title}"
                ))

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS(
            f"Finished. Created: {created}; skipped existing: {skipped}."
        ))

    def _preview_requirements(self, countries, document_types):
        total_create = 0
        total_skip = 0

        country_docs = {}

        for country_slug, (_, _, _, doc_slugs) in COUNTRY_DATA.items():
            country_docs[country_slug] = list(doc_slugs)

        for country in Country.objects.filter(is_active=True):
            country_docs.setdefault(country.slug, [])
            country_docs[country.slug].extend(
                ["tin-certificate", "income-tax-return"]
            )

        self.stdout.write("")
        self.stdout.write("GLOBAL REQUIREMENT PREVIEW:")

        for country_slug, doc_slugs in country_docs.items():
            country = countries.get(country_slug)

            if country is None:
                country = Country.objects.filter(slug=country_slug).first()

            if country is None:
                country_name = COUNTRY_DATA.get(
                    country_slug,
                    (country_slug, None, None, None),
                )[0]

                self.stdout.write(
                    f"  COUNTRY WILL BE CREATED FIRST: {country_name}"
                )

                for doc_slug in dict.fromkeys(doc_slugs):
                    total_create += 1
                    self.stdout.write(
                        f"  WOULD CREATE: {country_name} / {doc_slug}"
                    )
                continue

            for doc_slug in dict.fromkeys(doc_slugs):
                doc_type = document_types.get(doc_slug)

                if doc_type is None:
                    doc_type = DocumentType.objects.filter(
                        slug=doc_slug
                    ).first()

                if doc_type is None:
                    total_create += 1
                    self.stdout.write(
                        f"  WOULD CREATE: {country.name} / {doc_slug}"
                    )
                    continue

                exists = DocumentRequirement.objects.filter(
                    company__isnull=True,
                    country=country,
                    visa_type__isnull=True,
                    category__isnull=True,
                    document_type=doc_type,
                ).exists()

                if exists:
                    total_skip += 1
                    self.stdout.write(
                        f"  SKIP EXISTING: {country.name} / {doc_slug}"
                    )
                else:
                    total_create += 1
                    self.stdout.write(
                        f"  WOULD CREATE: {country.name} / {doc_slug}"
                    )

        self.stdout.write("")
        self.stdout.write(
            f"Preview totals: {total_create} would be created; "
            f"{total_skip} existing global requirements would be skipped."
        )
        self.stdout.write(
            "No database records were changed. Use --apply only after "
            "reviewing this preview."
        )
