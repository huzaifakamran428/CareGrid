import uuid
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

class SubscriptionPlan(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plan_name = models.TextField()
    plan_type = models.CharField(max_length=40)
    duration = models.PositiveIntegerField(help_text='Days for trial; months for annual')
    price = models.DecimalField(max_digits=14, decimal_places=2)
    beneficiary_limit = models.PositiveIntegerField()
    status = models.CharField(max_length=40, default='active')
    currency = models.CharField(max_length=3, default='PKR')

    class Meta:
        db_table = 'subscription_plans'
        constraints = [
            models.CheckConstraint(condition=Q(price__gte=0,duration__gt=0,beneficiary_limit__gt=0), name='ck_plan_values'),
            models.CheckConstraint(condition=Q(plan_type='trial',duration=30,price=0,beneficiary_limit=5)|Q(plan_type='annual',duration=12), name='ck_plan_type'),
            models.CheckConstraint(condition=Q(status__in=['active','disabled']), name='ck_plan_status'),
        ]
