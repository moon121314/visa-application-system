from django.apps import AppConfig


class VisaAppConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "visa_app"

    def ready(self):
        from django.db.models.signals import post_migrate

        post_migrate.connect(self._ensure_agency_groups, sender=self)

        # NEW: Register company → public link signal
        from . import signals  # noqa: F401

    def _ensure_agency_groups(self, sender, **kwargs):
        """
        Runs after every `migrate`. Idempotent.
        Creates agency:<slug>:admin and agency:<slug>:staff groups per company.
        """
        try:
            from django.contrib.auth.models import Group, Permission
            from .models import Company, CompanyMembership
        except Exception:
            return

        if not Permission.objects.filter(content_type__app_label="visa_app").exists():
            return

        visa_perms = Permission.objects.filter(content_type__app_label="visa_app")

        staff_codenames = [
            "view_application",
            "add_application",
            "change_application",
            "view_applicationdocument",
            "add_applicationdocument",
            "change_applicationdocument",
            "view_applicationdocumentrequirement",
            "view_applicationnote",
            "view_applicantprofile",
            "view_country",
            "view_visacategory",
            "view_visatype",
            "view_documentrequirement",
            "view_company",
            "view_publicformlink",
        ]
        staff_perms = visa_perms.filter(codename__in=staff_codenames)

        for company in Company.objects.all():
            admin_group, _ = Group.objects.get_or_create(
                name=f"agency:{company.slug}:admin"
            )
            staff_group, _ = Group.objects.get_or_create(
                name=f"agency:{company.slug}:staff"
            )
            admin_group.permissions.set(visa_perms)
            staff_group.permissions.set(staff_perms)

        for membership in CompanyMembership.objects.select_related("user", "company"):
            if not membership.company_id:
                continue
            try:
                group_name = f"agency:{membership.company.slug}:{membership.role}"
                group = Group.objects.get(name=group_name)
                membership.user.groups.add(group)
            except Group.DoesNotExist:
                pass
            except Exception:
                pass
