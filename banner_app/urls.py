from django.urls import path
from . import views

urlpatterns = [
    path('intern/', views.home_view, name='home'),
    path('banner/', views.banner_view, name='banner'),
]