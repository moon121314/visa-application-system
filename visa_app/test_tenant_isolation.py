"""
Tenant isolation + superuser audit tests for Stage 3.

Run: python3 manage.py test visa_app.tests.test_tenant_isolation
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from django.urls import reverse

from visa_app.models import (
    ApplicantProfile,
    Application,
    ApplicationDocument,
    AuditLog,
    Company,
    CompanyMembership,
    Country,
    DocumentRequirement,
    DocumentType,
    VisaCategory,
    VisaType,
)


class TenantIsolationTest(TestCase):
    def setUp(self):
        User = get_user_model()

        # Two isolated agencies
        self.company_a = Company.objects.create(
            name="Agency A", slug="agency-a", status="active"
        )
        self.company_b = Company.objects.create(
            name="Agency B", slug="agency-b", status="active"
        )

        # Users
        self.user_a = User.objects.create_user(
            "usera", password="testpass123", is_staff=True
        )
        self.user_b = User.objects.create_user(
            "userb", password="testpass123", is_staff=True
        )
        self.root = User.objects.create_superuser(
            "root", "root@example.com", "testpass123"
        )
        self.staff_no_company = User.objects.create_user(
            "loner", password="testpass123", is_staff=True
        )

        CompanyMembership.objects.create(
            user=self.user_a, company=self.company_a, role="staff"
        )
        CompanyMembership.objects.create(
            user=self.user_b, company=self.company_b, role="staff"
        )

        # Give user_a and user_b the needed permissions via groups
        perms = Permission.objects.filter(
            content_type__app_label="visa_app",
            codename__in=[
                "view_application",
                "change_application",
                "view_applicationdocument",
                "view_documentrequirement",
                "change_documentrequirement",
                "view_companymembership",
                "change_companymembership",
            ],
        )
        group_a = Group.objects.create(name="test:agency-a")
        group_a.permissions.set(perms)
        self.user_a.groups.add(group_a)

        group_b = Group.objects.create(name="test:agency-b")
        group_b.permissions.set(perms)
        self.user_b.groups.add(group_b)

        # Shared reference data
        self.profile = ApplicantProfile.objects.create(
            slug="student", name="Student", is_active=True
        )
        self.country = Country.objects.create(
            name="India",
            slug="india",
            iso_code="IN",
            region="Other Destinations",
            is_active=True,
        )
        self.category = VisaCategory.objects.create(
            slug="student-study", name="Student / Study", is_active=True
        )
        self.visa_type = VisaType.objects.create(
            country=self.country,
            category=self.category,
            name="India Student Visa",
            slug="india-student",
            is_active=True,
        )

        # One application + one document per company
        self.app_a = Application.objects.create(
            company=self.company_a,
            profile=self.profile,
            country=self.country,
            category=self.category,
            visa_type=self.visa_type,
            full_name="Alice A",
            phone="01711111111",
            passport_number="A11111111",
            national_id_number="1234567890",
            gender="male",
            status="submitted",
        )
        self.app_b = Application.objects.create(
            company=self.company_b,
            profile=self.profile,
            country=self.country,
            category=self.category,
            visa_type=self.visa_type,
            full_name="Bob B",
            phone="01722222222",
            passport_number="B22222222",
            national_id_number="1234567891",
            gender="male",
            status="submitted",
        )

    # ---------- Isolation ----------

    def test_staff_cannot_view_other_company_application(self):
        self.client.login(username="usera", password="testpass123")
        url = reverse("visa_application_detail", args=[self.app_b.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_staff_can_view_own_company_application(self):
        self.client.login(username="usera", password="testpass123")
        url = reverse("visa_application_detail", args=[self.app_a.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def test_staff_cannot_download_other_company_document(self):
        self.client.login(username="usera", password="testpass123")
        # Create a fake document attached to app_b
        doc_b = ApplicationDocument.objects.create(
            application=self.app_b,
            document_name="Passport",
            original_filename="passport.pdf",
            file="visa_documents/test.pdf",
        )
        url = reverse("secure_document_download", args=[doc_b.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_staff_cannot_print_other_company_application(self):
        self.client.login(username="usera", password="testpass123")
        url = reverse("application_print", args=[self.app_b.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_application_list_only_shows_own_company(self):
        self.client.login(username="usera", password="testpass123")
        response = self.client.get(reverse("application_list"))
        self.assertEqual(response.status_code, 200)
        apps = list(response.context["applications"])
        app_ids = [a.pk for a in apps]
        self.assertIn(self.app_a.pk, app_ids)
        self.assertNotIn(self.app_b.pk, app_ids)

    def test_staff_without_membership_denied(self):
        self.client.login(username="loner", password="testpass123")
        response = self.client.get(reverse("application_list"))
        # PermissionDenied → 403
        self.assertEqual(response.status_code, 403)

    # ---------- Superuser access + audit ----------

    def test_superuser_can_view_any_application(self):
        self.client.login(username="root", password="testpass123")
        url = reverse("visa_application_detail", args=[self.app_b.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def test_superuser_access_creates_audit_log(self):
        self.client.login(username="root", password="testpass123")
        AuditLog.objects.all().delete()  # clear any baseline
        url = reverse("visa_application_detail", args=[self.app_a.pk])
        self.client.get(url)
        # At least one superuser.view_application entry should exist
        logs = AuditLog.objects.filter(
            user=self.root,
            action="superuser.view_application",
            target_id=str(self.app_a.pk),
        )
        self.assertTrue(logs.exists())

    def test_superuser_print_creates_audit_log(self):
        self.client.login(username="root", password="testpass123")
        AuditLog.objects.all().delete()
        url = reverse("application_print", args=[self.app_a.pk])
        self.client.get(url)
        self.assertTrue(
            AuditLog.objects.filter(
                user=self.root,
                action="superuser.print_application",
            ).exists()
        )

    # ---------- Permission enforcement ----------

    def test_edit_requirement_requires_change_permission(self):
        # Create a bare staff user in company_a WITHOUT change_documentrequirement
        User = get_user_model()
        bare = User.objects.create_user("bare", password="testpass123", is_staff=True)
        CompanyMembership.objects.create(
            user=bare, company=self.company_a, role="staff"
        )

        self.client.login(username="bare", password="testpass123")
        response = self.client.get(reverse("add_requirement"))
        self.assertEqual(response.status_code, 403)

    def test_manage_staff_requires_change_permission(self):
        User = get_user_model()
        bare = User.objects.create_user("bare2", password="testpass123", is_staff=True)
        CompanyMembership.objects.create(
            user=bare, company=self.company_a, role="staff"
        )

        self.client.login(username="bare2", password="testpass123")
        response = self.client.get(reverse("manage_staff"))
        self.assertEqual(response.status_code, 403)

    def test_suspended_company_blocks_public_form(self):
        self.company_a.status = "suspended"
        self.company_a.save()
        response = self.client.get(f"/apply/{self.company_a.slug}/")
        self.assertEqual(response.status_code, 404)
