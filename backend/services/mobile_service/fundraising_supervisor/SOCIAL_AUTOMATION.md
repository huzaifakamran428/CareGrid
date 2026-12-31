# CAR-310 — Phases 5–7: connected Page, publication, Q&A and continuous evaluation

## Workflow

Phase 1 supervisor and Phase 2 financial intelligence continue to scan verified funding inputs. Phase 3–4 generate a creative plan and exact bilingual video candidate. The social supervisor notifies the configured active NGO officer once when a video is ready. The officer reviews the actual private MP4, language, caption, verified destination, account, schedule and digest in the authenticated Fundraising portal. No approval is manufactured by AI. Only a queued, still-current approval can be submitted. A returned Meta ID is **submitted**, not **published** until a read confirms processing and availability. Ambiguous writes are never replayed; manually reconcile them on the Page. Disconnecting blocks queued live jobs and discards the stored Page token, but does not retract already-sent or in-flight work.

The existing Phase 1 authorization configuration controls automatic execution. The new worker runs continuously and independently of the AI/creative worker:
```powershell
python manage.py run_fundraising_social_supervisor --check
python manage.py run_fundraising_social_supervisor --watch --poll 60 --limit 5
```
Use one supervised process per deployment; the durable outboxes claim rows atomically. The worker rotates across enabled NGOs, polls bounded recent comments, consumes verified Messenger webhooks, handles approved bilingual FAQ responses, opt-outs and daily duplicate limits, and records daily evidence snapshots. Unknown/sensitive questions are escalated for the officer to follow up on the original Page inbox; no raw viewer messages, passwords, or beneficiary data are stored or forwarded to an LLM. It does not initiate unsolicited contact. Daily evaluations report observed activity, authorized play counts when available, officer-attested settled receipts, and review-only next-cycle suggestions. No reactions or engagement are treated as donations; funding gaps continue to come from the actual verified financial ledger.

## Connection and deployment (Facebook Page only)

The NGO AI Studio link opens the existing same-origin CareGrid fundraising portal. Sign in as an active NGO administrator. The connection card provides OAuth Page selection or a manual **Page access token** fallback, not a personal login/password or app secret. The server validates the token against its own Meta app and verifies its Page identity and required scopes. One Facebook Page is reserved per NGO; disconnect/reconnect the same Page. Transfer to a different Page requires a controlled system-administrator migration so the old Page cannot be silently reassigned. Reconnect invalidates previous approval packages; generate a new verified video candidate for a new approval. The legacy environment Page mapping works only in the absence of a database account, cannot override a disconnected account, and is never exposed as a verified credential.

Server-side configuration (environment or deployment secret store, never Git or Flutter):
- `CAREGRID_SOCIAL_CONNECT_LIVE=1`: enables credential connection.
- `CAREGRID_META_APP_ID`, `CAREGRID_META_APP_SECRET`, `CAREGRID_META_GRAPH_VERSION`: approved Meta app and supported pinned Graph API version. Configure using Meta's developer dashboard and App Review/permissions as applicable.
- `CAREGRID_SOCIAL_TOKEN_KEY`: a persistent Fernet key. Generate once with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Keep it in the deployment secret store and back up securely. All portal/worker processes need the same key. Never commit, regenerate each boot or expose it to the browser. Key rotation requires re-encryption or explicit reconnect.
- `CAREGRID_META_REDIRECT_URI=https://YOUR_CAREGRID_HOST/api/mobile/v1/fundraising/social/accounts/oauth/callback/`: exact registered OAuth callback, on the same HTTPS origin as the signed-in portal. Web sessions and CSRF are enforced. Local HTTP OAuth will not work; the manual option is allowed over localhost development HTTP only. Never expose local debug over an Internet tunnel.
- Required Page scopes: `pages_read_engagement`, `pages_manage_posts`; discovery `pages_show_list`; optional `pages_manage_engagement` for comment replies, `pages_messaging` and `pages_manage_metadata` for messaging subscription, `read_insights` for authorized insights. Actual grants and provider limits govern available capabilities.
- `CAREGRID_SOCIAL_LIVE=1`: explicit live publishing switch. Requires authorized exact approval, verified Page binding, and NGO donation destination in the existing independently verified `CAREGRID_VERIFIED_DONATION_URLS` configuration.
- `CAREGRID_SOCIAL_ENGAGEMENT_LIVE=1`: additionally enables eligible comment and Messenger responses with the live switch; do not turn on unless approved by the NGO and provider.
- `CAREGRID_META_VERIFY_TOKEN`: minimum 16 characters, independently generated random token. Register the existing `https://YOUR_CAREGRID_HOST/api/mobile/v1/fundraising/social/webhook/` webhook in the Meta app with Page messages subscription and the identical verification token. Only signed inbound events are accepted. In the NGO panel click Enable Messenger to subscribe the Page. At both app and Page levels subscriptions must be configured.
- `CAREGRID_SOCIAL_INSIGHTS_LIVE=1`: opt in to fetching authorized video views; if unavailable, no fabricated metrics.

Production requires HTTPS, secret protection, durable PostgreSQL and private media storage, separate supervised worker processes, review/rollback of provider permissions, and outbound network to fixed Meta Graph hosts. Keep access logs limited to paths or redact callback query parameters; never log authentication headers, token bodies, provider responses, webhook message text or secrets. Disable live flags until all sandbox, permissions, review and webhook tests pass. Sandbox and live histories are separate.

Instagram and TikTok are not connected by this increment. They require separate provider implementations, approved scopes, content publishing capabilities, webhook/event schemas and platform review/consent. Do not present them as live or route their access tokens through the Facebook adapter. No live post, message, or payment is sent by the installer.

## Tests

The installer checks source hashes, portal identity, migrations, and configuration. `-RunTests -InstallOnly` additionally runs the synthetic isolated PostgreSQL integration suite and mocked provider contract tests. Never run live credentials during tests. Full live integration remains a later, explicitly authorized acceptance check.
