import uuid
from django.conf import settings
from django.db import models

def user(related_name='+'):
    return models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name=related_name)

def tenant():
    return models.ForeignKey('mobile_api.RegistrationApplication', on_delete=models.PROTECT, related_name='+')

class ServiceRating(models.Model):
    beneficiary = user("ratings_sent")
    provider = user("ratings_received")
    ngo = tenant()
    rating = models.PositiveSmallIntegerField()
    comment = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class AssistantMessage(models.Model):
    user = user()
    question = models.CharField(max_length=500)
    answer = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
