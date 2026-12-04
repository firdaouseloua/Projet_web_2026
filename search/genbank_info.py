from io import StringIO

from Bio import SeqIO
from Bio.Restriction import Analysis, RestrictionBatch
from Bio.Seq import Seq

ENZYMES = ["BsaI", "BsmBI", "BbsI", "EcoRI", "BamHI", "HindIII", "NotI", "XhoI"]


def parse_genbank(text):
    try:
        record = SeqIO.read(StringIO(text), "genbank")
    except Exception:
        return None

    general = {
        "topology": record.annotations.get("topology", ""),
        "molecule_type": record.annotations.get("molecule_type", ""),
        "date": record.annotations.get("date", ""),
    }

    features = []
    for f in record.features:
        strand = f.location.strand
        features.append({
            "type": f.type,
            "label": f.qualifiers.get("label", [""])[0],
            "start": int(f.location.start) + 1,   # GenBank compte à partir de 1
            "end": int(f.location.end),
            "length": len(f.location),
            "strand": "+" if strand == 1 else "−" if strand == -1 else "",
        })
    features.sort(key=lambda x: x["start"])

    batch = RestrictionBatch(ENZYMES)
    analysis = Analysis(batch, record.seq.upper(), linear=(general["topology"] != "circular"))
    sites = [
        {"enzyme": str(enzyme), "count": len(cuts), "positions": cuts}
        for enzyme, cuts in sorted(analysis.full().items(), key=lambda kv: str(kv[0]))
    ]

    return general, features, sites

def sequence_stats(sequence):
    """
    Returns length, GC content and restriction sites for a given sequence.
    Used in plasmid search results.
    """
    seq = (sequence or "").upper()
    length = len(seq)
    if not length:
        return 0, None, []
    gc = round(100 * (seq.count("G") + seq.count("C")) / length, 1)
    analysis = Analysis(RestrictionBatch(ENZYMES), Seq(seq), linear=False)  # séquence circulaire
    sites = [
        (str(enzyme), len(cuts))
        for enzyme, cuts in sorted(analysis.full().items(), key=lambda kv: str(kv[0]))
        if cuts
    ]
    return length, gc, sites