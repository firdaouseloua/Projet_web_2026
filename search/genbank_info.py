from io import StringIO

from Bio import SeqIO
from Bio.Restriction import Analysis, RestrictionBatch
from Bio.Seq import Seq

ENZYMES = ["BsaI", "BsmBI", "BbsI", "EcoRI", "BamHI", "HindIII", "NotI", "XhoI"]
FEATURE_COLORS = {
    "CDS": "#2f6fdb", "promoter": "#2e9e5b", "terminator": "#c0392b",
    "rep_origin": "#7f8c8d", "RBS": "#e08e0b", "protein_bind": "#8e44ad",
}
DEFAULT_COLOR = "#5b6577"
SITE_COLORS = ["#80001f", "#d35400", "#1b7f79", "#6c3483", "#2874a6", "#7d6608", "#117a65", "#a93226"]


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

def _nice_step(length, target=10):
    raw = max(length / target, 1)
    mag = 10 ** (len(str(int(raw))) - 1)
    return next(m * mag for m in (1, 2, 5, 10) if m * mag >= raw)


def build_map(length, features, sites, width=1000, margin=25):
    """Prépare toutes les coordonnées du SVG (le template ne fait aucun calcul)."""
    if not length:
        return None
    scale = (width - 2 * margin) / length

    def x(pos):
        return round(margin + (pos - 1) * scale, 1)

    ruler_y = 28
    step = _nice_step(length)
    tick_positions = [1] + list(range(step, length + 1, step))
    ticks = [{"x": x(p), "label": p} for p in tick_positions]

    markers, rows_end, legend = [], [], []
    for i, s in enumerate(sites):
        if not s["positions"]:
            continue
        color = SITE_COLORS[i % len(SITE_COLORS)]
        legend.append({"enzyme": s["enzyme"], "count": s["count"], "color": color})
        for pos in s["positions"]:
            cx = x(pos)
            w = 7 * len(s["enzyme"]) + 8
            left = cx - w / 2
            row = next((r for r, end in enumerate(rows_end) if left > end), len(rows_end))
            if row == len(rows_end):
                rows_end.append(0)
            rows_end[row] = cx + w / 2
            markers.append({"x": cx, "row": row, "enzyme": s["enzyme"], "pos": pos, "color": color})
    row_h = 16
    sites_top = ruler_y + 18
    sites_base = sites_top + max(len(rows_end), 1) * row_h + 4
    for m in markers:
        m["text_y"] = sites_top + m["row"] * row_h + 11
        m["y1"] = m["text_y"] + 3
        m["y2"] = sites_base

    feat_top = sites_base + 14
    bar_h, feat_row_h = 16, 24
    rows_last, bars = [], []
    for f in sorted((f for f in features if f["type"] != "source"), key=lambda f: f["start"]):
        x0 = x(f["start"])
        x1 = max(x(f["end"] + 1), x0 + 2)
        row = next((r for r, end in enumerate(rows_last) if x0 > end + 2), len(rows_last))
        if row == len(rows_last):
            rows_last.append(0)
        rows_last[row] = x1
        y = feat_top + row * feat_row_h
        a = min(8, (x1 - x0) / 2)
        if f["strand"] == "+":
            pts = [(x0, y), (x1 - a, y), (x1, y + bar_h / 2), (x1 - a, y + bar_h), (x0, y + bar_h)]
        elif f["strand"] == "−":
            pts = [(x0 + a, y), (x1, y), (x1, y + bar_h), (x0 + a, y + bar_h), (x0, y + bar_h / 2)]
        else:
            pts = [(x0, y), (x1, y), (x1, y + bar_h), (x0, y + bar_h)]
        label = f["label"] or f["type"]
        fits = (x1 - x0) > 6.2 * len(label) + 2 * a + 4
        bars.append({
            "points": " ".join(f"{px:.1f},{py:.1f}" for px, py in pts),
            "color": FEATURE_COLORS.get(f["type"], DEFAULT_COLOR),
            "title": f'{label} ({f["type"]}) {f["start"]}..{f["end"]} {f["strand"]}',
            "label": label if fits else "",
            "text_x": round((x0 + x1) / 2, 1),
            "text_y": y + bar_h - 4,
        })

    height = feat_top + max(len(rows_last), 1) * feat_row_h + 10
    return {
        "width": width, "height": height,
        "ruler_y": ruler_y, "ticks": ticks,
        "markers": markers, "legend": legend, "sites_base": sites_base,
        "bars": bars, "x_start": margin, "x_end": width - margin,
    }