from itertools import groupby

from django.conf import settings
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.utils.html import escape
from django.utils.text import Truncator

from vertraege.richtext import plain_text

from . import content, schema
from .models import Article, Event, Faq, Link, Medium, Partner, Project, SiteSettings, Streamer, TextPage


def page(request, template, title, description, *, seo_title='', crumbs=None, image='', nodes=(), **context):
    """Baut eine Seite. `crumbs` und `nodes` landen in den strukturierten Daten, `image` im Vorschaubild."""
    site = context.pop('s', None) or SiteSettings.load()
    if crumbs is None:
        crumbs = [(title, request.path)]
    graph = [*schema.base(site), *([schema.breadcrumbs(crumbs)] if crumbs else []), *nodes]
    return render(request, f'homepage/{template}.html', {
        'title': title, 'seo_title': seo_title or f'{title} | Jojo Gaming', 'description': description,
        'c': content, 's': site, 'canonical': schema.absolute(request.path), 'schema': schema.render(graph),
        'og_image': schema.image_url(image) if image else schema.absolute(static('homepage/img/og.jpg')), **context})


def summary(short, html):
    """Beschreibung für Google: der kurze Satz, wenn nötig ergänzt um den Anfang des Textes."""
    if len(short) >= 70 or not html:
        return short
    return Truncator(f'{short} {" ".join(plain_text(html).split())}').chars(155)


def home(request):
    site = SiteSettings.load()
    projects = list(Project.objects.filter(visible=True, on_home=True)[:5]) if site.show_projects else []
    current = next((p for p in projects if p.status == Project.LIVE), projects[0] if projects else None)
    return page(
        request, 'home', site.hero_title, site.description, s=site, seo_title=site.seo_title, crumbs=[],
        events=Event.objects.filter(visible=True) if site.show_events else [],
        current=current, featured=[p for p in projects if p is not current],
        streamers=Streamer.objects.filter(visible=True) if site.show_streamers else [],
        articles=Article.objects.public()[:3] if site.show_blog else [],
        partners=Partner.objects.filter(visible=True) if site.show_partners else [])


def projects(request, category=None):
    items = list(Project.objects.filter(visible=True))
    if category is None:
        cards = [{**cat, 'count': sum(p.category == cat['key'] for p in items)} for cat in content.CATEGORIES]
        return page(request, 'projects', 'Projekte', 'Alle Projekte des Jojo Gaming Teams im Überblick.',
                    categories=cards, running=[p for p in items if p.status != Project.DONE])
    items = [p for p in items if p.category == category['key']]
    return page(request, 'category', category['title'], f'Alle Projekte von Jojo Gaming im Bereich {category["name"]}: laufende, geplante und beendete.',
                seo_title=f'{category["title"]}-Projekte | Jojo Gaming', category=category,
                crumbs=[('Projekte', '/projekte'), (category['title'], category['path'])],
                running=[p for p in items if p.status != Project.DONE],
                done=[p for p in items if p.status == Project.DONE])


def without_slash(view):
    """Nimmt Adressen mit Schrägstrich am Ende an und leitet auf die ohne weiter."""
    def inner(request, rest):
        if request.path.endswith('/'):
            return redirect(request.path.rstrip('/'), permanent=True)
        return view(request, request.path)
    return inner


@without_slash
def project(request, path):
    item = get_object_or_404(Project, path=path, target='', visible=True)
    return render_project(request, item)


def render_project(request, item):
    category = next(x for x in content.CATEGORIES if x['key'] == item.category)
    return page(request, 'project', item.title, summary(item.short, item.body_html), project=item, category=category,
                image=item.image, crumbs=[('Projekte', '/projekte'), (category['title'], category['path']),
                                          (item.title, item.path)],
                more=Project.objects.filter(visible=True, category=item.category).exclude(pk=item.pk)[:3])


def blog(request):
    return page(request, 'blog', 'Blog', 'Neuigkeiten, Pläne und Ankündigungen vom Jojo Gaming Team.',
                articles=Article.objects.public())


@without_slash
def article(request, path):
    return render_article(request, get_object_or_404(Article.objects.public(), path=path))


def render_article(request, item):
    return page(request, 'article', item.title, item.short, article=item, og_type='article', image=item.image,
                crumbs=[('Blog', '/blog'), (item.title, item.path)], nodes=[schema.article(item)],
                more=Article.objects.public().exclude(pk=item.pk)[:3])


def _groups(area):
    links = Link.objects.filter(area=area, visible=True)
    order = {}
    for link in links:
        order.setdefault(link.group, len(order))
    return [(name, list(items)) for name, items in
            groupby(sorted(links, key=lambda x: order[x.group]), key=lambda x: x.group)]


def modlist(request, key):
    title = f'{key.upper()} Modlisten'
    return page(request, 'modlist', title, f'{title} und Downloads zu unseren Projekten.',
                groups=_groups(key), studios=f'{content.STUDIOS}{key}-mods')


def shop(request):
    return page(request, 'shop', 'LS25 kaufen', 'Landwirtschafts-Simulator 25 und DLCs über unseren Partner Instant Gaming kaufen und '
                'das Jojo Gaming Team unterstützen.', groups=_groups('shop'))


def streamer(request):
    items = Streamer.objects.filter(visible=True)
    return page(request, 'streamer', 'Streamer', 'Alle Streamer im Jojo Gaming Team mit ihren Kanälen auf Twitch, '
                'YouTube und TikTok.', seo_title='Streamer im Team | Jojo Gaming', streamers=items,
                nodes=[schema.streamers(items)])


def faq(request):
    items = Faq.objects.filter(visible=True)
    return page(request, 'faq', 'Häufige Fragen', 'Wer ist Jojo Gaming, wo gibt es Videos, Modlisten und den Podcast, '
                'und wie kann man mitmachen? Kurze Antworten.', questions=items,
                nodes=[schema.faq(items)] if items else [])


def partner(request):
    return page(request, 'partner', 'Unsere Partner', 'Partner und Rabatte für unsere Community.',
                partners=Partner.objects.filter(visible=True))


def simple(request, template, title, description):
    return page(request, template, title, description, noindex=template == 'soon')


def text(request, key, description):
    item = get_object_or_404(TextPage, key=key)
    more = {}
    if key == 'podcast':
        more = {'image': 'talk', 'nodes': [schema.podcast(item, SiteSettings.load())], 'crumbs': [
            ('Projekte', '/projekte'), ('Sonstiges', '/projekte/sonstiges'), (item.title, request.path)]}
    return page(request, 'talk' if key == 'podcast' else 'text', item.title, description, item=item, **more,
                legal=key in ('impressum', 'datenschutz'))


def medium(request, sha):
    item = Medium.objects.filter(sha=sha).first()
    if item is None:
        raise Http404
    return HttpResponse(bytes(item.data), content_type='image/webp',
                        headers={'Cache-Control': 'public, max-age=31536000, immutable'})


def sitemap(request):
    from .urls import FIXED
    articles = [(item.path, max(item.date, item.updated_at.date())) for item in Article.objects.public()]
    texts = {item.key: item.updated_at.date() for item in TextPage.objects.defer('body_html')}
    changed = {'/rechtliches/impressum': texts.get('impressum'), '/rechtliches/datenschutz': texts.get('datenschutz'),
               '/projekte/ets-2/ets2-speed-truckers/regelwerk': texts.get('regelwerk'),
               '/projekte/sonstiges/jojo-gaming-talk': texts.get('podcast'),
               '/blog': max((date for _, date in articles), default=None)}
    rows = [(path, changed.get(path)) for path in FIXED]
    rows += [(path, None) for path in Project.objects.filter(
        visible=True, target='').values_list('path', flat=True)]
    rows += articles
    xml = ''.join(f'<url><loc>{escape(schema.absolute(path))}</loc>'
                  f'{f"<lastmod>{changed.isoformat()}</lastmod>" if changed else ""}</url>' for path, changed in rows)
    return HttpResponse(
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{xml}</urlset>',
        content_type='application/xml')


def robots(request):
    return HttpResponse(
        'User-agent: *\nDisallow: /mitarbeiter/\nDisallow: /admin/\n'
        f'Sitemap: {settings.SITE_URL}/sitemap.xml\n', content_type='text/plain')


def llms(request):
    """Kurzübersicht für KI-Assistenten (llmstxt.org)."""
    site = SiteSettings.load()

    def links(title, items):
        return [f'\n## {title}\n', *(f'- [{name}]({url})' + (f': {info}' if info else '') for name, url, info in items)]

    lines = ['# Jojo Gaming', f'\n> {site.description}',
             *links('Seiten', [
                 ('Häufige Fragen', schema.absolute('/haeufige-fragen'), 'Kurze Antworten zum Team'),
                 ('Projekte', schema.absolute('/projekte'), 'Laufende, geplante und beendete Projekte'),
                 ('Streamer', schema.absolute('/streamer'), 'Alle Streamer mit ihren Kanälen'),
                 ('Modlisten LS25', schema.absolute('/modlisten/ls25'), ''),
                 ('Modlisten LS22', schema.absolute('/modlisten/ls22'), ''),
                 ('Kontakt', schema.absolute('/kontakt'), ''),
                 ('Impressum', schema.absolute('/rechtliches/impressum'), '')]),
             *links('Aktuelle Projekte', [
                 (item.title, schema.absolute(item.url) if item.url.startswith('/') else item.url,
                  f'{item.status}. {item.short}')
                 for item in Project.objects.filter(visible=True, status__in=[Project.LIVE, Project.SOON])]),
             *links('Blog', [(item.title, schema.absolute(item.path), item.short)
                             for item in Article.objects.public()[:20]]),
             *links('Kanäle', [(label, url, '') for _, label, url in site.social])]
    return HttpResponse('\n'.join(lines) + '\n', content_type='text/plain; charset=utf-8')


def not_found(request, exception):
    response = page(request, '404', 'Seite nicht gefunden', 'Diese Seite gibt es nicht.', crumbs=[], noindex=True)
    response.status_code = 404
    return response
