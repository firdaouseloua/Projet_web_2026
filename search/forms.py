from django import forms
from plasmids.models import Plasmid
from .filters import RESTRICTION_ENZYMES, ALL_ENZYMES, visible_plasmids


class PlasmidSearchForm(forms.Form):
    """
    Plasmid search form
    Possible filters: name, sequence motif, plasmid type, and restriction sites.
    """
    name = forms.CharField(
        label="Name", required=False,
        widget=forms.TextInput(attrs={"placeholder": "ex : pYTK001"}),
    )
    motif = forms.CharField(
        label="Sequence motif", required=False,
        widget=forms.TextInput(attrs={"placeholder": "ex : GGTCTC"})
    )
    plasmid_type = forms.ChoiceField(label="Type", required=False)
    restriction_sites = forms.MultipleChoiceField(
        label="Restriction sites", required=False,
        choices=[(ALL_ENZYMES, "Any restriction site")] + [(n, f"{n} ({site})") for n, site in RESTRICTION_ENZYMES.items()],
        widget=forms.CheckboxSelectMultiple,
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        base = visible_plasmids(user) if user is not None else Plasmid.objects.none()
        types = (Plasmid.objects.exclude(plasmid_type="")
                 .values_list("plasmid_type", flat=True)
                 .distinct().order_by("plasmid_type"))
        self.fields["plasmid_type"].choices = [("", "All types")] + [(t, t) for t in types]

    def clean_motif(self):
        motif = self.cleaned_data["motif"].strip().upper().replace(" ", "")
        if motif and set(motif) - set("ACGT"):
            raise forms.ValidationError("The motif must contain only A, C, G, and T.")
        return motif