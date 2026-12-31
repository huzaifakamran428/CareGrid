import uuid
from django.conf import settings
from django.db import models
from django.core.validators import MaxValueValidator, MinValueValidator

class Beneficiary(models.Model):
    class AccountStatus(models.TextChoices):
        ACTIVE = "active", "Active"
        PENDING = "pending", "Pending"
        BLOCKED = "blocked", "Blocked"
    class CardStatus(models.TextChoices):
        NOT_ISSUED = "not_issued", "Not issued"
        ACTIVE = "active", "Active"
        BLOCKED = "blocked", "Blocked"
        EXPIRED = "expired", "Expired"
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    ngo_reference = models.CharField(max_length=80, db_index=True)
    ngo_name = models.CharField(max_length=200)
    full_name = models.CharField(max_length=200)
    cnic = models.CharField(max_length=15, blank=True)
    address = models.CharField(max_length=500, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    account_status = models.CharField(max_length=12, choices=AccountStatus.choices, default=AccountStatus.PENDING)
    # No allowance is promised until the administrator assigns one.
    monthly_limit = models.DecimalField(max_digits=10, decimal_places=2, default=0,
        validators=[MinValueValidator(0)], verbose_name="Monthly subsidy limit (PKR)")
    lab_percent = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(100)])
    medicine_percent = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(100)])
    digital_id = models.CharField(max_length=80, unique=True, null=True, blank=True)
    card_status = models.CharField(max_length=12, choices=CardStatus.choices, default=CardStatus.NOT_ISSUED)
    issued_at = models.DateField(null=True, blank=True)
    expires_at = models.DateField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(self.pk)

class EmailChallenge(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    code_hash = models.CharField(max_length=255)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    consumed = models.BooleanField(default=False)
    method = models.CharField(max_length=12, default="email")
    purpose = models.CharField(max_length=12, default="login")
    binding = models.CharField(max_length=64, blank=True)

class AccountSecurity(models.Model):
    """Server-side account proof and encrypted authenticator enrollment."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    verified_email = models.EmailField(max_length=150, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    totp_ciphertext = models.TextField(blank=True, editable=False)
    last_counter = models.BigIntegerField(default=-1, editable=False)
    recovery_digests = models.JSONField(default=list, editable=False)
    google_sub = models.CharField(max_length=255, unique=True, null=True, blank=True, editable=False)
    version = models.PositiveIntegerField(default=0)

class EmailOwnershipChallenge(models.Model):
    """No User/Application is created until a proof for the exact email is consumed."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(max_length=150, db_index=True)
    code_hash = models.CharField(max_length=255)
    proof_hash = models.CharField(max_length=64, blank=True)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    consumed = models.BooleanField(default=False)

    class Meta:
        indexes = [models.Index(fields=["email", "created_at"], name="cg_email_proof_recent_idx")]

class MobileGoogleFlow(models.Model):
    """Short-lived browser handoff; no access token or Google credential is stored."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    poll_hash = models.CharField(max_length=64, editable=False)
    expires_at = models.DateTimeField()
    opened = models.BooleanField(default=False)
    consumed = models.BooleanField(default=False)
    challenge = models.ForeignKey(EmailChallenge, null=True, blank=True, on_delete=models.CASCADE)

class MobileSession(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

class RegistrationApplication(models.Model):
    ROLES = [(x, x.title()) for x in ("beneficiary", "restaurant", "sponsor", "ngo", "pharmacy", "lab")]
    STATES = [(x, x.title()) for x in ("pending", "approved", "rejected")]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    role = models.CharField(max_length=16, choices=ROLES)
    requested_ngo = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="participant_applications")
    full_name = models.CharField(max_length=200)
    phone = models.CharField(max_length=32)
    address = models.CharField(max_length=500)
    cnic = models.CharField(max_length=15, blank=True)
    status = models.CharField(max_length=12, choices=STATES, default="pending", db_index=True)
    decision_reason = models.CharField(max_length=500, blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="reviewed_caregrid_applications")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    membership_started_on = models.DateField(null=True, blank=True)
    membership_expires_on = models.DateField(null=True, blank=True)
    membership_plan = models.CharField(max_length=12, default="trial", choices=[("trial","Trial"),("annual","Annual")])
    membership_restriction = models.CharField(max_length=12, default="active", choices=[("active","Active"),("suspended","Suspended"),("blocked","Blocked")])
    membership_access_version = models.PositiveIntegerField(default=0)
    beneficiary_slots_used = models.PositiveIntegerField(default=0)

    @property
    def trial_expiry_cap(self):
        from .registration import add_months
        return add_months(self.membership_started_on,1) if self.membership_plan == "trial" and self.membership_started_on else None

    @property
    def full_access(self):
        from datetime import timedelta
        from django.utils import timezone
        return self.membership_active and (self.membership_plan=="annual" or bool(self.membership_started_on and self.membership_started_on<=timezone.localdate()<self.membership_started_on+timedelta(days=5)))

    @property
    def full_access_days_left(self):
        from datetime import timedelta
        from django.utils import timezone
        if self.membership_plan=="annual":
            return self.membership_days_left
        return max(0,(min(self.membership_expires_on,self.membership_started_on+timedelta(days=5))-timezone.localdate()).days) if self.membership_active and self.membership_started_on else 0

    @property
    def beneficiary_slots_left(self):
        return max(0, 5 - self.beneficiary_slots_used) if self.membership_plan == "trial" else None

    @property
    def membership_active(self):
        from django.utils import timezone
        return self.role == "ngo" and self.status == "approved" and self.membership_restriction == "active" and self.membership_expires_on is not None and timezone.localdate() < self.membership_expires_on

    @property
    def license_status(self):
        if self.status != "approved":
            return self.get_status_display()
        if self.membership_restriction != "active":
            return self.get_membership_restriction_display()
        return self.get_membership_plan_display() if self.membership_active else "Expired"

    @property
    def membership_days_left(self):
        from django.utils import timezone
        return max(0, (self.membership_expires_on - timezone.localdate()).days) if self.membership_expires_on else 0


class NgoAdministrator(models.Model):
    ngo = models.OneToOneField(RegistrationApplication, on_delete=models.CASCADE, related_name="ngo_administrator")
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="caregrid_ngo_administrator")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="created_ngo_administrators")
    created_at = models.DateTimeField(auto_now_add=True)


class NgoActivity(models.Model):
    ngo = models.ForeignKey(RegistrationApplication, on_delete=models.CASCADE, related_name="ngo_activities")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=40)
    beneficiary_reference = models.CharField(max_length=80, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]


class MembershipExpiryChange(models.Model):
    application = models.ForeignKey(RegistrationApplication, on_delete=models.CASCADE, related_name="expiry_changes")
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    old_expiry = models.DateField(null=True)
    new_expiry = models.DateField()
    reason = models.CharField(max_length=500)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-changed_at", "-pk"]


class RegistrationDocument(models.Model):
    application = models.ForeignKey(RegistrationApplication, on_delete=models.CASCADE, related_name="documents")
    kind = models.CharField(max_length=32)
    filename = models.CharField(max_length=200)
    content_type = models.CharField(max_length=40)
    content = models.BinaryField(editable=False)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["application", "kind"], name="unique_registration_document_kind")]

class BeneficiaryPhoto(models.Model):
    """Current normalized photograph; original application evidence stays unchanged."""
    beneficiary = models.OneToOneField(Beneficiary,on_delete=models.CASCADE,related_name="profile_photo")
    content = models.BinaryField(editable=False)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.SET_NULL,null=True)
    updated_at = models.DateTimeField(auto_now=True)


class BeneficiaryCorrection(models.Model):
    """Record reason and changed field names without duplicating sensitive identity values."""
    beneficiary=models.ForeignKey(Beneficiary,on_delete=models.CASCADE,related_name="corrections")
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.SET_NULL,null=True)
    reason=models.CharField(max_length=300)
    changed_fields=models.CharField(max_length=100)
    created_at=models.DateTimeField(auto_now_add=True)


class CoreIdentityLink(models.Model):
    """Verified external identity UUID; never matched by name, email or CNIC."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    identity_uuid = models.UUIDField(unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

class NgoWorkspaceRecord(models.Model):
    KINDS = [(x,x) for x in ("providers","sponsors","food","notifications","funds")]
    ngo = models.ForeignKey(RegistrationApplication,on_delete=models.CASCADE,related_name="workspace_records")
    kind = models.CharField(max_length=20,choices=KINDS)
    title = models.CharField(max_length=200)
    details = models.CharField(max_length=1000,blank=True)
    state = models.CharField(max_length=16,choices=[("open","Open"),("completed","Completed"),("archived","Archived")],default="open")
    amount = models.DecimalField(max_digits=12,decimal_places=2,null=True,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at","-pk"]


class SupportComplaint(models.Model):
    reference = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='support_complaints')
    category = models.CharField(max_length=40)
    subject = models.CharField(max_length=100)
    description = models.TextField(max_length=1200)
    service_reference = models.CharField(max_length=70, blank=True)
    status = models.CharField(max_length=20, choices=[('submitted', 'Submitted'), ('in_progress', 'In progress'), ('resolved', 'Resolved')], default='submitted')
    admin_response = models.TextField(blank=True, max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)


class EligibilityReview(models.Model):
    """An append-only NGO decision. The latest review supersedes all older decisions."""
    beneficiary = models.ForeignKey(Beneficiary, on_delete=models.PROTECT, related_name="reviews")
    ngo = models.ForeignKey(RegistrationApplication, on_delete=models.PROTECT, related_name="+")
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    decision = models.CharField(max_length=16, choices=[
        ("confirmed", "Confirmed"), ("clarify", "Needs clarification")])
    policy = models.CharField(max_length=80)
    basis = models.CharField(max_length=16, choices=[
        ("document", "Income document"), ("interview", "NGO interview"), ("pending", "Pending")])
    message = models.CharField(max_length=250)
    valid_through = models.DateField(null=True)
    evidence_version = models.CharField(max_length=64)

    class Meta:
        ordering = ["-pk"]
        constraints = [models.CheckConstraint(
            condition=(models.Q(decision="confirmed", valid_through__isnull=False,
                                basis__in=["document", "interview"]) |
                       models.Q(decision="clarify", valid_through__isnull=True, basis="pending")),
            name="caregrid_review_valid_decision")]


class FoodNeed(models.Model):
    """One daily portion request per beneficiary record, entered by the NGO."""
    ngo = models.ForeignKey(RegistrationApplication, on_delete=models.PROTECT, related_name="+")
    beneficiary = models.ForeignKey(Beneficiary, on_delete=models.PROTECT, related_name="food_needs")
    day = models.DateField()
    portions = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(100)])
    ready_at = models.DateTimeField()
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["ngo", "day", "beneficiary"], name="caregrid_daily_need"),
            models.CheckConstraint(condition=models.Q(portions__range=(1, 100)), name="caregrid_portion_range"),
        ]
