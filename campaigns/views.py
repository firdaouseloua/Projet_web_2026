import io
import re
import secrets
import zipfile
import logging

from django.core.cache import cache
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.utils.http import content_disposition_header
from .collection_utils import collection_to_zip
from django.views.decorators.cache import never_cache

from .forms import CampaignForm
from .runner import run_campaign

logger = logging.getLogger(__name__)
RESULT_LIFETIME = 15 * 60  # 15 minutes, then the results disappear :)


def get_campaign_results(request):
    # The session tells us which simulation belongs to this user
    # We don't want people downloading each other's plasmids hihihi
    token = request.session.get("campaign_result_token")

    if not token:
        raise Http404("No simulation results found.")

    results = cache.get(f"campaign:{token}")

    if results is None:
        raise Http404("Results expired. Please run the simulation again.")

    return results


def simulate_campaign(request):
    if request.method == "POST":
        form = CampaignForm(request.POST, request.FILES, user=request.user)

        if form.is_valid():
            try:
                optional_parameters = {}

                dilution_parameters = form.get_dilution_parameters()

                if dilution_parameters:
                    optional_parameters["dilution_parameters"] = (
                        dilution_parameters
                    )

                concentration_file = form.cleaned_data.get(
                    "concentration_file"
                )

                if concentration_file is not None:
                    optional_parameters["concentration_file"] = (
                        concentration_file
                    )

                for field in (
                    "restriction_enzyme",
                    "primers_file",
                    "primer_pairs",
                ):
                    value = form.cleaned_data.get(field)

                    if value:
                        optional_parameters[field] = value

                # Uploaded ZIP or database collection?
                # Either way, our runner gets the same thing :)

                if form.cleaned_data["plasmid_source"] == "collection":
                    plasmids_zip = collection_to_zip(
                        form.cleaned_data["collection"]
                    )
                else:
                    plasmids_zip = form.cleaned_data["plasmids_zip"]

                results = run_campaign(
                    template=form.cleaned_data["template"],
                    plasmids_zip=plasmids_zip,
                    correspondence=form.cleaned_data["correspondence"],
                    concentration=form.cleaned_data["concentration"],
                    **optional_parameters,
                )

                # Keep the results temporarily so the user can download them
                # No database model needed for this first version
                if len(results) > 20 * 1024 * 1024:
                    raise ValueError("The results archive is too large.")

                token = secrets.token_urlsafe(24)
                cache.set(
                    f"campaign:{token}",
                    results,
                    timeout=RESULT_LIFETIME,
                )

                request.session["campaign_result_token"] = token

                # Finally a real results page, not just a surprise download !
                return redirect("campaigns:result")

            except (ValueError, RuntimeError) as error:
                form.add_error(None, str(error))

            except OSError:
                # Internal server drama stays on the server :)
                logger.exception("Campaign file processing failed")

                form.add_error(
                    None,
                    "An error occurred while processing your files. "
                    "Please try again."
                )

    else:
        form = CampaignForm(user =request.user)

    return render(
        request,
        "campaigns/simulate.html",
        {"form": form},
    )

@never_cache
def campaign_result(request):
    results = get_campaign_results(request)

    # Open the ZIP in memory. No need to extract everything again
    try:
        with zipfile.ZipFile(io.BytesIO(results)) as archive:
            files = archive.namelist()

    except zipfile.BadZipFile as error:
        raise Http404("Invalid results archive.") from error

    # Only show the generated GenBank files in the plasmid list
    plasmids = sorted([
        name for name in files
        if re.fullmatch(r"[A-Za-z0-9_-]+\.gb", name, re.IGNORECASE)
    ])

    return render(
        request,
        "campaigns/result.html",
        {
            "plasmids": plasmids,
            "plasmid_count": len(plasmids),
            "file_count": len(files),
        },
    )

@never_cache
def download_results(request):
    # Download all the files, including gels and dilution tables
    results = get_campaign_results(request)

    response = HttpResponse(
        results,
        content_type="application/zip",
    )

    response["Content-Disposition"] = content_disposition_header(
        as_attachment=True,
        filename="campaign_results.zip",
    )

    return response

@never_cache
def download_plasmid(request, filename):
    # Just one plasmid this time. The others can stay home kkkkk
    if not re.fullmatch(r"[A-Za-z0-9_-]+\.gb", filename, re.IGNORECASE):
        raise Http404("Invalid plasmid filename.")

    results = get_campaign_results(request)

    try:
        with zipfile.ZipFile(io.BytesIO(results)) as archive:
            if filename not in archive.namelist():
                raise Http404("Plasmid not found.")

            plasmid_data = archive.read(filename)

    except zipfile.BadZipFile as error:
        raise Http404("Invalid results archive.") from error

    response = HttpResponse(
        plasmid_data,
        content_type="application/octet-stream",
    )

    response["Content-Disposition"] = content_disposition_header(
        as_attachment=True,
        filename=filename,
    )

    return response