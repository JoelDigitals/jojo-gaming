from itertools import groupby

from django.conf import settings
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.encoding import iri_to_uri
from django.utils.html import escape

from . import content
from .models import Article, Event, Link, Medium, Partner, Project, SiteSettings, Streamer, TextPage


def page(request, template, title, description, **context):
    return render(request, f'homepage/{template}.html', {
        'title': title, 'description': description, 'c': content, 's': SiteSettings.load(),
        'canonical': settings.SITE_URL + iri_to_uri(request.path), 'site_url': settings.SITE_URL, **context})


def home(request):
    site = SiteSettings.load()
    projects = list(Project.objects.filter(visible=True, on_home=True)[:5]) if site.show_projects else []
    current = next((p for p in projects if p.status == Project.LIVE), projects[0] if projects else None)
    return page(
        request, 'home', f'Jojo Gaming – {site.hero_title}', site.description, s=site,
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
    return page(request, 'category', category['title'], f'Unsere Projekte: {category["name"]}.', category=category,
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
    return page(request, 'project', item.title, item.short, project=item, category=category,
                more=Project.objects.filter(visible=True, category=item.category).exclude(pk=item.pk)[:3])


def blog(request):
    return page(request, 'blog', 'Blog', 'Neuigkeiten, Pläne und Ankündigungen vom Jojo Gaming Team.',
                articles=Article.objects.public())


@without_slash
def article(request, path):
    return render_article(request, get_object_or_404(Article.objects.public(), path=path))


def render_article(request, item):
    return page(request, 'article', item.title, item.short, article=item,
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
    return page(request, 'shop', 'LS25 kaufen', 'Landwirtschafts-Simulator 25 und alle DLCs.', groups=_groups('shop'))


def streamer(request):
    return page(request, 'streamer', 'Streamer', 'Alle Streamer des Jojo Gaming Teams.',
                streamers=Streamer.objects.filter(visible=True))


def partner(request):
    return page(request, 'partner', 'Unsere Partner', 'Partner und Rabatte für unsere Community.',
                partners=Partner.objects.filter(visible=True))


def simple(request, template, title, description):
    return page(request, template, title, description)


def text(request, key, description):
    item = get_object_or_404(TextPage, key=key)
    return page(request, 'talk' if key == 'podcast' else 'text', item.title, description, item=item,
                legal=key in ('impressum', 'datenschutz'))


def medium(request, sha):
    item = Medium.objects.filter(sha=sha).first()
    if item is None:
        raise Http404
    return HttpResponse(bytes(item.data), content_type='image/webp',
                        headers={'Cache-Control': 'public, max-age=31536000, immutable'})


def sitemap(request):
    from .urls import FIXED
    paths = [*FIXED, *Project.objects.filter(visible=True, target='').values_list('path', flat=True),
             *Article.objects.public().values_list('path', flat=True)]
    rows = ''.join(f'<url><loc>{escape(settings.SITE_URL + iri_to_uri(path))}</loc></url>' for path in paths)
    return HttpResponse(
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{rows}</urlset>',
        content_type='application/xml')


def robots(request):
    return HttpResponse(
        'User-agent: *\nDisallow: /mitarbeiter/\nDisallow: /admin/\n'
        f'Sitemap: {settings.SITE_URL}/sitemap.xml\n', content_type='text/plain')


def not_found(request, exception):
    response = page(request, '404', 'Seite nicht gefunden', 'Diese Seite gibt es nicht.')
    response.status_code = 404
    return response
