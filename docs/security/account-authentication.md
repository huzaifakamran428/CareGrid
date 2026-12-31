# CareGrid account security and Google authentication

## Sign-in and registration

- Public web/mobile registration must first request and verify a code at the exact email address. The server issues an opaque, short-lived, hashed one-use ownership proof; creating the application and consuming that proof are one database transaction. Changed, unverified, expired or replayed addresses/proofs cannot create accounts. NGO approval rules and direct sponsor registration are unchanged.
- Existing accounts use password + emailed one-time code until they choose Authenticator. Staff-provisioned accounts remain under the existing authorized provision workflow: the address is provisional until the recipient proves mailbox possession on first sign-in. Verified addresses cannot be reassigned by an NGO administrator; the account owner must use the verified change flow. The existing operator-only system superuser username sign-in is retained until the operator enrolls email or Authenticator; its password recovery remains operator-managed.
- MFA challenges are account-, credential-, purpose- and preference-version-bound, limited to five tries and five minutes. The local Flutter client and web portal respect the server-selected method. Browser sessions from before a sensitive preference change and all prior mobile sessions are revoked; a password reset invalidates Django session authentication hashes.
- From the signed-in website, open **Security** in the NGO or live-services workspace navigation (or the account/membership navigation). The identity card comes first: confirm your password, then your existing factor; the settings appear only after both checks succeed and remain unlocked for ten minutes. Start verification again if a code expires, or lock preferences explicitly when finished. Select email or set up any RFC 6238-compatible authenticator (Google Authenticator, etc.). QR images are generated solely on the CareGrid server; a manual Base32 key is available. Enrollment is confirmed with a fresh six-digit code, and eight single-use recovery codes appear once. The active TOTP secret is Fernet encrypted at rest, derived from the existing Django secret with a separate HMAC namespace. Preserve the secret key across releases and plan an explicit key migration/re-enrollment before rotating it. No codes are exposed through a public lookup endpoint.
- Google sign-in is a separate first factor, not TOTP. Link a Google account with the same verified email from Security Preferences after step-up verification. The subject identifier is unique, and verified email alone never automatically links or signs into any existing account. Authorization-code flow uses state, PKCE, nonce, signed ID-token validation, exact issuer/audience and verified email. The normal chosen MFA still applies. Mobile uses an external browser with explicit approval; the app polls with a separate one-use secret and must then complete its MFA challenge before receiving a mobile session. The mobile Profile tab opens the security portal (requires separate browser sign-in).

## Password reset

Open Forgot password, enter the registered email and check its inbox/spam. A branded email links to a dedicated reset form with Django's time-limited password reset token (30 minutes, invalidated on use/password change). The server uses a configured trusted origin, not the incoming Host. After reset, sign in with the new password and the existing MFA method; reset cannot disable MFA or Google linking. Lost Authenticator access requires an unused recovery code or operator-assisted account recovery. Don't share passwords, codes, reset links or QR keys.

## Configure OAuth later (no credentials checked into Git)

On Google Cloud Console, select the intended project, configure OAuth consent/branding, and create a **Web application** OAuth client. Register this exact redirect URI for the production site:

`https://care-grid.duckdns.org/auth/google/callback/`

Allow the intended test users if the consent screen is in testing mode. For production, complete any Google verification/domain requirements. Store the credentials securely in the existing AWS deployment environment through the operator's secret configuration, never a repository, issue, chat, frontend Dart define or client. The application reads:

- `CAREGRID_GOOGLE_CLIENT_ID`
- `CAREGRID_GOOGLE_CLIENT_SECRET`
- `CAREGRID_PUBLIC_ORIGIN` (default `https://care-grid.duckdns.org`; for local development set the exact local base, e.g. `http://localhost:8000`, and register the matching callback if testing Google.)

When both credentials are present, the web and mobile Google options become available. Without them, fail closed; email and Authenticator continue working. Do not configure a fabricated or shared test credential on production. Restrict log access and redact password-reset token paths and OAuth callback query strings in any external request logging.

Migrations: `mobile_api.0017`, `mobile_api.0018` add security records and challenge metadata without changing existing accounts, roles or eligibility data. Previously issued login challenges need to be requested again after deployment. Use the existing AWS gated release pipeline. Rebuild the Flutter app from updated main; the new URL launcher dependency opens the browser only after validating the CareGrid origin.

## Automated regression coverage

`mobile_api.test_account_security`: verified email proof and anti-replay, incorrect/expired codes, TOTP setup and replay prevention, recovery codes, verified email changes, password reset and mobile revocation, explicit Google linking, state and mobile browser handoff protection, missing OAuth configuration. All OAuth tests use mocked Google responses; a real Google OAuth sign-in is a distinct integration test after operator configuration. Existing backend/browser tests have been updated to obtain email ownership proof for public registrations.

HTTPS forms retain only same-origin referrers so browsers that omit Origin (including Safari) can pass Django’s normal HTTPS CSRF fallback. CSRF tokens and origin/referrer verification remain mandatory; rejected security forms provide a safe link to start again without repeating the POST. No cross-origin referrer is disclosed.
