import uuid
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

class ApplicationDocument(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    application = models.ForeignKey('beneficiary_beneficiaries.BeneficiaryApplication', on_delete=models.PROTECT)
    document_type = models.CharField(max_length=40)
    storage_reference = models.TextField()
    uploaded_at = models.DateTimeField(auto_now_add=True)
    verification_status = models.CharField(max_length=40, default='pending')

    class Meta:
        db_table = 'application_documents'
        constraints = [
            models.CheckConstraint(condition=Q(verification_status__in=['pending','verified','rejected']), name='ck_bdoc_status'),
        ]
