"""Erzeugt das unterschriebene PDF inklusive Signaturprotokoll."""
import io
from html import escape
from html.parser import HTMLParser
from pathlib import Path

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable, Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

FONT_DIR = Path(__file__).resolve().parent / 'fonts'
FONT = 'DejaVu'


def _register_fonts():
    if FONT in pdfmetrics.getRegisteredFontNames():
        return
    names = {'': 'DejaVuSans', '-Bold': 'DejaVuSans-Bold',
             '-Italic': 'DejaVuSans-Oblique', '-BoldItalic': 'DejaVuSans-BoldOblique'}
    for suffix, file_name in names.items():
        pdfmetrics.registerFont(TTFont(FONT + suffix, FONT_DIR / f'{file_name}.ttf'))
    pdfmetrics.registerFontFamily(
        FONT, normal=FONT, bold=f'{FONT}-Bold', italic=f'{FONT}-Italic', boldItalic=f'{FONT}-BoldItalic')


BASE = ParagraphStyle('base', fontName=FONT, fontSize=9.5, leading=14, spaceAfter=6)
SMALL = ParagraphStyle('small', parent=BASE, fontSize=7.5, leading=10.5, spaceAfter=0)
STYLES = {
    'p': BASE,
    'title': ParagraphStyle('title', parent=BASE, fontName=f'{FONT}-Bold', fontSize=17, leading=22,
                            alignment=TA_CENTER, spaceAfter=14),
    'h1': ParagraphStyle('h1', parent=BASE, fontName=f'{FONT}-Bold', fontSize=14, leading=19,
                         spaceBefore=10, keepWithNext=1),
    'h2': ParagraphStyle('h2', parent=BASE, fontName=f'{FONT}-Bold', fontSize=12, leading=17,
                         spaceBefore=8, keepWithNext=1),
    'h3': ParagraphStyle('h3', parent=BASE, fontName=f'{FONT}-Bold', fontSize=10.5, leading=15,
                         spaceBefore=6, keepWithNext=1),
    'blockquote': ParagraphStyle('quote', parent=BASE, leftIndent=8 * mm, textColor=colors.HexColor('#444444')),
}
INLINE = {'strong': 'b', 'em': 'i', 'u': 'u', 's': 'strike'}


class _BodyParser(HTMLParser):
    """Wandelt das bereinigte HTML (siehe richtext.py) in PDF-Absätze um."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.flow, self.buffer, self.lists = [], [], []
        self.block, self.bullet = 'p', None

    def _flush(self):
        text = ''.join(self.buffer).strip()
        self.buffer = []
        if self.lists:
            if not text and self.bullet is None:
                return
            indent = len(self.lists) * 7 * mm
            style = ParagraphStyle('li', parent=BASE, leftIndent=indent, bulletIndent=indent - 6 * mm,
                                   bulletFontName=FONT, bulletFontSize=9.5, spaceAfter=3)
            self.flow.append(Paragraph(text, style, bulletText=self.bullet))
            self.bullet = None
        elif text and text != '<br/>':
            self.flow.append(Paragraph(text, STYLES[self.block]))
        elif text:
            self.flow.append(Spacer(1, 8))

    def handle_starttag(self, tag, attrs):
        if tag in INLINE:
            self.buffer.append(f'<{INLINE[tag]}>')
        elif tag == 'br':
            self.buffer.append('<br/>')
        elif tag == 'hr':
            self.flow.append(HRFlowable(width='100%', color=colors.grey, spaceBefore=6, spaceAfter=8))
        elif tag in ('ul', 'ol'):
            if self.lists:
                self._flush()
            self.lists.append([tag, 0])
        elif tag == 'li':
            self.lists[-1][1] += 1
            self.bullet = '•' if self.lists[-1][0] == 'ul' else f'{self.lists[-1][1]}.'
        else:
            self.block = tag

    def handle_endtag(self, tag):
        if tag in INLINE:
            self.buffer.append(f'</{INLINE[tag]}>')
        elif tag in ('ul', 'ol'):
            self.lists.pop()
            if not self.lists:
                self.flow.append(Spacer(1, 4))
        elif tag != 'br':
            self._flush()

    def handle_data(self, data):
        self.buffer.append(escape(data, quote=False))


def _text(value):
    return escape(str(value), quote=False).replace('\r', '').replace('\n', '<br/>')


def _time(value):
    return timezone.localtime(value).strftime('%d.%m.%Y, %H:%M:%S Uhr (%Z)')


def _signature_block(image, name, role, when):
    width, height = ImageReader(io.BytesIO(bytes(image))).getSize()
    scale = min(65 * mm / width, 24 * mm / height)
    picture = Image(io.BytesIO(bytes(image)), width * scale, height * scale, hAlign='LEFT')
    return [picture, HRFlowable(width='100%', color=colors.black, spaceBefore=1, spaceAfter=3),
            Paragraph(f'<b>{_text(name)}</b><br/>{_text(role)}<br/>{_time(when)}', SMALL)]


def _table(rows, widths, header=False):
    table = Table([[Paragraph(cell, SMALL) for cell in row] for row in rows],
                  colWidths=widths, repeatRows=int(header))
    style = [('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#bbbbbb')),
             ('VALIGN', (0, 0), (-1, -1), 'TOP'),
             ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]
    if header:
        style.append(('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#eeeeee')))
    table.setStyle(TableStyle(style))
    return table


def build_pdf(contract):
    _register_fonts()
    birth = contract.signer_birth_date.strftime('%d.%m.%Y')
    flow = [
        Paragraph(_text(contract.title), STYLES['title']),
        Paragraph('<b>zwischen</b>', BASE), Paragraph(_text(contract.company_party), BASE),
        Paragraph('<b>und</b>', BASE),
        Paragraph(f'{_text(contract.signer_name)}, geboren am {birth}', BASE),
        HRFlowable(width='100%', color=colors.grey, spaceBefore=6, spaceAfter=10),
    ]
    body = _BodyParser()
    body.feed(contract.body_html)
    body.close()
    flow += body.flow

    if contract.company_signature:
        left = _signature_block(contract.company_signature, contract.company_signer_name,
                                'für die erstgenannte Vertragspartei', contract.sent_at)
    else:
        left = [Paragraph(f'Für die erstgenannte Vertragspartei verbindlich angeboten von<br/>'
                          f'<b>{_text(contract.company_signer_name)}</b><br/>{_time(contract.sent_at)}<br/>'
                          'Elektronisch freigegeben, ohne eigene Unterschrift.', SMALL)]
    right = _signature_block(contract.signature, contract.signer_name, 'Vertragspartner', contract.signed_at)
    rows = [[left, right]]
    if contract.guardian_signature:
        rows.append(['', _signature_block(
            contract.guardian_signature, contract.guardian_name,
            f'als gesetzliche Vertretung von {contract.signer_name}', contract.signed_at)])
    signatures = Table(rows, colWidths=[85 * mm, 85 * mm])
    signatures.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'BOTTOM'),
                                    ('BOTTOMPADDING', (0, 0), (-1, -1), 12)]))
    flow += [Spacer(1, 8 * mm), KeepTogether([Paragraph('Vertragsschluss', STYLES['h2']), signatures])]

    flow += [
        PageBreak(), Paragraph('Signaturprotokoll', STYLES['h1']),
        Paragraph('Dieser Vertrag wurde elektronisch mit einfacher elektronischer Signatur '
                  '(Art. 3 Nr. 10 eIDAS-VO) des Vertragspartners geschlossen.', BASE),
        _table([
            ['Vertragsnummer', str(contract.pk)],
            ['Bereitgestellt', _time(contract.sent_at)],
            ['Unterschrieben', _time(contract.signed_at)],
            ['Zugangscode verlangt', 'Ja' if contract.require_code else 'Nein'],
            ['Bestätigt', 'Vertrag vollständig gelesen und angenommen; Angaben zur Person sind richtig; '
                          'Einverständnis mit dem elektronischen Abschluss.'],
            ['Prüfsumme (SHA-256)', contract.document_hash],
        ], [42 * mm, 128 * mm]),
        Spacer(1, 6 * mm),
    ]
    rows = [['<b>Zeitpunkt</b>', '<b>Ereignis</b>', '<b>Person</b>', '<b>IP-Adresse / Gerät</b>']]
    for event in contract.events.all():
        rows.append([_time(event.created_at), _text(event.text), _text(event.actor),
                     _text(event.ip) + '<br/>' + _text(event.user_agent)])
    flow.append(_table(rows, [35 * mm, 45 * mm, 32 * mm, 58 * mm], header=True))

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(FONT, 6.5)
        canvas.setFillColor(colors.grey)
        canvas.drawString(20 * mm, 11 * mm, f'Vertrag Nr. {contract.pk} · SHA-256 {contract.document_hash}')
        canvas.drawRightString(190 * mm, 11 * mm, f'Seite {doc.page}')
        canvas.restoreState()

    out = io.BytesIO()
    SimpleDocTemplate(
        out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=20 * mm, bottomMargin=20 * mm,
        title=contract.title, author=contract.company_signer_name, lang='de',
    ).build(flow, onFirstPage=footer, onLaterPages=footer)
    return out.getvalue()
