from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from visa_app.models import Company, PublicFormLink


class LocalSetupCommandTests(TestCase):
    def test_init_local_is_idempotent_and_creates_default_link(self):
        call_command("init_local", optional=True, stdout=StringIO())
        call_command("init_local", optional=True, stdout=StringIO())

        company = Company.objects.get(slug="default-agency")
        self.assertEqual(company.status, "active")
        self.assertTrue(company.is_active)
        self.assertIsNotNone(company.default_public_link_id)
        self.assertEqual(
            PublicFormLink.objects.filter(company=company, title="Default").count(),
            1,
        )

    def test_favicon_is_available(self):
        response = self.client.get("/favicon.ico")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/svg+xml")
