import uuid
from django.db import models
from django.db.models import Q

class NGOProfile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ngo = models.OneToOneField('organization_ngos.NGO', on_delete=models.PROTECT, related_name='profile')
    description = models.TextField()
    logo = models.TextField(null=True, blank=True)
    website = models.TextField(null=True, blank=True)
    contact_person = models.TextField()

    class Meta:
        db_table = 'ngo_profiles'
