from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from .forms import RegisterForm, LoginForm

def home(request):
    return render(request, "home.html")


def login_register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    form = LoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())
        return redirect("dashboard")

    return render(request, "accounts/login.html", {
        "form": form,
        "register_form": RegisterForm(auto_id="reg_%s"),
    })

def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Created account, Hi !")
        return redirect("welcome")
    return render(request, "accounts/register.html", {"form": form})


@login_required
def welcome(request):
    return render(request, "accounts/welcome.html")

@login_required
def dashboard(request):
    return render(request, "accounts/dashboard.html")