import io
import json
import re
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.core.cache import caches
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from django.utils.encoding import iri_to_uri
from PIL import Image

from .models import Application, Article, Faq, Link, Medium, Message, Partner, Project, SiteSettings, Streamer, TextPage
from .richtext import sanitize
from .urls import PAGES


def all_urls():
    return [*(page[0] for page in PAGES), *Article.objects.public().values_list('path', flat=True),
            *Project.objects.filter(target='').values_list('path', flat=True)]

# Alle Adressen der alten Homepage. Sie müssen erreichbar bleiben.
OLD_URLS = '''/startseite /blog /streamer /kontakt /unsere-partner /soon /projekte /projekte/ls25 /projekte/ls22
/projekte/ets-2 /projekte/fahrsimulationen /projekte/wirtschaftssimulationen /projekte/sonstiges /modlisten/ls22
/modlisten/ls25 /farming-simulator/ls25-kaufen /rechtliches/impressum /rechtliches/datenschutz
/blog/artikel/2025/neuanfang-ab-januar-2026 /blog/artikel/2025/neue-homepage-von-hecker31
/blog/artikel/2026/das-jojo-gaming-team-wächst-willkommen-im-team /blog/artikel/2026/neuanfang-beginnt-bald
/blog/artikel/2026/neues-ls25-rp-projekt-startet-werde-teil-unseres-youtube-roleplays
/blog/artikel/2026/werde-teil-unseres-ls25-rp-projekts-wir-suchen-verstärkung
/projekte/ets-2/ets2-ats /projekte/ets-2/ets2-fahren-ohne-navi /projekte/ets-2/ets2-speed-truckers
/projekte/ets-2/ets2-speed-truckers/regelwerk /projekte/fahrsimulationen/the-bus /projekte/ls22/ls22-deutschland
/projekte/ls22/ls22-die-mission /projekte/ls22/ls22-farm-hero /projekte/ls22/ls22-hof-bergmann
/projekte/ls22/ls22-team /projekte/ls22/neuhausen24-lite /projekte/ls25/fs25-die-mission
/projekte/ls25/fs25-die-mission-2 /projekte/ls25/fs25-geistal /projekte/ls25/ls25-rp-projekt-bewerbung
/projekte/sonstiges/jojo-gaming-talk
/projekte/wirtschaftssimulationen/transport-fever-2-deutschland-karte-xxl'''.split()


class HomepageTests(TestCase):
    def test_old_urls_still_work(self):
        self.assertEqual(len(OLD_URLS), 41)
        for url in OLD_URLS:
            for variant in (url, url + '/'):
                with self.subTest(variant):
                    self.assertEqual(self.client.get(iri_to_uri(variant), follow=True).status_code, 200)

    def test_internal_links_and_files_exist(self):
        links = set()
        for url in all_urls():
            html = self.client.get(iri_to_uri(url)).content.decode()
            links |= set(re.findall(r'(?:href|src)="(/[^"#]*)', html))
        for link in links:
            with self.subTest(link):
                if link.startswith('/static/'):
                    self.assertTrue(finders.find(link.removeprefix('/static/').partition('?')[0]))
                else:
                    self.assertEqual(self.client.get(iri_to_uri(link), follow=True).status_code, 200)

    def test_nothing_external_is_loaded_before_click(self):
        for url in all_urls():
            html = self.client.get(iri_to_uri(url)).content.decode()
            self.assertNotRegex(html, r'<(?:img|script|iframe)[^>]* src="(?:https?:)?//')

    def test_streamers_and_404(self):
        self.assertContains(self.client.get('/streamer'), Streamer.objects.last().name)
        self.assertEqual(self.client.get('/gibt-es-nicht').status_code, 404)
        self.assertContains(self.client.get('/sitemap.xml'), '<loc>https://team-jojo-gaming.de/streamer</loc>')


class TeamAreaTests(TestCase):
    hosts = ('www.team-jojo-gaming.de', 'jojo-gaming.onrender.com')

    def test_member_page_needs_login(self):
        for host, url in [('team.team-jojo-gaming.de', '/'), ('team.localhost', '/'),
                          *[(host, '/intern/') for host in self.hosts]]:
            response = self.client.get(url, HTTP_HOST=host)
            self.assertRedirects(response, f'/mitarbeiter/login/?next={url}', fetch_redirect_response=False)
            self.assertNotContains(self.client.get(response.url, HTTP_HOST=host), 'JDS Management')

    def test_member_page_after_login(self):
        get_user_model().objects.create_user('mia', password='geheim-123', is_staff=True)
        host = 'team.team-jojo-gaming.de'
        response = self.client.post('/mitarbeiter/login/', {
            'username': 'mia', 'password': 'geheim-123', 'next': '/'}, HTTP_HOST=host)
        self.assertRedirects(response, '/', fetch_redirect_response=False)
        response = self.client.get('/', HTTP_HOST=host)
        self.assertContains(response, 'JDS Management')
        self.assertContains(response, 'http://team.team-jojo-gaming.de/banner/')
        self.assertIn('X-Frame-Options', response)

    def test_public_team_links_work_everywhere(self):
        for host in self.hosts:
            self.assertContains(self.client.get('/', HTTP_HOST=host), 'Erlebe Simulationen')
        for host in (*self.hosts, 'team.team-jojo-gaming.de'):
            for url in ('/banner/', '/mitarbeiter/login/', '/admin/login/'):
                self.assertEqual(self.client.get(url, HTTP_HOST=host).status_code, 200)

    def test_every_page_links_imprint_and_privacy(self):
        for url in all_urls():
            html = self.client.get(iri_to_uri(url)).content.decode()
            for link in ('/rechtliches/impressum', '/rechtliches/datenschutz', 'https://joel-digitals.de/shop/?ref=JojoGaming'):
                self.assertIn(f'href="{link}"', html)


class CmsTests(TestCase):
    base = '/mitarbeiter/homepage/'

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user('mia', password='x', is_staff=True))

    def png(self, name='Mein Foto.png', size=(2400, 1200)):
        out = io.BytesIO()
        Image.new('RGB', size, '#4a7862').save(out, 'PNG')
        return SimpleUploadedFile(name, out.getvalue(), 'image/png')

    def article(self, **extra):
        return {'title': 'Größte Ernte im Team', 'date': timezone.localdate().isoformat(), 'short': 'Kurz',
                'body_html': '<h1>Los</h1><p>Text <a href="https://example.org/a?b=1&c=2">Link</a></p>',
                'image': 'mission', 'published': 'on', **extra}

    def test_only_staff(self):
        urls = [self.base, self.base + 'blog/', self.base + 'blog/neu/', self.base + 'einstellungen/startseite/']
        self.client.force_login(get_user_model().objects.create_user('gast', password='x'))
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 403)
        self.client.logout()
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 302)
        self.assertEqual(self.client.post(self.base + 'bild/', {'image': self.png()}).status_code, 302)
        self.assertFalse(Medium.objects.exists())

    def test_all_forms_open_and_save_unchanged(self):
        """Jeder übernommene Inhalt lässt sich öffnen und ohne Verlust speichern."""
        for section in ('blog', 'events', 'projekte', 'streamer', 'partner', 'links', 'fragen', 'texte'):
            page = self.client.get(f'{self.base}{section}/')
            for url in set(re.findall(rf'href="({self.base}{section}/\d+/)"', page.content.decode())):
                with self.subTest(url):
                    form = self.client.get(url).context['form']
                    before = {name: form[name].value() for name in form.fields if not name.endswith('_upload')}
                    data = {k: v.isoformat() if hasattr(v, 'isoformat') else v
                            for k, v in before.items() if v not in (None, False)}
                    self.assertRedirects(self.client.post(url, data), f'{self.base}{section}/')
                    form = self.client.get(url).context['form']
                    self.assertEqual(before, {name: form[name].value() for name in before})

    def test_write_publish_and_delete_article(self):
        response = self.client.post(self.base + 'blog/neu/', self.article(published=''))
        self.assertRedirects(response, self.base + 'blog/')
        item = Article.objects.get(title__startswith='Größte')
        self.assertEqual(item.path, f'/blog/artikel/{timezone.localdate().year}/groesste-ernte-im-team')
        self.assertEqual(self.client.get(item.path).status_code, 404)
        self.assertContains(self.client.get(f'{self.base}blog/{item.pk}/vorschau/'), 'Größte Ernte')
        self.client.post(f'{self.base}blog/{item.pk}/', self.article(title='Neuer Titel'))
        self.assertContains(self.client.get(item.path), '<h2 id="los">Los</h2>')
        self.assertContains(self.client.get('/'), 'Neuer Titel')
        self.assertContains(self.client.get('/sitemap.xml'), item.path)
        tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
        self.client.post(f'{self.base}blog/{item.pk}/', self.article(date=tomorrow))
        self.assertEqual(self.client.get(item.path).status_code, 404)
        self.assertEqual(self.client.get(f'{self.base}blog/{item.pk}/loeschen/').status_code, 405)
        self.client.post(f'{self.base}blog/{item.pk}/loeschen/')
        self.assertFalse(Article.objects.filter(pk=item.pk).exists())

    def test_same_title_gets_own_address(self):
        for _ in range(2):
            self.client.post(self.base + 'blog/neu/', self.article())
        self.assertEqual(Article.objects.filter(path__contains='groesste-ernte').count(), 2)

    def test_image_upload(self):
        self.client.post(self.base + 'blog/neu/', self.article(image_upload=self.png()))
        item, medium = Article.objects.get(title__startswith='Größte'), Medium.objects.get()
        self.assertEqual(item.image, medium.url)
        response = self.client.get(medium.url)
        self.assertEqual(Image.open(io.BytesIO(response.content)).size, (1600, 800))
        self.assertEqual(response['Content-Type'], 'image/webp')
        self.assertContains(self.client.get(item.path), medium.url)
        self.assertEqual(self.client.post(self.base + 'bild/', {'image': self.png()}).json(), {'url': medium.url})
        bad = SimpleUploadedFile('x.png', b'<svg onload=alert(1)>', 'image/png')
        self.assertEqual(self.client.post(self.base + 'bild/', {'image': bad}).status_code, 400)
        self.assertEqual(self.client.get('/medien/' + '0' * 64 + '.webp').status_code, 404)

    def test_bad_input_is_rejected(self):
        clean = sanitize('<p onclick="x()"><a href="javascript:alert(1)">a</a><a href="//boese.de">b</a>'
                         '<img src="https://boese.de/x.png" onerror="x()"><img src="/medien/../x"></p><script>x</script>')
        self.assertEqual(clean, '<p>ab</p>')
        image = '<img src="/static/homepage/img/logo.webp%s" alt="" loading="lazy">'
        self.assertEqual(sanitize(image % '?v=1a2b3c4d'), sanitize(image % ''))
        self.assertIn('logo.webp', sanitize(image % '?v=1a2b3c4d'))
        self.assertNotIn('"onx', sanitize('<p><a href=\'/x"onx=1\'>a</a></p>').replace('&quot;', ''))
        for data in ({'image': '../../settings'}, {'video': 'https://example.org/'}, {'body_html': '<p><br></p>'}):
            self.assertContains(self.client.post(self.base + 'blog/neu/', self.article(**data)), 'Noch nicht gespeichert')
        event = {'title': 'E', 'text': 'T', 'button': 'B', 'url': 'javascript:alert(1)'}
        self.assertContains(self.client.post(self.base + 'events/neu/', event), 'Noch nicht gespeichert')
        project = {'title': 'P', 'category': 'ls25', 'short': 'x', 'links': 'Los | javascript:alert(1)'}
        self.assertContains(self.client.post(self.base + 'projekte/neu/', project), 'Noch nicht gespeichert')

    def test_video_link_becomes_id(self):
        for link in ('https://youtu.be/naF4lh7Wz64?si=x', 'https://www.youtube.com/watch?v=naF4lh7Wz64&t=3'):
            self.client.post(self.base + 'blog/neu/', self.article(video=link))
        self.assertEqual({a.video for a in Article.objects.filter(title__startswith='Größte')}, {'naF4lh7Wz64'})

    def test_order_and_visibility(self):
        first, second = Streamer.objects.all()[:2]
        self.client.post(f'{self.base}streamer/{second.pk}/hoch/')
        self.assertEqual(list(Streamer.objects.all()[:2]), [second, first])
        self.client.post(f'{self.base}streamer/{second.pk}/hoch/')
        self.assertEqual(Streamer.objects.first(), second)
        Streamer.objects.filter(pk=first.pk).update(visible=False)
        self.assertNotContains(self.client.get('/streamer'), first.name + '</h3>')
        link = Link.objects.filter(area='ls25').first()
        self.client.post(f'{self.base}links/{link.pk}/hoch/')
        self.assertEqual(Link.objects.filter(area='ls25').first(), link)

    def test_settings_change_the_homepage(self):
        def save(group, **data):
            self.assertRedirects(self.client.post(f'{self.base}einstellungen/{group}/', data),
                                 f'{self.base}einstellungen/{group}/')
        save('hinweis', notice_active='on', notice_text='Heute 20 Uhr live', notice_url='/streamer')
        save('bereiche', show_blog='on')
        html = self.client.get('/').content.decode()
        self.assertIn('Heute 20 Uhr live', html)
        self.assertIn('<h2>Blog</h2>', html)
        for text in ('Kommende Events', 'Unsere Streamer', 'Du brauchst eine eigene Homepage', 'Unsere Partner <'):
            self.assertNotIn(text, html)
        save('bewerbung', apply_text='Neu')
        response = self.client.get('/projekte/ls25/ls25-rp-projekt-bewerbung')
        self.assertContains(response, 'Zurzeit suchen wir niemanden</h2>')
        self.assertEqual(SiteSettings.objects.count(), 1)

    def test_homepage_survives_empty_database(self):
        for model in (Article, Project, Streamer, Link, SiteSettings):
            model.objects.all().delete()
        for url in ('/', '/blog', '/projekte', '/projekte/ls25', '/streamer', '/modlisten/ls25', '/kontakt'):
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_legal_texts(self):
        page = TextPage.objects.get(key='datenschutz')
        self.assertEqual(self.client.get(self.base + 'texte/neu/').status_code, 404)
        self.assertEqual(self.client.post(f'{self.base}texte/{page.pk}/loeschen/').status_code, 404)
        html = self.client.get('/rechtliches/datenschutz').content.decode()
        for anchor in re.findall(r'href="#([\w-]+)"', html):
            self.assertIn(f'id="{anchor}"', html)

    def test_joel_digitals_is_first_partner(self):
        self.assertEqual(Partner.objects.first().name, 'Joel Digitals')
        html = self.client.get('/unsere-partner').content.decode()
        self.assertEqual(html.count('<h2>Joel Digitals</h2>'), 1)
        self.assertContains(self.client.get('/'), '<h3>Joel Digitals</h3>')
        self.assertContains(self.client.get(self.base + 'partner/'), 'Joel Digitals')

    def test_joel_digitals_runs_over_one_affiliate_link(self):
        link = 'https://joel-digitals.de/?ref=test&x=1'
        page = self.client.get(self.base + 'einstellungen/joel-digitals/')
        data = {name: page.context['form'][name].value() for name in page.context['form'].fields}
        self.client.post(self.base + 'einstellungen/joel-digitals/', {**data, 'joel_url': link})
        for url in all_urls():
            html = self.client.get(iri_to_uri(url)).content.decode()
            self.assertIn('href="https://joel-digitals.de/?ref=test&amp;x=1"', html, url)
            self.assertNotRegex(html, r'href="https://joel-digitals\.de/?"', url)
            self.assertNotRegex(html, r'\bJojoGaming\b', url)
            self.assertNotIn('Affiliate-Code', html, url)

    def test_affiliate_link_is_set(self):
        self.assertEqual(SiteSettings.load().joel_url, 'https://joel-digitals.de/shop/?ref=JojoGaming')
        self.assertContains(self.client.get('/unsere-partner'), 'href="https://joel-digitals.de/shop/?ref=JojoGaming"')


class ContactTests(TestCase):
    data = {'name': 'Tim', 'email': 'tim@example.org', 'subject': 'Hallo & Moin', 'text': 'Zeile 1\n<b>fett</b>'}
    inbox = '/mitarbeiter/homepage/nachrichten/'

    def staff(self):
        self.client.force_login(get_user_model().objects.create_user('mia', password='x', is_staff=True))

    def test_message_reaches_the_team(self):
        self.assertRedirects(self.client.post('/kontakt', self.data), '/kontakt?gesendet=1#formular')
        self.assertContains(self.client.get('/kontakt?gesendet=1'), 'Danke für deine Nachricht')
        self.assertEqual(self.client.get(self.inbox).status_code, 302)
        self.staff()
        response = self.client.get(self.inbox)
        self.assertContains(response, '&lt;b&gt;fett')
        self.assertContains(response, 'mailto:tim@example.org?subject=Re%3A%20Hallo%20%26%20Moin')
        self.assertContains(self.client.get('/intern/'), '1 neu')
        pk = Message.objects.get().pk
        self.client.post(f'{self.inbox}{pk}/erledigt/')
        self.assertTrue(Message.objects.get().done)
        self.assertEqual(self.client.get(f'{self.inbox}{pk}/loeschen/').status_code, 405)
        self.client.post(f'{self.inbox}{pk}/loeschen/')
        self.assertFalse(Message.objects.exists())

    def test_wrong_input_and_spam(self):
        response = self.client.post('/kontakt', {**self.data, 'email': 'tim'})
        self.assertContains(response, 'Noch nicht gesendet')
        self.assertContains(response, 'value="Tim"')
        self.client.post('/kontakt', {**self.data, 'website': 'https://spam.example'})
        self.assertFalse(Message.objects.exists())
        Message.objects.bulk_create(Message(**self.data) for _ in range(30))
        self.assertContains(self.client.post('/kontakt', self.data), 'sehr viele Einsendungen')
        self.assertEqual(Message.objects.count(), 30)

    def test_csrf_and_strangers(self):
        client = self.client_class(enforce_csrf_checks=True)
        self.assertEqual(client.post('/kontakt', self.data).status_code, 403)
        message = Message.objects.create(**self.data)
        self.assertEqual(self.client.post(f'{self.inbox}{message.pk}/loeschen/').status_code, 302)
        self.assertTrue(Message.objects.exists())

    def test_form_can_be_switched_off(self):
        SiteSettings.objects.update(contact_active=False)
        self.assertNotContains(self.client.get('/kontakt'), '<form')
        self.client.post('/kontakt', self.data)
        self.assertFalse(Message.objects.exists())


class ApplicationTests(TestCase):
    url = '/projekte/ls25/ls25-rp-projekt-bewerbung'
    inbox = '/mitarbeiter/homepage/bewerbungen/'
    data = {'name': 'Tim Test', 'birthday': '1999-05-04', 'discord': 'tim#1',
            'role_choice': ['Landhändler', 'Bürgermeister'], 'voice': 'nein'}

    def setUp(self):
        SiteSettings.objects.update(apply_open=True)

    def test_application_reaches_the_team(self):
        self.assertRedirects(self.client.post(self.url, self.data), self.url + '?gesendet=1#formular')
        self.assertContains(self.client.get(self.url + '?gesendet=1'), 'Danke für deine Bewerbung')
        self.assertEqual(self.client.get(self.inbox).status_code, 302)
        entry = Application.objects.get()
        self.assertEqual((entry.roles, entry.voice), ('Landhändler, Bürgermeister', False))
        self.client.force_login(get_user_model().objects.create_user('mia', password='x', is_staff=True))
        response = self.client.get(self.inbox)
        for text in ('Tim Test', '04.05.1999', 'tim#1', 'nicht einverstanden'):
            self.assertContains(response, text)
        self.client.post(f'{self.inbox}{entry.pk}/erledigt/')
        self.assertTrue(Application.objects.get().done)
        self.client.post(f'{self.inbox}{entry.pk}/loeschen/')
        self.assertFalse(Application.objects.exists())

    def test_wrong_input_is_rejected(self):
        today = timezone.localdate()
        young = today.replace(year=today.year - 18, day=1) + timedelta(days=40)
        for bad in ({'birthday': young.isoformat()}, {'birthday': '0001-01-01'}, {'voice': ''}, {'role_choice': ['Kaiser']},
                    {'role_choice': []}, {'discord': ''}):
            self.assertContains(self.client.post(self.url, {**self.data, **bad}), 'Noch nicht gesendet')
        self.client.post(self.url, {**self.data, 'website': 'x'})
        self.assertFalse(Application.objects.exists())

    def test_closed_or_without_roles(self):
        SiteSettings.objects.update(apply_roles='')
        self.client.post(self.url, {**self.data, 'voice': 'ja'})
        self.assertTrue(Application.objects.get().voice)
        SiteSettings.objects.update(apply_open=False)
        self.client.post(self.url, self.data)
        self.assertEqual(Application.objects.count(), 1)
        self.assertNotContains(self.client.get(self.url), '<form')


class ClosedApplicationTests(TestCase):
    def test_nothing_asks_for_applications(self):
        for url in all_urls():
            html = self.client.get(iri_to_uri(url)).content.decode()
            self.assertNotIn('Jetzt bewerben', html, url)
            self.assertNotIn('Wir suchen Mitspieler', html, url)
        articles = Article.objects.filter(apply=True)
        self.assertEqual(articles.count(), 2)
        for article in articles:
            self.assertContains(self.client.get(iri_to_uri(article.path)), 'Die Bewerbung ist geschlossen.')


class PrivacyTextTests(TestCase):
    def test_privacy_text_covers_what_the_site_does(self):
        body = TextPage.objects.get(key='datenschutz').body_html
        self.assertEqual(sanitize(body), body)
        self.assertNotIn('Google Analytics', body)
        for text in ('Render Services, Inc.', 'Supabase Pte. Ltd.', 'csrftoken', 'sessionid', 'Stand: 29. Dezember 2026',
                     'setzen wir auf unserer Website nicht mehr ein', '<strong>JDS Insights: </strong>', '„cookie-auswahl“', '<h2>Bewerbungen für unsere Projekte</h2>',
                     '<h2>Digitale Verträge und Unterschriften</h2>', 'Ihre E-Mail-Adresse, den Betreff'):
            self.assertEqual(body.count(text), 1, text)
        html = self.client.get('/rechtliches/datenschutz').content.decode()
        for anchor in ('bewerbungen-fuer-unsere-projekte', 'digitale-vertraege-und-unterschriften'):
            self.assertIn(f'href="#{anchor}"', html)
            self.assertIn(f'id="{anchor}"', html)


class MenuTests(TestCase):
    def test_contact_replaces_more(self):
        html = self.client.get('/').content.decode()
        menu, rest = html.split('</nav>', 1)
        self.assertIn('<a href="/kontakt">Kontakt</a>', menu)
        self.assertNotIn('>Mehr<', menu)
        for url in ('/rechtliches/impressum', '/rechtliches/datenschutz', '/intern/', '/projekte/sonstiges/jojo-gaming-talk'):
            self.assertIn(f'href="{url}"', rest.split('<footer>')[1])


class SearchEngineTests(TestCase):
    def schema(self, url):
        html = self.client.get(iri_to_uri(url)).content.decode()
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
        self.assertEqual(len(blocks), 1, url)
        return html, {node['@type']: node for node in json.loads(blocks[0])['@graph']}

    def test_every_page_has_unique_title_description_and_schema(self):
        titles, descriptions = {}, {}
        for url in all_urls():
            html, nodes = self.schema(url)
            title = re.search('<title>(.*?)</title>', html)[1]
            description = re.search('name="description" content="(.*?)"', html)[1]
            self.assertNotIn(title, titles, url)
            titles[title] = url
            if url != '/soon':
                self.assertNotIn(description, descriptions, url)
            descriptions[description] = url
            self.assertEqual(len(re.findall('<h1', html)), 1, url)
            self.assertIn('Organization', nodes)
            self.assertEqual('BreadcrumbList' in nodes, url != '/', url)
            self.assertRegex(html, r'og:image" content="https://team-jojo-gaming\.de/\S+"')

    def test_page_specific_schema(self):
        item = Article.objects.public().first()
        self.assertEqual(self.schema(item.path)[1]['BlogPosting']['headline'], item.title)
        self.assertEqual(len(self.schema('/streamer')[1]['ItemList']['itemListElement']), Streamer.objects.count())
        self.assertIn('PodcastSeries', self.schema('/projekte/sonstiges/jojo-gaming-talk')[1])
        html, nodes = self.schema('/haeufige-fragen')
        self.assertEqual(len(nodes['FAQPage']['mainEntity']), Faq.objects.count())
        for entry in nodes['FAQPage']['mainEntity']:
            self.assertIn(entry['name'], html)

    def test_schema_cannot_be_broken_by_content(self):
        Article.objects.filter(pk=Article.objects.public().first().pk).update(title='</script><script>alert(1)')
        _, nodes = self.schema(Article.objects.public().first().path)
        self.assertEqual(nodes['BlogPosting']['headline'], '</script><script>alert(1)')

    def test_private_and_unfinished_pages_stay_out(self):
        for url in ('/mitarbeiter/login/', '/intern/', '/banner/', '/vertrag/x/'):
            self.assertIn('noindex', self.client.get(url)['X-Robots-Tag'])
        self.assertIn('noindex', self.client.get('/', HTTP_HOST='team.team-jojo-gaming.de')['X-Robots-Tag'])
        self.assertNotIn('X-Robots-Tag', self.client.get('/'))
        self.assertContains(self.client.get('/soon'), 'content="noindex"')
        self.assertContains(self.client.get('/gibt-es-nicht'), 'content="noindex"', status_code=404)
        self.assertNotContains(self.client.get('/'), 'content="noindex"')

    def test_one_address_for_the_homepage(self):
        # Render leitet www um. Django darf nicht zusätzlich umleiten, sonst entsteht eine Schleife.
        for host in ('team-jojo-gaming.de', 'www.team-jojo-gaming.de'):
            response = self.client.get('/blog', HTTP_HOST=host)
            self.assertContains(response, '<link rel="canonical" href="https://team-jojo-gaming.de/blog">')

    def test_llms_and_sitemap(self):
        text = self.client.get('/llms.txt').content.decode()
        self.assertTrue(text.startswith('# Jojo Gaming\n'))
        self.assertIn('LS25 Die Mission 2', text)
        xml = self.client.get('/sitemap.xml').content.decode()
        self.assertIn('/haeufige-fragen</loc>', xml)
        self.assertIn('<lastmod>', xml)
        self.assertRegex(xml, r'/rechtliches/impressum</loc><lastmod>\d{4}-\d\d-\d\d</lastmod>')
        self.assertNotIn('/soon', xml)


class CookieBannerTests(TestCase):
    def test_statistics_wait_for_consent(self):
        for url in all_urls():
            html = self.client.get(iri_to_uri(url)).content.decode()
            self.assertRegex(html, r'<section class="cookies"[^>]* data-site="400ec16496f315fe" hidden>', url)
            self.assertIn('class="cookie-open"', html, url)
            self.assertNotIn('src="https://jds-search.de', html, url)
            banner = html[html.index('<section class="cookies"'):]
            for text in ('Nur notwendige', 'Alle akzeptieren', 'Auswahl speichern', 'href="/rechtliches/impressum"'):
                self.assertIn(text, banner, url)
            # Nichts darf vorausgewählt sein.
            self.assertNotIn(' checked', banner, url)


class SpeedTests(TestCase):
    def setUp(self):
        caches['pages'].clear()
        self.addCleanup(caches['pages'].clear)

    def test_small_images_exist(self):
        found = set()
        for url in all_urls():
            html = self.client.get(iri_to_uri(url)).content.decode()
            for value in re.findall(r' srcset="([^"]+)"', html):
                found |= {part.split()[0] for part in value.split(', ')}
        self.assertTrue(any('/img/640/' in x for x in found))
        for url in found:
            path, _, version = url.partition('?v=')
            self.assertTrue(finders.find(path.removeprefix('/static/')), url)
            self.assertEqual(len(version), 8, url)

    @override_settings(PAGE_CACHE_SECONDS=60)
    def test_pages_are_cached_until_the_team_changes_something(self):
        first = self.client.get('/')
        with self.assertNumQueries(0):
            second = self.client.get('/')
        self.assertEqual(first.content, second.content)
        self.assertEqual(second['X-Frame-Options'], 'DENY')
        self.client.force_login(get_user_model().objects.create_user('mia', password='x', is_staff=True))
        self.client.post('/mitarbeiter/homepage/einstellungen/hinweis/', {'notice_active': 'on', 'notice_text': 'Neu da'})
        self.assertContains(self.client.get('/'), 'Neu da')

    @override_settings(PAGE_CACHE_SECONDS=60)
    def test_personal_pages_are_never_cached(self):
        for url in ('/kontakt', '/mitarbeiter/login/', '/gibt-es-nicht', '/blog?seite=1'):
            self.client.get(url)
            self.assertIsNone(caches['pages'].get(url.partition('?')[0]), url)
        # Die Startseite der Team-Subdomain darf nicht als Homepage erscheinen und umgekehrt.
        self.client.get('/')
        self.assertEqual(self.client.get('/', HTTP_HOST='team.team-jojo-gaming.de').status_code, 302)
