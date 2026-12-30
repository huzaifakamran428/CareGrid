# CAR-310 — Phase 1B and Phase 2 (low-resource agent + edited video)

Target baseline: develop `75fb40f77cfe5a1a4b1a1958b5ae034b83ef8f71`.
The installer also checks/applies Phase 1A if absent. Use the existing integrated
PostgreSQL portal and developer-owned feature/database branch, not core DB.
Never use real people or real financial records in the FYP environment.

## What is implemented

* One opt-in scoped worker scans the current month (or an explicitly chosen
  month) for the latest officer-verified need and authorized budget. No
  positive verified gap means no campaign. Existing manual campaigns are not
  overwritten. No unverified pledge is counted. A run is unique per FundingGap.
* LangGraph routes among the three allowed write tools: A2 draft, A3 media,
  and private CPU video rendering. Gemini (if configured) generates the
  bilingual script/strategy through the existing internal service; it does not
  receive amounts, identities, evidence or messages. Tool selection is a
  deliberately bounded workflow, not arbitrary LLM-controlled actions.
* PostgreSQL checkpoints after each stage. Stable request UUIDs reuse saved
  A2/A3 artifacts on restart; lease and three-attempt cap prevent overlapping
  workers or unbounded billable retries. Failed runs require an explicit
  one-shot --retry; normal scheduled scans do not retry them.
* Two 720x1280 H.264/AAC MP4s, English/Urdu, cut scenes from the existing
  validated bilingual script. Pillow shapes captions with local fonts (native RAQM, or BASIC with Arabic reshaper and BiDi fallback),
  eSpeak NG voice, FFmpeg encodes/concatenates and muxes narration, SRT timing
  is derived from each scene's audio duration, and ffprobe validates playback
  metadata. Each video is visibly marked DRAFT. The amount is injected from
  verified facts locally; no fabricated images of beneficiaries. The
  video style is a text/graphics explainer, not photorealistic generative video.
  The CPU worker uses two encoder threads, 150 s per language, 18 scenes per
  language, 80 MiB per final video. Speech quality, spelling and semantic
  accuracy still require an NGO reviewer.
* New migration finance_live/0010 adds FundraisingAgentRun. Manifest binds
  both MP4s, subtitles, thumbnails, script/storyboard, verified facts and
  existing asset content hash. Authenticated officer-only preview verifies
  scope, currentness, manifest and requested file hash. Web fundraising page
  has a new AI agent · Video drafts panel.
* An awaiting_review checkpoint is terminal for this version. Existing A4
  still reviews **SVG/poster assets only**. No video approval, scheduling,
  publishing, payment, chatbot or externally sent message is added. Phase 3
  must bind video manifest/identity/account to an authorized human decision
  and add a live connector. No approval or job is created by this worker.

## Prerequisites and installation

Use the standalone installer supplied with this change from the repository
root. It recognizes a previously applied Phase 1A and refuses conflicting
changes. It never commits, pushes, resets, cleans, seeds, or drops any database.
It installs existing Python requirements plus LangGraph and Pillow in the
existing portal venv. On Windows, missing media binaries can be installed using
winget packages Gyan.FFmpeg and eSpeak-NG.eSpeak-NG; approval prompts may
appear. Open a fresh terminal if PATH has not refreshed. For Linux, install
ffmpeg, espeak-ng, fonts-dejavu-core, fonts-noto-core via your OS package
manager. Both ffmpeg and ffprobe must be available; eSpeak NG must include
English and Urdu voices. If PATH is unavailable, set CAREGRID_FFMPEG,
CAREGRID_FFPROBE, CAREGRID_ESPEAK to trusted absolute executable paths.
Optional CAREGRID_VIDEO_FONT_EN/UR select installed font files; RAQM is optional; on a build without RAQM, the installer adds arabic-reshaper and python-bidi. Check Urdu preview manually. Media must NOT be under static/media
directories, a project directory, or a publicly shared path. Restrict its
filesystem permissions to the portal/worker OS account.

Before migration back up the local portal DB, stop old servers, reuse your
existing configured DB environment (START_HERE.md). From project root:
```powershell
python "$HOME\Downloads\Install_CareGrid_Phases_1B_2.py" --migrate --db-tests
```
The installer checks the configured PostgreSQL portal and refuses SQLite,
shared-core, or a DB matching DB_CORE_NAME. Without --migrate, it does not
modify your database. The optional --db-tests runs only the new integration
suite in the separate Django test DB; existing tested fixtures are reused.
Finish all A1–A7 regression tests before merging.

## Start services (PowerShell; repository root, same configured portal env)

Use fictional data in the integrated portal. Set a private directory path and
an internal authentication token. Run this in the portal terminal; retain
the token securely and make the exact same settings available to the child
service/worker. Do not commit tokens, do not paste an API key in chat.

```powershell
$py = (Resolve-Path .\backend\services\mobile_service\.venv\Scripts\python.exe).Path
$env:PYTHONPATH = (Resolve-Path .\backend).Path
$env:CAREGRID_AGENT_MEDIA_ROOT = Join-Path $HOME ".caregrid\agent-media"
$env:CAREGRID_FUNDRAISING_TOKEN = (& $py -c "import secrets; print(secrets.token_urlsafe(48))")
$env:CAREGRID_FUNDRAISING_PROVIDER = "mock"
# For real Gemini only, synthetic/public non-sensitive facts:
# $env:CAREGRID_FUNDRAISING_PROVIDER = "gemini"
# $env:CAREGRID_FUNDRAISING_MODEL = "gemini-3.1-flash-lite"
# $env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new("",(Read-Host "Gemini key" -AsSecureString)).Password
$ai = Start-Process -FilePath $py -ArgumentList @("-m","uvicorn","ai_services.fundraising_service.app.main:app","--host","127.0.0.1","--port","8011") -PassThru
# Verify health before generating.
Invoke-RestMethod http://127.0.0.1:8011/health
# Inspect authorized fictional officers and NGOs without showing credentials:
& $py backend/services/mobile_service/manage.py shell -c "from mobile_api.models import NgoAdministrator; print(list(NgoAdministrator.objects.values('user_id','ngo_id')))"
```

Authorize a fictional monthly budget and record a fictional verified need from
the NGO portal. Set the actor ID and NGO ID shown for your active test NGO.
The process operator is responsible for authorization to run the worker as
this officer; the code checks active user, tenant, membership and officer
role on every protected stage. Never run it under a generic superuser.
```powershell
$actor = Read-Host "Authorized NGO administrator user_id"
$ngo = Read-Host "NGO ngo_id"
& $py backend/services/mobile_service/manage.py run_fundraising_agent --actor-id $actor --ngo-id $ngo
```
Use --month YYYY-MM-01 if the verified records were created for a historical
fictional month. To run automatically add --watch --interval 300 (one worker,
one scoped NGO; run as a managed service on Linux). A failed checkpoint will
not auto-repeat: fix the diagnosed issue and run the same command once with
--retry, up to three total attempts. Runs for newer verified gaps use a
different FundingGap ID; old assets become stale and their previews fail closed.
If no gap or manual campaign is present, the worker stops without generation.

Start the web portal with the same environment, including identical media
root and token, e.g. in the original terminal:
```powershell
& $py backend/services/mobile_service/manage.py runserver 127.0.0.1:8001
```
Sign in as your NGO officer and open Fundraising; click Refresh agent runs.
Expected: awaiting_review with both playable videos and subtitles. Check all
words/narration, exact verified amount and lack of invented claims. Use
manual video review only. Stop the AI child process you launched via
`Stop-Process -Id $ai.Id` when finished. Never terminate unrelated processes.

## Verification

Offline unit tests in fundraising_service/tests verify parser/response, graph
routing and continuation, letter shaping, bounded scenes, audio timing, real
FFmpeg output (synthetic waveform fixture), integrity hashes, invalid input.
Actual narration needs installed eSpeak NG. PostgreSQL tests verify no-input
stop, zero-gap stop, same-gap idempotency, checkpoint retry, foreign officer
and file access rejection, tampering, stale source and no approval/publication.
Run a real low-volume Gemini synthetic smoke test and record it separately.
This script does not claim empirical live inference, real TTS, complete portal
regression, or production deployment. Rerun tests on your system.

## Deployment

4 vCPU / 8 GB Linux VPS pilot estimate; 2 vCPU / 4 GB only for a limited demo.
Use one CPU worker, process supervisor, HTTPS proxy, separate private FastAPI
service bound to loopback, private PostgreSQL/media root. Keep provider keys in
a secret store; mock default tests and approve paid data terms before live
private information; never send confidential records to unpaid Gemini.
Monitor CPU, disk, memory, rendering times, lease-expired jobs and API quota.
Back up database and video files together. Review and remove abandoned,
unreferenced render directories under the private root (never delete files
referenced by an active lease or manifest; automate retention in production).
No external social accounts are modified.
