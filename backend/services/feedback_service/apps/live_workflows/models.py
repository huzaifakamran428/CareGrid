from django.db import models

from mobile_api.workflow_fields import tenant_field, user_field


class ServiceRating(models.Model):
    beneficiary = user_field("ratings_sent")
    provider = user_field("ratings_received")
    ngo = tenant_field()
    rating = models.PositiveSmallIntegerField()
    comment = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class AssistantMessage(models.Model):
    user = user_field()
    question = models.CharField(max_length=500)
    answer = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
