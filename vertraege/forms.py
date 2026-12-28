import base64
import binascii
import io
from datetime import date, timedelta

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone
from PIL import Image

from .models import Contract
from .richtext import plain_text, sanitize

PNG_PREFIX = 'data:image/png;base64,'
DATE_INPUT = forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'})


class SignatureField(forms.CharField):
    """Nimmt die gezeichnete Unterschrift an und gibt geprüfte PNG-Bytes zurück."""
    widget = forms.HiddenInput

    def __init__(self, **kwargs):
        kwargs.setdefault('error_messages', {'required': 'Bitte unterschreiben.'})
        super().__init__(max_length=700_000, **kwargs)

    def clean(self, value):
        value = super().clean(value)
        if not value:
            return None
        error = forms.ValidationError('Die Unterschrift konnte nicht gelesen werden. Bitte erneut unterschreiben.')
        if not value.startswith(PNG_PREFIX):
            raise error
        try:
            raw = base64.b64decode(value[len(PNG_PREFIX):], validate=True)
            image = Image.open(io.BytesIO(raw), formats=['PNG'])
            if image.width > 3000 or image.height > 1500:
                raise error
            image = image.convert('RGBA')
        except (binascii.Error, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            raise error
        if image.getchannel('A').getextrema()[1] == 0:
            raise forms.ValidationError('Bitte unterschreiben.')
        flat = Image.new('RGB', image.size, 'white')
        flat.paste(image, mask=image.getchannel('A'))
        out = io.BytesIO()
        flat.save(out, 'PNG', optimize=True)
        return out.getvalue()


class ContractForm(forms.ModelForm):
    class Meta:
        model = Contract
        fields = ['title', 'signer_first_name', 'company_party', 'body_html',
                  'valid_until', 'require_code']
        widgets = {
            'company_party': forms.Textarea(attrs={'rows': 4}),
            'valid_until': DATE_INPUT,
        }

    def clean_body_html(self):
        html = sanitize(self.cleaned_data['body_html'])
        if not plain_text(html):
            raise forms.ValidationError('Bitte einen Vertragstext eingeben.')
        return html

    def clean_valid_until(self):
        value = self.cleaned_data['valid_until']
        if value < timezone.localdate():
            raise forms.ValidationError('Das Datum liegt in der Vergangenheit.')
        return value


def default_valid_until():
    return timezone.localdate() + timedelta(days=14)


class SendForm(forms.Form):
    company_signer_name = forms.CharField(label='Dein vollständiger Name', max_length=200)


class CodeForm(forms.Form):
    code = forms.CharField(
        label='Zugangscode', max_length=12,
        widget=forms.TextInput(attrs={'inputmode': 'numeric', 'autocomplete': 'one-time-code'}))

    def clean_code(self):
        return self.cleaned_data['code'].replace(' ', '')


def age_on(birth_date, day):
    return day.year - birth_date.year - ((day.month, day.day) < (birth_date.month, birth_date.day))


class SignForm(forms.Form):
    last_name = forms.CharField(label='Nachname', max_length=100)
    birth_date = forms.DateField(label='Geburtsdatum', widget=DATE_INPUT)
    accept_contract = forms.BooleanField()
    accept_identity = forms.BooleanField()
    signature = SignatureField()
    guardian_name = forms.CharField(
        label='Vor- und Nachname der erziehungsberechtigten Person', max_length=200, required=False)
    guardian_accept = forms.BooleanField(required=False)
    guardian_signature = SignatureField(required=False)

    def clean_birth_date(self):
        value = self.cleaned_data['birth_date']
        today = timezone.localdate()
        if value < date(1900, 1, 1) or value > today:
            raise forms.ValidationError('Bitte ein gültiges Geburtsdatum angeben.')
        if age_on(value, today) < 7:
            raise forms.ValidationError(
                'Personen unter 7 Jahren können nicht selbst unterschreiben. Bitte melde dich bei uns.')
        return value

    def clean(self):
        data = super().clean()
        birth_date = data.get('birth_date')
        if not birth_date:
            return data
        self.is_minor = age_on(birth_date, timezone.localdate()) < 18
        if self.is_minor:
            for name, message in (
                ('guardian_name', 'Bitte den Namen der erziehungsberechtigten Person angeben.'),
                ('guardian_accept', 'Die Zustimmung einer erziehungsberechtigten Person ist nötig.'),
                ('guardian_signature', 'Bitte auch die erziehungsberechtigte Person unterschreiben lassen.'),
            ):
                if not data.get(name) and name not in self.errors:
                    self.add_error(name, message)
        else:
            data['guardian_name'], data['guardian_signature'] = '', None
        return data


class DeclineForm(forms.Form):
    reason = forms.CharField(label='Grund (freiwillig)', max_length=300, required=False)


class StaffCreateForm(UserCreationForm):
    class Meta:
        model = get_user_model()
        fields = ['username', 'first_name', 'last_name']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['first_name'].required = True
        self.fields['last_name'].required = True

    def save(self, commit=True):
        self.instance.is_staff = True
        return super().save(commit)
