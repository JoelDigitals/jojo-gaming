"""Adressen auf team.team-jojo-gaming.de: Teambereich, Banner, Mitarbeiter und Verträge."""
from django.contrib import admin
from django.urls import include, path

from banner_app import views

urlpatterns = [
    path('', views.home_view),
    path('admin/', admin.site.urls),
    path('', include('banner_app.urls')),
    path('', include('vertraege.urls')),
    path('', include('homepage.cms_urls')),
]
