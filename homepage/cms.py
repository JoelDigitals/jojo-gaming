"""Verwaltung der Homepage im Teambereich (/mitarbeiter/homepage/)."""
from django import forms
from django.conf import settings
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Max
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from vertraege.auth import staff_required

from .cms_forms import ContentForm, builtin_images, read_image, store_image
from .models import Application, Article, Event, Faq, Link, Medium, Message, Partner, Project, SiteSettings, Streamer, TextPage
from .views import render_article, render_project


class Section:
    def __init__(self, model, title, single, info, fields, group=None, fixed=False, page=None):
        self.model, self.title, self.single, self.info = model, title, single, info
        self.fields, self.group, self.fixed, self.page = fields, group, fixed, page
        self.sortable = any(field.name == 'position' for field in model._meta.fields)

    def items(self):
        items = self.model.objects.all()
        return items.order_by(self.group, 'position', 'pk') if self.group else items


SECTIONS = {
    'blog': Section(Article, 'Blog', 'Artikel', 'Neue Artikel schreiben und alte bearbeiten.', [
        'title', 'date', 'short', 'body_html', 'image', 'video', 'video_title', 'apply', 'ad', 'published'],
        page='/blog'),
    'events': Section(Event, 'Events', 'Event', 'Kommende Events auf der Startseite. Das erste wird groß gezeigt.', [
        'title', 'text', 'points', 'image', 'url', 'button', 'url2', 'button2', 'visible'], page='/'),
    'projekte': Section(Project, 'Projekte', 'Projekt', 'Alle Projekte mit Text, Bild und Links.', [
        'title', 'category', 'status', 'short', 'body_html', 'image', 'contain', 'links', 'video', 'video_title',
        'target', 'on_home', 'visible'], group='category', page='/projekte'),
    'streamer': Section(Streamer, 'Streamer', 'Streamer', 'Streamer mit Logo und Kanälen. Der erste wird groß gezeigt.', [
        'name', 'role', 'focus', 'image', 'twitch', 'youtube', 'tiktok', 'instagram', 'discord', 'whatsapp', 'web',
        'visible'], page='/streamer'),
    'partner': Section(Partner, 'Partner', 'Partner', 'Partner und Rabatte in der Reihenfolge der Homepage.', [
        'name', 'short', 'text', 'image', 'url', 'button', 'visible'], page='/unsere-partner'),
    'links': Section(Link, 'Modlisten & Shop', 'Eintrag', 'Modlisten, Savegames und die Links bei „LS25 kaufen“.', [
        'area', 'group', 'title', 'info', 'image', 'url', 'visible'], group='area', page='/modlisten/ls25'),
    'fragen': Section(Faq, 'Fragen', 'Frage', 'Häufige Fragen mit kurzen Antworten, auch für Google und KI-Suchen.', [
        'question', 'body_html', 'visible'], page='/haeufige-fragen'),
    'texte': Section(TextPage, 'Texte', 'Text', 'Impressum, Datenschutz, Regelwerk und Podcast.', [
        'title', 'body_html'], fixed=True, page='/rechtliches/impressum'),
}

SETTINGS = {
    'startseite': ('Startseite', [
        'hero_title', 'hero_text', 'hero_image', 'trailer', 'trailer_title', 'seo_title', 'description']),
    'bereiche': ('Bereiche', [
        'show_events', 'show_projects', 'show_streamers', 'show_joel', 'show_podcast', 'show_trailer', 'show_blog',
        'show_partners']),
    'hinweis': ('Hinweisleiste', ['notice_active', 'notice_text', 'notice_url']),
    'links': ('Links & Kontakt', [
        'email', 'youtube', 'twitch', 'instagram', 'tiktok', 'discord', 'whatsapp', 'podcast', 'contact_active']),
    'bewerbung': ('RP-Bewerbung', ['apply_open', 'apply_text', 'apply_roles', 'apply_requirements']),
    'joel-digitals': ('Joel Digitals', [
        'joel_url', 'joel_title', 'joel_text', 'joel_points', 'joel_line']),
}


INBOXES = {
    'nachrichten': {'model': Message, 'title': 'Nachrichten', 'single': 'Nachricht',
                    'info': 'Nachrichten aus dem Kontaktformular. Lösche sie, wenn ihr sie nicht mehr braucht.'},
    'bewerbungen': {'model': Application, 'title': 'Bewerbungen', 'single': 'Bewerbung',
                    'info': 'Bewerbungen für das RP-Projekt. Lösche sie, wenn ihr sie nicht mehr braucht.'},
}


def open_inboxes():
    return [(key, x['title'], x['info'], x['model'].objects.filter(done=False).count()) for key, x in INBOXES.items()]


def homepage_url(request):
    """Adresse der öffentlichen Homepage, auch wenn man auf der Team-Subdomain arbeitet."""
    host = request.get_host()
    if host.split(':')[0] == settings.TEAM_HOST:
        return settings.SITE_URL
    return f'{request.scheme}://{host.removeprefix("team.")}'


def show(request, template, **context):
    return render(request, f'homepage/cms/{template}.html', {
        'sections': SECTIONS, 'homepage': homepage_url(request),
        'inboxes': open_inboxes(), **context})


def find(name):
    if name not in SECTIONS:
        raise Http404
    return SECTIONS[name]


@staff_required
def start(request):
    return show(request, 'start', cards=[
        (key, section, section.model.objects.count()) for key, section in SECTIONS.items()])


@staff_required
def item_list(request, section):
    config = find(section)
    return show(request, 'list', key=section, section=config, items=config.items())


@staff_required
def item_edit(request, section, pk=None):
    config = find(section)
    if pk is None and config.fixed:
        raise Http404
    item = get_object_or_404(config.model, pk=pk) if pk else None
    form = _form(request, config.model, config.fields, item)
    if request.method == 'POST' and form.is_valid():
        if item is None and config.sortable:
            form.instance.position = (config.model.objects.aggregate(top=Max('position'))['top'] or 0) + 1
        item = form.save()
        messages.success(request, f'„{item}“ wurde gespeichert.')
        if 'stay' in request.POST:
            return redirect('cms:edit', section, item.pk)
        return redirect('cms:list', section)
    return show(request, 'form', key=section, section=config, form=form, item=item, images=_images(),
                heading=str(item) if item else f'{config.single} anlegen',
                can_preview=item and config.model in (Article, Project))


def _form(request, model, fields, instance):
    form_class = forms.modelform_factory(model, form=ContentForm, fields=fields)
    return form_class(request.POST or None, request.FILES or None, instance=instance)


def _images():
    # Erst die hochgeladenen, dann die mitgelieferten. Die Bilddaten selbst werden nicht geladen.
    return [*(medium.url for medium in Medium.objects.defer('data')[:60]), *builtin_images()]


@staff_required
def preview(request, section, pk):
    config = find(section)
    if config.model not in (Article, Project):
        raise Http404
    item = get_object_or_404(config.model, pk=pk)
    return (render_article if config.model is Article else render_project)(request, item)


@staff_required
@require_POST
def delete(request, section, pk):
    config = find(section)
    if config.fixed:
        raise Http404
    item = get_object_or_404(config.model, pk=pk)
    item.delete()
    messages.success(request, f'„{item}“ wurde gelöscht.')
    return redirect('cms:list', section)


@staff_required
@require_POST
@transaction.atomic
def move(request, section, pk, direction):
    config = find(section)
    if not config.sortable or direction not in ('hoch', 'runter'):
        raise Http404
    item = get_object_or_404(config.model, pk=pk)
    same = {config.group: getattr(item, config.group)} if config.group else {}
    items = list(config.model.objects.filter(**same))
    positions = [x.position for x in items]
    index = items.index(item)
    other = index + (1 if direction == 'runter' else -1)
    if 0 <= other < len(items):
        items[index], items[other] = items[other], items[index]
        for entry, position in zip(items, positions):
            entry.position = position
        config.model.objects.bulk_update(items, ['position'])
    return redirect('cms:list', section)


@staff_required
def site_settings(request, group):
    if group not in SETTINGS:
        raise Http404
    title, fields = SETTINGS[group]
    form = _form(request, SiteSettings, fields, SiteSettings.load())
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Die Einstellungen wurden gespeichert.')
        return redirect('cms:settings', group)
    return show(request, 'form', form=form, heading=title, groups=SETTINGS, group=group, images=_images())


@staff_required
def inbox(request, key):
    config = INBOXES[key]
    page = Paginator(config['model'].objects.all(), 25).get_page(request.GET.get('seite'))
    return show(request, 'inbox', page=page, inbox=config, key=key)


@staff_required
@require_POST
def inbox_done(request, key, pk):
    entry = get_object_or_404(INBOXES[key]['model'], pk=pk)
    entry.done = not entry.done
    entry.save(update_fields=['done'])
    return redirect('cms:inbox', key=key)


@staff_required
@require_POST
def inbox_delete(request, key, pk):
    get_object_or_404(INBOXES[key]['model'], pk=pk).delete()
    messages.success(request, f'{INBOXES[key]["single"]} gelöscht.')
    return redirect('cms:inbox', key=key)


@staff_required
@require_POST
def upload(request):
    """Bild aus dem Texteditor speichern."""
    file = request.FILES.get('image')
    if not file:
        return JsonResponse({'error': 'Es wurde kein Bild ausgewählt.'}, status=400)
    try:
        medium = store_image(read_image(file), file.name)
    except forms.ValidationError as error:
        return JsonResponse({'error': error.messages[0]}, status=400)
    return JsonResponse({'url': medium.url})
