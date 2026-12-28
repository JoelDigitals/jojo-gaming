from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.utils.text import slugify
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .auth import staff_required, superuser_required
from .forms import (
    CodeForm, ContractForm, DeclineForm, SendForm, SignForm, StaffCreateForm, default_valid_until,
)
from .models import MAX_CODE_ATTEMPTS, Contract, new_access_code, sha256
from .pdf import build_pdf

Status = Contract.Status


def client_info(request):
    ip = request.META.get('REMOTE_ADDR', '')
    if settings.BEHIND_PROXY:
        ip = request.META.get('HTTP_X_FORWARDED_FOR', '').split(',')[0].strip() or ip
    return {'ip': ip, 'user_agent': request.META.get('HTTP_USER_AGENT', '')}


def staff_name(user):
    return user.get_full_name() or user.get_username()


def pdf_response(contract):
    if contract.status != Status.SIGNED:
        raise Http404
    response = HttpResponse(bytes(contract.pdf), content_type='application/pdf')
    name = slugify(f'{contract.title}-{contract.signer_name}') or 'vertrag'
    response['Content-Disposition'] = f'attachment; filename="{name}.pdf"'
    return response


# --- Mitarbeiterbereich ---------------------------------------------------

@staff_required
def contract_list(request):
    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', '')
    contracts = Contract.objects.select_related('created_by').defer(
        'pdf', 'signature', 'company_signature', 'guardian_signature', 'body_html')
    if query:
        contracts = contracts.filter(
            Q(title__icontains=query) | Q(signer_first_name__icontains=query)
            | Q(signer_last_name__icontains=query))
    if status in Status.values:
        contracts = contracts.filter(status=status)
    return render(request, 'vertraege/list.html', {
        'contracts': contracts, 'query': query, 'status': status, 'statuses': Status.choices})


@staff_required
def contract_edit(request, pk=None):
    contract = get_object_or_404(Contract, pk=pk) if pk else None
    if contract and contract.status != Status.DRAFT:
        messages.error(request, 'Nur Entwürfe können bearbeitet werden.')
        return redirect('vertraege:detail', pk=pk)
    initial = {}
    if not contract:
        latest = Contract.objects.only('company_party').first()
        initial = {'valid_until': default_valid_until(),
                   'company_party': latest.company_party if latest else ''}
    form = ContractForm(request.POST or None, instance=contract, initial=initial)
    if request.method == 'POST' and form.is_valid():
        contract = form.save(commit=False)
        if not contract.pk:
            contract.created_by = request.user
        contract.save()
        messages.success(request, 'Entwurf gespeichert.')
        return redirect('vertraege:detail', pk=contract.pk)
    return render(request, 'vertraege/edit.html', {'form': form, 'contract': contract})


@staff_required
def contract_detail(request, pk):
    contract = get_object_or_404(Contract, pk=pk)
    return _render_detail(request, contract, SendForm(
        initial={'company_signer_name': request.user.get_full_name()}))


def _render_detail(request, contract, send_form):
    return render(request, 'vertraege/detail.html', {
        'contract': contract, 'send_form': send_form, 'events': contract.events.all(),
        'intact': contract.check_integrity(),
        'sign_url': request.build_absolute_uri(contract.get_sign_path())})


@staff_required
def contract_pdf(request, pk):
    return pdf_response(get_object_or_404(Contract, pk=pk))


@staff_required
@require_POST
@transaction.atomic
def contract_action(request, pk, action):
    contract = get_object_or_404(Contract.objects.select_for_update(), pk=pk)
    who = {'actor': staff_name(request.user), **client_info(request)}

    if action == 'senden' and contract.status == Status.DRAFT:
        form = SendForm(request.POST)
        if contract.valid_until < timezone.localdate():
            form.add_error(None, 'Die Frist ist abgelaufen. Bitte zuerst den Entwurf anpassen.')
        if not contract.signer_first_name:
            form.add_error(None, 'Bitte zuerst im Entwurf den Vornamen eintragen.')
        if not form.is_valid():
            return _render_detail(request, contract, form)
        contract.company_signer_name = form.cleaned_data['company_signer_name']
        contract.sent_at = timezone.now()
        contract.status = Status.SENT
        contract.save()
        contract.log(f'Vertrag von {contract.company_signer_name} verbindlich angeboten und Link freigegeben', **who)
        messages.success(request, 'Der Link ist jetzt aktiv.')
    elif action == 'zurueckziehen' and contract.status == Status.SENT:
        contract.status = Status.WITHDRAWN
        contract.save()
        contract.log('Vertrag zurückgezogen', **who)
        messages.success(request, 'Vertrag zurückgezogen. Der Link kann nicht mehr unterschrieben werden.')
    elif action == 'neuer-code' and contract.status != Status.DRAFT and contract.require_code:
        # update(), weil der Zugangscode nicht zum Vertragsinhalt gehört.
        Contract.objects.filter(pk=pk).update(access_code=new_access_code(), failed_codes=0)
        contract.log('Neuer Zugangscode erzeugt', **who)
        messages.success(request, 'Neuer Zugangscode erzeugt.')
    elif action == 'duplizieren':
        copy = Contract.objects.create(
            title=contract.title, company_party=contract.company_party, body_html=contract.body_html,
            signer_first_name='', require_code=contract.require_code,
            valid_until=default_valid_until(), created_by=request.user)
        messages.success(request, 'Kopie erstellt. Bitte den Vornamen eintragen.')
        return redirect('vertraege:edit', pk=copy.pk)
    elif action == 'loeschen' and contract.status == Status.DRAFT:
        contract.delete()
        messages.success(request, 'Entwurf gelöscht.')
        return redirect('vertraege:list')
    else:
        messages.error(request, 'Diese Aktion ist beim aktuellen Status nicht möglich.')
    return redirect('vertraege:detail', pk=pk)


@superuser_required
def team(request):
    form = StaffCreateForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        messages.success(request, f'Zugang für {staff_name(user)} angelegt.')
        return redirect('vertraege:team')
    members = get_user_model().objects.filter(is_staff=True).order_by('username')
    return render(request, 'vertraege/team.html', {'form': form, 'members': members})


@superuser_required
@require_POST
def team_toggle(request, pk):
    member = get_object_or_404(get_user_model(), pk=pk, is_staff=True)
    if member.is_superuser:
        messages.error(request, 'Administratoren können hier nicht gesperrt werden.')
    else:
        member.is_active = not member.is_active
        member.save(update_fields=['is_active'])
        messages.success(request, f'{staff_name(member)} ist jetzt '
                                  f'{"aktiv" if member.is_active else "gesperrt"}.')
    return redirect('vertraege:team')


# --- Öffentliche Unterschriftsseite ---------------------------------------

def public_page(view):
    @wraps(view)
    def inner(*args, **kwargs):
        response = view(*args, **kwargs)
        response['Referrer-Policy'] = 'same-origin'
        response['X-Robots-Tag'] = 'noindex, nofollow'
        return response
    return never_cache(inner)


def _session_key(contract):
    return f'vertrag_{contract.pk}'


def _find(token, lock=False):
    contracts = Contract.objects.exclude(status=Status.DRAFT)
    return get_object_or_404(contracts.select_for_update() if lock else contracts, token=token)


def _unlocked(request, contract):
    return (not contract.require_code
            or request.session.get(_session_key(contract)) == contract.access_code)


@public_page
@transaction.atomic
def sign(request, token):
    contract = _find(token, lock=request.method == 'POST')
    info = client_info(request)

    if not _unlocked(request, contract):
        form = CodeForm(request.POST if 'code' in request.POST else None)
        if form.is_bound and form.is_valid() and not contract.code_locked:
            if constant_time_compare(form.cleaned_data['code'], contract.access_code):
                request.session[_session_key(contract)] = contract.access_code
                Contract.objects.filter(pk=contract.pk).update(failed_codes=0)
                contract.log('Mit richtigem Zugangscode geöffnet', actor=contract.signer_name, **info)
                return redirect('vertraege:sign', token=token)
            Contract.objects.filter(pk=contract.pk).update(failed_codes=F('failed_codes') + 1)
            contract.failed_codes += 1
            contract.log(f'Falscher Zugangscode ({contract.failed_codes} von {MAX_CODE_ATTEMPTS})', **info)
            form.add_error('code', 'Der Code ist nicht richtig.')
        return render(request, 'vertraege/code.html', {'form': form, 'contract': contract})

    if contract.status != Status.SENT or contract.is_expired:
        return render(request, 'vertraege/closed.html', {'contract': contract})

    if not contract.require_code and request.method == 'GET' and not request.session.get(_session_key(contract)):
        request.session[_session_key(contract)] = 'geöffnet'
        contract.log('Link aufgerufen', **info)

    form = SignForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        contract.signer_last_name = data['last_name']
        contract.signer_birth_date = data['birth_date']
        contract.signature = data['signature']
        contract.guardian_name = data['guardian_name']
        contract.guardian_signature = data['guardian_signature']
        contract.signed_at = timezone.now()
        contract.document_hash = contract.compute_document_hash()
        contract.log('Vertrag gelesen, angenommen und unterschrieben', actor=contract.signer_name, **info)
        if form.is_minor:
            contract.log('Zustimmung und Unterschrift der gesetzlichen Vertretung',
                         actor=contract.guardian_name, **info)
        contract.pdf = build_pdf(contract)
        contract.pdf_sha256 = sha256(contract.pdf)
        contract.status = Status.SIGNED
        contract.save()
        return redirect('vertraege:sign', token=token)
    return render(request, 'vertraege/sign.html', {
        'contract': contract, 'form': form, 'decline_form': DeclineForm()})


@public_page
@require_POST
@transaction.atomic
def decline(request, token):
    contract = _find(token, lock=True)
    form = DeclineForm(request.POST)
    if (_unlocked(request, contract) and contract.status == Status.SENT
            and not contract.is_expired and form.is_valid()):
        contract.status = Status.DECLINED
        contract.save()
        reason = form.cleaned_data['reason']
        contract.log('Vertrag abgelehnt' + (f': {reason}' if reason else ''),
                     actor=contract.signer_name, **client_info(request))
    return redirect('vertraege:sign', token=token)


@public_page
def sign_pdf(request, token):
    contract = _find(token)
    if not _unlocked(request, contract):
        return redirect('vertraege:sign', token=token)
    return pdf_response(contract)
