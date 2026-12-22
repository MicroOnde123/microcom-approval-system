from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("core", "0007_tropical_animation_policy")]
    operations = [migrations.AddField(model_name="seasonalappreciation", name="dashboard_celebrated", field=models.BooleanField(default=False))]
