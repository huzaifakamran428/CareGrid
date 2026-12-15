from pathlib import Path
from uuid import uuid4
from django.apps import apps
from django.db import connection, transaction, IntegrityError
from django.utils import timezone
from django.db.migrations.executor import MigrationExecutor

with connection.cursor() as c:
    c.execute('SELECT current_database(), current_user')
    db, user = c.fetchone()
if db not in ('caregrid_core_test_db', 'caregrid_admin_test_db') or user != 'caregrid_dev':
    raise RuntimeError('Refusing to test outside isolated databases')
# Reuse the committed fixture, changing only its database guard and dispatch.
source = Path('backend/database/seed_data/synthetic_demo/seed.py').read_text(encoding='utf-8')
source = source.replace('caregrid_core_db', 'caregrid_core_test_db').replace('caregrid_admin_db', 'caregrid_admin_test_db')
exec(compile(source, 'test_fixture', 'exec'), {})
passed = 0

def model(label):
    return apps.get_model(label)

def row(label, **filters):
    return model(label).objects.filter(**filters).order_by('pk').first()

def change(obj, **fields):
    type(obj).objects.filter(pk=obj.pk).update(**fields)

def reject(name, fn, expected=None):
    global passed
    try:
        with transaction.atomic():
            fn()
            with connection.cursor() as c:
                c.execute('SET CONSTRAINTS ALL IMMEDIATE')
            transaction.set_rollback(True)
    except IntegrityError as exc:
        actual = getattr(getattr(exc.__cause__, 'diag', None), 'constraint_name', None)
        if expected and actual != expected:
            raise AssertionError(f'{name}: expected {expected}, got {actual}') from exc
        print(f'PASS {name}: {actual}')
        passed += 1
    else:
        raise AssertionError(f'FAIL {name}: invalid write accepted')

if db == 'caregrid_core_test_db':
    n = row('organization_ngos.NGO', registration_number='DEMO-NGO-1')
    n2 = row('organization_ngos.NGO', registration_number='DEMO-NGO-2')
    b = row('beneficiary_beneficiaries.Beneficiary', ngo=n, account_status='active')
    b2 = row('beneficiary_beneficiaries.Beneficiary', ngo=n, account_status='pending')
    card = row('beneficiary_beneficiaries.DigitalID', unique_code='DEMO-ID-1')
    card2 = row('beneficiary_beneficiaries.DigitalID', unique_code='DEMO-ID-2')
    app = row('beneficiary_beneficiaries.BeneficiaryApplication', application_status='rejected')
    doc = row('organization_ngos.OrganizationDocument', ngo=n)
    sub = row('subscription_licensing.NGOSubscription', ngo=n)
    trial = row('subscription_licensing.Trial', subscription=sub)
    reject('duplicate NGO number', lambda: change(n2, registration_number=n.registration_number))
    reject('invalid NGO status', lambda: change(n, status='invalid'))
    reject('missing NGO FK', lambda: change(b, ngo_id=uuid4()))
    reject('invalid CNIC', lambda: change(b, cnic='abc'), 'ck_ben_cnic')
    with transaction.atomic():
        change(b, cnic_verified_at=timezone.now())
        reject('duplicate verified CNIC', lambda: change(b2, cnic=b.cnic, cnic_verified_at=timezone.now()), 'uq_ben_verified_cnic')
        transaction.set_rollback(True)
    reject('active beneficiary without NGO', lambda: change(b, ngo_id=None), 'ck_ben_active_ngo')
    reject('duplicate ID code', lambda: change(card2, unique_code=card.unique_code))
    reject('two active cards', lambda: change(card2, beneficiary_id=b.pk, card_status='active'), 'uq_did_active')
    reject('negative income', lambda: change(app, monthly_income=-1), 'ck_bapp_income')
    reject('missing rejection reason', lambda: change(app, rejection_reason=None), 'ck_bapp_reason')
    reject('document without owner', lambda: change(doc, ngo_id=None, service_provider_id=None))
    reject('invalid subscription dates', lambda: change(sub, expiry_date=sub.start_date), 'ck_sub_dates')
    reject('old five-day trial plan', lambda: change(sub.plan, duration=5), 'ck_plan_type')
    reject('invalid trial limit', lambda: change(trial, beneficiary_limit=6), 'ck_trial_limit')
    for label, fields in [('organization_ngos.NGOMembership', ['ngo_id','user_reference_id','designation','status']), ('organization_ngos.NGOProviderAssociation',['ngo_id','provider_id','association_status']), ('subscription_licensing.TrialRegistration',['trial_id','beneficiary_id'])]:
        obj=row(label)
        reject('duplicate '+label, lambda: type(obj).objects.create(**{f:getattr(obj,f) for f in fields}))
    sa=row('organization_sponsors.SponsorAccount')
    reject('duplicate sponsor NGO pair', lambda: type(sa).objects.create(sponsor_id=sa.sponsor_id,ngo_id=sa.ngo_id,user_reference_id=uuid4(),account_number='TEST-DUP',account_status='active'))
    reject('multiple active subscriptions', lambda: type(sub).objects.create(ngo_id=n.pk,plan_id=sub.plan_id,start_date=sub.start_date,expiry_date=sub.expiry_date,subscription_status='active'), 'uq_ngo_active_sub')
    target=n
else:
    target=row('admin_audit_logs.TransactionLog')
    reject('negative transaction', lambda: change(target, amount=-1))
    reject('missing transaction reference', lambda: change(target,payment_reference_id=None,settlement_reference_id=None))
field='name' if db=='caregrid_core_test_db' else 'status'
original=getattr(target,field)
with transaction.atomic():
    change(target, **{field:'rollback_test'})
    transaction.set_rollback(True)
target.refresh_from_db()
assert getattr(target,field)==original
passed+=1
print('PASS transaction rollback')
# Reverse only project apps, preserving Django contenttypes.
executor=MigrationExecutor(connection)
leaves=executor.loader.graph.leaf_nodes()
project_apps={a for a,m in leaves if a!='contenttypes'}
tables={m._meta.db_table for m in apps.get_models() if m._meta.app_label in project_apps}
executor.migrate([(a,None) for a in sorted(project_apps)])
assert not (tables & set(connection.introspection.table_names())), 'Project tables remain after reversal'
print('PASS migration reversal')
executor=MigrationExecutor(connection)
executor.migrate(leaves)
assert tables <= set(connection.introspection.table_names()), 'Missing tables after reapplication'
print('PASS migration reapplication')
print(f'{db}: {passed+2} tests passed')
