from os import link

from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import render, get_object_or_404
from django.db.models import Min

from plasmids.models import Plasmid
from .filters import search_plasmids
from .forms import PlasmidSearchForm
from .genbank_info import parse_genbank

RESULTS_PER_PAGE = 20
LINE_WIDTH = 60
SORT_FIELDS = {
    "name": "name",
    "type": "plasmid_type",
    "collection": "first_collection",
}
COLUMNS = [("name", "Nom"), ("type", "Type"), ("collection", "Collection")]


def search(request):
    return render(request, "search/search.html", {"form": PlasmidSearchForm()})


def results(request):
    form = PlasmidSearchForm(request.GET or None)
    if not form.is_valid():
        return render(request, "search/search.html", {"form": form})

    sort = request.GET.get("sort", "name")
    direction = request.GET.get("dir", "asc")
    if sort not in SORT_FIELDS:
        sort = "name"
    if direction not in ("asc", "desc"):
        direction = "asc"

    queryset = search_plasmids(form.cleaned_data).annotate(
        first_collection=Min("entries__name")
    )
    field = SORT_FIELDS[sort]
    order = [field if direction == "asc" else f"-{field}"]
    if sort != "name":
        order.append("name")
    order.append("pk")
    queryset = queryset.order_by(*order)

    paginator = Paginator(queryset, RESULTS_PER_PAGE)
    page = paginator.get_page(request.GET.get("page"))

    params = request.GET.copy()
    params.pop("page", None)

    headers = []
    for key, label in COLUMNS:
        link_params = request.GET.copy()
        link_params.pop("page", None)
        link_params["sort"] = key
        link_params["dir"] = "desc" if (key == sort and direction == "asc") else "asc"
        arrow = ""
        if key == sort:
            label += " ▲" if direction == "asc" else " ▼"
        headers.append({"label": label, "query": link_params.urlencode(), "arrow": arrow})


    return render(request, "search/results.html", {
        "form": form,
        "page": page,
        "total": paginator.count,
        "querystring": params.urlencode(),
        "headers": headers,
        "sort": sort,
        "direction": direction,
    })

def plasmid_detail(request, pk):
    plasmid = get_object_or_404(Plasmid, pk=pk)
    sequence = (plasmid.sequence or "").upper()
    length = len(sequence)

    lines = [(i + 1, sequence[i:i + LINE_WIDTH]) for i in range(0, length, LINE_WIDTH)]
    gc = round(100 * (sequence.count("G") + sequence.count("C")) / length, 1) if length else None

    parsed = parse_genbank(plasmid.genbank) if plasmid.genbank else None
    general, features, sites = parsed if parsed else ({}, [], [])

    return render(request, "search/plasmid_detail.html", {
        "plasmid": plasmid,
        "length": length,
        "gc": gc,
        "lines": lines,
        "general": general,
        "features": features,
        "sites": sites,
        "composition": {b: sequence.count(b) for b in "ACGT"},
    })

def plasmid_fasta(request, pk):
    plasmid = get_object_or_404(Plasmid, pk=pk)
    sequence = plasmid.sequence or ""
    body = "\n".join(sequence[i:i + LINE_WIDTH] for i in range(0, len(sequence), LINE_WIDTH))
    response = HttpResponse(f">{plasmid.name}\n{body}\n", content_type="text/plain")
    response["Content-Disposition"] = f'attachment; filename="{plasmid.name}.fasta"'
    return response