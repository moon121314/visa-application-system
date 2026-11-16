from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("visa_app", "0016_public_form_link"),
    ]

    operations = [
        migrations.AddField(
            model_name="company",
            name="default_public_link",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="default_for_company",
                to="visa_app.publicformlink",
            ),
        ),
    ]
