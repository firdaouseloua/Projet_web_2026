from django.urls import path
from . import views

app_name = "search"

urlpatterns = [
    path("", views.search, name="search"),
    path("results/", views.results, name="results"),
    path("plasmid/<int:pk>/", views.plasmid_detail, name="plasmid_detail"),
    path("plasmid/<int:pk>/fasta/", views.plasmid_fasta, name="plasmid_fasta"),
]