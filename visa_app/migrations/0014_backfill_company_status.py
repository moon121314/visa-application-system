from django.db import migrations


def backfill_status(apps, schema_editor):
    Company = apps.get_model("visa_app", "Company")
    # is_active=True → status="active"
    Company.objects.filter(is_active=True).update(status="active")
    # is_active=False → status="suspended"
    Company.objects.filter(is_active=False).update(status="suspended")


def reverse_backfill(apps, schema_editor):
    Company = apps.get_model("visa_app", "Company")
    Company.objects.filter(status="active").update(is_active=True)
    Company.objects.filter(status__in=["suspended", "archived"]).update(is_active=False)


class Migration(migrations.Migration):

    dependencies = [
        ("visa_app", "0013_company_status_fields"),
    ]

    operations = [
        migrations.RunPython(backfill_status, reverse_backfill),
    ]
