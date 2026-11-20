from django.urls import path
from . import views

app_name = "campaigns"

# All our campaign pages in one place
# Organization? In this economy? We're trying hihihi 
urlpatterns = [
    path("", views.simulate_campaign, name="simulate"),

    path("result/", views.campaign_result, name="result"),

    path(
        "download/",
        views.download_results,
        name="download_results",
    ),

    path(
        "download/plasmid/<str:filename>/",
        views.download_plasmid,
        name="download_plasmid",
    ),
]
