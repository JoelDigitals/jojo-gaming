"""Strukturierte Daten (schema.org) für Google und KI-Suchen. Nur Angaben, die auch sichtbar auf der Seite stehen."""
import json

from django.conf import settings
from django.utils.encoding import iri_to_uri
from django.utils.html import strip_tags
from django.utils.safestring import mark_safe

from .templatetags.homepage import bild


def absolute(path):
    return settings.SITE_URL + iri_to_uri(path)


def image_url(image):
    return absolute(bild(image))


TEAM = {'@id': settings.SITE_URL + '/#team'}


def base(site):
    links = [url for _, _, url in site.social] + ([site.podcast] if site.podcast else [])
    team = {'@type': 'Organization', **TEAM, 'name': 'Jojo Gaming', 'alternateName': 'Jojo Gaming Team',
            'url': settings.SITE_URL + '/', 'logo': image_url('logo'), 'sameAs': links}
    if site.description:
        team['description'] = site.description
    if site.email:
        team['email'] = site.email
    return [team, {'@type': 'WebSite', '@id': settings.SITE_URL + '/#website', 'name': 'Jojo Gaming',
                   'url': settings.SITE_URL + '/', 'inLanguage': 'de', 'publisher': TEAM}]


def breadcrumbs(crumbs):
    return {'@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': number, 'name': name, 'item': absolute(path)}
        for number, (name, path) in enumerate([('Startseite', '/'), *crumbs], 1)]}


def article(item):
    data = {'@type': 'BlogPosting', 'headline': item.title, 'description': item.short, 'inLanguage': 'de',
            'datePublished': item.date.isoformat(), 'dateModified': max(item.date, item.updated_at.date()).isoformat(),
            'mainEntityOfPage': absolute(item.path), 'author': TEAM, 'publisher': TEAM}
    if item.image:
        data['image'] = image_url(item.image)
    return data


def streamers(items):
    return {'@type': 'ItemList', 'name': 'Streamer im Jojo Gaming Team', 'itemListElement': [
        {'@type': 'ListItem', 'position': number, 'item': {
            '@type': 'Person', 'name': item.name.lstrip('@'), 'memberOf': TEAM,
            'sameAs': [url for _, _, url in item.social]}}
        for number, item in enumerate(items, 1)]}


def podcast(item, site):
    data = {'@type': 'PodcastSeries', 'name': item.title, 'inLanguage': 'de', 'url': absolute(
        '/projekte/sonstiges/jojo-gaming-talk'), 'image': image_url('talk'), 'publisher': TEAM}
    if site.podcast:
        data['sameAs'] = site.podcast
    return data


def faq(items):
    return {'@type': 'FAQPage', 'mainEntity': [
        {'@type': 'Question', 'name': item.question, 'acceptedAnswer': {
            '@type': 'Answer', 'text': ' '.join(strip_tags(item.body_html.replace('</p>', ' ')).split())}}
        for item in items]}


def render(nodes):
    data = json.dumps({'@context': 'https://schema.org', '@graph': nodes}, ensure_ascii=False)
    # „<“ maskieren, damit kein Text den Script-Block beenden kann.
    return mark_safe(data.replace('<', '\\u003c'))
