from django.db import migrations


def add_no_overlap_constraint(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return

    schema_editor.execute(
        'CREATE EXTENSION IF NOT EXISTS btree_gist'
    )

    schema_editor.execute(
        '''
        ALTER TABLE finance_live_personalsubsidyrate
        ADD CONSTRAINT finance_rate_no_overlap
        EXCLUDE USING gist (
            ngo_id WITH =,
            beneficiary_id WITH =,
            tstzrange(
                effective_from,
                effective_until,
                '[)'
            ) WITH &&
        )
        '''
    )


def remove_no_overlap_constraint(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return

    schema_editor.execute(
        '''
        ALTER TABLE finance_live_personalsubsidyrate
        DROP CONSTRAINT IF EXISTS finance_rate_no_overlap
        '''
    )


class Migration(migrations.Migration):
    dependencies = [
        ('finance_live', '0002_personal_subsidy_rates'),
    ]

    operations = [
        migrations.RunPython(
            add_no_overlap_constraint,
            remove_no_overlap_constraint,
        ),
    ]
