import re

from django.db import migrations

F = 'Berechtigte Interessen (Art. 6 Abs. 1 S. 1 lit. f) DSGVO)'
B = 'Vertragserfüllung und vorvertragliche Anfragen (Art. 6 Abs. 1 S. 1 lit. b) DSGVO)'
A = 'Einwilligung (Art. 6 Abs. 1 S. 1 lit. a) DSGVO)'


def link(url):
    return f'<a href="{url}" target="_blank" rel="noopener">{url}</a>'


HOSTING = (
    '<li><strong>Render: </strong>Hosting unserer Website und des Teambereichs. Beim Aufruf der Seiten verarbeitet '
    'Render technisch notwendige Verbindungsdaten, insbesondere die IP-Adresse, den Zeitpunkt des Zugriffs, die '
    'aufgerufene Adresse sowie Angaben zu Browser und Betriebssystem. Eine Verarbeitung in den USA ist möglich; '
    '<strong>Dienstanbieter:</strong> Render Services, Inc., 525 Brannan St, San Francisco, CA 94131, USA; '
    f'<strong>Rechtsgrundlagen:</strong> {F}; '
    f'<strong>Website:</strong> {link("https://render.com")}; '
    f'<strong>Datenschutzerklärung:</strong> {link("https://render.com/privacy")}; '
    f'<strong>Auftragsverarbeitungsvertrag:</strong> {link("https://render.com/dpa")}. '
    '<strong>Grundlage Drittlandtransfers:</strong> Data Privacy Framework (DPF), hilfsweise '
    'Standardvertragsklauseln.</li>'
    '<li><strong>Supabase: </strong>Datenbank unserer Website. Hier werden die Inhalte der Website, Nachrichten aus '
    'dem Kontaktformular, Bewerbungen, digitale Verträge und die Zugänge unseres Teams gespeichert. Die Datenbank '
    'liegt in einem Rechenzentrum in Irland (EU). Ein Zugriff aus Ländern außerhalb der EU, etwa im Rahmen von '
    'Wartung und Support, ist möglich; '
    '<strong>Dienstanbieter:</strong> Supabase Pte. Ltd., 65 Chulia Street #38-02/03, OCBC Centre, Singapore 049513, '
    f'Singapur; <strong>Rechtsgrundlagen:</strong> {F}, {B}; '
    f'<strong>Website:</strong> {link("https://supabase.com")}; '
    f'<strong>Datenschutzerklärung:</strong> {link("https://supabase.com/privacy")}; '
    f'<strong>Auftragsverarbeitungsvertrag:</strong> {link("https://supabase.com/legal/dpa")}. '
    '<strong>Grundlage Drittlandtransfers:</strong> Standardvertragsklauseln.</li>'
    '<li><strong>Technisch notwendige Cookies: </strong>Beim Aufruf von Seiten mit einem Formular setzen wir das '
    'Cookie „csrftoken“. Es schützt vor gefälschten Einsendungen und wird bis zu einem Jahr gespeichert. Beim Login '
    'in den Teambereich und beim Öffnen eines digitalen Vertrags setzen wir zusätzlich das Cookie „sessionid“, das '
    'bis zu zwei Wochen gespeichert wird. Beide Cookies sind für die gewünschte Funktion erforderlich und dienen '
    f'nicht der Auswertung Ihres Verhaltens; <strong>Rechtsgrundlagen:</strong> § 25 Abs. 2 Nr. 2 TDDDG, {F}.</li>')

CONTACT = (
    '<li><strong>Kontaktformular: </strong>Über das Kontaktformular auf unserer Website erheben wir Ihren Namen, Ihre '
    'E-Mail-Adresse, den Betreff, Ihre Nachricht und den Zeitpunkt der Einsendung. Alle Felder sind '
    'Pflichtfelder, da wir Ihre Anfrage sonst nicht zuordnen oder beantworten können. Die Angaben werden in unserer '
    'Datenbank bei Supabase gespeichert und sind nur für angemeldete Mitglieder unseres Teams mit entsprechender '
    'Berechtigung einsehbar. Ihre IP-Adresse speichern wir nicht zusammen mit der Nachricht. Zum Schutz vor Spam enthält '
    'das Formular ein unsichtbares Prüffeld; ein externer Dienst wird dafür nicht eingesetzt. Bei einer '
    'Kontaktaufnahme per E-Mail oder auf anderen Wegen verarbeiten wir die Angaben, die Sie uns mitteilen. Wir '
    'nutzen die Daten ausschließlich zur Bearbeitung Ihres Anliegens; '
    f'<strong>Rechtsgrundlagen:</strong> {B}, {F}. '
    '<strong>Löschung von Daten:</strong> Wir löschen die Nachrichten, sobald Ihr Anliegen abschließend bearbeitet '
    'ist und keine gesetzlichen Aufbewahrungspflichten entgegenstehen.</li>')

APPLICATION = (
    '<h2>Bewerbungen für unsere Projekte</h2><p>Wenn wir Mitspieler für ein Roleplay-Projekt suchen, können Sie sich '
    'über ein Formular auf unserer Website bewerben. Die Angaben werden in unserer Datenbank bei Supabase '
    'gespeichert und sind nur für angemeldete Mitglieder unseres Teams mit entsprechender Berechtigung '
    'einsehbar.</p><ul>'
    '<li><strong>Verarbeitete Datenarten:</strong> Vor- und Nachname, Geburtsdatum, Discord-Name, gewünschte Rolle, '
    'Angabe zur Einwilligung in Stimmaufnahmen und Zeitpunkt der Einsendung.</li>'
    '<li><strong>Betroffene Personen:</strong> Bewerber.</li>'
    '<li><strong>Zwecke der Verarbeitung:</strong> Auswahl der Mitspieler, Kontaktaufnahme über Discord und Prüfung '
    'des Mindestalters von 18 Jahren.</li>'
    '<li><strong>Aufbewahrung und Löschung:</strong> Wir löschen Bewerbungen, sobald die Auswahl abgeschlossen ist und '
    'die Angaben nicht mehr benötigt werden. Bei einer Teilnahme speichern wir die erforderlichen Angaben für die '
    'Dauer des Projekts. Den Nachweis einer Einwilligung bewahren wir so lange auf, wie wir uns auf sie '
    'stützen.</li>'
    f'<li><strong>Rechtsgrundlagen:</strong> {B}, {F}.</li>'
    '<li><strong>Stimmaufnahmen: </strong>Im Formular fragen wir, ob Ihre Stimme im Rahmen des Projekts '
    'aufgezeichnet und veröffentlicht werden darf, insbesondere auf YouTube. Die Einwilligung ist freiwillig und '
    'kann jederzeit mit Wirkung für die Zukunft widerrufen werden, zum Beispiel per E-Mail an uns. Die '
    'Rechtmäßigkeit der Verarbeitung bis zum Widerruf bleibt davon unberührt; '
    f'<strong>Rechtsgrundlagen:</strong> {A}.</li></ul>')

CONTRACTS = (
    '<h2>Digitale Verträge und Unterschriften</h2><p>Wir schließen Verträge auch digital ab. Der Vertragspartner '
    'erhält dafür einen persönlichen Link, unter dem er den Vertrag lesen, unterschreiben oder ablehnen kann. '
    'Verträge und Nachweise werden in unserer Datenbank bei Supabase gespeichert und sind nur für angemeldete '
    'Mitglieder unseres Teams mit entsprechender Berechtigung einsehbar.</p><ul>'
    '<li><strong>Verarbeitete Datenarten:</strong> Vor- und Nachname, Geburtsdatum, gezeichnete Unterschrift, Inhalt '
    'und Status des Vertrags, gegebenenfalls der Grund einer Ablehnung sowie bei Minderjährigen Name und Unterschrift '
    'der gesetzlichen Vertretung. Zusätzlich protokollieren wir beim Öffnen, Unterschreiben und Ablehnen den '
    'Zeitpunkt, die IP-Adresse und die Browserkennung.</li>'
    '<li><strong>Betroffene Personen:</strong> Vertragspartner und deren gesetzliche Vertretung.</li>'
    '<li><strong>Zwecke der Verarbeitung:</strong> Abschluss und Durchführung des Vertrags, Nachweis des '
    'Vertragsschlusses und Schutz vor Missbrauch.</li>'
    '<li><strong>Aufbewahrung und Löschung:</strong> Wir speichern Verträge und Protokolle für die Dauer des Vertrags '
    'und danach bis zum Ablauf der gesetzlichen Verjährungs- und Aufbewahrungsfristen. Einzelheiten stehen im '
    'Abschnitt "Allgemeine Informationen zur Datenspeicherung und Löschung".</li>'
    f'<li><strong>Rechtsgrundlagen:</strong> {B}, {F}.</li></ul>')

OLD_FORM = '<li><strong>Google-Formular: </strong>Erstellung und Auswertung von Onineformularen, Umfragen, Feedbackbögen, etc;'
NEW_FORM = (
    '<li><strong>Google-Formular: </strong>Kontaktanfragen und Bewerbungen liefen früher über Google-Formulare. Diese '
    'setzen wir auf unserer Website nicht mehr ein. Früher eingegangene Angaben können dort noch gespeichert sein, bis '
    'wir sie löschen;')


def section(html, title):
    """Anfang und Ende eines Abschnitts oder None."""
    start = html.find(f'<h2>{title}</h2>')
    if start < 0:
        return None
    end = html.find('<h2>', start + 4)
    return start, len(html) if end < 0 else end


def update_text(html):
    if '<strong>Supabase: </strong>' in html:
        return html
    hosting = section(html, 'Bereitstellung des Onlineangebots und Webhosting')
    if hosting and html[:hosting[1]].endswith('</ul>'):
        cut = hosting[1] - len('</ul>')
        html = html[:cut] + HOSTING + html[cut:]
    else:
        html += f'<h2>Hosting und Datenbank</h2><ul>{HOSTING}</ul>'

    html, found = re.subn(r'<li><strong>Kontaktformular: </strong>.*?</li>', lambda _: CONTACT, html, count=1, flags=re.S)
    if not found:
        html += f'<h2>Kontaktformular</h2><ul>{CONTACT}</ul>'

    contact = section(html, 'Kontakt- und Anfrageverwaltung')
    cut = contact[1] if contact else len(html)
    html = html[:cut] + APPLICATION + CONTRACTS + html[cut:]

    entry = '<li><a href="#kontakt-und-anfrageverwaltung">Kontakt- und Anfrageverwaltung</a></li>'
    html = html.replace(entry, entry + (
        '<li><a href="#bewerbungen-fuer-unsere-projekte">Bewerbungen für unsere Projekte</a></li>'
        '<li><a href="#digitale-vertraege-und-unterschriften">Digitale Verträge und Unterschriften</a></li>'))
    html = html.replace(OLD_FORM, NEW_FORM)
    return html.replace('Stand: 17. Dezember 2025', 'Stand: 29. Dezember 2026')


def update(apps, schema_editor):
    page = apps.get_model('homepage', 'TextPage').objects.filter(key='datenschutz').first()
    if page:
        page.body_html = update_text(page.body_html)
        page.save()


class Migration(migrations.Migration):
    dependencies = [('homepage', '0010_keine_mitspieler_gesucht')]
    operations = [migrations.RunPython(update, migrations.RunPython.noop)]
