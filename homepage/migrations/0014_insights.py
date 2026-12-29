from django.db import migrations

from homepage.richtext import sanitize


def link(url):
    return f'<a href="{url}" target="_blank" rel="noopener">{url}</a>'


TITLE = 'Webanalyse, Monitoring und Optimierung'
INSIGHTS = (
    '<li><strong>JDS Insights: </strong>Mit Ihrer Einwilligung zählen wir die Besuche auf unserer Website. Dafür lädt '
    'Ihr Browser ein Skript von jds-search.de. Übertragen werden die aufgerufene Seite und ihr Titel, die zuvor '
    'besuchte Seite, die Spracheinstellung, die Verweildauer sowie Klicks auf externe Links, Telefonnummern und '
    'E-Mail-Adressen. Beim Abruf werden technisch bedingt auch die IP-Adresse und die Browserkennung übermittelt. Das '
    'Skript setzt keine Cookies. Nach Angaben des Anbieters werden IP-Adressen nicht gespeichert. Ohne Ihre '
    'Einwilligung wird das Skript nicht geladen; '
    '<strong>Dienstanbieter:</strong> Joel Digitals, Joel Nicolay, Niederwiesstraße 20, 66822 Lebach, Deutschland; '
    '<strong>Rechtsgrundlagen:</strong> Einwilligung (Art. 6 Abs. 1 S. 1 lit. a) DSGVO); '
    f'<strong>Website:</strong> {link("https://jds-search.de/insights/")}; '
    f'<strong>Datenschutzerklärung:</strong> {link("https://jds-search.de/search/privacy/")}. '
    '<strong>Widerruf:</strong> jederzeit mit Wirkung für die Zukunft über „Cookie-Einstellungen“ am Ende jeder '
    'Seite.</li>'
    '<li><strong>Speicherung Ihrer Auswahl: </strong>Ihre Entscheidung im Cookie-Banner speichern wir unter dem Namen '
    '„cookie-auswahl“ im lokalen Speicher Ihres Browsers, damit wir Sie nicht bei jedem Besuch erneut fragen. Der '
    'Eintrag bleibt, bis Sie ihn im Browser löschen, und wird nicht an uns übertragen; '
    '<strong>Rechtsgrundlagen:</strong> § 25 Abs. 2 Nr. 2 TDDDG, Berechtigte Interessen (Art. 6 Abs. 1 S. 1 lit. f) '
    'DSGVO).</li>')


def update_text(html):
    if '<strong>JDS Insights: </strong>' in html:
        return html
    start = html.find(f'<h2>{TITLE}</h2>')
    end = html.find('<h2>', start + 4) if start >= 0 else -1
    end = len(html) if end < 0 else end
    if start >= 0 and html[:end].endswith('</ul>'):
        cut = end - len('</ul>')
        return html[:cut] + INSIGHTS + html[cut:]
    return html + f'<h2>Besucherstatistik</h2><ul>{INSIGHTS}</ul>'


def update(apps, schema_editor):
    page = apps.get_model('homepage', 'TextPage').objects.filter(key='datenschutz').first()
    if page:
        page.body_html = sanitize(update_text(page.body_html))
        page.save()


class Migration(migrations.Migration):
    dependencies = [('homepage', '0013_seo_inhalte')]
    operations = [migrations.RunPython(update, migrations.RunPython.noop)]
