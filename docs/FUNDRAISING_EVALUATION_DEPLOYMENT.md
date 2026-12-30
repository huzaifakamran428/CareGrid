# CareGrid Agentic AI — Phases 5 and 6

## Phase 5: evidence → evaluation → next-cycle recommendation

1. The NGO officer continues to approve the exact video and destination using the existing Phase 3 workflow. Phase 4 retains deduplicated viewer events and reply receipts.
2. Open the fundraising workspace, enter the agent run ID, select sandbox or live, and view results or save an immutable snapshot. POST requests have a UUID idempotency key; authorizations follow the existing NGO administrator scope.
3. The evaluation includes approval/publication status, recorded inbound events by intent and outcome, confirmed or simulated replies, reply percentage of **recorded events** (not a unique-person or delivery rate), and review-only suggestions. Counts are cumulative; snapshots retain point-in-time evidence and the dashboard compares the two newest snapshots in the selected mode. Sandbox never contributes to live totals.
4. A scheduled worker saves at most one snapshot per run/mode/UTC day. It can request Meta's documented lifetime total_video_views per confirmed Facebook video, only with CAREGRID_SOCIAL_INSIGHTS_LIVE=1 and the existing Page allowlist, live flag, token and version. No additional write endpoints are introduced. Unsupported, denied, malformed and unrequested values stay null; summing plays does not measure unique people, reach, impressions or conversions. The dashboard's current internal report does not call Meta; the latest stored snapshot contains worker observations.
5. For live confirmed publications only, an authorized NGO administrator may attest that an external finance receipt has settled, using an opaque finance reference (not donor identity, bank/card data or transaction credentials), PKR amount and settlement date. References are deduplicated per NGO across runs and stored as a digest. The receipt attestation is immutable and audited; it does not create a payment, allocate funds, change the need or independently verify payment. If an attestation is wrong, stop using that report and reconcile offline; reversal UI is not implemented. The total and comparison to the original verified gap are labeled officer-attested evidence only. Actual total donations, causal conversion and ROI are unknown.
6. The deterministic evaluation creates recommendations for unresolved questions, uncertain writes, blocked actions, insufficient insights or missing settlement evidence. The next-cycle plan is proposed for review only. An officer must verify the new monthly funding need, approve any new candidate, and review the existing scope constraints. No automatic reduction of the gap, repeated posting, model fine-tuning or autonomous policy changes.

### Local Windows verification

Use the same portal database environment established for phases 1–4, back it up, then run the combined installer. Keep workers stopped while migrating/testing. All installer tests use mock provider, sandbox flags, and synthetic test records. Existing PostgreSQL tests use Django's separate test database.

Run evaluation from the existing portal service directory with the same private environment and interpreter:
```powershell
python manage.py run_fundraising_evaluation --actor-id <existing-officer-id> --ngo-id <existing-ngo-uuid> --watch --interval 3600
```
No IDs or keys are generated or inferred. See FUNDRAISING_AGENT_VIDEO.md and FUNDRAISING_SOCIAL_ENGAGEMENT.md for the Phase 1–4 workers. Run one worker per authorized NGO; retry uncertain remote writes only after manual reconciliation, never automatically. The evaluation command performs reads and writes evaluation records only.

## Phase 6: low-resource deployment (private, isolated pilot)

This first deployable profile is **not a public production configuration**. The legacy integrated portal was explicitly local-only; the new private-pilot setting permits it with DEBUG off, sandbox-only flags, secure cookies and localhost host validation. The reverse proxy publishes only to host loopback at HTTPS port 8443. No publicly accessible database/AI service or webhook. Do not bind to 0.0.0.0, expose this through a public tunnel, substitute real beneficiary data or use a live Page token. Public production needs a security/privacy review of the full portal, domain and TLS, durable public webhook, dedicated database roles, real SMTP, permissions, retention and reconciled backups. Gemini/Meta keys belong in protected runtime configuration only, not Git or image builds. The pilot intentionally rejects non-mock and live flags; test real APIs separately on the existing local system before engineering a reviewed public deployment.

Services: PostgreSQL 17 isolated pilot volume; one Gunicorn Django process (two threads); loopback FastAPI/Uvicorn; a single serial worker profile (agent, social, daily evaluation); Caddy serving collected static files and HTTPS using a private development CA. The AI and worker share the portal's network namespace to preserve the existing loopback-only draft endpoint. The private media volume is not exposed by Caddy. The worker profile is opt-in and requires an existing authorized officer and NGO UUID in the pilot DB.

Recommended starting hardware (estimates, not benchmark claims):
- Existing Windows development: 4 CPU threads, 8 GB RAM and at least 15 GB free disk; no GPU.
- Private Docker pilot: 4 vCPU, 6 GB RAM, 25 GB SSD. Containers have individual CPU/memory ceilings; worker capped at 2 CPUs/1.5 GB; single render; video is existing CPU FFmpeg/eSpeak/Pillow. No GPU or Ollama models required.
- 2 vCPU/4 GB may be usable without concurrent rendering but measure latency, memory and job failures. Start 4 vCPU/8 GB for a small real deployment and adjust based on actual load; no claim of production capacity. PostgreSQL and private media volumes grow; monitor and set retention manually with backup/review.
- Docker Engine + Compose, Python, Django, FastAPI, PostgreSQL, Gunicorn, Caddy, FFmpeg, eSpeak NG, Pillow and LangGraph are free/open-source technologies (hosting, storage, email and API usage may cost money). Gemini API offloads model inference but current quotas, pricing and data terms need verification before production.

### Pilot launch (Linux or Docker Desktop with Linux containers)

From the repository root:
```bash
cd deploy/agentic
cp pilot.env.example pilot.env
python -c "import secrets; print(secrets.token_urlsafe(64)); print(secrets.token_urlsafe(32)); print(secrets.token_urlsafe(48))"
```
Privately fill DJANGO_SECRET_KEY, DB_PASSWORD and CAREGRID_FUNDRAISING_TOKEN with separate generated values. Restrict pilot.env permissions (Linux chmod 600). Never commit or share. Use a fresh pilot database; do not point the profile at your existing portal/core DB. Synthetic accounts only; email is console-only in this profile, so test codes may appear in private administrator logs.

```bash
docker compose --env-file pilot.env config --quiet
docker compose --env-file pilot.env build
docker compose --env-file pilot.env up -d db
docker compose --env-file pilot.env run --rm portal python manage.py check
docker compose --env-file pilot.env run --rm portal python manage.py migrate --database default
docker compose --env-file pilot.env run --rm portal python manage.py createsuperuser
docker compose --env-file pilot.env up -d
docker compose --env-file pilot.env ps
```
Use https://localhost:8443 from the Docker host (or authorized SSH local port forwarding). Caddy uses a local CA. Export its certificate with:
```bash
docker compose --env-file pilot.env cp proxy:/data/caddy/pki/authorities/local/root.crt ./pilot-root.crt
```
Verify the certificate against your own container and trust it only on your authorized test machine; never bypass TLS warnings. Remove test CA trust when done. Root certificate export may require waiting for Caddy to initialize. Configure synthetic NGO and officer with existing registration/approval flow. Put their IDs in pilot.env. Start worker:
```bash
docker compose --env-file pilot.env --profile workers up -d worker
docker compose --env-file pilot.env --profile workers logs --tail=50 worker
docker compose --env-file pilot.env --profile workers ps
docker stats --no-stream
```
Check both AI and portal health in compose ps (portal readiness checks PostgreSQL and pending migrations); readiness has no public route. Worker logs have stage and snapshot IDs. A healthy service does not prove Gemini, Meta or payment operation.

### Backup and operation
```bash
docker compose --env-file pilot.env exec -T db pg_dump -U caregrid -d caregrid_agentic_pilot -Fc > caregrid_agentic_pilot.dump
docker compose --env-file pilot.env --profile workers stop
```
On Windows use a binary-safe shell or pg_dump -f inside the container and copy the file. Backup private media separately with the stack stopped; protect both backups, test restore to a disposable DB, and do not use down -v unless deliberately deleting all pilot data. Do not publish backups, private media or environment files. Monitor disk, OOM, latency, error logs, DB connection and per-worker success. Stop workers before applying new migrations and backup first. Rebuild application image after code changes.

### Final acceptance gates (not performed by installer)
- Local Gemini: set a supported model and private API key server-side, test one minimal sanitized prompt; verify rate limits and quota behavior.
- Meta: verify app/Page permissions, authorized Page mapping, supported Graph version, webhook signature and URL, then live approval of one exact test candidate; confirm Page receipt. Test viewer consent/opt-out, unknown escalation and verified donation destination.
- Evaluation: verify actual insight endpoint permissions and lifetime count, compare with Page data; confirm no invented donations, independent settlement attestation and tenant isolation. Review recommendations with officer.
- Deploy public only after full security review, domain/HTTPS/webhook, accurate backups/restore, secret rotation, load test, SMTP/privacy and audit review. The provided private pilot profile is not a production public deploy.

References: https://developers.facebook.com/docs/graph-api/reference/video/video_insights/ ; https://docs.docker.com/compose/how-tos/startup-order/ ; https://docs.docker.com/compose/how-tos/networking/
