from django.db import models

from mobile_api.workflow_fields import user_field


class Notice(models.Model):
    recipient = user_field()
    text = models.CharField(max_length=300)
    read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
