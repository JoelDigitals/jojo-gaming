import re
from functools import lru_cache
from pathlib import Path

from django import template
from django.contrib.staticfiles import finders
from django.templatetags.static import static
from django.utils.html import escape
from django.utils.safestring import mark_safe
from PIL import Image

from ..richtext import with_anchors

register = template.Library()
JOEL = r'https?://(?:www\.)?joel-digitals\.de/?'


@register.filter
def bild(value):
    """Adresse eines Bildes: hochgeladen (/medien/…) oder mitgeliefert (nur der Name)."""
    return value if value and value.startswith('/') else static(f'homepage/img/{value or "logo"}.webp')


@lru_cache(maxsize=None)
def _widths(name):
    """Vorhandene Breiten eines mitgelieferten Bildes: kleine Fassungen (img/640/, img/960/) und das Original."""
    small = [(width, f'{width}/{name}') for width in (640, 960) if finders.find(f'homepage/img/{width}/{name}.webp')]
    if not small:
        return []
    with Image.open(Path(finders.find(f'homepage/img/{name}.webp'))) as original:
        return [*small, (original.width, name)]


@register.filter
def groessen(value, sizes):
    """Attribute, mit denen der Browser die passende Bildgröße wählt. `sizes` ist die Breite auf der Seite."""
    if not value or value.startswith('/'):
        return ''
    options = ', '.join(f'{bild(name)} {width}w' for width, name in _widths(value))
    return mark_safe(f' srcset="{escape(options)}" sizes="{escape(sizes)}"') if options else ''


@register.filter
def affiliate(url, link):
    """Links auf die Startseite von Joel Digitals laufen über den Affiliate-Link aus den Einstellungen."""
    return link if re.fullmatch(JOEL, url) else url


@register.filter
def text(value, link):
    # Der Text wurde beim Speichern bereinigt (richtext.sanitize).
    value = re.sub(f'href="{JOEL}" target="_blank" rel="noopener"',
                   lambda _: f'href="{escape(link)}" target="_blank" rel="noopener sponsored"', value)
    return mark_safe(with_anchors(value))
