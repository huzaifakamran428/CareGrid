"""Apply the approved five-day trial policy without deleting historical usage."""
from datetime import timedelta
from django.db import migrations, models
from django.db.models import Q

def forwards(apps, schema_editor):
    alias = schema_editor.connection.alias
    Plan = apps.get_model("subscription_licensing", "SubscriptionPlan")
    Sub = apps.get_model("subscription_licensing", "NGOSubscription")
    Trial = apps.get_model("subscription_licensing", "Trial")
    History = apps.get_model("subscription_licensing", "SubscriptionHistory")
    Plan.objects.using(alias).filter(plan_type="trial").update(duration=5)
    for sub in Sub.objects.using(alias).filter(plan__plan_type="trial").iterator():
        trial = Trial.objects.using(alias).filter(subscription_id=sub.pk).first()
        cap = min(sub.expiry_date, sub.start_date + timedelta(days=5))
        if trial:
            cap = min(cap, trial.trial_start_date + timedelta(days=5), trial.trial_end_date)
            if cap <= trial.trial_start_date or cap <= sub.start_date:
                raise ValueError("Inconsistent legacy trial dates; reconcile before migrating.")
            if trial.trial_end_date != cap:
                trial.trial_end_date = cap
                trial.save(using=alias, update_fields=["trial_end_date"])
        if sub.expiry_date > cap:
            old = sub.expiry_date
            sub.expiry_date = cap
            sub.save(using=alias, update_fields=["expiry_date"])
            History.objects.using(alias).create(subscription_id=sub.pk, action=f"trial_policy_5_days: {old} -> {cap}", previous_status=sub.subscription_status, new_status=sub.subscription_status)

def backwards(apps, schema_editor):
    # Restore the old plan constraint, not the previously shortened entitlements.
    apps.get_model("subscription_licensing", "SubscriptionPlan").objects.using(schema_editor.connection.alias).filter(plan_type="trial").update(duration=30)

class Migration(migrations.Migration):
    dependencies = [("subscription_licensing", "0001_initial")]
    operations = [
        migrations.RemoveConstraint(model_name="subscriptionplan", name="ck_plan_type"),
        migrations.RunPython(forwards, backwards),
        migrations.AddConstraint(model_name="subscriptionplan", constraint=models.CheckConstraint(condition=Q(plan_type="trial", duration=5, price=0, beneficiary_limit=5)|Q(plan_type="annual", duration=12), name="ck_plan_type")),
    ]
