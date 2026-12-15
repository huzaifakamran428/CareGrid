from uuid import uuid5, NAMESPACE_URL
from datetime import timedelta
from django.apps import apps
from django.db import connection, transaction
from django.utils import timezone


def uid(key):
    return uuid5(NAMESPACE_URL, 'caregrid.synthetic.s2.v1/' + key)


def run():
    with connection.cursor() as c:
        c.execute('SELECT current_database(), current_user')
        db, user = c.fetchone()
    if db not in ('caregrid_core_db', 'caregrid_admin_db') or user != 'caregrid_dev':
        raise RuntimeError('Unexpected database or role; refusing seed')
    counts = [0, 0]
    def put(label, key, **fields):
        model = apps.get_model(label)
        obj, created = model.objects.get_or_create(pk=uid(key), defaults=fields)
        counts[0 if created else 1] += 1
        return obj
    now = timezone.now()
    today = timezone.localdate()
    actor = uid('actor')
    with transaction.atomic():
        if db == 'caregrid_core_db':
            trialplan = put('subscription_licensing.SubscriptionPlan', 'trialplan', plan_name='DEMO Trial', plan_type='trial', duration=30, price=0, beneficiary_limit=5)
            annual = put('subscription_licensing.SubscriptionPlan', 'annualplan', plan_name='DEMO Annual', plan_type='annual', duration=12, price=12000, beneficiary_limit=100)
            for i, plan in enumerate((trialplan, annual, annual), 1):
                k = f'ngo{i}'
                ngo = put('organization_ngos.NGO', k, name=f'DEMO NGO {i}', registration_number=f'DEMO-NGO-{i}', email=f'ngo{i}@example.invalid', phone='00000000000', address='Synthetic address', status='active')
                put('organization_ngos.NGOProfile', k+'/profile', ngo=ngo, description='Synthetic fixture', contact_person='Demo contact')
                put('organization_ngos.NGOMembership', k+'/member', ngo=ngo, user_reference_id=uid(k+'/user'), designation='Demo administrator', status='active')
                put('organization_ngos.OrganizationDocument', k+'/doc', ngo=ngo, document_type='registration', storage_reference='demo://'+k, verification_status='verified')
                put('organization_approvals.RegistrationRequest', k+'/approval', applicant_type='ngo', applicant_ngo=ngo, status='approved', reviewed_by_reference_id=actor, reviewed_at=now)
                start = today if i != 3 else today-timedelta(days=400)
                end = __import__('services.organization_service.apps.ngos.domain',fromlist=['plus_months']).plus_months(start,1) if i == 1 else start.replace(year=start.year+1) if not (start.month==2 and start.day==29) else start.replace(year=start.year+1, day=28)
                status = 'expired' if i == 3 else 'active'
                sub = put('subscription_licensing.NGOSubscription', k+'/sub', ngo=ngo, plan=plan, start_date=start, expiry_date=end, subscription_status=status, purchased_price=plan.price)
                put('subscription_licensing.SubscriptionHistory', k+'/history', subscription=sub, action='demo_license', previous_status='pending', new_status=status, changed_by_reference_id=actor)
                trial = put('subscription_licensing.Trial', k+'/trial', subscription=sub, trial_start_date=sub.start_date, trial_end_date=sub.expiry_date) if i==1 else None
                for j, state in enumerate(('approved','pending','rejected'),1):
                    bkey=f'{k}/ben{j}'
                    ben=put('beneficiary_beneficiaries.Beneficiary', bkey, ngo=ngo, full_name=f'DEMO Beneficiary {i}-{j}', cnic=f'{i*10+j:013d}', address='Synthetic address', account_status=('active' if j==1 else 'pending') if i!=2 else ('blocked' if j==1 else 'pending'))
                    app=put('beneficiary_beneficiaries.BeneficiaryApplication', bkey+'/app', beneficiary=ben, reference_number=f'DEMO-APP-{i}-{j}', employment_status='unemployed', monthly_income=10000, household_size=3, assistance_reason='Synthetic test', application_status=state, reviewed_by_reference_id=actor if j!=2 else None, reviewed_at=now if j!=2 else None, rejection_reason='Synthetic rejection' if j==3 else None)
                    put('beneficiary_beneficiaries.ApplicationDocument', bkey+'/doc', application=app, document_type='cnic', storage_reference='demo://'+bkey)
                    if j==1:
                        put('beneficiary_beneficiaries.DigitalID', bkey+'/card', beneficiary=ben, unique_code=f'DEMO-ID-{i}', card_status=('active','blocked','expired')[i-1], issued_at=now-timedelta(days=400 if i==3 else 1), expires_at=now+timedelta(days=-1 if i==3 else 365))
                    if trial:
                        put('subscription_licensing.TrialRegistration', bkey+'/trial', trial=trial, beneficiary=ben)
                sponsor=put('organization_sponsors.Sponsor', k+'/sponsor', full_name=f'DEMO Sponsor {i}', email=f'sponsor{i}@example.invalid', phone='00000000000', sponsor_type='individual', status='approved')
                put('organization_sponsors.SponsorAccount', k+'/sponsoraccount', sponsor=sponsor, ngo=ngo, user_reference_id=uid(k+'/sponsoruser'), account_number=f'DEMO-SP-{i}', account_status='active')
                for kind,label,extra in [('restaurant','organization_restaurants.Restaurant',dict(business_name='DEMO Restaurant',food_type='prepared')),('pharmacy','organization_pharmacies.Pharmacy',dict(business_name='DEMO Pharmacy',license_number=f'DEMO-PH-{i}')),('laboratory','organization_labs.Laboratory',dict(lab_name='DEMO Lab',license_number=f'DEMO-LAB-{i}',lab_type='diagnostic'))]:
                    pkey=k+'/'+kind
                    provider=put('organization_ngos.ServiceProvider', pkey, provider_type=kind,name='DEMO '+kind,contact_person='Demo contact',email=f'{kind}{i}@example.invalid',phone='00000000000',address='Synthetic address',registration_status='approved')
                    put(label,pkey+'/subtype',provider=provider,**extra)
                    put('organization_ngos.NGOProviderAssociation',pkey+'/association',ngo=ngo,provider=provider,association_status='active')
        else:
            put('admin_audit_logs.ActivityLog','activity',user_reference_id=actor,ngo_reference_id=uid('ngo1'),action='demo_seed',entity_type='NGO',entity_reference=str(uid('ngo1')),description='Synthetic activity')
            put('admin_audit_logs.AuditLog','audit',actor_reference_id=actor,ngo_reference_id=uid('ngo1'),action='demo_seed',affected_entity='NGO',affected_record=str(uid('ngo1')),change_details={'synthetic':True},outcome='success')
            put('admin_audit_logs.TransactionLog','transaction',transaction_type='demo_payment',status='completed',amount=12000,payment_reference_id=uid('placeholder-payment'))
    print(f'{db}: created={counts[0]}, existing={counts[1]}')

run()
