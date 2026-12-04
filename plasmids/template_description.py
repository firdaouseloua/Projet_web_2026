import openpyxl
from django.core.exceptions import ValidationError

def extract_xlxs(file):
    rows = []
    read = openpyxl.load_workbook(file, read_only = True)
    reading = read.active
    for row in reading.iter_rows(values_only=True):
        if any(value is not None for value in row):
            rows.append([str(value).strip() if value is not None else "" for value in row])
    read.close()
    return rows

def extract_template_desc(file):
    if not getattr(file, "_reading", True):
        file.seek(0)
        rows = extract_xlxs(file)
        file.seek(0)
        return rows
    with file.open("rb") as f:
        return extract_xlxs(f)

def parse_template(rows):
    if not rows:
        return ValidationError("Invalid template format: the file is empty.")
    description = {"template_name": "", "restriction_enzyme": "", "separator": "", "parts": [], "output_plasmid_id": []}
    name = ""
    restriction_enzyme = ""
    separator = ""
    parts = []
    output_plasmid_id = []
    reading_plasmid = False
    for row in rows:
        col0 = row[0] if len(row) > 0 else ""
        col1 = row[1] if len(row) > 1 else ""

        if col0 == "Restriction enzyme" and col1:
            description["restriction_enzyme"] = col1
        elif col0 == "Name" and col1:
            description["template_name"] = col1
        elif col0 == "Output separator" and col1:
            description["separator"] = col1
        elif col1.startswith("Part name ->"):
            description["parts"] = [value for value in row[2:] if value]
        elif col0.startswith("Output plasmid id"):
            reading_plasmid = True
        elif reading_plasmid and col0:
            description["output_plasmid_id"].append(col0)
    if not any(description.values()):
        raise ValidationError("Invalid template format: the file does not match an InSillyClo template.")
    
    return description