from django.db import migrations, models


def forward(apps, schema_editor):
    """child_1 → child (sort_order=0), child_2 → child (sort_order=1)."""
    FM = apps.get_model("visa_app", "FamilyMember")
    china_ids = (
        FM.objects
        .filter(relation__in=["child_1", "child_2"])
        .values_list("china_info_id", flat=True)
        .distinct()
    )
    for cid in china_ids:
        children = list(
            FM.objects.filter(china_info_id=cid, relation__in=["child_1", "child_2"]).order_by("relation")
        )
        for i, fm in enumerate(children):
            fm.relation = "child"
            fm.sort_order = i
            fm.save(update_fields=["relation", "sort_order"])


def backward(apps, schema_editor):
    """Reverse: child sort_order 0→child_1, 1→child_2. Others (≥2) left as 'child'."""
    FM = apps.get_model("visa_app", "FamilyMember")
    for fm in FM.objects.filter(relation="child", sort_order=0):
        fm.relation = "child_1"
        fm.save(update_fields=["relation"])
    for fm in FM.objects.filter(relation="child", sort_order=1):
        fm.relation = "child_2"
        fm.save(update_fields=["relation"])


class Migration(migrations.Migration):
    dependencies = [
        ("visa_app", "0004_application_family_profile_fields"),
    ]

    operations = [
        migrations.AddField(
            "familymember", "sort_order",
            models.PositiveIntegerField(default=0),
        ),
        migrations.AlterUniqueTogether(
            name="familymember", unique_together=set(),
        ),
        migrations.AlterField(
            model_name="familymember", name="relation",
            field=models.CharField(
                choices=[("father", "Father"), ("mother", "Mother"),
                         ("spouse", "Spouse"), ("child", "Child")],
                max_length=20,
            ),
        ),
        migrations.AlterModelOptions(
            name="familymember",
            options={"ordering": ["relation", "sort_order"]},
        ),
        migrations.RunPython(forward, backward),
    ]