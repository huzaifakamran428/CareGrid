from django.urls import path
from .views import Login, Verify, Logout, Profile, AccountStatus, DigitalID, DigitalIDPhoto
from .registration import Signup, SignupNgos
urlpatterns = [
    path("auth/signup/", Signup.as_view()),
    path("auth/signup/ngos/", SignupNgos.as_view()),
    path("auth/login/", Login.as_view()), path("auth/verify/", Verify.as_view()),
    path("auth/logout/", Logout.as_view()), path("beneficiary/me/", Profile.as_view()),
    path("beneficiary/me/status/", AccountStatus.as_view()), path("beneficiary/me/digital-id/", DigitalID.as_view()),
    path("beneficiary/me/digital-id/photo/", DigitalIDPhoto.as_view(), name="mobile_digital_id_photo"),
]

from .support import Complaints
urlpatterns += [path('beneficiary/me/complaints/', Complaints.as_view())]

from .workflow_api import WorkflowAPI
urlpatterns += [path("workflows/", WorkflowAPI.as_view()),path("workflows/<str:module>/", WorkflowAPI.as_view()),path("workflows/<str:module>/<int:pk>/download/", WorkflowAPI.as_view())]

# CAR-310 A3: authenticated draft campaign assets.
from .fundraising_assets_api import CampaignAssetsAPI, CampaignAssetAPI
urlpatterns += [
    path("fundraising/campaigns/<int:campaign_id>/assets/", CampaignAssetsAPI.as_view()),
    path("fundraising/assets/<int:asset_id>/", CampaignAssetAPI.as_view()),
]

# CAR-310 A4/A5: human decision, manual export and sandbox queue endpoints.
from .fundraising_review_api import CampaignReviewAPI, ApprovedExportAPI, SchedulePublicationAPI, PublicationStatusAPI
urlpatterns += [
    path("fundraising/assets/<int:asset_id>/review/", CampaignReviewAPI.as_view()),
    path("fundraising/approvals/<int:approval_id>/export/", ApprovedExportAPI.as_view()),
    path("fundraising/approvals/<int:approval_id>/publications/", SchedulePublicationAPI.as_view()),
    path("fundraising/publications/<int:job_id>/", PublicationStatusAPI.as_view()),
]

# CAR-310 A6/A7: approved donor FAQ retrieval and observed campaign analytics.
from .fundraising_insights_api import CampaignFAQAPI, DonorCampaignsAPI, DonorAssistantAPI, CampaignBaselineAPI, CampaignAnalyticsAPI, FundraisingRecommendationsAPI
urlpatterns += [
    path("fundraising/approvals/<int:approval_id>/faqs/", CampaignFAQAPI.as_view()),
    path("fundraising/donor/campaigns/", DonorCampaignsAPI.as_view()),
    path("fundraising/approvals/<int:approval_id>/ask/", DonorAssistantAPI.as_view()),
    path("fundraising/campaigns/<int:campaign_id>/baseline/", CampaignBaselineAPI.as_view()),
    path("fundraising/campaigns/<int:campaign_id>/analytics/", CampaignAnalyticsAPI.as_view()),
    path("fundraising/recommendations/", FundraisingRecommendationsAPI.as_view()),
]

# CAR-310 A1/A2 and workspace discovery.
from .fundraising_workspace import (
    AuthorizedBudgetAPI, VerifiedNeedAPI, FundingGapAPI, FundingGapDetailAPI,
    CampaignCreateAPI, CampaignDetailAPI, FundraisingWorkspaceAPI,
)
urlpatterns += [
    path("fundraising/workspace/", FundraisingWorkspaceAPI.as_view()),
    path("fundraising/budgets/", AuthorizedBudgetAPI.as_view()),
    path("fundraising/needs/", VerifiedNeedAPI.as_view()),
    path("fundraising/needs/<int:need_id>/gap/", FundingGapAPI.as_view()),
    path("fundraising/gaps/<int:gap_id>/", FundingGapDetailAPI.as_view()),
    path("fundraising/gaps/<int:gap_id>/campaigns/", CampaignCreateAPI.as_view()),
    path("fundraising/campaigns/<int:campaign_id>/", CampaignDetailAPI.as_view()),
]

# CAR-310 Phase 1B/2: scoped agent status and private video previews.
from .fundraising_agent_api import AgentRunsAPI, AgentVideoAPI, AgentCreativeAPI
urlpatterns += [
    path("fundraising/agent/runs/", AgentRunsAPI.as_view()),
    path("fundraising/agent/runs/<int:run_id>/creative/", AgentCreativeAPI.as_view()),
    path("fundraising/agent/runs/<int:run_id>/<str:lang>.<str:extension>", AgentVideoAPI.as_view()),
]

# CAR-310 Phases 3/4: explicit MP4 approval and social engagement.
from .fundraising_social_api import (
    VideoSocialReviewAPI, VideoSocialListAPI, VideoSocialCancelAPI,
    VideoSocialExchangesAPI, VideoSocialSimulateAPI, meta_webhook,
)
urlpatterns += [
    path("fundraising/social/runs/<int:run_id>/review/", VideoSocialReviewAPI.as_view()),
    path("fundraising/social/publications/", VideoSocialListAPI.as_view()),
    path("fundraising/social/publications/<int:publication_id>/cancel/", VideoSocialCancelAPI.as_view()),
    path("fundraising/social/publications/<int:publication_id>/simulate/", VideoSocialSimulateAPI.as_view()),
    path("fundraising/social/exchanges/", VideoSocialExchangesAPI.as_view()),
    path("fundraising/social/webhook/", meta_webhook),
]

from .fundraising_evaluation_api import SocialEvaluationAPI, SocialDonationEvidenceAPI
urlpatterns += [
    path("fundraising/social/runs/<int:run_id>/evaluation/", SocialEvaluationAPI.as_view()),
    path("fundraising/social/publications/<int:publication_id>/donation-evidence/", SocialDonationEvidenceAPI.as_view()),
]

from .security_api import EmailProofRequest, EmailProofVerify, PasswordResetRequest
urlpatterns += [
    path("auth/email/request/", EmailProofRequest.as_view(), name="email_proof_request"),
    path("auth/email/verify/", EmailProofVerify.as_view(), name="email_proof_verify"),
    path("auth/password/reset/", PasswordResetRequest.as_view()),
]

from .security_api import GoogleAvailability, MobileGoogleStart, MobileGooglePoll
urlpatterns += [
    path("auth/google/availability/", GoogleAvailability.as_view()),
    path("auth/google/mobile/start/", MobileGoogleStart.as_view()),
    path("auth/google/mobile/poll/", MobileGooglePoll.as_view()),
]


# BEGIN CAR-310 autonomous supervisor phase 1
from fundraising_supervisor.api import SupervisorStatusAPI
urlpatterns += [path("fundraising/supervisor/", SupervisorStatusAPI.as_view(), name="fundraising_supervisor")]
# END CAR-310 autonomous supervisor phase 1

# CAR-310 financial intelligence phase 2
from financial_intelligence.api import IntelligenceAPI, ReceiptAPI
urlpatterns += [
    path("fundraising/intelligence/", IntelligenceAPI.as_view(), name="fundraising_intelligence"),
    path("fundraising/intelligence/receipts/", ReceiptAPI.as_view(), name="fundraising_intelligence_receipts"),
]


# CAR-310 Phases 5–7: NGO-owned credentials and social automation.
from .fundraising_accounts_api import SocialAccountAPI, oauth_callback
urlpatterns += [
    path("fundraising/social/accounts/", SocialAccountAPI.as_view()),
    path("fundraising/social/accounts/oauth/callback/", oauth_callback, name="fundraising_meta_callback"),
    path("fundraising/social/accounts/oauth/start/", SocialAccountAPI.as_view(), {"action": "oauth/start"}),
    path("fundraising/social/accounts/oauth/confirm/", SocialAccountAPI.as_view(), {"action": "oauth/confirm"}),
    path("fundraising/social/accounts/manual/", SocialAccountAPI.as_view(), {"action": "manual"}),
    path("fundraising/social/accounts/manual/confirm/", SocialAccountAPI.as_view(), {"action": "manual/confirm"}),
    path("fundraising/social/accounts/disconnect/", SocialAccountAPI.as_view(), {"action": "disconnect"}),
    path("fundraising/social/accounts/messenger/subscribe/", SocialAccountAPI.as_view(), {"action": "messenger/subscribe"}),
]
