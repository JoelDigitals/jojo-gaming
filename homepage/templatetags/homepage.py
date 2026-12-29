import re

from django import template
from django.templatetags.static import static
from django.utils.html import escape
from django.utils.safestring import mark_safe

from ..richtext import with_anchors

register = template.Library()
JOEL = r'https?://(?:www\.)?joel-digitals\.de/?'


@register.filter
def bild(value):
    """Adresse eines Bildes: hochgeladen (/medien/…) oder mitgeliefert (nur der Name)."""
    return value if value and value.startswith('/') else static(f'homepage/img/{value or "logo"}.webp')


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
