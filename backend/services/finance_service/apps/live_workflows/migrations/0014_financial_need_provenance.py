from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("finance_live", "0013_separate_medicine_lab_rates"),
    ]
    operations = [
        migrations.AddField(model_name="verifiedfundingneed", name="source_kind",
                            field=models.CharField(max_length=24, default="officer_attested",
                                                   choices=[("officer_attested", "Officer attested"), ("ledger_reconciled", "Ledger reconciled")])),
        migrations.AlterField(model_name="verifiedfundingneed", name="verified_by",
                              field=models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", null=True, blank=True)),
        migrations.AddConstraint(model_name="verifiedfundingneed",
            constraint=models.CheckConstraint(condition=(models.Q(source_kind="officer_attested", verified_by__isnull=False) |
                models.Q(source_kind="ledger_reconciled", verified_by__isnull=True)), name="fi_need_source_valid")),
    ]
