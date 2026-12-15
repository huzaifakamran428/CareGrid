"""Tenant-scoped corrections to current beneficiary records (local portal)."""
import re
from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from .models import Beneficiary, BeneficiaryPhoto, NgoActivity, RegistrationApplication
from .photos import authorized, normalized_upload

class BeneficiaryEditForm(forms.Form):
    full_name=forms.CharField(min_length=3,max_length=200)
    cnic=forms.CharField(max_length=15)
    address=forms.CharField(max_length=500)
    reason=forms.CharField(max_length=300)
    photo=forms.FileField(required=False)

    def clean_cnic(self):
        value=self.cleaned_data["cnic"]
        if re.fullmatch(r"[0-9]{13}",value):
            value=value[:5]+"-"+value[5:12]+"-"+value[12:]
        if not re.fullmatch(r"[0-9]{5}-[0-9]{7}-[0-9]",value):
            raise ValidationError("Enter a 13-digit CNIC.")
        return value

    def clean_photo(self):
        photo=self.cleaned_data.get("photo")
        return normalized_upload(photo) if photo else None

def update_beneficiary(ngo_id,user,version,beneficiary_id,values):
    if settings.CAREGRID_SHARED_CORE:
        raise PermissionError("Local portal only.")
    with transaction.atomic():
        ngo=RegistrationApplication.objects.select_for_update().get(pk=ngo_id,role="ngo")
        if not authorized(ngo,user,version):
            raise PermissionError("Active annual NGO membership required.")
        beneficiary=Beneficiary.objects.select_for_update().get(pk=beneficiary_id,ngo_reference=str(ngo.pk))
        fields=[field for field in ("full_name","cnic","address") if getattr(beneficiary,field)!=values[field]]
        # Check duplicates within the same NGO, including existing unformatted CNICs.
        if "cnic" in fields:
            cnic=values["cnic"]
            if Beneficiary.objects.filter(ngo_reference=str(ngo.pk),cnic__in=[cnic,cnic.replace("-","")]).exclude(pk=beneficiary.pk).exists():
                raise ValidationError("This CNIC is already registered with your NGO.")
        if fields:
            for field in fields:
                setattr(beneficiary,field,values[field])
            beneficiary.save(update_fields=fields+["updated_at"])
            # Preserve submitted application and original documents as historical evidence.
            NgoActivity.objects.create(ngo=ngo,actor=user,action="beneficiary_details_updated",beneficiary_reference=str(beneficiary.pk))
        if values.get("photo"):
            BeneficiaryPhoto.objects.update_or_create(beneficiary=beneficiary,defaults={"content":values["photo"],"updated_by":user})
            NgoActivity.objects.create(ngo=ngo,actor=user,action="beneficiary_photo_updated",beneficiary_reference=str(beneficiary.pk))
        if fields or values.get("photo"):
            from .models import BeneficiaryCorrection
            BeneficiaryCorrection.objects.create(beneficiary=beneficiary,actor=user,reason=values["reason"],changed_fields=",".join(fields+(["photo"] if values.get("photo") else [])))
        return beneficiary
