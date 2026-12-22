from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [("core", "0004_seasonalappearance"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [migrations.CreateModel(name="SeasonalAppreciation", fields=[("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")), ("theme", models.CharField(max_length=12)), ("period", models.PositiveIntegerField()), ("word_index", models.PositiveSmallIntegerField()), ("opened", models.BooleanField(default=False)), ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL))], options={"constraints": [models.UniqueConstraint(fields=("user", "theme", "period"), name="core_unique_seasonal_appreciation")]})]
