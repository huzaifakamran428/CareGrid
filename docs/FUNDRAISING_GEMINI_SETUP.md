# CAR-310 — Phase 1A: Gemini draft provider

This is the first incremental Gemini-first change, against develop commit
`75fb40f77cfe5a1a4b1a1958b5ae034b83ef8f71`. It enables remote text inference
for A2, not autonomous orchestration or social publication. No GPU or local model
download is needed for Gemini.

## Behavior and safeguards

- Mock remains the default (no provider traffic). Ollama stays available.
- Gemini uses the fixed internal purpose `monthly_welfare_subsidy`; the request
  contains only a generic prompt and bilingual JSON schema, never amounts,
  beneficiary details, donor messages, payment credentials, names or case records.
- The framework authenticates `X-Service-Token` before calling a provider.
  Provider failures fail closed; no synthetic fallback is silently saved.
- The API key travels in the HTTPS request header and must only be stored in a
  server-side environment/secret store. The adapter doesn't return upstream
  error bodies or keys. No redirects or automatic billable retries are performed.
- Existing shared validation rejects invented numbers/URLs, missing/extra fields,
  invalid lengths, unsupported strategies and invalid language fields.
  This is not semantic fact verification; officer review is still required.
- Finance attaches verified facts and amounts, validates current gap and retains
  the provider/model when saving a review-only draft. No new database migration.
- Timeout/rate-limit/provider errors return sanitized 503; invalid/incomplete
  results return 502. Existing Django client treats unsuccessful results as failed
  generation, with no campaign saved. Retry scheduling belongs to the next agent
  milestone; an interactive call is limited to one external request.

## Local development (PowerShell, repository root)

Create a key privately in Google AI Studio (https://aistudio.google.com/apikey).
Check eligibility and current model quota. Free-tier tests must use synthetic or
non-sensitive public information, not private donor or beneficiary data. Do not
paste a key in chat, commit it, or store it in Flutter or frontend JavaScript.

Activate the same Python virtual environment used by the CareGrid fundraising
service and install the existing service requirements if necessary:

```powershell
python -m pip install -r backend/ai_services/fundraising_service/requirements.txt
$env:PYTHONPATH = (Resolve-Path ./backend).Path
python -m unittest discover -s backend/ai_services/fundraising_service/tests -p "test_*.py" -v
```

Run the service with the existing strong internal token (the exact same token
must be set in Django and FastAPI); configure the following in the **FastAPI
process shell**:

```powershell
$env:CAREGRID_FUNDRAISING_PROVIDER = "gemini"
$env:CAREGRID_FUNDRAISING_MODEL = "gemini-3.1-flash-lite"
# PowerShell 7+: concealed input. Never type or expose the key in command history.
$env:GEMINI_API_KEY = Read-Host "Google Gemini API key" -MaskInput
# Set CAREGRID_FUNDRAISING_TOKEN securely here if not already configured.
python -m uvicorn ai_services.fundraising_service.app.main:app --host 127.0.0.1 --port 8011
```

Use a separate terminal for a single synthetic smoke test. The terminal
must inherit the same existing internal service token:

```powershell
$body = @{ purpose = "monthly_welfare_subsidy" } | ConvertTo-Json
$result = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8011/draft" `
  -Headers @{"X-Service-Token"=$env:CAREGRID_FUNDRAISING_TOKEN} `
  -ContentType "application/json" -Body $body
$result | Select-Object provider, model, strategy
```

Inspect both draft languages locally. Restart with mock provider for routine
automated tests. Use existing PostgreSQL test setup to rerun A1–A7 and frontend
integration. Do not enable real publication with this change.

## Status

Offline adapter tests cover mock/Ollama dispatch, authenticated Gemini success,
strict purpose, credential and model validation, rate limits/timeouts, malformed,
blocked, truncated and unsafe outputs, size limits and secret redaction. Live
Gemini access, deployment load, bilingual quality and Django/PostgreSQL regression
tests require the project environment and user-authorized API key. The next
increment is LangGraph state/steps, scheduled verified gap selection, durable
review pause/resume and guarded tool execution.

Official docs:
- https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite
- https://ai.google.dev/gemini-api/docs/structured-output
- https://ai.google.dev/gemini-api/docs/api-key
- https://ai.google.dev/gemini-api/docs/rate-limits
- https://ai.google.dev/gemini-api/terms
