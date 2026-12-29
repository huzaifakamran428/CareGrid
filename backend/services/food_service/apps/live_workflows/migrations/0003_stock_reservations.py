from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def backfill_quantities(apps, schema_editor):
    Request = apps.get_model('food_live', 'CollectionRequest')
    Listing = apps.get_model('food_live', 'FoodListing')
    db = schema_editor.connection.alias

    if Listing.objects.using(db).filter(quantity__lte=0).exists():
        raise RuntimeError('Existing listings contain invalid quantities.')

    for request in Request.objects.using(db).select_related('listing').iterator():
        request.requested_quantity = request.listing.quantity

        if request.status in ('approved', 'collected', 'distributed'):
            request.approved_quantity = request.requested_quantity

        if request.status in ('collected', 'distributed'):
            request.collected_quantity = request.approved_quantity

        request.save(
            using=db,
            update_fields=[
                'requested_quantity',
                'approved_quantity',
                'collected_quantity',
            ],
        )


class Migration(migrations.Migration):
    dependencies = [
        ('food_live', '0002_foodallocation'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterField(
            model_name='collectionrequest',
            name='listing',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='collection_requests',
                to='food_live.foodlisting',
            ),
        ),
        migrations.AddField(
            model_name='collectionrequest',
            name='requested_quantity',
            field=models.PositiveIntegerField(null=True),
        ),
        migrations.AddField(
            model_name='collectionrequest',
            name='approved_quantity',
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.AddField(
            model_name='collectionrequest',
            name='collected_quantity',
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.AddField(
            model_name='collectionrequest',
            name='request_key',
            field=models.UUIDField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='collectionrequest',
            name='approved_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='collectionrequest',
            name='collected_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.RunPython(backfill_quantities),
        migrations.AlterField(
            model_name='collectionrequest',
            name='requested_quantity',
            field=models.PositiveIntegerField(),
        ),
        migrations.AddConstraint(
            model_name='foodlisting',
            constraint=models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name='food_listing_positive_quantity',
            ),
        ),
        migrations.AddConstraint(
            model_name='collectionrequest',
            constraint=models.CheckConstraint(
                condition=models.Q(requested_quantity__gt=0),
                name='food_request_positive_quantity',
            ),
        ),
        migrations.AddConstraint(
            model_name='collectionrequest',
            constraint=models.CheckConstraint(
                condition=models.Q(
                    approved_quantity__lte=models.F('requested_quantity'),
                    collected_quantity__lte=models.F('approved_quantity'),
                ),
                name='food_request_quantity_bounds',
            ),
        ),
        migrations.AddConstraint(
            model_name='collectionrequest',
            constraint=models.UniqueConstraint(
                fields=('listing', 'request_key'),
                name='food_request_unique_retry_key',
            ),
        ),
        migrations.CreateModel(
            name='FoodStockEvent',
            fields=[
                ('id', models.BigAutoField(
                    auto_created=True,
                    primary_key=True,
                    serialize=False,
                    verbose_name='ID',
                )),
                ('kind', models.CharField(
                    choices=[
                        ('reserved', 'Reserved'),
                        ('collected', 'Collected'),
                        ('released', 'Released'),
                    ],
                    max_length=16,
                )),
                ('quantity', models.PositiveIntegerField()),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('actor', models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name='+',
                    to=settings.AUTH_USER_MODEL,
                )),
                ('collection_request', models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name='stock_events',
                    to='food_live.collectionrequest',
                )),
            ],
            options={
                'ordering': ['created_at', 'pk'],
                'constraints': [
                    models.CheckConstraint(
                        condition=models.Q(quantity__gt=0),
                        name='food_stock_event_positive_quantity',
                    ),
                    models.UniqueConstraint(
                        fields=('collection_request', 'kind'),
                        name='food_stock_event_unique_transition',
                    ),
                ],
            },
        ),
    ]
