from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import render, get_object_or_404

from plasmids.models import Plasmid
from .filters import search_plasmids
from .forms import PlasmidSearchForm
from .genbank_info import parse_genbank

RESULTS_PER_PAGE = 20
LINE_WIDTH = 60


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