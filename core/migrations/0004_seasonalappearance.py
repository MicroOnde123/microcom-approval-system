from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("core", "0003_site")]
    operations = [migrations.CreateModel(name="SeasonalAppearance", fields=[("id", models.PositiveSmallIntegerField(default=1, editable=False, primary_key=True, serialize=False)), ("enabled", models.BooleanField(default=False)), ("theme", models.CharField(choices=[("christmas", "Christmas"), ("new_year", "New Year")], default="christmas", max_length=12))], options={"verbose_name": "Seasonal appearance", "verbose_name_plural": "Seasonal appearance", "constraints": [models.CheckConstraint(condition=models.Q(pk=1), name="core_single_seasonal_appearance")]})]
