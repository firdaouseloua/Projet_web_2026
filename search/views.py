from django.core.paginator import Paginator
from django.shortcuts import render
from .filters import search_plasmids
from .forms import PlasmidSearchForm

RESULTS_PER_PAGE = 20


def search(request):
    return render(request, "search/search.html", {"form": PlasmidSearchForm()})


def results(request):
    form = PlasmidSearchForm(request.GET or None)
    if not form.is_valid():
        return render(request, "search/search.html", {"form": form})

    paginator = Paginator(search_plasmids(form.cleaned_data), RESULTS_PER_PAGE)
    page = paginator.get_page(request.GET.get("page"))

    params = request.GET.copy()
    params.pop("page", None)

    return render(request, "search/results.html", {
        "form": form,
        "page": page,
        "total": paginator.count,
        "querystring": params.urlencode(),
    })