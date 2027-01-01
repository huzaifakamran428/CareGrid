import uuid

from django.conf import settings
from django.db import models

from mobile_api.workflow_fields import tenant_field, user_field


class Donation(models.Model):
    sponsor = user_field()
    ngo = tenant_field()
    category = models.CharField(max_length=60)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    note = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=20, default='pledged')
    receipt = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)



class PersonalSubsidyRate(models.Model):

    class Status(models.TextChoices):
        ACTIVE = 'active', 'Active'
        SUSPENDED = 'suspended', 'Suspended'

    ngo = tenant_field()

    beneficiary = models.ForeignKey(
        'mobile_api.Beneficiary',
        on_delete=models.PROTECT,
        related_name='personal_subsidy_rates',
    )

    percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
    )

    # NULL is a legacy rate: the original percentage applies to that category.
    medicine_percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    lab_percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    def percent_for(self, kind):
        if kind not in ("medicine", "lab"):
            raise ValueError("Unknown subsidy category")
        value = getattr(self, kind + "_percentage")
        return self.percentage if value is None else value

    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    effective_from = models.DateTimeField()

    effective_until = models.DateTimeField(
        null=True,
        blank=True,
    )

    reason = models.CharField(max_length=500)

    recorded_by = user_field()

    end_reason = models.CharField(max_length=500, blank=True)

    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='+',
    )

    closed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-effective_from', '-pk']

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    percentage__gte=0,
                    percentage__lte=100,
                ),
                name='finance_personal_rate_range',
            ),
            models.CheckConstraint(
                condition=models.Q(medicine_percentage__isnull=True) | models.Q(
                    medicine_percentage__gte=0, medicine_percentage__lte=100),
                name='finance_medicine_rate_range',
            ),
            models.CheckConstraint(
                condition=models.Q(lab_percentage__isnull=True) | models.Q(
                    lab_percentage__gte=0, lab_percentage__lte=100),
                name='finance_lab_rate_range',
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(effective_until__isnull=True) |
                    models.Q(effective_until__gt=models.F('effective_from'))
                ),
                name='finance_rate_valid_period',
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=['active', 'suspended']
                ),
                name='finance_rate_valid_status',
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        closed_by__isnull=True,
                        closed_at__isnull=True,
                    ) |
                    models.Q(
                        closed_by__isnull=False,
                        closed_at__isnull=False,
                        effective_until__isnull=False,
                    )
                ),
                name='finance_rate_closure_pair',
            ),
            models.UniqueConstraint(
                fields=['ngo', 'beneficiary', 'effective_from'],
                name='finance_rate_unique_start',
            ),
            models.UniqueConstraint(
                fields=['ngo', 'beneficiary'],
                condition=models.Q(effective_until__isnull=True),
                name='finance_rate_single_open_period',
            ),
        ]

        indexes = [
            models.Index(
                fields=['ngo', 'beneficiary', 'effective_from'],
                name='finance_rate_lookup_idx',
            ),
        ]


class MonthlySubsidyBudget(models.Model):
    """Explicitly authorized funds; donation pledges never become verified cash."""
    ngo = tenant_field()
    month = models.DateField()
    amount = models.DecimalField(max_digits=12,decimal_places=2)
    approved_by = user_field()
    approved_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["ngo","month"],name="finance_ngo_month_budget_unique"),
            models.CheckConstraint(condition=models.Q(amount__gte=0),name="finance_budget_nonnegative"),
        ]



class VerifiedFundingNeed(models.Model):
    """Officer-attested or deterministically ledger-reconciled monthly requirement."""

    ngo = tenant_field()

    month = models.DateField()

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    evidence_reference = models.CharField(max_length=200)

    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", null=True, blank=True)
    source_kind = models.CharField(max_length=24, default="officer_attested", choices=[("officer_attested", "Officer attested"), ("ledger_reconciled", "Ledger reconciled")])

    verified_at = models.DateTimeField(auto_now_add=True)

    request_key = models.UUIDField()

    class Meta:
        ordering = ["-verified_at", "-pk"]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gte=0),
                name="fundraising_need_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(month__day=1),
                name="fundraising_need_month_start",
            ),
            models.UniqueConstraint(
                fields=["ngo", "request_key"],
                name="fundraising_need_retry_unique",
            ),
            models.CheckConstraint(condition=(models.Q(source_kind="officer_attested", verified_by__isnull=False) | models.Q(source_kind="ledger_reconciled", verified_by__isnull=True)), name="fi_need_source_valid"),
        ]

        indexes = [
            models.Index(
                fields=["ngo", "month"],
                name="fundraising_need_month_idx",
            ),
        ]


class FundingGap(models.Model):
    """Historical comparison of verified demand and authorized funding."""

    need = models.ForeignKey(
        VerifiedFundingNeed,
        on_delete=models.PROTECT,
        related_name="funding_gaps",
    )

    budget = models.ForeignKey(
        MonthlySubsidyBudget,
        on_delete=models.PROTECT,
        related_name="funding_gaps",
    )

    verified_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    authorized_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    shortfall = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    budget_approved_at = models.DateTimeField()

    calculated_by = user_field()

    calculated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-calculated_at", "-pk"]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    verified_amount__gte=0,
                    authorized_amount__gte=0,
                    shortfall__gte=0,
                    shortfall__lte=models.F("verified_amount"),
                ),
                name="fundraising_gap_valid_amounts",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        verified_amount__lte=models.F("authorized_amount"),
                        shortfall=0,
                    )
                    |
                    models.Q(
                        verified_amount__gt=models.F("authorized_amount"),
                        shortfall=(
                            models.F("verified_amount")
                            - models.F("authorized_amount")
                        ),
                    )
                ),
                name="fundraising_gap_correct_amount",
            ),
            models.UniqueConstraint(
                fields=["need", "budget", "budget_approved_at"],
                name="fundraising_gap_version_unique",
            ),
        ]



class FundraisingCampaign(models.Model):
    """A proposed campaign; creation never authorizes publication."""

    gap = models.ForeignKey(
        FundingGap,
        on_delete=models.PROTECT,
        related_name="campaigns",
    )

    target_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    strategy = models.CharField(max_length=40)

    content = models.JSONField()

    facts = models.JSONField()

    generation_provider = models.CharField(max_length=30)

    generation_model = models.CharField(max_length=120)
    # Historical rows are unknown, not zero. New rows record provider call duration.
    generation_duration_ms = models.PositiveIntegerField(null=True, blank=True)

    status = models.CharField(max_length=20, default="draft")

    request_key = models.UUIDField()

    created_by = user_field()

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(target_amount__gt=0),
                name="fundraising_campaign_target_positive",
            ),
            models.UniqueConstraint(
                fields=["gap", "request_key"],
                name="fundraising_campaign_retry_unique",
            ),
        ]

# CAR-310 A3: versioned media bundles (approval is a separate milestone).
class CampaignAsset(models.Model):
    """Append-only through the fundraising service; contains draft media only."""

    campaign = models.ForeignKey(
        FundraisingCampaign, on_delete=models.PROTECT, related_name="assets",
    )
    version = models.PositiveIntegerField()
    request_key = models.UUIDField()
    source_digest = models.CharField(max_length=64)
    content_digest = models.CharField(max_length=64)
    payload = models.JSONField()
    created_by = user_field()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version"]
        constraints = [
            models.CheckConstraint(condition=models.Q(version__gte=1), name="fundraising_asset_positive_version"),
            models.UniqueConstraint(fields=["campaign", "version"], name="fundraising_asset_unique_version"),
            models.UniqueConstraint(fields=["campaign", "request_key"], name="fundraising_asset_unique_request"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError("Campaign assets are immutable; create a new version.")
        return super().save(*args, **kwargs)

# CAR-310 A4/A5: human decisions and scheduled sandbox publications.
class CampaignApproval(models.Model):
    """One immutable human decision for one exact asset version."""
    class Decision(models.TextChoices):
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    asset = models.OneToOneField(CampaignAsset, on_delete=models.PROTECT, related_name="approval")
    content_digest = models.CharField(max_length=64)
    decision = models.CharField(max_length=12, choices=Decision.choices)
    reason = models.CharField(max_length=500, blank=True)
    reviewed_by = user_field()
    reviewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(decision__in=["approved", "rejected"]), name="fundraising_review_decision_valid"),
            models.CheckConstraint(condition=models.Q(decision="approved") | ~models.Q(reason=""), name="fundraising_review_reason_required"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError("Review decisions are immutable; create a new asset version.")
        return super().save(*args, **kwargs)


class PublicationJob(models.Model):
    class Platform(models.TextChoices):
        FACEBOOK = "facebook", "Facebook"
        INSTAGRAM = "instagram", "Instagram"
        TIKTOK = "tiktok", "TikTok"

    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        RETRY = "retry", "Retry scheduled"
        SIMULATED = "simulated", "Simulated (not published)"
        FAILED = "failed", "Failed"
        BLOCKED = "blocked", "Blocked"

    approval = models.ForeignKey(CampaignApproval, on_delete=models.PROTECT, related_name="publication_jobs")
    content_digest = models.CharField(max_length=64)
    platform = models.CharField(max_length=12, choices=Platform.choices)
    mode = models.CharField(max_length=12, default="sandbox")
    request_key = models.UUIDField()
    scheduled_for = models.DateTimeField()
    next_attempt_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.SCHEDULED)
    attempts = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=3)
    receipt_id = models.CharField(max_length=100, blank=True)
    last_error = models.CharField(max_length=80, blank=True)
    scheduled_by = user_field()
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["approval", "request_key"], name="fundraising_job_request_unique"),
            models.UniqueConstraint(fields=["approval", "platform"], name="fundraising_job_platform_unique"),
            models.CheckConstraint(condition=models.Q(mode="sandbox"), name="fundraising_job_sandbox_only"),
            models.CheckConstraint(condition=models.Q(platform__in=["facebook", "instagram", "tiktok"]), name="fundraising_job_platform_valid"),
            models.CheckConstraint(condition=models.Q(status__in=["scheduled", "retry", "simulated", "failed", "blocked"]), name="fundraising_job_status_valid"),
            models.CheckConstraint(condition=models.Q(attempts__lte=models.F("max_attempts"), max_attempts__gte=1, max_attempts__lte=5), name="fundraising_job_attempts_valid"),
        ]
        indexes = [models.Index(fields=["status", "next_attempt_at"], name="fundraising_job_due_idx")]


class PublicationAttempt(models.Model):
    """Append-only record of sandbox dispatch attempts."""
    job = models.ForeignKey(PublicationJob, on_delete=models.PROTECT, related_name="attempt_log")
    number = models.PositiveSmallIntegerField()
    outcome = models.CharField(max_length=12)
    detail = models.CharField(max_length=80, blank=True)
    receipt_id = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["number"]
        constraints = [
            models.UniqueConstraint(fields=["job", "number"], name="fundraising_attempt_unique"),
            models.CheckConstraint(condition=models.Q(number__gte=1, outcome__in=["simulated", "retry", "failed"]), name="fundraising_attempt_valid"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError("Publication attempts are immutable.")
        return super().save(*args, **kwargs)

# CAR-310 A6/A7: approved FAQ sources, privacy-minimized exchanges and evaluation.
class DonorFAQ(models.Model):
    approval = models.ForeignKey(CampaignApproval, on_delete=models.PROTECT, related_name="donor_faqs")
    code = models.CharField(max_length=24)
    content_digest = models.CharField(max_length=64)
    content = models.JSONField()
    approved_by = user_field()
    approved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["approval", "code"], name="fundraising_faq_unique_code")]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError("Approved FAQ records are immutable.")
        return super().save(*args, **kwargs)


class DonorExchange(models.Model):
    approval = models.ForeignKey(CampaignApproval, on_delete=models.PROTECT, related_name="donor_exchanges")
    faq = models.ForeignKey(DonorFAQ, null=True, blank=True, on_delete=models.PROTECT, related_name="exchanges")
    actor = user_field()
    request_key = models.UUIDField()
    question_digest = models.CharField(max_length=64)
    language = models.CharField(max_length=2)
    outcome = models.CharField(max_length=12)
    answer = models.CharField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["approval", "actor", "request_key"], name="fundraising_exchange_retry_unique"),
            models.CheckConstraint(condition=models.Q(language__in=["en", "ur"]), name="fundraising_exchange_language"),
            models.CheckConstraint(condition=models.Q(outcome="answered", faq__isnull=False) | models.Q(outcome="escalated", faq__isnull=True), name="fundraising_exchange_source_valid"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError("Donor exchange history is immutable.")
        return super().save(*args, **kwargs)


class CampaignManualBaseline(models.Model):
    """Human-attested elapsed milliseconds for equivalent draft generation."""
    campaign = models.OneToOneField(FundraisingCampaign, on_delete=models.PROTECT, related_name="manual_baseline")
    duration_ms = models.PositiveIntegerField()
    evidence_reference = models.CharField(max_length=200)
    recorded_by = user_field()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(duration_ms__gt=0), name="fundraising_baseline_positive")]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError("Evaluation baseline is immutable.")
        return super().save(*args, **kwargs)


class CampaignMetric(models.Model):
    """Snapshot of actual internal observations, not external reach or donations."""
    campaign = models.ForeignKey(FundraisingCampaign, on_delete=models.PROTECT, related_name="metric_snapshots")
    request_key = models.UUIDField()
    observations = models.JSONField()
    recorded_by = user_field()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [models.UniqueConstraint(fields=["campaign", "request_key"], name="fundraising_metric_retry_unique")]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError("Metric snapshots are immutable.")
        return super().save(*args, **kwargs)


class FundraisingAgentRun(models.Model):
    """Durable, one-per-gap checkpoint; never authorizes publication."""
    gap = models.OneToOneField(FundingGap, on_delete=models.PROTECT, related_name="agent_run")
    campaign = models.ForeignKey(FundraisingCampaign, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    asset = models.ForeignKey(CampaignAsset, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    actor = user_field()
    stage = models.CharField(max_length=24, default="discovered")
    manifest = models.JSONField(default=dict)
    attempts = models.PositiveSmallIntegerField(default=0)
    lease = models.UUIDField(null=True, blank=True)
    lease_until = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=80, blank=True)
    review_notified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(stage__in=["discovered", "drafted", "assets_ready", "awaiting_review", "stale"]), name="fundraising_agent_stage_valid"),
            models.CheckConstraint(condition=models.Q(attempts__lte=3), name="fundraising_agent_attempt_cap"),
        ]


class VideoSocialPublication(models.Model):
    """Exact, immutable approval package + one-shot durable publishing outbox."""
    run = models.ForeignKey(FundraisingAgentRun, on_delete=models.PROTECT, related_name="social_publications")
    approved_by = user_field()
    language = models.CharField(max_length=2)
    mode = models.CharField(max_length=10)
    page_id = models.CharField(max_length=80)
    package = models.JSONField()
    package_digest = models.CharField(max_length=64)
    decision = models.CharField(max_length=12)
    reason = models.CharField(max_length=500, blank=True)
    scheduled_for = models.DateTimeField()
    status = models.CharField(max_length=16)
    receipt_id = models.CharField(max_length=120, blank=True)
    last_error = models.CharField(max_length=80, blank=True)
    last_comment_poll_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["run", "language", "mode"], name="social_video_unique_review"),
            models.CheckConstraint(condition=models.Q(language__in=["en", "ur"], mode__in=["sandbox", "live"], decision__in=["approved", "rejected"]), name="social_video_review_values"),
            models.CheckConstraint(condition=models.Q(status__in=["rejected", "queued", "cancelled", "sending", "submitted", "published", "simulated", "blocked", "uncertain"]), name="social_video_status_values"),
            models.CheckConstraint(condition=models.Q(decision="approved") | models.Q(status="rejected"), name="social_video_rejected_closed"),
        ]
        indexes = [models.Index(fields=["status", "scheduled_for"], name="social_video_due_idx")]


class SocialViewerExchange(models.Model):
    """Minimized inbound event and reply outbox. Raw viewer messages are never stored."""
    publication = models.ForeignKey(VideoSocialPublication, on_delete=models.PROTECT, related_name="viewer_exchanges")
    channel = models.CharField(max_length=12)
    event_digest = models.CharField(max_length=64, unique=True)
    viewer_digest = models.CharField(max_length=64)
    target_id = models.CharField(max_length=180, blank=True)
    received_at = models.DateTimeField()
    language = models.CharField(max_length=2)
    intent = models.CharField(max_length=16)
    reply = models.CharField(max_length=1000, blank=True)
    status = models.CharField(max_length=16)
    receipt_id = models.CharField(max_length=180, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(channel__in=["comment", "messenger"], language__in=["en", "ur"]), name="social_exchange_channel_lang"),
            models.CheckConstraint(condition=models.Q(status__in=["queued", "sending", "sent", "simulated", "escalated", "opted_out", "blocked", "uncertain"]), name="social_exchange_status"),
        ]
        indexes = [models.Index(fields=["status", "received_at"], name="social_exchange_due_idx"),
                   models.Index(fields=["viewer_digest", "created_at"], name="social_exchange_viewer_idx")]


class SocialCampaignEvaluation(models.Model):
    """Append-only, point-in-time evidence and a review-only improvement plan."""
    run = models.ForeignKey(FundraisingAgentRun, on_delete=models.PROTECT, related_name="evaluations")
    recorded_by = user_field()
    mode = models.CharField(max_length=10)
    request_key = models.UUIDField()
    observations = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["run", "mode", "request_key"], name="social_eval_unique_request"),
            models.CheckConstraint(condition=models.Q(mode__in=["sandbox", "live"]), name="social_eval_mode_valid"),
        ]


class SocialDonationEvidence(models.Model):
    """Officer-attested external settled receipt, not a payment or pledge."""
    publication = models.ForeignKey(VideoSocialPublication, on_delete=models.PROTECT, related_name="donation_evidence")
    recorded_by = user_field()
    reference_digest = models.CharField(max_length=64, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    received_at = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0), name="social_donation_positive")]


class CampaignCreativePlan(models.Model):
    """Immutable creative decisions bound to the exact run and verified asset."""
    run = models.OneToOneField(FundraisingAgentRun, on_delete=models.PROTECT, related_name="creative_plan")
    source_digest = models.CharField(max_length=64)
    plan_digest = models.CharField(max_length=64)
    plan = models.JSONField()
    provider = models.CharField(max_length=12, choices=[("local", "Local"), ("gemini", "Gemini")])
    model = models.CharField(max_length=80)
    work_key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(provider__in=["local", "gemini"]), name="creative_plan_provider")]


class CampaignVideoJob(models.Model):
    """One provider submission per plan; the POST uncertainty boundary is durable."""
    plan = models.OneToOneField(CampaignCreativePlan, on_delete=models.PROTECT, related_name="video_job")
    status = models.CharField(max_length=16, default="submitting")
    operation_id = models.CharField(max_length=220, blank=True, default="")
    source_sha256 = models.CharField(max_length=64, blank=True, default="")
    source_size = models.PositiveBigIntegerField(default=0)
    error_code = models.CharField(max_length=64, blank=True, default="")
    requested_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(status__in=["submitting", "submitted", "ready", "failed", "uncertain"]), name="creative_job_status"),
            models.CheckConstraint(condition=~models.Q(status__in=["submitted", "ready"]) | ~models.Q(operation_id=""), name="creative_job_known_id"),
            models.CheckConstraint(condition=~models.Q(status="ready") | (models.Q(source_size__gt=0) & ~models.Q(source_sha256="")), name="creative_job_ready_source"),
            models.UniqueConstraint(fields=["operation_id"], condition=~models.Q(operation_id=""), name="creative_job_unique_operation"),
        ]


class CampaignVideoQuota(models.Model):
    """Global daily count of reserved billable POST attempts, including uncertain ones."""
    day = models.DateField(unique=True)
    reserved = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(reserved__lte=20), name="creative_daily_quota_cap")]


class SocialAccount(models.Model):
    """One Page per NGO; disconnected Page IDs remain reserved to that tenant."""
    ngo = models.OneToOneField("mobile_api.RegistrationApplication", on_delete=models.PROTECT, related_name="+")
    page_id = models.CharField(max_length=40, unique=True)
    display_name = models.CharField(max_length=200)
    token_ciphertext = models.TextField(blank=True, default="")
    scopes = models.JSONField(default=list)
    expires_at = models.DateTimeField(null=True, blank=True)
    active = models.BooleanField(default=False)
    revision = models.PositiveIntegerField(default=1)
    messenger_subscribed = models.BooleanField(default=False)
    connected_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class SocialOAuthFlow(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ngo = models.ForeignKey("mobile_api.RegistrationApplication", on_delete=models.CASCADE, related_name="+")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    membership_version = models.PositiveIntegerField()
    state_digest = models.CharField(max_length=64, unique=True)
    candidates_ciphertext = models.TextField(blank=True, default="")
    status = models.CharField(max_length=16, default="pending")
    expires_at = models.DateTimeField(db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)


class SocialConnectionAttempt(models.Model):
    """Bounded credential verification attempts; never records credentials."""
    ngo = models.ForeignKey("mobile_api.RegistrationApplication", on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
