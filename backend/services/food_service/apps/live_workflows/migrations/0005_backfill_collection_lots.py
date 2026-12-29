from zoneinfo import ZoneInfo

from django.db import migrations


def backfill_lots(apps, schema_editor):
    Request = apps.get_model('food_live', 'CollectionRequest')
    Lot = apps.get_model('food_live', 'FoodCollectionLot')
    Allocation = apps.get_model('food_live', 'FoodAllocation')
    Need = apps.get_model('mobile_api', 'FoodNeed')

    db = schema_editor.connection.alias

    for request in Request.objects.using(db).filter(
        collected_quantity__gt=0
    ).select_related('listing').iterator():

        Lot.objects.using(db).get_or_create(
            collection_request_id=request.pk,
            defaults={
                'quantity': request.collected_quantity,
                'expires_at': request.listing.expires_at,
                'received_at': request.collected_at,
                'legacy_imported': True,
            },
        )

    for allocation in Allocation.objects.using(db).select_related(
        'listing'
    ).iterator():

        lots = list(
            Lot.objects.using(db).filter(
                collection_request__listing_id=allocation.listing_id
            ).order_by('pk')[:2]
        )

        updates = {}

        if len(lots) == 1:
            updates['collection_lot_id'] = lots[0].pk

        if allocation.listing.unit.strip().lower() in ('portion', 'portions'):
            day = allocation.created_at.astimezone(
                ZoneInfo('Asia/Karachi')
            ).date()

            need = Need.objects.using(db).filter(
                ngo_id=allocation.listing.ngo_id,
                beneficiary__user_id=allocation.beneficiary_id,
                day=day,
            ).first()

            if need:
                updates['food_need_id'] = need.pk

        if updates:
            Allocation.objects.using(db).filter(
                pk=allocation.pk
            ).update(**updates)


class Migration(migrations.Migration):
    dependencies = [
        ('food_live', '0004_collection_lots_and_handovers'),
        ('mobile_api', '0016_eligibility_and_food_need'),
    ]

    operations = [
        migrations.RunPython(backfill_lots),
    ]
