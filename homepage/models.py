from django.db import models
from django.utils import timezone

from . import content
from .richtext import slugify

LINES_HELP = 'Ein Eintrag pro Zeile.'
SOCIAL = [('youtube', 'YouTube'), ('twitch', 'Twitch'), ('instagram', 'Instagram'), ('tiktok', 'TikTok'),
          ('discord', 'Discord'), ('whatsapp', 'WhatsApp')]


def lines(text):
    return [line.strip() for line in text.splitlines() if line.strip()]


def pairs(text):
    """Zeilen der Form „Text | Wert“ als Paare."""
    return [tuple(part.strip() for part in line.partition('|')[::2]) for line in lines(text)]


def image_field(label='Bild', **kwargs):
    # Name eines mitgelieferten Bildes oder Adresse eines hochgeladenen (/medien/…).
    return models.CharField(label, max_length=100, blank=True, **kwargs)


def video_field():
    return models.CharField('YouTube-Video', max_length=200, blank=True,
                            help_text='Link zum Video. Leer lassen, wenn es keins gibt.')


class Medium(models.Model):
    """Hochgeladenes Bild. Liegt in der Datenbank, weil Render Dateien bei jedem Deploy löscht."""
    name = models.CharField(max_length=200)
    sha = models.CharField(max_length=64, unique=True)
    data = models.BinaryField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    @property
    def url(self):
        return f'/medien/{self.sha}.webp'


class ArticleQuerySet(models.QuerySet):
    def public(self):
        return self.filter(published=True, date__lte=timezone.localdate())


class Article(models.Model):
    title = models.CharField('Titel', max_length=200)
    path = models.CharField(max_length=250, unique=True, editable=False)
    date = models.DateField('Datum', default=timezone.localdate,
                            help_text='Liegt das Datum in der Zukunft, erscheint der Artikel erst dann.')
    short = models.TextField('Kurzbeschreibung', max_length=400, help_text='Steht in der Übersicht und bei Google.')
    body_html = models.TextField('Text')
    image = image_field()
    video = video_field()
    video_title = models.CharField('Titel des Videos', max_length=150, blank=True)
    apply = models.BooleanField('Button „Jetzt bewerben“ anzeigen', default=False)
    ad = models.BooleanField('Als Werbung kennzeichnen', default=False)
    published = models.BooleanField('Veröffentlicht', default=False, help_text='Ohne Haken bleibt es ein Entwurf.')
    updated_at = models.DateTimeField(auto_now=True)

    objects = ArticleQuerySet.as_manager()

    class Meta:
        ordering = ['-date', '-pk']

    def __str__(self):
        return self.title

    @property
    def url(self):
        return self.path

    @property
    def state(self):
        if not self.published:
            return 'Entwurf'
        return 'Geplant' if self.date > timezone.localdate() else 'Online'

    def save(self, *args, **kwargs):
        # Die Adresse bleibt nach dem ersten Speichern gleich, damit geteilte Links weiter gehen.
        if not self.path:
            self.path = free_path(Article, f'/blog/artikel/{self.date.year}/{slugify(self.title) or "artikel"}')
        super().save(*args, **kwargs)


def free_path(model, base):
    path, number = base, 2
    while model.objects.filter(path=path).exists():
        path, number = f'{base}-{number}', number + 1
    return path


class Entry(models.Model):
    """Gemeinsame Felder für alles, was man sortieren und ausblenden kann."""
    position = models.PositiveIntegerField(default=0, editable=False)
    visible = models.BooleanField('Sichtbar', default=True)

    class Meta:
        abstract = True
        ordering = ['position', 'pk']

    @property
    def state(self):
        return 'Sichtbar' if self.visible else 'Ausgeblendet'


class Event(Entry):
    title = models.CharField('Titel', max_length=120)
    text = models.TextField('Text', max_length=600)
    points = models.TextField('Liste', blank=True, help_text=LINES_HELP)
    image = image_field()
    url = models.CharField('Link', max_length=300)
    button = models.CharField('Text auf dem Button', max_length=40, default='Mehr erfahren')
    url2 = models.CharField('Zweiter Link', max_length=300, blank=True)
    button2 = models.CharField('Text des zweiten Links', max_length=40, blank=True)

    def __str__(self):
        return self.title

    @property
    def point_list(self):
        return lines(self.points)


class Project(Entry):
    LIVE, SOON, DONE = 'Läuft', 'In Planung', 'Beendet'

    title = models.CharField('Titel', max_length=120)
    path = models.CharField(max_length=250, unique=True, null=True, editable=False)
    category = models.CharField('Bereich', max_length=40, choices=[(c['key'], c['title']) for c in content.CATEGORIES])
    status = models.CharField('Status', max_length=20, blank=True, choices=[(x, x) for x in (LIVE, SOON, DONE)])
    short = models.CharField('Kurzbeschreibung', max_length=200)
    body_html = models.TextField('Text', blank=True)
    image = image_field()
    contain = models.BooleanField('Bild ganz zeigen (für Logos)', default=False)
    links = models.TextField('Buttons', blank=True, help_text='Pro Zeile: Text | Adresse, '
                             'zum Beispiel: Zur Playlist | https://www.youtube.com/…')
    video = video_field()
    video_title = models.CharField('Titel des Videos', max_length=150, blank=True)
    target = models.CharField('Andere Seite öffnen', max_length=300, blank=True,
                              help_text='Nur ausfüllen, wenn das Projekt keine eigene Seite haben soll, z. B. /soon')
    on_home = models.BooleanField('Auf der Startseite zeigen', default=False)

    def __str__(self):
        return self.title

    @property
    def url(self):
        return self.target or self.path

    @property
    def link_list(self):
        return pairs(self.links)

    def save(self, *args, **kwargs):
        if not self.path:
            self.path = free_path(Project, f'/projekte/{self.category}/{slugify(self.title) or "projekt"}')
        super().save(*args, **kwargs)


class Streamer(Entry):
    name = models.CharField('Name', max_length=80)
    role = models.CharField('Rolle', max_length=80, default='Streamer')
    focus = models.CharField('Schwerpunkt', max_length=80, blank=True)
    image = image_field('Logo')
    youtube = models.URLField('YouTube', blank=True)
    twitch = models.URLField('Twitch', blank=True)
    instagram = models.URLField('Instagram', blank=True)
    tiktok = models.URLField('TikTok', blank=True)
    discord = models.URLField('Discord', blank=True)
    whatsapp = models.URLField('WhatsApp', blank=True)
    web = models.URLField('Eigene Homepage', blank=True)

    def __str__(self):
        return self.name

    @property
    def social(self):
        return [(key, label, getattr(self, key)) for key, label in [*SOCIAL, ('web', 'Homepage')] if getattr(self, key)]


class Partner(Entry):
    name = models.CharField('Name', max_length=80)
    short = models.CharField('Kurzbeschreibung', max_length=150)
    text = models.TextField('Text')
    image = image_field()
    url = models.URLField('Link', max_length=300, help_text='Bei https://joel-digitals.de/ wird automatisch der '
                          'Affiliate-Link aus den Einstellungen benutzt.')
    button = models.CharField('Text auf dem Button', max_length=40, default='Zum Partner')

    def __str__(self):
        return self.name


class Link(Entry):
    AREAS = [('ls25', 'Modlisten LS25'), ('ls22', 'Modlisten LS22'), ('shop', 'LS25 kaufen')]
    area = models.CharField('Seite', max_length=10, choices=AREAS)
    group = models.CharField('Überschrift', max_length=80, help_text='Einträge mit gleicher Überschrift stehen zusammen.')
    title = models.CharField('Titel', max_length=120)
    info = models.CharField('Zusatz', max_length=80, blank=True, help_text='Zum Beispiel „PC & Mac“ oder „Modliste öffnen“.')
    image = image_field(help_text='Nur bei Modlisten sichtbar.')
    url = models.URLField('Link', max_length=500)

    def __str__(self):
        return self.title


class Faq(Entry):
    question = models.CharField('Frage', max_length=150)
    body_html = models.TextField('Antwort', help_text='Am besten mit einem kurzen Satz anfangen, der die Frage direkt '
                                                      'beantwortet.')

    def __str__(self):
        return self.question

    @property
    def anchor(self):
        return slugify(self.question)


class TextPage(models.Model):
    key = models.SlugField(unique=True, editable=False)
    title = models.CharField('Titel', max_length=120)
    body_html = models.TextField('Text')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['pk']

    def __str__(self):
        return self.title


class Submission(models.Model):
    """Was Besucher über ein Formular schicken."""
    created_at = models.DateTimeField(auto_now_add=True)
    done = models.BooleanField(default=False)

    class Meta:
        abstract = True
        ordering = ['done', '-created_at', '-pk']


class Message(Submission):
    name = models.CharField('Dein Name', max_length=80)
    email = models.EmailField('Deine E-Mail-Adresse')
    subject = models.CharField('Betreff', max_length=120)
    text = models.TextField('Nachricht', max_length=5000)

    @property
    def reply_subject(self):
        return f'Re: {self.subject}'


class Application(Submission):
    name = models.CharField('Vorname und Name', max_length=120)
    birthday = models.DateField('Geburtstag (mindestens 18 Jahre)')
    discord = models.CharField('Discord-Name', max_length=80)
    roles = models.TextField(blank=True)
    voice = models.BooleanField()


class SiteSettings(models.Model):
    hero_title = models.CharField('Überschrift', max_length=80)
    hero_text = models.TextField('Text darunter', max_length=300)
    hero_image = image_field('Großes Bild')
    seo_title = models.CharField('Titel für Google', max_length=70,
                                 default='Jojo Gaming: LS25, ETS2 und The Bus auf YouTube & Twitch')
    description = models.CharField('Beschreibung für Google', max_length=200)
    trailer = video_field()
    trailer_title = models.CharField('Titel des Trailers', max_length=100, blank=True)

    notice_active = models.BooleanField('Hinweisleiste anzeigen', default=False)
    notice_text = models.CharField('Text', max_length=140, blank=True, help_text='Zum Beispiel „Heute 20 Uhr live“.')
    notice_url = models.CharField('Link', max_length=300, blank=True)

    show_events = models.BooleanField('Kommende Events', default=True)
    show_projects = models.BooleanField('Projekte', default=True)
    show_streamers = models.BooleanField('Streamer', default=True)
    show_joel = models.BooleanField('Werbeblock Joel Digitals', default=True)
    show_podcast = models.BooleanField('Podcast', default=True)
    show_trailer = models.BooleanField('Trailer', default=True)
    show_blog = models.BooleanField('Blog', default=True)
    show_partners = models.BooleanField('Partner', default=True)

    youtube = models.URLField('YouTube', blank=True)
    twitch = models.URLField('Twitch', blank=True)
    instagram = models.URLField('Instagram', blank=True)
    tiktok = models.URLField('TikTok', blank=True)
    discord = models.URLField('Discord', blank=True)
    whatsapp = models.URLField('WhatsApp', blank=True)
    podcast = models.URLField('Podcast', blank=True)
    email = models.EmailField('E-Mail-Adresse')
    contact_active = models.BooleanField('Kontaktformular anzeigen', default=True)

    apply_open = models.BooleanField('Bewerbung ist offen', default=True,
                                     help_text='Ohne Haken steht auf der Seite, dass gerade niemand gesucht wird, und die Buttons „Jetzt bewerben“ in Artikeln '
                                               'verschwinden.')
    apply_text = models.TextField('Einleitung', max_length=400)
    apply_roles = models.TextField('Gesuchte Rollen', blank=True, help_text='Pro Zeile: Rolle | Beschreibung')
    apply_requirements = models.TextField('Voraussetzungen', blank=True, help_text=LINES_HELP)

    joel_url = models.URLField('Affiliate-Link', max_length=500, default='https://joel-digitals.de/shop/?ref=JojoGaming',
                               help_text='Gilt auf der ganzen Homepage, auch in Artikeln und bei den Partnern.')
    joel_line = models.BooleanField('Schmale Werbezeile auf den Unterseiten', default=True)
    joel_title = models.CharField('Überschrift', max_length=100)
    joel_text = models.TextField('Text', max_length=500)
    joel_points = models.TextField('Leistungen', blank=True, help_text=LINES_HELP)

    @classmethod
    def load(cls):
        return cls.objects.filter(pk=1).first() or cls(pk=1, hero_title='Erlebe Simulationen hautnah')

    @property
    def social(self):
        return [(key, label, getattr(self, key)) for key, label in SOCIAL if getattr(self, key)]

    @property
    def roles(self):
        return pairs(self.apply_roles)

    @property
    def requirements(self):
        return lines(self.apply_requirements)

    @property
    def joel_list(self):
        return lines(self.joel_points)
