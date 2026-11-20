from django.shortcuts import render, get_object_or_404
from .models import Collection


def collection_list(request):
    # Retrieve public collections from the database
    collections = Collection.objects.filter(is_public=True)

    return render(
        request,
        "plasmids/collection_list.html",
        {"collections": collections},
    )


def collection_detail(request, pk):
    # Retrieve the selected public collection
    collection = get_object_or_404(
        Collection.objects.prefetch_related("plasmids"),
        pk=pk,
        is_public=True,
    )

    return render(
        request,
        "plasmids/collection_detail.html",
        {
            "collection": collection,
            "plasmids": collection.plasmids.all(),
        },
    )