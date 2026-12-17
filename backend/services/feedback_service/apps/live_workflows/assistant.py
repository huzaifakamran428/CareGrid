"""Private platform help. Rank curated answers locally using TF-IDF similarity."""
from collections import Counter
from math import log, sqrt
import re

from django.db import transaction
from rest_framework.exceptions import ValidationError
from mobile_api.workflow_common import field, form, page, record, text
from .models import AssistantMessage


TOPICS = {
    'digital id card blocked expired pass identity':
        'Open Digital ID Pass on Home. Your NGO administrator issues cards and reviews blocked or expired IDs.',
    'book booking bookings appointment schedule laboratory lab test labs slots':
        'Open Labs, search for a test or lab, select View & Book and confirm a slot. The lab reviews your request.',
    'cancel reschedule move change time':
        'In Bookings, choose an upcoming appointment. Select Cancel or use Reschedule when the same lab offers another time.',
    'medical report reports results pdf download':
        'Open Medical Reports on Home. Once the lab uploads a report, select Download report on the completed booking.',
    'prescription prescriptions upload medicine pharmacy medicines meds':
        'Choose Upload Prescription, select an approved pharmacy and attach a PDF, JPEG or PNG. The pharmacy reviews it.',
    'update replace delete withdraw':
        'Open Subsidy & Meds and find your submitted prescription. Choose Update prescription or Delete before pharmacy review.',
    'profile name address phone email cnic change update':
        'Check Profile for your registered details. Ask your NGO administrator to correct your beneficiary record.',
    'notifications notification unread alerts bell':
        'Open the bell at the top of the dashboard to check your notifications and mark them as read.',
    'subsidy subsidies welfare allowance monthly balance cost':
        'Welfare overview shows your available monthly support. Bookings and pharmacy quotes reserve support. Ask your NGO about changes.',
    'donation sponsor pledge donations':
        'CareGrid records sponsorship pledges. No payment is taken in the portal.',
    'complaint complaints support issue problem concern':
        'Open Support to submit a complaint. Expand a case to view its reference, progress and any response.',
    'review rate rating feedback':
        'Under Support choose Rate a service after a completed booking or dispensed prescription. Each provider can be rated once.',
    'membership license renewal':
        'Contact your Membership Administrator for NGO membership access and renewal.',
    'food meal restaurant surplus collection':
        'Restaurants list food and NGO administrators assign portions. Check Food redistribution under live services.',
    'application registration documents status':
        'Open Application Status on Home for the registration decision and submitted document list.',
}
WORDS = [set(topic.split()) for topic in TOPICS]
FREQUENCY = Counter(w for words in WORDS for w in words)
WEIGHT = {w: 1 + log(len(WORDS) / n) for w, n in FREQUENCY.items()}


def answer_for(question):
    query = set(re.findall(r'[a-z]+', question.lower())) & WEIGHT.keys()
    # Prefer a specific action or document over general service names.
    # A question about rescheduling a lab booking should not start a new one.
    context_words = {'lab', 'laboratory', 'test', 'labs', 'booking', 'bookings',
                     'appointment', 'prescription', 'prescriptions', 'pharmacy'}
    if not query:
        return 'I can help with CareGrid services. Try asking about a booking, subsidy or Digital ID, or contact your NGO.'
    def score(words):
        # The query norm is constant across candidates.
        match = sum(WEIGHT[w] ** 2 * (0.15 if w in context_words else 1) for w in words & query)
        return match / sqrt(sum(WEIGHT[w] ** 2 for w in words))
    return list(TOPICS.values())[max(range(len(WORDS)), key=lambda i: score(WORDS[i]))]


def load(ctx):
    history = AssistantMessage.objects.filter(user=ctx.user).order_by('-created_at', '-pk')[:100]
    return page('CareGrid help', [form('ask', 'Ask a question', [field('question', 'Question')])],
                [record(r, r.question, {'Answer': r.answer, 'Date': r.created_at}) for r in history],
                'Search CareGrid help topics. For platform questions only. Do not enter medical or ID details.')


@transaction.atomic
def perform(ctx, action, pk, data, files):
    if action != 'ask':
        raise ValidationError('Unknown action.')
    question = text(data, 'question', 500)
    AssistantMessage.objects.create(user=ctx.user, question=question, answer=answer_for(question))
