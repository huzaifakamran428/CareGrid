from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('food_live', '0008_restaurant_listing_lifecycle')]

    operations = [
        migrations.AddField(
            model_name='foodlisting',
            name='suspension_reason',
            field=models.CharField(blank=True, max_length=500),
        ),
    ]
