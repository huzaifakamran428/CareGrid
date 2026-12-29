"""Lab offers, beneficiary bookings and provider review share one workflow."""
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError
from mobile_api.eligibility import require_eligible
from mobile_api.workflow_common import (
    Beneficiary, audit, beneficiary_card_required, field, form, future, get,
    integer, money, notice, page, record, require, text, upload,
)
from mobile_api.welfare import allowance, discount, lock_scope, record_quote, confirm_quote, release_unused
from .models import LabTest, Booking

CATEGORIES = ('Blood Tests', 'Diabetes', 'Liver & Kidney', 'Radiology', 'Other')
INACTIVE = ('cancelled', 'rejected')


def tests(ctx):
    require(ctx, 'lab', 'beneficiary')
    qs = LabTest.objects.filter(ngo=ctx.ngo)
    if ctx.role == 'lab':
        return qs.filter(lab=ctx.user)
    return qs.filter(enabled=True, starts_at__gt=timezone.now(), lab__is_active=True,
                     lab__registrationapplication__role='lab',
                     lab__registrationapplication__requested_ngo=ctx.ngo,
                     lab__registrationapplication__status='approved')


def bookings(ctx):
    require(ctx, 'lab', 'beneficiary')
    qs = Booking.objects.filter(ngo=ctx.ngo, test__ngo=ctx.ngo)
    return qs.filter(test__lab=ctx.user) if ctx.role == 'lab' else qs.filter(beneficiary=ctx.user)


def load(ctx):
    forms, rows = [], []
    if ctx.role == 'lab':
        forms.append(form('create_test', 'Add diagnostic test and slot', [
            field('name', 'Test name'),
            field('category', 'Category', 'select', required=False,
                  options=[{'label': c, 'value': c} for c in CATEGORIES]),
            field('instructions', 'Preparation instructions', required=False),
            field('turnaround', 'Report turnaround', required=False),
            field('price', 'Standard price (PKR)', 'number'),
            field('starts_at', 'Slot date/time (UTC)', 'datetime'),
            field('capacity', 'Capacity', 'number'),
        ]))
    else:
        plan = allowance(Beneficiary.objects.get(user=ctx.user), ctx.ngo)

    alternatives = {}
    slots = tests(ctx).select_related('lab__registrationapplication').annotate(
        taken=Count('bookings', filter=~Q(bookings__status__in=INACTIVE)),
        mine=Count('bookings', filter=Q(bookings__beneficiary=ctx.user) & ~Q(bookings__status__in=INACTIVE)),
    ).order_by('starts_at', 'pk')
    for slot in slots:
        left = max(0, slot.capacity - slot.taken)
        actions = []
        if ctx.role == 'lab' and slot.enabled:
            actions = [form('disable', 'Close slot')]
        elif ctx.role == 'beneficiary' and left and not slot.mine:
            actions = [form('book', 'Request booking')]
        lab = slot.lab.registrationapplication.full_name
        details = {'Type': 'Diagnostic slot', 'Lab': lab, 'Category': slot.category,
                   'Starts (UTC)': slot.starts_at, 'Price (PKR)': slot.price,
                   'Capacity': slot.capacity, 'Booked': slot.taken,
                   'Status': 'Open' if slot.enabled else 'Closed',
                   'Instructions': slot.instructions, 'Turnaround': slot.turnaround}
        row = record(slot, slot.name, details, actions)
        if ctx.role == 'beneficiary':
            if left and not slot.mine:
                alternatives.setdefault((slot.lab_id, slot.name), []).append(slot)
            credit = discount(plan, slot.price, 'lab')
            row['slot'] = {
                'lab': lab, 'lab_id': slot.lab_id, 'category': slot.category,
                'starts_at': slot.starts_at, 'available': left, 'booked': bool(slot.mine),
                'instructions': slot.instructions, 'turnaround': slot.turnaround,
                'price': slot.price, 'subsidy': credit, 'due': slot.price - credit,
            }
        rows.append(row)

    history = bookings(ctx).select_related('test__lab__registrationapplication', 'beneficiary').defer('report')
    for b in history.order_by('-created_at', '-pk'):
        actions = []
        if ctx.role == 'lab' and b.status == 'requested':
            actions = [form('approve', 'Approve appointment'), form('reject', 'Reject appointment')]
        if ctx.role == 'lab' and b.status == 'approved':
            actions = [form('complete', 'Upload report and complete', [field('report', 'Diagnostic report (PDF/JPEG/PNG)', 'file')])]
        if ctx.role == 'beneficiary' and b.status in ('requested', 'approved'):
            actions = [form('cancel', 'Cancel appointment')]
        details = {'Type': 'Booking', 'Slot': b.test.starts_at, 'Status': b.status,
                   'Price (PKR)': b.price, 'Subsidy (PKR)': b.subsidy, 'Patient share (PKR)': b.price - b.subsidy, 'Subsidy cap': b.subsidy_cap_reason}
        if ctx.role == 'lab':
            details['Patient'] = b.beneficiary.get_full_name() or b.beneficiary.get_username()
        row = record(b, b.test.name, details, actions, download=bool(b.report_type))
        if ctx.role == 'beneficiary':
            row['booking'] = {
                'slot_id': b.test_id, 'lab_id': b.test.lab_id,
                'lab': b.test.lab.registrationapplication.full_name, 'starts_at': b.test.starts_at,
                'status': b.status, 'price': b.price, 'subsidy': b.subsidy, 'due': b.price - b.subsidy,
                'instructions': b.test.instructions, 'turnaround': b.test.turnaround,
            }
            if actions:
                released = b.subsidy if plan['month'] == b.funding_month else 0
                revised = {**plan, 'balance': max(0, plan['limit'] - plan['used'] + released), 'funds': plan['funds'] + released}
                row['booking']['alternatives'] = [
                    {'slot_id': s.pk, 'starts_at': s.starts_at, 'due': s.price - discount(revised, s.price, 'lab')}
                    for s in alternatives.get((b.test.lab_id, b.test.name), [])
                ]
        rows.append(row)
    return page('Laboratory and appointments', forms, rows,
                'Book a diagnostic slot, review requests, and exchange private reports.')


@transaction.atomic
def reserve(ctx, pk, data, *, move):
    require(ctx, 'beneficiary', write=True)
    lock_scope(ctx)
    person = Beneficiary.objects.select_for_update().get(user=ctx.user)
    if person.ngo_reference != str(ctx.ngo.pk): raise ValidationError('Incorrect NGO.')
    beneficiary_card_required(ctx)
    from uuid import UUID
    key = None
    if data.get('request_key'):
        try: key = UUID(str(data['request_key']))
        except (TypeError, ValueError): raise ValidationError('Invalid request key.')
        prior = Booking.objects.filter(request_key=key).first()
        if prior:
            if (prior.ngo_id != ctx.ngo.pk or prior.beneficiary_id != ctx.user.pk
                    or str(prior.test_id) != str(data.get('slot_id') if move else pk)):
                raise ValidationError('Request key payload mismatch.')
            prior._s3_retry = True
            return prior
    current = get(bookings(ctx), pk, True) if move else None
    slot = get(tests(ctx), data.get('slot_id') if move else pk, True)
    if move and (current.status not in ('requested', 'approved') or current.test_id == slot.pk
                 or current.test.lab_id != slot.lab_id or current.test.name != slot.name):
        raise ValidationError('Select a different time for the same lab and test.')
    taken = slot.bookings.exclude(status__in=INACTIVE)
    if taken.count() >= slot.capacity or taken.filter(beneficiary=ctx.user).exists():
        raise ValidationError('Slot is full or already booked.')
    plan = allowance(person, ctx.ngo, exclude_booking=current.pk if move else None)
    credit = discount(plan, slot.price, 'lab')
    if credit:
        require_eligible(person, ctx.ngo)
    if 'expected_due' in data and money(data, 'expected_due') != slot.price - credit:
        raise ValidationError('The price has changed. Refresh your labs and check the new amount.')
    if current:
        current.status = 'cancelled'
        release_unused(current)
        current.save(update_fields=['status','subsidy_released_at'])
        audit(ctx,'lab.reschedule.release',current)
    obj = Booking(beneficiary=ctx.user, ngo=ctx.ngo, request_key=key)
    obj.test, obj.price, obj.status = slot, slot.price, 'requested'
    record_quote(obj,plan,slot.price,'lab')
    obj.save()
    notice(slot.lab, ('Rescheduled booking: ' if move else 'New booking: ') + slot.name)
    return obj


@transaction.atomic
def perform(ctx, action, pk, data, files):
    require(ctx, 'beneficiary', 'lab', write=True)
    lock_scope(ctx)
    if action == 'create_test':
        require(ctx, 'lab', write=True)
        category = text(data, 'category', 32, False) or 'Other'
        if category not in CATEGORIES:
            raise ValidationError('Choose a valid category.')
        obj = LabTest.objects.create(
            lab=ctx.user, ngo=ctx.ngo, name=text(data, 'name', 160), category=category,
            turnaround=text(data, 'turnaround', 80, False), instructions=text(data, 'instructions', 500, False),
            price=money(data, 'price'), starts_at=future(data, 'starts_at'), capacity=integer(data, 'capacity', 1, 500))
    elif action == 'disable':
        require(ctx, 'lab', write=True)
        obj = get(tests(ctx), pk, True)
        obj.enabled = False
        obj.save(update_fields=['enabled'])
    elif action in ('book', 'reschedule'):
        obj = reserve(ctx, pk, data, move=action == 'reschedule')
        if getattr(obj,'_s3_retry',False): return
    else:
        obj = get(bookings(ctx), pk, True)
        if action == 'cancel' and ctx.role == 'beneficiary' and obj.status == 'cancelled':
            return
        if action == 'reject' and ctx.role == 'lab' and obj.status == 'rejected':
            return
        if action in ('approve', 'reject') and ctx.role == 'lab' and obj.status == 'requested':
            if action == 'approve':
                person = Beneficiary.objects.select_for_update().filter(
                    user=obj.beneficiary, ngo_reference=str(ctx.ngo.pk)).first()
                if not person:
                    raise ValidationError("Beneficiary record is no longer active.")
                if obj.subsidy: require_eligible(person, ctx.ngo)
                confirm_quote(obj,person,ctx.ngo,'lab',obj.price)
            obj.status = 'approved' if action == 'approve' else 'rejected'
            if action == 'reject': release_unused(obj)
        elif action == 'complete' and ctx.role == 'lab' and obj.status == 'approved':
            obj.report, obj.report_type = upload(files, 'report')
            obj.status = 'completed'
        elif action == 'cancel' and ctx.role == 'beneficiary' and obj.status in ('requested', 'approved'):
            obj.status = 'cancelled'
            release_unused(obj)
        else:
            raise ValidationError('Invalid booking action or status.')
        obj.save()
        notice(obj.beneficiary if ctx.role == 'lab' else obj.test.lab, f'Booking {obj.status}: {obj.test.name}')
    audit(ctx, 'lab.' + action, obj)


def download(ctx, pk):
    b = get(bookings(ctx), pk)
    if not b.report_type:
        raise NotFound()
    return bytes(b.report), b.report_type, 'diagnostic-report'
