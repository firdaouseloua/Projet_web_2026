from django.http import HttpResponse
from django.shortcuts import render

from .forms import CampaignForm
from .runner import run_campaign


def simulate_campaign(request):
    if request.method == "POST":
        # Someone clicked Run Simulation. No pressure or anything!
        form = CampaignForm(request.POST, request.FILES)

        if form.is_valid():
            try:
                results = run_campaign(
                    template=form.cleaned_data["template"],
                    plasmids_zip=form.cleaned_data["plasmids_zip"],
                    correspondence=form.cleaned_data["correspondence"],
                    concentration=form.cleaned_data["concentration"],
                )

                # Send the results directly to the user's computer
                # We finally have something worth downloading
                response = HttpResponse(
                    results,
                    content_type="application/zip",
                )
                response["Content-Disposition"] = (
                    'attachment; filename="campaign_results.zip"'
                )
                return response

            except (ValueError, RuntimeError, OSError) as error:
                # If the plasmids rebel, at least explain what happened :)
                form.add_error(None, str(error))

    else:
        # Just opening the page, nothing dramatic yettt 
        form = CampaignForm()

    return render(
        request,
        "campaigns/simulate.html",
        {"form": form},
    )