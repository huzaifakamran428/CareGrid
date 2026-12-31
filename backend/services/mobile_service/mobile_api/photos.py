"""Tenant-private local card photographs; never serve original uploaded bytes inline."""
from io import BytesIO
import warnings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from PIL import Image, ImageOps, UnidentifiedImageError
from .models import Beneficiary, BeneficiaryPhoto, NgoActivity, NgoAdministrator, RegistrationApplication, RegistrationDocument

MAX_BYTES=5*1024*1024

def normalize_photo(data, *, thumbnail_size=(600,800)):
    if not data or len(data)>MAX_BYTES:
        raise ValidationError("Choose a JPEG or PNG photograph no larger than 5 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as image:
                if image.format not in ("JPEG","PNG") or getattr(image,"n_frames",1)!=1:
                    raise ValidationError("Choose a single JPEG or PNG photograph.")
                if image.width<1 or image.height<1 or image.width*image.height>16_000_000 or max(image.size)>6000:
                    raise ValidationError("Photograph dimensions are too large.")
                image.verify()
            with Image.open(BytesIO(data)) as image:
                image=ImageOps.exif_transpose(image)
                image.thumbnail(thumbnail_size)
                rgb=Image.new("RGB",image.size,"white")
                rgba=image.convert("RGBA")
                rgb.paste(rgba,mask=rgba.getchannel("A"))
                out=BytesIO()
                rgb.save(out,format="JPEG",quality=88,optimize=True)
                return out.getvalue()
    except (UnidentifiedImageError,OSError,ValueError,OverflowError,SyntaxError,Image.DecompressionBombError,Image.DecompressionBombWarning) as exc:
        raise ValidationError("The photograph is invalid or damaged. Choose a readable JPEG or PNG.") from exc

def authorized(ngo,user,version):
    return bool(user.is_authenticated and user.is_active and not user.is_staff and not user.is_superuser
        and ngo.full_access and ngo.membership_access_version==version
        and (ngo.user_id==user.pk or NgoAdministrator.objects.filter(ngo=ngo,user=user).exists()))

def current_photo(beneficiary,ngo):
    saved=BeneficiaryPhoto.objects.filter(beneficiary=beneficiary).values_list("content",flat=True).first()
    if saved:
        return bytes(saved)
    # Legacy original photo is decoded and re-encoded, never returned verbatim.
    original=RegistrationDocument.objects.filter(application__user_id=beneficiary.user_id,
        application__role="beneficiary",application__status="approved",kind="photo").filter(
        Q(application__requested_ngo=ngo)|Q(application__requested_ngo__isnull=True)).values_list("content",flat=True).first()
    if original:
        return normalize_photo(bytes(original))
    return None

def normalized_upload(uploaded):
    if not uploaded or uploaded.size<=0 or uploaded.size>MAX_BYTES:
        raise ValidationError("Choose a JPEG or PNG photograph no larger than 5 MB.")
    data=uploaded.read(MAX_BYTES+1)
    if len(data)!=uploaded.size:
        raise ValidationError("Invalid photograph size.")
    return normalize_photo(data)

def save_current_photo(beneficiary, ngo, user, normalized):
    """Called with the beneficiary/NGO locked. A no-op must not invalidate review."""
    try:
        previous = current_photo(beneficiary, ngo)
    except ValidationError:
        previous = None  # A valid replacement may repair a damaged legacy upload.
    if previous == normalized:
        return False
    BeneficiaryPhoto.objects.update_or_create(
        beneficiary=beneficiary, defaults={"content": normalized, "updated_by": user})
    NgoActivity.objects.create(ngo=ngo, actor=user, action="beneficiary_photo_updated",
                               beneficiary_reference=str(beneficiary.pk))
    return True


def replace_photo(ngo_id,user,version,beneficiary_id,uploaded):
    normalized=normalized_upload(uploaded)
    with transaction.atomic():
        ngo=RegistrationApplication.objects.select_for_update().get(pk=ngo_id,role="ngo")
        if not authorized(ngo,user,version):
            raise PermissionError("Full-access NGO membership required.")
        beneficiary=Beneficiary.objects.select_for_update().get(pk=beneficiary_id,ngo_reference=str(ngo.pk))
        return save_current_photo(beneficiary, ngo, user, normalized)
