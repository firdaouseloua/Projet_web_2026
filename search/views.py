from os import link

from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import render, get_object_or_404
from django.db.models import FloatField, Value, Q
from django.db.models.functions import Cast, Length, Replace

from .genbank_info import parse_genbank, sequence_stats, build_map
from plasmids.models import Plasmid
from .filters import search_plasmids, visible_plasmids
from .forms import PlasmidSearchForm
from .genbank_info import parse_genbank

RESULTS_PER_PAGE = 20
LINE_WIDTH = 60
SORT_FIELDS = {
    "name": "name",
    "type": "plasmid_type",
    "length": "seq_length",
    "gc": "gc_ratio",
}
COLUMNS = [("name", "Name", True),
           ("type", "Type", True),
           ("length", "Length", True),
           ("gc", "GC Content", True),
           ("sites", "Restriction Sites", False),
           ]
PIE_COLORS = {"A": "#fb6424", "C": "#7a8f1e", "G": "#037a58", "T": "#c0392b"}


def search(request):
    return render(request, "search/search.html", {"form": PlasmidSearchForm(user=request.user)})


def results(request):
    form = PlasmidSearchForm(request.GET, user=request.user)
    if not form.is_valid():
        return render(request, "search/search.html", {"form": form})

    sort = request.GET.get("sort", "name")
    direction = request.GET.get("dir", "asc")
    if sort not in SORT_FIELDS:
        sort = "name"
    if direction not in ("asc", "desc"):
        direction = "asc"

    queryset = search_plasmids(form.cleaned_data, request.user).annotate(**_annotations(sort))

    field = SORT_FIELDS[sort]
    order = [field if direction == "asc" else f"-{field}"]
    if sort != "name":
        order.append("name")
    order.append("pk")
    queryset = queryset.order_by(*order)

    paginator = Paginator(queryset, RESULTS_PER_PAGE)
    page = paginator.get_page(request.GET.get("page"))

    page.object_list = list(page.object_list)
    for p in page.object_list:
        p.length, p.gc, p.sites = sequence_stats(p.sequence)

    params = request.GET.copy()
    params.pop("page", None)

    headers = []
    for key, label, sortable in COLUMNS:
        header = {"label": label, "sortable": sortable, "arrow": ""}
        if sortable:
            link_params = request.GET.copy()
            link_params.pop("page", None)
            link_params["sort"] = key
            link_params["dir"] = "desc" if (sort == key and direction == "asc") else "asc"
            header["query"] = link_params.urlencode()
            if sort == key:
                header["active"] = True
                header["arrow"] = "▲" if direction == "asc" else "▼"
            else:
                header["active"] = False
                header["arrow"] = "⇅"
        headers.append(header)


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
    plasmid = get_object_or_404(visible_plasmids(request.user), pk=pk)
    visible = Q(is_public=True)
    if request.user.is_authenticated:
        visible |= Q(owner=request.user)
    collections = list(plasmid.entries.filter(visible).order_by("name"))
    sequence = (plasmid.sequence or "").upper()

    composition = {b: sequence.count(b) for b in "ACGT"}
    total = sum(composition.values())
    pie, cumulative = [], 0.0
    for base, n in composition.items():
        pct = 100 * n / total if total else 0
        pie.append({
            "base": base,
            "count": n,
            "color": PIE_COLORS[base],
            "pct_label": f"{pct:.1f}",
            "show": n > 0,
            "dash": f"{pct:.3f} {100 - pct:.3f}",
            "offset": f"{25 - cumulative:.3f}",
        })
        cumulative += pct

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
        "pie": pie,
        "seqmap": build_map(length, features, sites),
        "first_collection": collections[0] if collections else None,
        "other_collections": collections[1:],
    })

def plasmid_fasta(request, pk):
    plasmid = get_object_or_404(visible_plasmids(request.user), pk=pk)
    sequence = plasmid.sequence or ""
    body = "\n".join(sequence[i:i + LINE_WIDTH] for i in range(0, len(sequence), LINE_WIDTH))
    response = HttpResponse(f">{plasmid.name}\n{body}\n", content_type="text/plain")
    response["Content-Disposition"] = f'attachment; filename="{plasmid.name}.fasta"'
    return response

def _annotations(sort):
    if sort == "length":
        return {"seq_length": Length("sequence")}
    if sort == "gc":
        total = Length("sequence")
        without_gc = Length(Replace(Replace("sequence", Value("G"), Value("")), Value("C"), Value("")))
        return {"gc_ratio": Cast(total - without_gc, FloatField()) / Cast(total, FloatField())}
    return {}