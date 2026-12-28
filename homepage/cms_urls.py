"""Verwaltung der Homepage und hochgeladene Bilder. Auf jeder Domain erreichbar."""
from django.urls import path, re_path

from . import cms, views

app_name = 'cms'
INBOX = 'mitarbeiter/homepage/(?P<key>nachrichten|bewerbungen)/'

urlpatterns = [
    path('mitarbeiter/homepage/', cms.start, name='start'),
    re_path(rf'^{INBOX}$', cms.inbox, name='inbox'),
    re_path(rf'^{INBOX}(?P<pk>\d+)/erledigt/$', cms.inbox_done, name='inbox_done'),
    re_path(rf'^{INBOX}(?P<pk>\d+)/loeschen/$', cms.inbox_delete, name='inbox_delete'),
    path('mitarbeiter/homepage/bild/', cms.upload, name='upload'),
    path('mitarbeiter/homepage/einstellungen/<slug:group>/', cms.site_settings, name='settings'),
    path('mitarbeiter/homepage/<slug:section>/', cms.item_list, name='list'),
    path('mitarbeiter/homepage/<slug:section>/neu/', cms.item_edit, name='create'),
    path('mitarbeiter/homepage/<slug:section>/<int:pk>/', cms.item_edit, name='edit'),
    path('mitarbeiter/homepage/<slug:section>/<int:pk>/vorschau/', cms.preview, name='preview'),
    path('mitarbeiter/homepage/<slug:section>/<int:pk>/loeschen/', cms.delete, name='delete'),
    path('mitarbeiter/homepage/<slug:section>/<int:pk>/<slug:direction>/', cms.move, name='move'),
    re_path(r'^medien/(?P<sha>[0-9a-f]{64})\.webp$', views.medium, name='medium'),
]
