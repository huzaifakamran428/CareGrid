import uuid
from django.db import models
from django.db.models import Q

class OrganizationDocument(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document_type = models.CharField(max_length=40)
    storage_reference = models.TextField()
    uploaded_at = models.DateTimeField(auto_now_add=True)
    verification_status = models.CharField(max_length=40, default='pending', choices=[(x, x.title()) for x in ('pending', 'verified', 'rejected')])
    ngo = models.ForeignKey('organization_ngos.NGO', on_delete=models.PROTECT, null=True, blank=True, related_name='documents')
    service_provider = models.ForeignKey('organization_ngos.ServiceProvider', on_delete=models.PROTECT, null=True, blank=True, related_name='documents')

    class Meta:
        db_table = 'organization_documents'
        constraints = [
            models.CheckConstraint(condition=Q(ngo__isnull=False, service_provider__isnull=True) | Q(ngo__isnull=True, service_provider__isnull=False), name='ck_org_doc_owner_xor'),
            models.CheckConstraint(condition=Q(verification_status__in=['pending', 'verified', 'rejected']), name='ck_org_doc_status'),
        ]
