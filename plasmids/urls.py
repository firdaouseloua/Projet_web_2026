from django.urls import path
from . import views

app_name = "plasmids"

urlpatterns = [
    path("", views.collection_list, name="collection_list"),
    path("<int:pk>/", views.collection_detail, name="collection_detail"),
]
