from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('food_live', '0009_collectionrequest_direction_and_more')]

    operations = [
        migrations.AddField(
            model_name='foodlisting',
            name='suspension_reason',
            field=models.CharField(blank=True, max_length=500),
        ),
    ]
