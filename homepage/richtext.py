"""Text aus dem Homepage-Editor: wie im Vertragseditor, zusätzlich mit Links und Bildern."""
import re
from html import escape, unescape

from vertraege.richtext import INLINE, _Sanitizer

LINK = re.compile(r'(https?://|mailto:|/(?!/)|#)[^\s\\]*$', re.I)
IMAGE = re.compile(r'/(medien/[0-9a-f]{64}\.webp|static/homepage/img/[\w-]+\.\w+)$')


class _WebSanitizer(_Sanitizer):
    inline = INLINE | {'a'}

    def handle_starttag(self, tag, attrs):
        if self.skip or tag not in ('a', 'img'):
            # Die Hauptüberschrift ist der Seitentitel, im Text beginnt es bei h2.
            return super().handle_starttag('h2' if tag == 'h1' else tag, attrs)
        attrs = dict(attrs)
        if tag == 'img':
            src = re.sub(r'\?v=[0-9a-f]+$', '', attrs.get('src') or '')  # Prüfsumme aus banner/staticfiles.py
            if IMAGE.match(src):
                self._ensure_block()
                self.out.append(f'<img src="{src}" alt="{escape(attrs.get("alt") or "")}" loading="lazy">')
            return
        href = (attrs.get('href') or '').strip()
        if 'a' not in self.stack and LINK.match(href):
            self._ensure_block()
            extra = ' target="_blank" rel="noopener"' if href.lower().startswith('http') else ''
            self.out.append(f'<a href="{escape(href)}"{extra}>')
            self.stack.append('a')

    def handle_endtag(self, tag):
        super().handle_endtag('h2' if tag == 'h1' else tag)


def sanitize(html):
    parser = _WebSanitizer()
    parser.feed(html or '')
    return parser.result()


def slugify(text, limit=80):
    text = re.sub('<[^>]+>', '', unescape(text)).lower()
    for old, new in (('ä', 'ae'), ('ö', 'oe'), ('ü', 'ue'), ('ß', 'ss')):
        text = text.replace(old, new)
    return re.sub('[^a-z0-9]+', '-', text).strip('-')[:limit].strip('-')


def with_anchors(html):
    """Gibt Überschriften eine Sprungmarke, z. B. für die Inhaltsübersicht im Datenschutz."""
    return re.sub('<h2>(.*?)</h2>', lambda m: f'<h2 id="{slugify(m[1])}">{m[1]}</h2>', html, flags=re.S)
