"""Die Adressen sind dieselben wie auf der alten Homepage, damit alle Links weiter funktionieren."""
from django.urls import path
from django.views.generic import RedirectView

from . import content, views
from .contact import apply, contact

PAGES = [
    ('/', views.home, {}),
    ('/projekte', views.projects, {}),
    *[(cat['path'], views.projects, {'category': cat}) for cat in content.CATEGORIES],
    ('/projekte/ets-2/ets2-speed-truckers/regelwerk', views.text, {
        'key': 'regelwerk', 'description': 'Die Regeln für unsere LKW-Rennen.'}),
    (content.APPLY, apply, {}),
    ('/projekte/sonstiges/jojo-gaming-talk', views.text, {
        'key': 'podcast', 'description': 'Der Podcast mit Joel & Ayuki.'}),
    ('/blog', views.blog, {}),
    ('/streamer', views.streamer, {}),
    ('/haeufige-fragen', views.faq, {}),
    ('/unsere-partner', views.partner, {}),
    ('/modlisten/ls25', views.modlist, {'key': 'ls25'}),
    ('/modlisten/ls22', views.modlist, {'key': 'ls22'}),
    ('/farming-simulator/ls25-kaufen', views.shop, {}),
    ('/kontakt', contact, {}),
    ('/rechtliches/impressum', views.text, {
        'key': 'impressum', 'description': 'Impressum des Jojo Gaming Teams.'}),
    ('/rechtliches/datenschutz', views.text, {
        'key': 'datenschutz', 'description': 'Datenschutzerklärung von Jojo Gaming.'}),
    ('/soon', views.simple, {
        'template': 'soon', 'title': 'Coming soon', 'description': 'Hier entsteht etwas Großes.'}),
]
FIXED = [page[0] for page in PAGES if page[0] != '/soon']

urlpatterns = [
    *[path(url[1:], view, kwargs) for url, view, kwargs in PAGES],
    # Schreibweise mit Schrägstrich am Ende ebenfalls annehmen.
    *[path(url[1:] + '/', RedirectView.as_view(url=url, permanent=True)) for url, _, _ in PAGES if url != '/'],
    path('projekte/<path:rest>', views.project),
    path('blog/artikel/<path:rest>', views.article),
    path('startseite', RedirectView.as_view(url='/', permanent=True)),
    path('startseite/', RedirectView.as_view(url='/', permanent=True)),
    path('sitemap.xml', views.sitemap),
    path('robots.txt', views.robots),
    path('llms.txt', views.llms),
]
