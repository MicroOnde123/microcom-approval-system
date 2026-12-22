from django.db import migrations, models


def migrate_gentle_policy(apps, schema_editor):
    apps.get_model("core", "SeasonalAppearance").objects.using(schema_editor.connection.alias).filter(animation_policy="gentle").update(animation_policy="system")


class Migration(migrations.Migration):
    dependencies = [("core", "0006_seasonal_animation_policy")]
    operations = [
        migrations.RunPython(migrate_gentle_policy, migrations.RunPython.noop),
        migrations.AlterField(model_name="seasonalappearance", name="animation_policy", field=models.CharField(choices=[("enabled", "Enabled by default"), ("system", "Respect browser preferences"), ("disabled", "Disabled")], default="enabled", help_text="Enabled starts seasonal motion by default. Users can pause it. Respect browser preferences follows reduced-motion settings.", max_length=12, verbose_name="Animation policy")),
    ]
