import operator
from functools import reduce
from Bio.Seq import Seq
from django.db.models import Q
from plasmids.models import Plasmid

# Recognition sites (5'->3')
# Other restriction enzymes can be added here
RESTRICTION_ENZYMES = {
    "BsaI": "GGTCTC",
    "BsmBI": "CGTCTC",
    "BbsI": "GAAGAC",
    "EcoRI": "GAATTC",
    "BamHI": "GGATCC",
    "HindIII": "AAGCTT",
    "NotI": "GCGGCCGC",
    "XhoI": "CTCGAG",
}
ALL_ENZYMES = "all" # special value to get all restriction sites when filtering


def _on_both_strands(pattern):
    """
    Q object that searches for the motif on both the forward and reverse complement strands.
    """
    reverse = str(Seq(pattern).reverse_complement())
    q = Q(sequence__icontains=pattern)
    if reverse != pattern:
        q |= Q(sequence__icontains=reverse)
    return q


def filter_name(name):
    return Q(name__icontains=name) if name else None


def filter_motif(motif):
    return _on_both_strands(motif) if motif else None


def filter_type(plasmid_type):
    return Q(plasmid_type=plasmid_type) if plasmid_type else None


def filter_restriction_sites(enzymes):
    """
    Plasmids containing the site of at least one of the selected enzymes.
    """
    if ALL_ENZYMES in enzymes:
        enzymes = list(RESTRICTION_ENZYMES)
    qs = [_on_both_strands(RESTRICTION_ENZYMES[e]) for e in enzymes if e in RESTRICTION_ENZYMES]
    return reduce(operator.or_, qs) if qs else None


def combine(qs):
    return reduce(operator.and_, qs)


def search_plasmids(cleaned_data, user):
    criteria = [
        filter_name(cleaned_data.get("name")),
        filter_motif(cleaned_data.get("motif")),
        filter_type(cleaned_data.get("plasmid_type")),
        filter_restriction_sites(cleaned_data.get("restriction_sites")),
    ]
    criteria = [c for c in criteria if c is not None]

    queryset = visible_plasmids(user).order_by("name")
    if not criteria:
        return queryset
    return queryset.filter(combine(criteria))


def visible_plasmids(user):
    q = Q(entries__is_public=True)
    if user.is_authenticated:
        q |= Q(entries__owner=user)
    return Plasmid.objects.filter(pk__in=Plasmid.objects.filter(q).values("pk"))