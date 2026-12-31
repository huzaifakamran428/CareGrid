"""Shared authentication primitives. No secrets or verification codes in URLs/logs."""
import base64
import hashlib
import math
import secrets
from datetime import timedelta
from io import BytesIO
from uuid import UUID

import pyotp
import qrcode
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from .email_delivery import account_greeting_name, send_verification_code
from .models import AccountSecurity, EmailChallenge, EmailOwnershipChallenge, MobileSession

User = get_user_model

class SecurityError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def email_address(value):
    email = str(value).strip().lower()
    if len(email) > 150:
        raise SecurityError("Enter a valid email address.")
    try:
        validate_email(email)
    except ValidationError as exc:
        raise SecurityError("Enter a valid email address.") from exc
    return email


def digest(value, namespace):
    return salted_hmac("caregrid.security." + namespace, value, algorithm="sha256").hexdigest()


def profile(user):
    return AccountSecurity.objects.filter(user=user).first()


def verified(user, security=None):
    security = security or profile(user)
    return bool(security and security.verified_at and
                security.verified_email == user.email.strip().lower())


def record_email(user):
    obj, _ = AccountSecurity.objects.get_or_create(user=user)
    obj.verified_email = user.email.strip().lower()
    obj.verified_at = timezone.now()
    obj.save(update_fields=["verified_email", "verified_at"])
    return obj


def encrypt(secret):
    key = base64.urlsafe_b64encode(bytes.fromhex(digest("totp-v1", "encryption")))
    return Fernet(key).encrypt(secret.encode("ascii")).decode("ascii")


def decrypt(ciphertext):
    key = base64.urlsafe_b64encode(bytes.fromhex(digest("totp-v1", "encryption")))
    try:
        return Fernet(key).decrypt(ciphertext.encode("ascii")).decode("ascii")
    except (InvalidToken, ValueError, UnicodeError) as exc:
        raise SecurityError("Authenticator temporarily unavailable. Contact support.", 503) from exc


def binding(user, security=None):
    return digest(f"{user.pk}:{user.email.lower()}:{user.password}:{security.version if security else 0}", "challenge")


def challenge_retry_after(user, purpose, now=None):
    """Return the remaining per-account, per-purpose issue cooldown in seconds."""
    now = now or timezone.now()
    last = (EmailChallenge.objects.filter(user=user, purpose=purpose)
            .order_by("-created_at").values_list("created_at", flat=True).first())
    return max(0, math.ceil((last + timedelta(seconds=60) - now).total_seconds())) if last else 0


def issue_challenge(user, *, purpose="login", sender=send_verification_code, google_sub=None,
                    expected_binding=None):
    """Serialize issuance and protect each distinct login or security challenge."""
    if purpose not in ("login", "security"):
        raise ValueError("Unknown MFA challenge purpose")
    previous_password = user.password
    previous_email = user.email
    with transaction.atomic():
        user = User().objects.select_for_update().get(pk=user.pk)
        if user.password != previous_password or user.email != previous_email:
            raise SecurityError("Account changed. Sign in again.", 401)
        security = profile(user)
        if expected_binding is not None and not constant_time_compare(expected_binding, binding(user, security)):
            raise SecurityError("Account changed. Confirm your password again.", 401)
        if google_sub is not None and (not security or security.google_sub != google_sub or not verified(user,security)):
            raise SecurityError("Google sign-in is no longer linked.",401)
        if not user.is_active or not user.email:
            raise SecurityError("Account unavailable.", 401)
        # Never silently downgrade a configured authenticator to email.
        if security and security.totp_ciphertext and not verified(user, security):
            raise SecurityError("Account email needs verified recovery. Contact support.", 403)
        method = "totp" if security and security.totp_ciphertext else "email"
        # A consumed sign-in code must not block an authenticated user's first
        # security check. Neither purpose can invalidate the other's challenge;
        # repeated issues within either purpose are still serialized and limited.
        now = timezone.now()
        if challenge_retry_after(user, purpose, now):
            raise SecurityError("Please wait one minute before requesting another code.", 429)
        EmailChallenge.objects.filter(user=user, purpose=purpose, consumed=False).update(consumed=True)
        code = f"{secrets.randbelow(1000000):06d}"
        challenge = EmailChallenge.objects.create(
            user=user, method=method, purpose=purpose,
            code_hash=make_password(code) if method == "email" else "",
            binding=binding(user, security), expires_at=now+timedelta(minutes=5))
    if method == "email":
        try:
            if purpose == "security":
                sender(user.email, code, account_greeting_name(user), security=True)
            else:
                sender(user.email, code, account_greeting_name(user))
        except Exception as exc:
            EmailChallenge.objects.filter(pk=challenge.pk).update(consumed=True)
            raise SecurityError("Email delivery unavailable. Try again later.", 503) from exc
    return challenge


def match_totp(secret, code, last_counter=-1):
    if len(code) != 6 or not code.isascii() or not code.isdigit():
        return None
    counter = int(timezone.now().timestamp()) // 30
    totp = pyotp.TOTP(secret)
    for slot in (counter, counter-1, counter+1):
        if slot > last_counter and constant_time_compare(totp.generate_otp(slot), code):
            return slot
    return None


def verify_challenge(challenge_id, code, *, purpose="login", expected_user=None, allowed=lambda u: u.is_active):
    """Consume once; persist failed attempts and TOTP replay counters under user lock."""
    try:
        challenge_id = UUID(str(challenge_id))
    except (ValueError, TypeError, AttributeError):
        return None
    code = str(code).strip().upper()
    with transaction.atomic():
        initial = EmailChallenge.objects.filter(pk=challenge_id, purpose=purpose).values("user_id").first()
        if not initial or (expected_user is not None and initial["user_id"] != expected_user.pk):
            return None
        user = User().objects.select_for_update().filter(pk=initial["user_id"]).first()
        challenge = EmailChallenge.objects.select_for_update().filter(pk=challenge_id, purpose=purpose).first()
        if not user:
            return None
        security = profile(user)
        if (not challenge or not challenge.binding or challenge.consumed or
                challenge.expires_at <= timezone.now() or challenge.attempts >= 5 or
                not constant_time_compare(challenge.binding, binding(user, security))):
            return None
        challenge.attempts += 1
        valid = False
        if challenge.method == "email":
            valid = len(code) == 6 and code.isascii() and code.isdigit() and check_password(code, challenge.code_hash)
        elif challenge.method == "totp" and security and security.totp_ciphertext and verified(user, security):
            counter = match_totp(decrypt(security.totp_ciphertext), code, security.last_counter)
            if counter is not None:
                security.last_counter = counter
                security.save(update_fields=["last_counter"])
                valid = True
            elif len(code) == 16 and all(c in "0123456789ABCDEF" for c in code):
                hashed = digest(code, "recovery")
                remaining = [d for d in security.recovery_digests if not constant_time_compare(d, hashed)]
                if len(remaining) < len(security.recovery_digests):
                    security.recovery_digests = remaining
                    security.save(update_fields=["recovery_digests"])
                    valid = True
        challenge.consumed = valid or challenge.attempts >= 5
        challenge.save(update_fields=["attempts", "consumed"])
        if not valid or not allowed(user):
            return None
        if challenge.method == "email":
            record_email(user)
        return user


def issue_email_proof(email):
    """Prove mailbox possession without creating a user. Rate limit by email and API IP."""
    email = email_address(email)
    now = timezone.now()
    if EmailOwnershipChallenge.objects.filter(email=email, created_at__gt=now-timedelta(seconds=60)).exists():
        raise SecurityError("Please wait a minute before requesting another email code.", 429)
    if EmailOwnershipChallenge.objects.filter(email=email, created_at__gt=now-timedelta(hours=1)).count() >= 5:
        raise SecurityError("Too many email requests. Try again later.", 429)
    code = f"{secrets.randbelow(1000000):06d}"
    challenge = EmailOwnershipChallenge.objects.create(email=email, code_hash=make_password(code),
                                                      expires_at=now+timedelta(minutes=10))
    try:
        send_verification_code(email, code, ownership=True)
    except Exception as exc:
        EmailOwnershipChallenge.objects.filter(pk=challenge.pk).update(consumed=True)
        raise SecurityError("Email delivery unavailable. Try again later.", 503) from exc
    return challenge


def verify_email_proof(challenge_id, code):
    try:
        key = UUID(str(challenge_id))
    except (ValueError, TypeError, AttributeError) as exc:
        raise SecurityError("Invalid or expired email code.") from exc
    with transaction.atomic():
        obj = EmailOwnershipChallenge.objects.select_for_update().filter(pk=key).first()
        if not obj or obj.consumed or obj.proof_hash or obj.expires_at <= timezone.now() or obj.attempts >= 5:
            raise SecurityError("Invalid or expired email code.")
        obj.attempts += 1
        code = str(code).strip()
        if len(code) == 6 and code.isascii() and code.isdigit() and check_password(code, obj.code_hash):
            proof = secrets.token_urlsafe(32)
            obj.proof_hash = digest(proof, "email-proof")
            obj.save(update_fields=["attempts", "proof_hash"])
            return f"{obj.pk}.{proof}"
        obj.save(update_fields=["attempts"])
    raise SecurityError("Invalid or expired email code.")


def consume_email_proof(email, proof):
    """Called inside the same DB transaction as linking/creating the user."""
    try:
        raw_id, token = str(proof).split(".", 1)
        if len(token) > 100:
            raise ValueError
        key = UUID(raw_id)
    except (ValueError, TypeError, AttributeError) as exc:
        raise SecurityError("Verify your email address before continuing.") from exc
    obj = EmailOwnershipChallenge.objects.select_for_update().filter(pk=key, email=email_address(email)).first()
    if (not obj or obj.consumed or not obj.proof_hash or obj.expires_at <= timezone.now() or
            not constant_time_compare(obj.proof_hash, digest(token, "email-proof"))):
        raise SecurityError("Verify your email address before continuing.")
    obj.consumed = True
    obj.save(update_fields=["consumed"])


def enrollment_uri(secret, email):
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name="CareGrid")


def qr_png(secret, email):
    buf = BytesIO()
    qrcode.make(enrollment_uri(secret, email)).save(buf, format="PNG")
    return buf.getvalue()


def revoke_challenges(user):
    EmailChallenge.objects.filter(user=user, consumed=False).update(consumed=True)
    MobileSession.objects.filter(user=user).delete()


def new_recovery_codes(security):
    codes = [secrets.token_hex(8).upper() for _ in range(8)]
    security.recovery_digests = [digest(code, "recovery") for code in codes]
    return codes
