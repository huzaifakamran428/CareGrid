"""Destructive synthetic integration smoke test, restricted to disposable CI databases."""
import os
from uuid import uuid4
from unittest.mock import patch

import psycopg
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import override_settings
from rest_framework.test import APIClient
from mobile_api.models import CoreIdentityLink, MobileSession

assert os.environ.get("GITHUB_ACTIONS") == "true"
assert settings.CAREGRID_SHARED_CORE and settings.DEBUG
assert settings.DATABASES["default"]["NAME"] == "caregrid_mobile_ci"
assert settings.DATABASES["core"]["NAME"] == "caregrid_core_ci"
assert os.environ["DB_HOST"] == "127.0.0.1"
assert os.environ["DB_USER"] == "caregrid_ci_owner"

def require(condition, label):
    if not condition:
        raise AssertionError(label)

with psycopg.connect(dbname="caregrid_core_ci", host=os.environ["DB_HOST"],
                     port=os.environ["DB_PORT"], user=os.environ["DB_USER"],
                     password=os.environ["DB_PASSWORD"], autocommit=True) as db:
    ngo, beneficiary, identity, card, other, other_identity = (uuid4() for _ in range(6))
    db.execute("INSERT INTO public.ngos (id,name,registration_number,email,phone,address,status,created_at) VALUES (%s,'CI NGO','CI-NGO','ngo@example.test','0000000','CI address','active',now())", [ngo])
    for bid, uid, name in [(beneficiary, identity, "CI beneficiary"), (other, other_identity, "Other CI beneficiary")]:
        db.execute("INSERT INTO public.beneficiaries (id,user_reference_id,ngo_id,full_name,address,account_status) VALUES (%s,%s,%s,%s,'CI address','active')", [bid, uid, ngo, name])
    db.execute("INSERT INTO public.digital_ids (id,beneficiary_id,unique_code,card_status,issued_at,expires_at,updated_at) VALUES (%s,%s,'CI-CARD','active',now(),now()+interval '1 day',now())", [card, beneficiary])

    password = "CI-synthetic-password-42!"
    user = get_user_model().objects.create_user(username="ci@example.test", email="ci@example.test", password=password)
    CoreIdentityLink.objects.create(user=user, identity_uuid=identity)
    client = APIClient()
    root = "/api/mobile/v1/"
    with override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
        with patch("mobile_api.views.secrets.randbelow", return_value=123456):
            result = client.post(root+"auth/login/", {"email":user.email,"password":password})
        require(result.status_code == 200 and "123456" in mail.outbox[-1].body, "OTP login failed")
        result = client.post(root+"auth/verify/", {"challenge_id":result.data["challenge_id"],"code":"123456"})
        require(result.status_code == 200 and result.data["role"] == "beneficiary", "OTP verification failed")
    client.credentials(HTTP_AUTHORIZATION="Bearer "+result.data["token"])
    profile = client.get(root+"beneficiary/me/?user_id="+str(other))
    require(profile.status_code == 200 and profile.data["full_name"] == "CI beneficiary", "Profile isolation failed")
    result = client.get(root+"beneficiary/me/digital-id/")
    require(result.status_code == 200 and result.data["digital_id"] == "CI-CARD" and result.data["status"] == "active", "Active card missing")
    db.execute("UPDATE public.digital_ids SET card_status='blocked',updated_at=now() WHERE id=%s", [card])
    result = client.get(root+"beneficiary/me/digital-id/")
    require(result.status_code == 200 and result.data["status"] == "blocked", "Card change did not propagate")
    db.execute("UPDATE public.beneficiaries SET account_status='blocked' WHERE id=%s", [beneficiary])
    require(client.get(root+"beneficiary/me/status/").status_code == 401, "Blocked account still authorized")
    require(not MobileSession.objects.filter(user=user).exists(), "Blocked session was not revoked")
print("Live PostgreSQL mobile integration smoke test passed (synthetic CI records).")
