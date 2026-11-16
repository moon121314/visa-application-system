from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("visa_app", "0017_company_default_link"),
    ]

    operations = [
        migrations.AddField(
            model_name="application",
            name="public_link",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="applications",
                to="visa_app.publicformlink",
            ),
        ),
    ]
