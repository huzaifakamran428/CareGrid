# CAR-310 — Phase 3/4: approved video publishing and donor assistance

Base: develop `d5249ad5387b1956612a7c1ad0775dbff38c02eb` (PR 73).
Existing Phase 0–2 functionality is preserved. 0011 adds two tables; do not
change the canonical core database. Install using the standalone installer.
This is the Facebook Page vertical slice; Instagram/TikTok and wider
multilingual free-form replies are not implemented here.

## Workflow

1. Run the existing scoped Phase 1B/2 agent against a **fictional verified
   current positive funding gap**. New videos are private publication candidates
   without an embedded "DRAFT" watermark. The preview dashboard and manifest
   still treat them as unapproved. Older watermarked videos are sandbox-only.
2. Sign in as an authorized NGO administrator. From Fundraising, refresh
   agent runs. In the new Video approval and social engagement panel select
   the run ID, language, sandbox mode and a schedule (now or shortly ahead).
   Load the exact video package, watch it and check the fixed fact-based
   caption, verified donation link, Page and hash. Confirm and approve (or
   reject with a reason). Approval is immutable per run, language and mode.
   Poster approvals cannot approve videos. Sandbox and live decisions are
   separate. Only an approved package creates a queued publication. Cancel
   is allowed before claim; no approval bypass.
3. In a PowerShell terminal with the same portal settings, media root and
   virtual environment already configured, use:

```powershell
$py = (Resolve-Path .\backend\services\mobile_service\.venv\Scripts\python.exe).Path
$env:PYTHONPATH = (Resolve-Path .\backend).Path
$env:CAREGRID_SOCIAL_LIVE = "0"
$env:CAREGRID_SOCIAL_ENGAGEMENT_LIVE = "0"
$actor = Read-Host "Authorized NGO administrator user_id"
$ngo = Read-Host "NGO ngo_id"
& $py backend/services/mobile_service/manage.py run_fundraising_social --actor-id $actor --ngo-id $ngo
```

   Continue with `--watch --interval 300` for automatic bounded processing.
   Refresh social status: the sandbox receipt is explicitly synthetic.
   No Facebook account or API calls are needed.
4. In the new panel, use the simulated publication ID, unique fictional event
   ID and fictional viewer ID, channel comment or messenger, and message
   "How can I donate?" (or Urdu "عطیہ کیسے دیں؟"). If a fictional verified
   donation destination is configured before creation of the A3 asset, the
   agent queues a reply with that exact link; otherwise escalates.
   Use a fictional example.org link for test only, never collect real money.
   Run the social worker again; see simulated reply. Other supported intents:
   thanks and stop; unknown, risky, unsupported and missing-link messages
   are escalated without sending. Opt-out is persistent for Page/channel.
   A viewer receives at most one automated response per 24 hours per
   Page/channel; deduplicated event IDs prevent duplicate sends.
5. No automatic payment, bank details, card credentials, public donation
   confirmations, or false donation statistics are generated. Donation
   completion occurs through the independently verified NGO landing page.

## Live API configuration (deferred; do not set during this test)

The first supported platform is Facebook Page video upload and replies to
public video comments / user-initiated Messenger texts. Restrictions and
permissions are subject to Meta review and platform policies. For official
documentation:
- https://developers.facebook.com/docs/graph-api/reference/page/videos/
- https://developers.facebook.com/docs/graph-api/reference/object/comments/
- https://developers.facebook.com/docs/graph-api/webhooks/getting-started/
- https://developers.facebook.com/docs/graph-api/webhooks/getting-started/webhooks-for-pages/
- https://developers.facebook.com/docs/messenger-platform/send-messages/

Obtain authorized Page access and appropriate app permissions first
(pages_show_list, pages_manage_posts, pages_read_engagement,
pages_manage_engagement, pages_manage_metadata, pages_messaging as applicable).
Verify current API version, Page tasks, video upload method/limits and
status fields in an isolated test Page. A real upload or permission check
has NOT been performed here. Graph API version is explicitly configured.

Server-side secret configuration (do not commit, log, or send in chat):
- CAREGRID_SOCIAL_PAGES_JSON maps an approved CareGrid NGO UUID to
  its numeric Facebook Page ID (unique Page per NGO).
- CAREGRID_META_GRAPH_VERSION e.g. v27.0 if your app supports it
- CAREGRID_META_PAGE_TOKEN_<page_id> for the authorized Page only
- CAREGRID_META_APP_SECRET and CAREGRID_META_VERIFY_TOKEN (private)
- CAREGRID_VERIFIED_DONATION_URLS already maps NGO ID to verified HTTPS link
- CAREGRID_SOCIAL_LIVE=1 permits live review/publish; separate
  CAREGRID_SOCIAL_ENGAGEMENT_LIVE=1 permits live inbound and replies.

Keep both flags at 0 until operator intentionally enables the pilot.
Configure HTTPS callback /api/mobile/v1/fundraising/social/webhook/ and
subscribe Page messages through the authorized app. Verify reverse proxy
body cap of 256 KB and redaction of request query strings (verify token),
headers, bodies and credentials. Check the actual portal URL prefix.
The webhook verifies the HMAC SHA256 signature and queues only inbound
recipient-matched text events. No unsigned/echo/proactive messages,
foreign Pages or out-of-window replies. Comment polling covers the latest
25 top-level comments returned per confirmed video per cycle; no pagination
or full historical backfill in this pilot. Unknown events are ignored or
escalated, with manual review in the actual Page inbox (raw text not stored).
Messenger assistance is Page-level; association with latest approved
publication is routing context only, not source/attribution evidence.

Once live is explicitly enabled, a fresh live review package must be
approved and queued (a sandbox decision never transfers). Worker rechecks
the scope, approver, current gap, exact package, destination and file integrity.
It attempts one upload using the Page video edge. An ID marks submitted,
not published; a subsequent read must confirm published and ready. The
remote video ID is retained. If response is uncertain or process crashes
during a send, the outbox stays uncertain or sending; it is NEVER blindly
replayed. Reconcile manually in Meta Business Suite before any new action.
Turning off flags prevents new live dispatch. A stale/cancelled queued job
is blocked; already submitted or published content must be reviewed/removed
in the authorized Page interface. No automatic deletion is provided.
Limit one worker per NGO and one publishing cycle per 300 seconds during
the pilot; set smaller operational limits and monitor rate quotas and storage.

The reply assistant uses a deterministic English/Urdu exact-intent
allowlist rather than transmitting viewer messages to Gemini. This is
intentional for privacy, no extra LLM cost and guardrails. The system does
not retain raw message text or user names. Temporarily retains raw reply
target for pending live reply only; clears it before submitting, at expiry
or blocking. HMAC fingerprints persist for deduplication and opt-outs.
Treat identifiers as pseudonymous personal data; restrict database access,
set retention/deletion policy and coordinate app secret rotation (rotation
changes fingerprints). Never share screenshots or raw identifiers.

## Verification and limitations

Run the installer with --migrate --db-tests after backing up the actual
integrated PostgreSQL DB. It checks migration drift and tests existing
provider/agent/video and new connector and synthetic Django tests. No
external requests are made by tests. No public live publish or live
Messenger/Meta token check has been executed here. Run full A1–A7 regression
and live low-volume test only after all phases are ready. Phase 5 will
consume confirmed publication and exchange receipts separately from sandbox
data, and must never infer donation completion from a link click or message.
