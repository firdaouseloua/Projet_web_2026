from django.shortcuts import render, get_object_or_404
from .models import Collection, CampaignTemplate, Plasmid, CollectionPlasmid
from django.contrib import messages
from django.db.models.functions import Length
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.urls import reverse
from django.http import FileResponse, Http404, HttpResponse
import zipfile
from django.shortcuts import get_object_or_404, render, redirect
from django.db import transaction
from django.db.models import Count, Q
from search.genbank_info import sequence_stats
import os
import csv
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Border, Font, PatternFill, Side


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
    """    Retrieve all the templates to display, allow a detail search looking at the template
    information whether it is in its description, name or whatever
    pagination is built in to not overwork the display
    """
    collection = Collection.objects.filter(is_visible(request.user))
    req = request.GET.get("q", "").strip()
    if req:
        terms = [term.strip() for term in req.split(";") if term.strip()]
        for term in terms:
            collection = collection.filter(Q(name__icontains=term) | 
                                           Q(description__icontains=term) | 
                                           Q(entries__plasmid__name__icontains=term) | 
                                           Q(entries__plasmid__identifier__icontains=term))
        collection = (collection.annotate(n_plasmid=Count("entries", distinct=True)).order_by("name"))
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
    """
    Retrieve collection information to display in its own page
    """
    collection = get_object_or_404(Collection.objects.filter(is_visible(request.user)), pk=pk)
    entries = collection.entries.select_related("plasmid").defer("plasmid__sequence", "plasmid__genbank").order_by("plasmid__identifier")
    page = Paginator(entries, 50).get_page(request.GET.get("page"))
    return render(request,
                  "plasmids/collection_detail.html",
                  {"collection": collection,
                   "page": page})

@login_required
def collection_archive_dw(request, pk):
    """
    Retrieve all the plasmid of a collection and create its archive to download
    """
    collection = get_object_or_404(Collection.objects.filter(is_visible(request.user)), pk=pk)
    entries = collection.entries.select_related("plasmid").only("filename", "plasmid__identifier", "plasmid__genbank")
    buffer = BytesIO()
    used_names = set()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for entry in entries.iterator():
            if not entry.plasmid.genbank:
                continue

            filename = os.path.basename((entry.filename or entry.plasmid.identifier).strip())
            if not filename.lower().endswith((".gb", ".gbk")):
                filename = f"{filename}.gb"
            zip_file = filename
            stem, ext = os.path.splitext(filename)
            n = 2
            while zip_file in used_names:
                zip_file = f"{stem}_{n}{ext}"
                n += 1
            used_names.add(zip_file)
            archive.writestr(zip_file, entry.plasmid.genbank)
    response = HttpResponse(buffer.getvalue(), content_type="application/zip")
    response["Content-Disposition"] = f'attachment; filename="{collection.name}.zip"'
    return response

def template_list(request):
    """
    similarly to plasmids collection but for template
    """
    template = CampaignTemplate.objects.filter(is_visible(request.user))
    req = request.GET.get("q", "").strip().lower()
    if req:
        terms = [term.strip() for term in req.split(";") if term.strip()]
        for term in terms:
            parts_length = [t.pk for t in template if term in (f"{len(t.parts)} part", f"{len(t.parts)} parts")]
            template = template.filter(Q(pk__in=parts_length) |
                                       Q(name__icontains=term) | 
                                       Q(template_name__icontains=term) | 
                                       Q(restriction_enzyme__icontains=term) | 
                                       Q(separator__icontains=term) | 
                                       Q(parts__icontains=term) | 
                                       Q(output_plasmid_id__icontains=term))
        template = template.order_by("name")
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
    """
    Allow the download of the template given that the user is logged in"""
    template = get_object_or_404(CampaignTemplate.objects.filter(is_visible(request.user)), pk=pk)
    if not template.file:
        raise Http404
    extension = os.path.splitext(template.file.name.rsplit("/", 1)[-1])[1]
    return FileResponse(template.file.open("rb"), 
                        as_attachment=True, 
                        filename=template.name+extension)

@login_required
def collection_dw(request, pk):
    """
    Allow the download of the correspondance table of a given plasmid collection
    """
    collection = get_object_or_404(Collection.objects.filter(is_visible(request.user)), pk=pk)
    csv_file = HttpResponse(headers={"Content-disposition": f'attachment; filename="{collection.name}.csv"'})
    writer = csv.writer(csv_file, delimiter=";")
    writer.writerow(["pID", "Name"])
    writer.writerows(collection.entries.values_list("plasmid__identifier", "plasmid__name").iterator())
    return csv_file

def get_all_plasmids(user):
    """
    Retrieve every findable plasmids to the current user
    """
    plasmids = CollectionPlasmid.objects.filter(Q(collection__is_public=True) | Q(collection__owner=user))
    return Plasmid.objects.filter(pk__in=plasmids.values("plasmid_id"))

@login_required
def collection_create(request):
    """
    Allow the creation of new private collection of plasmids
    """
    available = get_all_plasmids(request.user)
    if request.method == "POST":
        name = request.POST.get("name", "").strip()[:255]
        description = request.POST.get("description", "").strip()
        wanted = {int(values) for values in request.POST.getlist("plasmids") if values.isascii() and values.isdigit()}
        chosen_plasmid = list(available.filter(pk__in=wanted).values_list("pk", "identifier"))
        if not name or not chosen_plasmid:
            messages.error(request, "Give your collection a name and select at least one plasmid.")
            return redirect("plasmids:collection_create")
        dup_name = name
        n = 2

        while Collection.objects.filter(owner=request.user, name=dup_name).exists():
            dup_name = f"{name[:240]} ({n})"
            n += 1

        with transaction.atomic():
            collection = Collection.objects.create(name=dup_name, description=description, is_public=False, owner=request.user)
            CollectionPlasmid.objects.bulk_create(CollectionPlasmid(collection_id=collection.pk, plasmid_id=pk, filename=f"{ident}.gb") for pk, ident in chosen_plasmid)

        messages.success(request, f"Private Collection '{dup_name}' created with {len(chosen_plasmid)} plasmids.")
        return redirect("plasmids:collection_detail", pk=collection.pk)

    request_column = available.only("identifier", "name", "plasmid_type", "sequence").order_by("identifier")
    req = request.GET.get("q", "").strip()
    terms = [t.strip() for t in req.split(";") if t.strip()]
    if terms:
        condition = Q()
        for term in terms:
            condition |= Q(identifier__icontains=term) | Q(name__icontains=term) | Q(plasmid_type__icontains=term)
        request_column = request_column.filter(condition)

    page = Paginator(request_column, 50).get_page(request.GET.get("page"))
    for plasmid in page:
        plasmid.seq_length = sequence_stats(plasmid.sequence)[0]

    return render(request, "plasmids/collection_create.html", {"page": page, "q": req})

@login_required
def template_create(request):
    """
    Create a hardcoded template exactly matching Insillyclo template format
    """
    if request.method == "POST":
        enzyme = request.POST.get("restriction_enzyme", "").strip()
        name = request.POST.get("name", "").strip()[:255]
        output_sep = request.POST.get("output_separator", "").strip() or ";"

        part_names = request.POST.getlist("part_name")
        part_types = request.POST.getlist("part_types")
        part_opt = request.POST.getlist("is_optional")
        part_in_out = request.POST.getlist("in_output_name")
        part_seps = request.POST.getlist("part_separator")

        errors = []
        if not enzyme:
            errors.append("Restriction enzyme is required.")
        if not name:
            errors.append("Template name is required.")
        if not part_names:
            errors.append("You must define at least 1 part.")

        parts = []
        seen_names = set()
        for i, raw_name in enumerate(part_names):
            p_name = raw_name.strip()
            p_type = part_types[i].strip() if i < len(part_types) else ""
            opt_raw = part_opt[i].strip() if i < len(part_opt) else "False"
            in_out_raw = part_in_out[i].strip() if i < len(part_in_out) else "True"
            p_sep = part_seps[i].strip() if i < len(part_seps) else ""

            if not p_name:
                errors.append(f"Part {i + 1}: Part name is missing.")
            elif p_name.lower() in seen_names:
                errors.append(f"Part {i + 1}: Duplicate part name '{p_name}'.")
            else:
                seen_names.add(p_name.lower())

            if not p_type:
                errors.append(f"Part {i + 1} ({p_name or 'unnamed'}): Part types is missing.")

            parts.append((p_name, p_type, opt_raw, in_out_raw, p_sep))

        if errors:
            return render(request, "plasmids/template_create.html", {"errors": errors}, status=400)

        dup_name, n = name, 2
        while CampaignTemplate.objects.filter(owner=request.user, name=dup_name).exists():
            dup_name = f"{name[:240]} ({n})"
            n += 1

        # Build .xlsx workbook
        wb = Workbook()
        ws = wb.active
        blue = PatternFill("solid", fgColor="BCE4F7")
        green = PatternFill("solid", fgColor="C6EBC5")
        bold = Font(bold=True)
        divider = Border(right=Side(style="medium", color="000000"))

        ws["A1"] = "Assembly settings"
        ws["A1"].font = bold
        ws["A1"].fill = blue

        for row, (label, val) in enumerate([
            ("Restriction enzyme", enzyme),
            ("Name", dup_name),
            ("Output separator", output_sep),
        ], start=2):
            c_label = ws.cell(row=row, column=1, value=label)
            c_label.font = bold
            c_label.fill = blue
            c_val = ws.cell(row=row, column=2, value=val)
            c_val.fill = green

        ws["A9"] = "Assembly composition"
        ws["A9"].font = bold
        ws["A9"].fill = blue
        for r in (11, 12, 13):
            ws.cell(row=r, column=1).fill = blue

        labels = [
            "Part name ->",
            "Part types ->",
            "Is optional part ->",
            "Part name should be in output name ->",
            "Part separator ->",
        ]
        for row, label in enumerate(labels, start=9):
            cell = ws.cell(row=row, column=2, value=label)
            cell.font = bold
            cell.fill = blue

        for idx, values in enumerate(parts, start=3):
            for row, val in enumerate(values, start=9):
                cell = ws.cell(row=row, column=idx, value=val)
                cell.fill = green
            ws.cell(row=14, column=idx).fill = blue

        ws["A14"] = "Output plasmid id ↓"
        ws["A14"].font = bold
        ws["A14"].fill = blue
        ws["B14"] = "OutputType (optional) ↓"
        ws["B14"].font = bold
        ws["B14"].fill = blue

        for r in range(14, 45):
            ws.cell(row=r, column=1).border = divider

        ws.column_dimensions["A"].width = 24
        ws.column_dimensions["B"].width = 38

        buffer = BytesIO()
        wb.save(buffer)

        xlsx_file = ContentFile(buffer.getvalue(), name=f"{dup_name}.xlsx")
        xlsx_file._reading = False  

        try:
            tpl = CampaignTemplate.objects.create(
                name=dup_name,
                owner=request.user,
                is_public=False,
                file=xlsx_file)
        except ValidationError as e:
            return render(request, "plasmids/template_create.html", {"errors": e.messages}, status=400)

        messages.success(request, f"Private template '{dup_name}' created.")
        return redirect(f"{reverse('plasmids:template_list')}?download={tpl.pk}")

    return render(request, "plasmids/template_create.html")