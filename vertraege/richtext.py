"""Bereinigt den HTML-Text aus dem Editor.

Die Ausgabe wird komplett neu aufgebaut: nur erlaubte Tags, keinerlei
Attribute, Text immer escaped. Dadurch kann kein Skript in den Vertrag
gelangen und der PDF-Export kennt jedes mögliche Tag.
"""
from html import escape
from html.parser import HTMLParser

INLINE = {'strong', 'em', 'u', 's'}
TEXT_BLOCKS = {'p', 'h1', 'h2', 'h3', 'blockquote'}
LISTS = {'ul', 'ol'}
ALIASES = {
    'b': 'strong', 'i': 'em', 'strike': 's', 'del': 's', 'div': 'p',
    'h4': 'h3', 'h5': 'h3', 'h6': 'h3',
}
DROP_CONTENT = {'script', 'style', 'title', 'template', 'noscript', 'iframe', 'textarea'}


class _Sanitizer(HTMLParser):
    inline = INLINE

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.stack = []
        self.skip = None

    def _open(self, tag):
        self.out.append(f'<{tag}>')
        self.stack.append(tag)

    def _pop(self):
        self.out.append(f'</{self.stack.pop()}>')

    def _close_text(self):
        """Schließt offene Inline-Tags und den offenen Textblock."""
        while self.stack and self.stack[-1] in self.inline:
            self._pop()
        if self.stack and self.stack[-1] in TEXT_BLOCKS:
            self._pop()

    def _ensure_block(self):
        if not self.stack:
            self._open('p')
        elif self.stack[-1] in LISTS:
            self._open('li')

    def handle_starttag(self, tag, attrs):
        if self.skip:
            return
        if tag in DROP_CONTENT:
            self.skip = tag
            return
        tag = ALIASES.get(tag, tag)
        in_list = any(t in LISTS for t in self.stack)
        if tag == 'li' and not in_list:
            tag = 'p'
        if tag == 'br':
            self._ensure_block()
            self.out.append('<br>')
        elif tag == 'hr':
            if not in_list:
                self._close_text()
                self.out.append('<hr>')
        elif tag in self.inline:
            self._ensure_block()
            if tag not in self.stack:
                self._open(tag)
        elif tag in TEXT_BLOCKS:
            if not in_list:
                self._close_text()
                self._open(tag)
        elif tag in LISTS:
            self._close_text()
            self._open(tag)
        elif tag == 'li':
            while self.stack[-1] not in LISTS:
                self._pop()
            self._open('li')

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip:
                self.skip = None
            return
        tag = ALIASES.get(tag, tag)
        if tag not in self.stack:
            return
        if tag in self.inline:
            # Nicht über Blockgrenzen hinweg schließen.
            for open_tag in reversed(self.stack):
                if open_tag == tag:
                    break
                if open_tag not in self.inline:
                    return
        while True:
            last = self.stack[-1]
            self._pop()
            if last == tag:
                break

    def handle_data(self, data):
        if self.skip:
            return
        if not self.stack or self.stack[-1] in LISTS:
            if not data.strip():
                return
            self._ensure_block()
        self.out.append(escape(data.replace('\xa0', ' '), quote=False))

    def result(self):
        self.close()
        while self.stack:
            self._pop()
        return ''.join(self.out).replace('<p></p>', '')


def sanitize(html):
    parser = _Sanitizer()
    parser.feed(html or '')
    return parser.result()


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def plain_text(html):
    parser = _Text()
    parser.feed(html or '')
    parser.close()
    return ''.join(parser.parts).strip()
