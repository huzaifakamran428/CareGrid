from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('food_live', '0007_stock_transaction_metadata')]

    operations = [
        migrations.AddField(model_name='foodlisting', name='food_type',
                            field=models.CharField(blank=True, max_length=60)),
        migrations.AddField(model_name='foodlisting', name='description',
                            field=models.CharField(blank=True, max_length=500)),
        migrations.AddField(model_name='foodlisting', name='pickup_from',
                            field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name='foodlisting', name='submission_key',
                            field=models.UUIDField(blank=True, null=True)),
        migrations.AddField(model_name='foodlisting', name='submission_digest',
                            field=models.CharField(blank=True, max_length=64)),
        migrations.AddField(model_name='foodlisting', name='version',
                            field=models.PositiveIntegerField(default=1)),
        migrations.AddField(model_name='foodlisting', name='withdrawal_reason',
                            field=models.CharField(blank=True, max_length=500)),
        migrations.AddConstraint(model_name='foodlisting', constraint=models.UniqueConstraint(
            fields=('restaurant', 'submission_key'), name='food_listing_unique_submission')),
    ]
