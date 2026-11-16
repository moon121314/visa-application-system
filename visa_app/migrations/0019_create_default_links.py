import secrets

from django.db import migrations


def create_default_links(apps, schema_editor):
    Company = apps.get_model("visa_app", "Company")
    PublicFormLink = apps.get_model("visa_app", "PublicFormLink")

    for company in Company.objects.all():
        if company.default_public_link_id:
            continue
        # Check if a default link already exists by title
        existing = PublicFormLink.objects.filter(
            company=company, title="Default"
        ).first()
        if existing:
            company.default_public_link = existing
            company.save(update_fields=["default_public_link"])
            continue

        link = PublicFormLink.objects.create(
            company=company,
            token=secrets.token_urlsafe(24),
            title="Default",
            is_active=True,
        )
        company.default_public_link = link
        company.save(update_fields=["default_public_link"])


def reverse_create_default_links(apps, schema_editor):
    Company = apps.get_model("visa_app", "Company")
    Company.objects.update(default_public_link=None)
    # Don't delete the links themselves — only unlink.
    # Rolling back further will drop the table via 0017.


class Migration(migrations.Migration):

    dependencies = [
        ("visa_app", "0018_application_public_link"),
    ]

    operations = [
        migrations.RunPython(create_default_links, reverse_create_default_links),
    ]
