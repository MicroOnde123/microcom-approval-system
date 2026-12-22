from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("core", "0005_seasonalappreciation")]
    operations = [migrations.AddField(model_name="seasonalappearance", name="animation_policy", field=models.CharField(choices=[("system", "System preference"), ("gentle", "Gentle seasonal effects"), ("disabled", "Disabled")], default="system", help_text="System preference respects reduced motion. Gentle effects permit subtle lighting. Disabled keeps all decorations static.", max_length=12, verbose_name="Animation policy"))]
