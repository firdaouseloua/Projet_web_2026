from django.shortcuts import render, get_object_or_404
from .models import Collection, CampaignTemplate, Plasmid

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator

from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, render

from django.db.models import Count, Q
import os
import csv

# def collection_list(request):
#     """
#     Retrieve public collections from the database
#     """
#     collections = Collection.objects.filter(is_public=True)

#     return render(
#         request,
#         "plasmids/collection_list.html",
#         {"collections": collections},
#     )

def collection_list(request):
    collection = Collection.objects.filter(is_visible(request.user)).annotate(n_plasmid=Count("entries")).order_by("name")
    req = request.GET.get("q", "").strip()
    if req:
        collection = collection.filter(name__icontains=req)
    page = Paginator(collection, 50).get_page(request.GET.get("page"))

    return render(request, "plasmids/collection_list.html", {"page": page, "q": req})

# def collection_detail(request, pk):
#     """
#     Retrieve the selected public collection
#     """ 
#     collection = get_object_or_404(
#         Collection.objects.prefetch_related("plasmids"),
#         pk=pk,
#         is_public=True,
#     )

#     return render(
#         request,
#         "plasmids/collection_detail.html",
#         {
#             "collection": collection,
#             "plasmids": collection.plasmids.all(),
#         },
#     )

def collection_detail(request, pk):
    collection = get_object_or_404(Collection.objects.filter(is_visible(request.user)), pk=pk)
    entries = collection.entries.select_related("plasmid").defer("plasmid__sequence", "plasmid__genbank").order_by("plasmid__identifier")
    page = Paginator(entries, 50).get_page(request.GET.get("page"))
    return render(request,
                  "plasmids/collection_detail.html",
                  {"collection": collection,
                   "page": page})

def template_list(request):
    template = CampaignTemplate.objects.filter(is_visible(request.user)).order_by("name")
    req = request.GET.get("q", "").strip()
    if req:
        template = template.filter(name__icontains=req)
    page = Paginator(template, 50).get_page(request.GET.get("page"))
    return render(request, "plasmids/template_list.html", {"page":page, "q":req})

def is_visible(user):
    """
    check visibility related to an user
    """
    condition = Q(is_public=True)
    if user.is_authenticated:
        condition |= Q(owner=user)
    return condition

@login_required
def template_dw(request, pk):
    template = get_object_or_404(CampaignTemplate.objects.filter(is_visible(request.user)), pk=pk)
    if not template.file:
        raise Http404
    extension = os.path.splitext(template.file.name.rsplit("/", 1)[-1])[1]
    return FileResponse(template.file.open("rb"), 
                        as_attachment=True, 
                        filename=template.name+extension)

@login_required
def collection_dw(request, pk):
    collection = get_object_or_404(Collection.objects.filter(is_visible(request.user)), pk=pk)
    csv_file = HttpResponse(headers={"Content-disposition": f'attachment; filename="{collection.name}.csv"'})
    writer = csv.writer(csv_file, delimiter=";")
    writer.writerow(["pID", "Name"])
    writer.writerows(collection.entries.values_list("plasmid__identifier", "plasmid__name").iterator())
    return csv_file