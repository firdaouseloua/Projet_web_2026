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

    if request.method == "POST":
        register_form = RegisterForm(request.POST, auto_id="reg_%s")
        if register_form.is_valid():
            user = register_form.save()
            login(request, user)
            messages.success(request, "Created account, Hi !")
            return redirect("welcome")
    else:
        register_form = RegisterForm(auto_id="reg_%s")

    return render(request, "accounts/login.html", {
        "form": LoginForm(request),
        "register_form": register_form,
    })


@login_required
def welcome(request):
    return render(request, "accounts/welcome.html")

@login_required
def dashboard(request):
    return render(request, "accounts/dashboard.html")