"""Kontakt- und Bewerbungsformular der Homepage. Beides landet im Teambereich."""
from datetime import timedelta

from django import forms
from django.shortcuts import redirect
from django.utils import timezone

from . import content
from .models import Application, Message, SiteSettings
from .views import page

MAX_PER_HOUR = 30


class PublicForm(forms.ModelForm):
    # Unsichtbares Feld: Menschen lassen es leer, Spam-Programme füllen es aus.
    website = forms.CharField(required=False, widget=forms.TextInput(attrs={'tabindex': '-1', 'autocomplete': 'off'}))

    def clean(self):
        data = super().clean()
        since = timezone.now() - timedelta(hours=1)
        if self._meta.model.objects.filter(created_at__gte=since).count() >= MAX_PER_HOUR:
            raise forms.ValidationError('Gerade kommen sehr viele Einsendungen an. Bitte versuche es später noch '
                                        'einmal oder schreib uns eine E-Mail.')
        return data


class ContactForm(PublicForm):
    class Meta:
        model = Message
        fields = ['name', 'email', 'subject', 'text']
        widgets = {
            'name': forms.TextInput(attrs={'autocomplete': 'name'}),
            'email': forms.EmailInput(attrs={'autocomplete': 'email'}),
            'text': forms.Textarea(attrs={'rows': 8}),
        }


class ApplicationForm(PublicForm):
    role_choice = forms.MultipleChoiceField(label='Welche Rolle möchtest du übernehmen? Mehrere sind möglich.',
                                            widget=forms.CheckboxSelectMultiple)
    voice = forms.TypedChoiceField(
        label='Bist du ausdrücklich damit einverstanden, dass deine Stimme im Rahmen des YouTube-RP-Projekts '
              'aufgezeichnet, veröffentlicht und auf dem YouTube-Kanal des Projekts sowie gegebenenfalls auf weiteren '
              'projektbezogenen Plattformen öffentlich zugänglich gemacht wird?',
        choices=[('ja', 'Ja, ich bin ausdrücklich damit einverstanden.'),
                 ('nein', 'Nein, ich bin damit nicht einverstanden.')],
        coerce=lambda value: value == 'ja', empty_value=None, widget=forms.RadioSelect)

    class Meta:
        model = Application
        fields = ['name', 'birthday', 'discord', 'role_choice', 'voice']
        widgets = {
            'name': forms.TextInput(attrs={'autocomplete': 'name'}),
            'birthday': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'autocomplete': 'bday'}),
        }

    def __init__(self, *args, roles, **kwargs):
        super().__init__(*args, **kwargs)
        if roles:
            self.fields['role_choice'].choices = [(name, name) for name, _ in roles]
        else:
            del self.fields['role_choice']

    def clean_birthday(self):
        birthday, today = self.cleaned_data['birthday'], timezone.localdate()
        if birthday.year < 1900 or birthday > today:
            raise forms.ValidationError('Bitte prüfe dein Geburtsdatum.')
        if today.year - birthday.year - ((today.month, today.day) < (birthday.month, birthday.day)) < 18:
            raise forms.ValidationError('Für das Projekt musst du mindestens 18 Jahre alt sein.')
        return birthday

    def save(self, commit=True):
        self.instance.roles = ', '.join(self.cleaned_data.get('role_choice', []))
        return super().save(commit)


def handle(request, form, url):
    """Speichert eine gültige Einsendung und leitet weiter, damit Neuladen nichts doppelt sendet."""
    if request.method == 'POST' and form.is_valid():
        if not form.cleaned_data['website']:
            form.save()
        return redirect(f'{url}?gesendet=1#formular')


def contact(request):
    form = ContactForm(request.POST or None, label_suffix='') if SiteSettings.load().contact_active else None
    return form and handle(request, form, '/kontakt') or page(
        request, 'contact', 'Kontakt', 'So erreichst du das Jojo Gaming Team: Kontaktformular, E-Mail, Discord und '
        'Social Media.', form=form,
        sent='gesendet' in request.GET, action='/kontakt', submit='Nachricht senden')


def apply(request):
    site = SiteSettings.load()
    form = ApplicationForm(request.POST or None, label_suffix='', roles=site.roles) if site.apply_open else None
    return form and handle(request, form, content.APPLY) or page(
        request, 'apply', 'LS25 RP-Projekt: ' + ('Jetzt bewerben' if form else 'Bewerbung geschlossen'),
        'Informationen zur Bewerbung für unser LS25-Roleplay-Projekt.', form=form, image='rp',
        crumbs=[('Projekte', '/projekte'), ('LS25', '/projekte/ls25'), ('RP-Projekt', content.APPLY)],
        sent='gesendet' in request.GET, action=content.APPLY, submit='Bewerbung absenden')
