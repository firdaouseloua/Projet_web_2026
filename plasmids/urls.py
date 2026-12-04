from django.urls import path
from . import views

app_name = "plasmids"

urlpatterns = [
    path("", views.collection_list, name="collection_list"),
    path("<int:pk>/", views.collection_detail, name="collection_detail"),
    path("templates/", views.template_list, name="template_list"),
    path("templates/<int:pk>/download/", views.template_dw, name="template_download"),
    path("collection/<int:pk>/download/", views.collection_dw, name="correspondance_table_download")
]
