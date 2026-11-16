from django.core.management.base import BaseCommand

from visa_app.seed import seed_demo_data, seed_phase3_data


class Command(BaseCommand):
    help = "Seed base data and real agency checklists."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset", action="store_true", help="Delete all requirements first."
        )

    def handle(self, *args, **options):
        seed_demo_data()
        summary = seed_phase3_data(reset=options["reset"])
        if summary["reset_deleted"]:
            self.stdout.write(
                self.style.WARNING(
                    f"Reset: deleted {summary['reset_deleted']} requirement rows."
                )
            )
        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded: {summary['profiles']} profiles, "
                f"{summary['document_types']} document types, "
                f"{summary['requirements']} requirements."
            )
        )
