import hashlib
import json
import secrets
from datetime import timezone as dt_timezone

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone

MAX_CODE_ATTEMPTS = 5


def new_token():
    return secrets.token_urlsafe(32)


def new_access_code():
    return f'{secrets.randbelow(10**6):06d}'


def sha256(data):
    if isinstance(data, str):
        data = data.encode('utf-8')
    return hashlib.sha256(bytes(data)).hexdigest()


def _iso(value):
    return value.astimezone(dt_timezone.utc).isoformat() if value else ''


class Contract(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Entwurf'
        SENT = 'sent', 'Wartet auf Unterschrift'
        SIGNED = 'signed', 'Unterschrieben'
        DECLINED = 'declined', 'Abgelehnt'
        WITHDRAWN = 'withdrawn', 'Zurückgezogen'

    # Diese Felder sind ab dem Versand unveränderlich.
    FROZEN = (
        'title', 'body_html', 'company_party', 'signer_first_name', 'valid_until',
        'company_signer_name', 'company_signature', 'sent_at', 'token',
    )

    title = models.CharField('Titel', max_length=200)
    company_party = models.TextField(
        'Unsere Vertragspartei', max_length=1000,
        help_text='Vollständiger Name bzw. Firma, Rechtsform, Anschrift und wer vertritt.')
    signer_first_name = models.CharField(
        'Vorname des Vertragspartners', max_length=100,
        help_text='Damit ist der Link zuordenbar. Nachname und Geburtsdatum gibt die Person selbst an.')
    body_html = models.TextField('Vertragstext')
    valid_until = models.DateField('Unterschrift möglich bis')
    require_code = models.BooleanField(
        'Zusätzlichen Zugangscode verlangen', default=True,
        help_text='Den Code getrennt vom Link schicken. Das stärkt den Nachweis, wer unterschrieben hat.')

    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    token = models.CharField(max_length=64, unique=True, default=new_token, editable=False)
    access_code = models.CharField(max_length=6, default=new_access_code, editable=False)
    failed_codes = models.PositiveSmallIntegerField(default=0, editable=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='contracts')
    created_at = models.DateTimeField(auto_now_add=True)

    company_signer_name = models.CharField(max_length=200, blank=True)
    # Nur bei älteren Verträgen gefüllt; wir unterschreiben nicht mehr selbst.
    company_signature = models.BinaryField(null=True)
    sent_at = models.DateTimeField(null=True)

    signer_last_name = models.CharField(max_length=100, blank=True)
    signer_birth_date = models.DateField(null=True)
    signature = models.BinaryField(null=True)
    guardian_name = models.CharField(max_length=200, blank=True)
    guardian_signature = models.BinaryField(null=True)
    signed_at = models.DateTimeField(null=True)

    document_hash = models.CharField(max_length=64, blank=True)
    pdf = models.BinaryField(null=True)
    pdf_sha256 = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.title} – {self.signer_name}'

    @property
    def signer_name(self):
        return f'{self.signer_first_name} {self.signer_last_name}'.strip()

    @property
    def is_expired(self):
        return self.status == self.Status.SENT and self.valid_until < timezone.localdate()

    @property
    def status_label(self):
        return 'Abgelaufen' if self.is_expired else self.get_status_display()

    @property
    def status_key(self):
        return 'expired' if self.is_expired else self.status

    @property
    def code_locked(self):
        return self.require_code and self.failed_codes >= MAX_CODE_ATTEMPTS

    def get_sign_path(self):
        return reverse('vertraege:sign', args=[self.token])

    def save(self, *args, **kwargs):
        if self.pk:
            old = Contract.objects.filter(pk=self.pk).first()
            if old and old.status == self.Status.SIGNED:
                raise ValidationError('Ein unterschriebener Vertrag kann nicht geändert werden.')
            if old and old.status != self.Status.DRAFT:
                for name in self.FROZEN:
                    before, now = getattr(old, name), getattr(self, name)
                    if isinstance(before, (bytes, memoryview)):
                        before, now = bytes(before), bytes(now or b'')
                    if before != now:
                        raise ValidationError('Ein versendeter Vertrag kann nicht geändert werden.')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.status != self.Status.DRAFT:
            raise ValidationError('Nur Entwürfe können gelöscht werden.')
        return super().delete(*args, **kwargs)

    def compute_document_hash(self):
        """Prüfsumme über Vertragstext, Parteien, Zeitpunkte und Unterschriften."""
        payload = {
            'id': self.pk,
            'title': self.title,
            'company_party': self.company_party,
            'body_html': self.body_html,
            'signer_first_name': self.signer_first_name,
            'signer_last_name': self.signer_last_name,
            'signer_birth_date': str(self.signer_birth_date or ''),
            'guardian_name': self.guardian_name,
            'company_signer_name': self.company_signer_name,
            'sent_at': _iso(self.sent_at),
            'signed_at': _iso(self.signed_at),
            'company_signature': sha256(self.company_signature or b''),
            'signature': sha256(self.signature or b''),
            'guardian_signature': sha256(self.guardian_signature or b''),
        }
        return sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False))

    def check_integrity(self):
        """True, wenn Vertrag, PDF und Protokoll unverändert sind."""
        previous = ''
        for event in self.events.all():
            if event.previous_hash != previous or event.hash != event.compute_hash():
                return False
            previous = event.hash
        if self.status != self.Status.SIGNED:
            return True
        return (self.document_hash == self.compute_document_hash()
                and self.pdf_sha256 == sha256(self.pdf or b''))

    def log(self, text, *, actor='', ip='', user_agent=''):
        last = self.events.last()
        event = Event(
            contract=self, text=text, actor=actor[:200], ip=ip[:100],
            user_agent=user_agent[:500], created_at=timezone.now(),
            previous_hash=last.hash if last else '')
        event.hash = event.compute_hash()
        event.save()
        return event


class Event(models.Model):
    """Protokolleintrag; jeder Eintrag enthält die Prüfsumme des vorherigen."""
    contract = models.ForeignKey(Contract, on_delete=models.CASCADE, related_name='events')
    text = models.CharField(max_length=500)
    actor = models.CharField(max_length=200, blank=True)
    ip = models.CharField(max_length=100, blank=True)
    user_agent = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField()
    previous_hash = models.CharField(max_length=64, blank=True)
    hash = models.CharField(max_length=64)

    class Meta:
        ordering = ['pk']

    def compute_hash(self):
        return sha256(json.dumps([
            self.contract_id, self.text, self.actor, self.ip, self.user_agent,
            _iso(self.created_at), self.previous_hash,
        ], ensure_ascii=False))
