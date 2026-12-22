"""
Public link security + behaviour tests for Stage 4.

Run: python3 manage.py test visa_app.tests.test_public_links -v 2
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from visa_app.models import (
    ApplicantProfile, Application, Company, CompanyMembership,
    Country, DocumentType, PublicFormLink, VisaCategory, VisaType,
)


class PublicLinkTest(TestCase):
    def setUp(self):
        User = get_user_model()

        # Two companies, each with a link
        self.company_a = Company.objects.create(name="Agency A", slug="agency-a", status="active")
        self.company_b = Company.objects.create(name="Agency B", slug="agency-b", status="active")

        self.link_a = PublicFormLink.objects.create(
            company=self.company_a, title="A Link", is_active=True,
        )
        self.link_b = PublicFormLink.objects.create(
            company=self.company_b, title="B Link", is_active=True,
        )

        # Admin user
        self.admin = User.objects.create_user("admin", password="testpass123", is_staff=True)
        CompanyMembership.objects.create(user=self.admin, company=self.company_a, role="admin")

        # Give permissions
        perms = Permission.objects.filter(
            content_type__app_label="visa_app",
            codename__in=["view_publicformlink", "add_publicformlink", "change_publicformlink"],
        )
        group = Group.objects.create(name="test:link-admin")
        group.permissions.set(perms)
        self.admin.groups.add(group)

        # Shared data
        self.profile = ApplicantProfile.objects.create(slug="student", name="Student", is_active=True)
        self.country = Country.objects.create(
            name="India", slug="india", iso_code="IN",
            region="Other Destinations", is_active=True,
        )
        self.category = VisaCategory.objects.create(
            slug="student-study", name="Student / Study", is_active=True,
        )
        self.visa_type = VisaType.objects.create(
            country=self.country, category=self.category,
            name="India Student Visa", slug="india-student", is_active=True,
        )
        self.doc_type = DocumentType.objects.create(
            slug="passport", name="Passport", document_group="identity",
        )

    # ---------- Public form access ----------

    def test_valid_link_renders_form(self):
        response = self.client.get(f"/f/{self.link_a.token}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.company_a.name)

    def test_inactive_link_returns_404(self):
        self.link_a.is_active = False
        self.link_a.save()
        response = self.client.get(f"/f/{self.link_a.token}/")
        self.assertEqual(response.status_code, 404)

    def test_expired_link_returns_404(self):
        self.link_a.expires_at = timezone.now() - timedelta(hours=1)
        self.link_a.save()
        response = self.client.get(f"/f/{self.link_a.token}/")
        self.assertEqual(response.status_code, 404)

    def test_unknown_token_returns_404(self):
        response = self.client.get("/f/nonexistenttoken123456789/")
        self.assertEqual(response.status_code, 404)

    def test_suspended_company_link_returns_404(self):
        self.company_a.status = "suspended"
        self.company_a.save()
        response = self.client.get(f"/f/{self.link_a.token}/")
        self.assertEqual(response.status_code, 404)

    # ---------- Routing isolation ----------

    def test_link_a_shows_company_a_not_company_b(self):
        response = self.client.get(f"/f/{self.link_a.token}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["company"].id, self.company_a.id)

    def test_link_b_shows_company_b(self):
        response = self.client.get(f"/f/{self.link_b.token}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["company"].id, self.company_b.id)

    # ---------- Backward compat ----------

    def test_apply_slug_keeps_meaningful_url_and_uses_default_link(self):
        self.company_a.default_public_link = self.link_a
        self.company_a.save()
        response = self.client.get(f"/apply/{self.company_a.slug}/", follow=False)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["company"].id, self.company_a.id)
        self.assertEqual(response.context["public_link"].id, self.link_a.id)

    def test_apply_and_track_slug_pages_require_active_company(self):
        response = self.client.get(f"/apply/{self.company_a.slug}/", follow=False)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get(f"/apply/{self.company_a.slug}/track/").status_code, 200)

        self.company_a.status = "suspended"
        self.company_a.save()
        self.assertEqual(self.client.get(f"/apply/{self.company_a.slug}/").status_code, 404)
        self.assertEqual(self.client.get(f"/apply/{self.company_a.slug}/track/").status_code, 404)

    def test_homepage_links_to_an_active_company(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'/apply/{self.company_a.slug}/')
        self.assertContains(response, f'/apply/{self.company_a.slug}/track/')

    # ---------- Management ----------

    def test_staff_can_view_own_links_only(self):
        self.client.login(username="admin", password="testpass123")
        response = self.client.get(reverse("manage_public_links"))
        self.assertEqual(response.status_code, 200)
        link_ids = [l.pk for l in response.context["links"]]
        self.assertIn(self.link_a.pk, link_ids)
        self.assertNotIn(self.link_b.pk, link_ids)

    def test_staff_cannot_edit_other_company_link(self):
        self.client.login(username="admin", password="testpass123")
        response = self.client.get(reverse("edit_public_link", args=[self.link_b.pk]))
        self.assertEqual(response.status_code, 403)
