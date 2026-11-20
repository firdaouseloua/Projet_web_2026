from django.urls import path
from . import views

app_name = "search"

urlpatterns = [
    path("", views.search, name="search"),
    path("results/", views.results, name="results"),
    # FUTURE : path("plasmid/<int:pk>/", views.plasmid_detail, name="plasmid_detail")
]