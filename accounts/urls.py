from django.contrib.auth import views as auth_views
from django.urls import path

from . import views
from .forms import LoginForm

urlpatterns = [
    path("", views.home, name="home"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("my-creations/", views.my_creations, name="my_creations"),
    path("welcome/", views.welcome, name="welcome"),
    path("register/", views.register, name="register"),
    path("login/", views.login_register, name="login"),    
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
]