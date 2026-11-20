from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

Utilisateur = get_user_model()


class RegisterForm(UserCreationForm):
    class Meta:
        model = Utilisateur
        fields = ("email", "first_name", "last_name")


class LoginForm(AuthenticationForm):
    username = forms.EmailField(label="Email", widget=forms.EmailInput(attrs={"autofocus": True}))