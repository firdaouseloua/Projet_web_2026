from django.urls import path
from . import views

app_name = "campaigns"

urlpatterns = [
    # One page for now . We re trying to survive this step by step !
    path("", views.simulate_campaign, name="simulate"),
]
