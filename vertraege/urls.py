from django.contrib.auth import views as auth_views
from django.urls import path

from . import views
from .auth import StaffLoginForm

app_name = 'vertraege'

urlpatterns = [
    path('mitarbeiter/login/', auth_views.LoginView.as_view(
        template_name='vertraege/login.html', authentication_form=StaffLoginForm,
        redirect_authenticated_user=False), name='login'),
    path('mitarbeiter/logout/', auth_views.LogoutView.as_view(next_page='vertraege:login'), name='logout'),
    path('mitarbeiter/', views.contract_list, name='list'),
    path('mitarbeiter/team/', views.team, name='team'),
    path('mitarbeiter/team/<int:pk>/umschalten/', views.team_toggle, name='team_toggle'),
    path('mitarbeiter/vertraege/neu/', views.contract_edit, name='create'),
    path('mitarbeiter/vertraege/<int:pk>/', views.contract_detail, name='detail'),
    path('mitarbeiter/vertraege/<int:pk>/bearbeiten/', views.contract_edit, name='edit'),
    path('mitarbeiter/vertraege/<int:pk>/pdf/', views.contract_pdf, name='pdf'),
    path('mitarbeiter/vertraege/<int:pk>/<str:action>/', views.contract_action, name='action'),
    path('vertrag/<str:token>/', views.sign, name='sign'),
    path('vertrag/<str:token>/ablehnen/', views.decline, name='decline'),
    path('vertrag/<str:token>/pdf/', views.sign_pdf, name='sign_pdf'),
]
