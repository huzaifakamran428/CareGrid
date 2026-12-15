from calendar import monthrange
from datetime import timedelta
from django.db import migrations,models
from django.db.models import Q

def extend_trials(apps,schema_editor):
    db=schema_editor.connection.alias
    Plan=apps.get_model("subscription_licensing","SubscriptionPlan")
    Sub=apps.get_model("subscription_licensing","NGOSubscription")
    Trial=apps.get_model("subscription_licensing","Trial")
    History=apps.get_model("subscription_licensing","SubscriptionHistory")
    Plan.objects.using(db).filter(plan_type="trial").update(duration=30)
    for sub in Sub.objects.using(db).filter(plan__plan_type="trial").iterator():
        start=sub.start_date
        trial=Trial.objects.using(db).filter(subscription_id=sub.pk).first()
        if not trial or trial.trial_start_date!=start or sub.expiry_date!=start+timedelta(days=5) or trial.trial_end_date!=sub.expiry_date:
            continue
        if History.objects.using(db).filter(subscription_id=sub.pk,action__startswith="expiry").exists():
            continue
        year,month=divmod(start.year*12+start.month,12)
        end=start.replace(year=year,month=month+1,day=min(start.day,monthrange(year,month+1)[1]))
        Sub.objects.using(db).filter(pk=sub.pk).update(expiry_date=end)
        Trial.objects.using(db).filter(pk=trial.pk).update(trial_end_date=end)
        History.objects.using(db).create(subscription_id=sub.pk,action="trial_policy_one_month",previous_status=sub.subscription_status,new_status=sub.subscription_status)

class Migration(migrations.Migration):
    dependencies=[("subscription_licensing","0002_five_day_trial")]
    operations=[migrations.RemoveConstraint(model_name="subscriptionplan",name="ck_plan_type"),migrations.RunPython(extend_trials),migrations.AddConstraint(model_name="subscriptionplan",constraint=models.CheckConstraint(condition=Q(plan_type="trial",duration=30,price=0,beneficiary_limit=5)|Q(plan_type="annual",duration=12),name="ck_plan_type"))]
