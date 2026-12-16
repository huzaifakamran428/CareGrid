"""Explicit, synthetic local-portal test accounts. No changes to canonical core."""
from getpass import getpass
from uuid import uuid4
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from mobile_api.models import RegistrationApplication as App, Beneficiary, NgoAdministrator, CoreIdentityLink
from mobile_api.registration import add_months

class Command(BaseCommand):
    help='Create synthetic approved accounts for local integrated workflow tests. Never run with real data.'
    def add_arguments(self, parser):
        parser.add_argument('--confirm-local-fictional',action='store_true',required=True)
        parser.add_argument('--reuse-fictional-core-login', help='Optional existing .test user previously linked to a fictional core identity. Adds a separate local portal beneficiary; does not edit core.')
    def handle(self,*args,**opts):
        if not settings.DEBUG or not settings.CAREGRID_PORTAL_POSTGRES or settings.CAREGRID_SHARED_CORE:
            raise CommandError('Use local PostgreSQL portal mode.')
        if settings.DATABASES['default']['HOST'] not in ('localhost','127.0.0.1','::1'):
            raise CommandError('Only a local PostgreSQL host is supported.')
        password=getpass('New fictional fixture account password: ')
        if password!=getpass('Repeat password: '): raise CommandError('Passwords differ.')
        User=get_user_model()
        roles=('ngo','ngo-admin','beneficiary','restaurant','sponsor','pharmacy','lab','membership')
        suffix='@fullstack.caregrid.test'
        emails={r:r+suffix for r in roles}
        try:
            for e in emails.values(): validate_password(password,User(username=e,email=e))
        except ValidationError as exc: raise CommandError('; '.join(exc.messages))
        today=timezone.localdate()
        with transaction.atomic():
            if User.objects.filter(username__in=emails.values()).exists() or User.objects.filter(email__in=emails.values()).exists():
                raise CommandError('Fixture accounts already exist. No changes made. Use existing credentials or Django Admin password reset.')
            users={r:User.objects.create_user(username=e,email=e,password=password,first_name='Synthetic '+r) for r,e in emails.items()}
            ngo=App.objects.create(user=users['ngo'],role='ngo',full_name='FULLSTACK TEST NGO',phone='00000000000',address='Fictional test address',status='approved',membership_plan='annual',membership_started_on=today,membership_expires_on=add_months(today,12))
            admin=NgoAdministrator.objects.create(ngo=ngo,user=users['ngo-admin'])
            users['membership'].is_staff=True; users['membership'].save(update_fields=['is_staff'])
            group,_=Group.objects.get_or_create(name='CareGrid Membership Admin');users['membership'].groups.add(group)
            for r in ('beneficiary','restaurant','sponsor','pharmacy','lab'):
                App.objects.create(user=users[r],role=r,full_name='Synthetic '+r,phone='00000000000',address='Fictional test address',status='approved',requested_ngo=ngo)
            def attach(user,name):
                Beneficiary.objects.create(user=user,ngo_reference=str(ngo.pk),ngo_name=ngo.full_name,full_name=name,address='Fictional test address',account_status='active',digital_id='TEST-'+uuid4().hex[:16],card_status='active',issued_at=today,expires_at=add_months(today,12))
            attach(users['beneficiary'],'Synthetic beneficiary')
            reuse=opts.get('reuse_fictional_core_login')
            if reuse:
                if not reuse.lower().endswith('.test'): raise CommandError('Only fictional .test email permitted.')
                old=User.objects.filter(email__iexact=reuse).first()
                if not old or old.is_staff or old.is_superuser or not old.is_active or not CoreIdentityLink.objects.filter(user=old).exists() or Beneficiary.objects.filter(user=old).exists() or App.objects.filter(user=old).exists():
                    raise CommandError('Existing test user not eligible for local fixture association.')
                App.objects.create(user=old,role='beneficiary',full_name='Existing synthetic beneficiary',phone='00000000000',address='Fictional test address',status='approved',requested_ngo=ngo)
                attach(old,'Existing synthetic beneficiary')
            ngo.beneficiary_slots_used=2 if reuse else 1;ngo.save(update_fields=['beneficiary_slots_used'])
        self.stdout.write(self.style.SUCCESS('Synthetic local accounts created. Use the chosen password and console OTP.'))
        for r,e in emails.items(): self.stdout.write(f'{r}: {e}')
