"""Personal prescription files and the assigned pharmacy's review queue."""
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from mobile_api.eligibility import require_eligible
from mobile_api.workflow_common import (Beneficiary, audit, beneficiary_card_required,
    choice_options, field, form, get, money, notice, page, participants, record, require, text, upload)
from mobile_api.welfare import allowance, discount, lock_scope, record_quote, confirm_quote, release_unused
from .models import Prescription
from .scan import scan_document


def rows(ctx):
    require(ctx, 'beneficiary', 'pharmacy')
    qs = Prescription.objects.filter(ngo=ctx.ngo).select_related('pharmacy__registrationapplication', 'beneficiary')
    return qs.filter(beneficiary=ctx.user) if ctx.role == 'beneficiary' else qs.filter(pharmacy=ctx.user)


def load(ctx):
    forms, items = [], []
    document = field('document', 'Prescription (PDF/JPEG/PNG)', 'file')
    if ctx.role == 'beneficiary':
        options = choice_options(participants(ctx, 'pharmacy'), lambda x: x.full_name)
        forms = [form('submit', 'Upload Prescription', [
            field('pharmacy', 'Approved pharmacy', 'select', options=options),
            field('note', 'Notes', required=False), document])]
    for p in rows(ctx).defer('document').order_by('-created_at', '-pk')[:100]:
        actions = []
        if ctx.role == 'pharmacy' and p.status == 'submitted':
            actions = [form('review', 'Review and quote', [
                field('quoted_amount', 'Standard price (PKR)', 'number'), field('pharmacy_note', 'Review note')]),
                form('reject', 'Reject', [field('pharmacy_note', 'Reason')])]
        if ctx.role == 'pharmacy' and p.status == 'reviewed':
            actions = [form('dispense', 'Confirm dispensing', [field('pharmacy_note', 'Dispensing note')])]
        if ctx.role == 'beneficiary' and p.status == 'submitted':
            actions = [form('update', 'Update prescription', [document]),
                       form('cancel', 'Cancel'), form('delete', 'Delete')]
        if ctx.role == 'beneficiary' and p.status == 'reviewed':
            actions = [form('cancel','Cancel unused prescription')]
        details = {'Status': p.status, 'Pharmacy': p.pharmacy.registrationapplication.full_name,
                   'Note': p.note, 'Review': p.pharmacy_note, 'Submitted': p.created_at}
        if p.quoted_amount is not None:
            details.update({'Quoted price (PKR)': p.quoted_amount, 'Subsidy (PKR)': p.subsidy,
                            'You pay (PKR)': p.quoted_amount - p.subsidy, 'Subsidy cap': p.subsidy_cap_reason})
        if p.scan_text:
            details['Unverified scan (first page)'] = p.scan_text
        if ctx.role == 'pharmacy':
            details['Patient'] = p.beneficiary.get_full_name() or p.beneficiary.get_username()
        items.append(record(p, 'Prescription '+str(p.pk), details, actions, True))
    return page('Prescriptions and pharmacy', forms, items,
                'Upload a prescription for pharmacy review. Scanned text may contain errors. Always check the original.')


def save_document(obj, files):
    obj.document, obj.document_type = upload(files, 'document')
    obj.scan_text = scan_document(obj.document, obj.document_type)


@transaction.atomic
def perform(ctx, action, pk, data, files):
    require(ctx, 'beneficiary', 'pharmacy', write=True)
    lock_scope(ctx)
    if action == 'submit':
        require(ctx, 'beneficiary', write=True)
        beneficiary_card_required(ctx)
        provider = get(participants(ctx, 'pharmacy'), data.get('pharmacy'))
        obj = Prescription(beneficiary=ctx.user, pharmacy=provider.user, ngo=ctx.ngo,
                           note=text(data, 'note', 500, False))
        save_document(obj, files)
        obj.save()
        notice(provider.user, 'A new prescription is awaiting review.')
    else:
        obj = get(rows(ctx).select_related(None), pk, True)
        if action == 'cancel' and ctx.role == 'beneficiary' and obj.status == 'cancelled':
            return
        if action == 'cancel' and ctx.role == 'beneficiary' and obj.status == 'reviewed':
            obj.status = 'cancelled'
            release_unused(obj)
        elif ctx.role == 'beneficiary' and obj.status == 'submitted':
            if action == 'delete':
                audit(ctx, 'pharmacy.delete', obj)
                notice(obj.pharmacy, f'Prescription {obj.pk} was withdrawn.')
                obj.delete()
                return
            if action == 'update':
                beneficiary_card_required(ctx)
                save_document(obj, files)
                if 'note' in data:
                    obj.note = text(data, 'note', 500, False)
            elif action == 'cancel':
                obj.status = 'cancelled'
            else:
                raise ValidationError('Invalid prescription action.')
        elif action == 'review' and ctx.role == 'pharmacy' and obj.status == 'submitted':
            person = Beneficiary.objects.select_for_update().filter(user=obj.beneficiary,
                ngo_reference=str(ctx.ngo.pk), account_status='active').first()
            if not person:
                raise ValidationError('Beneficiary eligibility is no longer active.')
            plan = allowance(person, ctx.ngo)
            obj.quoted_amount = money(data, 'quoted_amount')
            record_quote(obj, plan, obj.quoted_amount, 'medicine')
            if obj.subsidy:
                require_eligible(person, ctx.ngo)
            obj.pharmacy_note = text(data, 'pharmacy_note', 500)
            obj.status = 'reviewed'
        elif action == 'reject' and ctx.role == 'pharmacy' and obj.status == 'submitted':
            obj.pharmacy_note = text(data, 'pharmacy_note', 500)
            obj.status = 'rejected'
        elif action == 'dispense' and ctx.role == 'pharmacy' and obj.status == 'reviewed':
            active = Beneficiary.objects.select_for_update().filter(user=obj.beneficiary, ngo_reference=str(ctx.ngo.pk),
                account_status='active', card_status='active', issued_at__isnull=False,
                expires_at__gte=timezone.localdate()).exclude(digital_id__isnull=True).exclude(digital_id='').first()
            if not active:
                raise ValidationError('Beneficiary eligibility is no longer active.')
            obj.pharmacy_note = text(data, 'pharmacy_note', 500)
            if obj.subsidy:
                require_eligible(active, ctx.ngo)
            confirm_quote(obj,active,ctx.ngo,'medicine',obj.quoted_amount)
            obj.status = 'dispensed'
        else:
            raise ValidationError('Invalid prescription action or status.')
        obj.save()
        notice(obj.beneficiary if ctx.role == 'pharmacy' else obj.pharmacy,
               f'Prescription {obj.pk}: {"updated" if action == "update" else obj.status}')
    audit(ctx, 'pharmacy.'+action, obj)


def download(ctx, pk):
    p = get(rows(ctx), pk)
    return bytes(p.document), p.document_type, 'prescription'
