import csv
import io
import math
import zipfile

from django import forms
from openpyxl import load_workbook
from django.db.models import Q
from plasmids.models import Collection

MAX_XLSX_MEMBERS = 2000
MAX_XLSX_UNCOMPRESSED_SIZE = 100 * 1024 * 1024

class CampaignForm(forms.Form):
    # The Excel file telling InSillyClo what we're trying to build
    template = forms.FileField(
        label="Campaign template (.xlsx)"
    )

    # Upload a ZIP or reuse a collection. Finally, fewer files to upload :)
    plasmid_source = forms.ChoiceField(
        label="Plasmid source",
        choices=[
            ("upload", "Upload a GenBank archive"),
            ("collection", "Select an existing collection"),
        ],
        widget=forms.RadioSelect,
        initial="upload",
        required=False,
    )

    plasmids_zip = forms.FileField(
        label="Plasmid GenBank archive (.zip)",
        required=False,
    )

    collection = forms.ModelChoiceField(
        label="Plasmid collection",
        queryset=Collection.objects.none(),
        required=False,
        empty_label="Select a collection",
    )

    # Helps InSillyClo figure out which plasmid is which
    correspondence = forms.FileField(
        label="Correspondence table (.csv)"
    )

    # Starting with 200 ng/uL, just like in the professor's examples
    concentration = forms.FloatField(
        label="Default plasmid concentration (ng/µL)",
        initial=200,
        min_value=0,
    )

    #optionam settings : cuz apparently 200 ng/uL isn't enough ;)
    output_volume = forms.FloatField(
        label="Output plasmid volume (µL)",
        required = False,
        min_value = 0,
        widget=forms.NumberInput(
            attrs={"placeholder": "10", "step": "any"}
        ),
    )
    enzyme_buffer_volume = forms.FloatField(
        label="Enzyme and buffer volume (µL)",
        required = False,
        min_value = 0,
        widget=forms.NumberInput(
                attrs={"placeholder": "2", "step": "any"}
            ),
    )
    minimal_tip_volume = forms.FloatField(
        label="Minimum tip volume (µL)",
        required=False,
        min_value=0,
        widget=forms.NumberInput(
            attrs={"placeholder": "0", "step": "any"}
        ),
    )

    minimal_remaining_well_volume = forms.FloatField(
        label="Minimum remaining well volume for 10x dilution (µL)",
        required=False,
        min_value=0,
        widget=forms.NumberInput(
            attrs={"placeholder": "2", "step": "any"}
        ),
    )

    dilution_tip_volume = forms.FloatField(
        label="Tip volume for 10x dilution (µL)",
        required=False,
        min_value=0,
        widget=forms.NumberInput(
            attrs={"placeholder": "1", "step": "any"}
        ),
    )

    output_concentration = forms.FloatField(
        label="Input plasmid concentration in final dilution (fmol/µL)",
        required=False,
        min_value=0,
        widget=forms.NumberInput(
            attrs={"placeholder": "2", "step": "any"}
        ),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        # Public collections for everyone, private ones for their owners
        # Nooo sneaky collection stealing here ablabalaba

        visibility = Q(is_public=True)

        if user is not None and user.is_authenticated:
            visibility |= Q(owner=user)

        self.fields["collection"].queryset = (
            Collection.objects.filter(visibility)
            .order_by("name", "pk")
        )

    def clean_template(self):
        template = self.cleaned_data["template"]

        if not template.name.lower().endswith(".xlsx"):
            raise forms.ValidationError(
                "Please upload an Excel file (.xlsx)."
            )

        if template.size > 10 * 1024 * 1024:
            raise forms.ValidationError(
                "The Excel template must not exceed 10 MB."
            )

        try:
            # Excel files are ZIP archives in disguise!! Trust issues again :)
            with zipfile.ZipFile(template) as archive:
                members = archive.infolist()

                if (
                    len(members) > MAX_XLSX_MEMBERS
                    or sum(m.file_size for m in members)
                    > MAX_XLSX_UNCOMPRESSED_SIZE
                ):
                    raise forms.ValidationError(
                        "The decompressed Excel template is too large."
                    )

            template.seek(0)

            workbook = load_workbook(
                template,
                read_only=True,
                data_only=True,
            )

            workbook.close()

        except forms.ValidationError:
            raise

        except Exception:
            raise forms.ValidationError(
                "Invalid Excel template. Please upload a readable "
                ".xlsx workbook."
            )

        finally:
            template.seek(0)

        return template

    def clean_plasmids_zip(self):
        archive = self.cleaned_data["plasmids_zip"]

        if archive is None:
            return None

        if not archive.name.lower().endswith(".zip"):
            raise forms.ValidationError(
                "Please upload a ZIP archive (.zip)."
            )

        if archive.size > 50 * 1024 * 1024:
            raise forms.ValidationError(
                "The ZIP archive must not exceed 50 MB."
            )

        return archive

    def clean_correspondence(self):
        correspondence = self.cleaned_data["correspondence"]

        if not correspondence.name.lower().endswith(".csv"):
            raise forms.ValidationError(
                "Please upload a CSV correspondence file."
            )

        if correspondence.size > 5 * 1024 * 1024:
            raise forms.ValidationError(
                "The correspondence file must not exceed 5 MB."
            )

        # Two or three columns, Please don't invent a fourth one :)
        try:
            content = correspondence.read().decode("utf-8-sig")

            reader = csv.reader(
                io.StringIO(content),
                delimiter=";",
                strict=True,
            )

            rows = [
                row for row in reader
                if any(value.strip() for value in row)
            ]

        except (UnicodeDecodeError, csv.Error):
            raise forms.ValidationError(
                "Invalid CSV file. Please upload a valid "
                "UTF-8 correspondence table."
            )

        finally:
            correspondence.seek(0)

        if len(rows) < 2:
            raise forms.ValidationError(
                "The correspondence table is empty."
            )

        column_count = len(rows[0])

        if column_count not in (2, 3):
            raise forms.ValidationError(
                "The correspondence table must contain two or "
                "three semicolon-separated columns."
            )

        for row in rows[1:]:
            if len(row) != column_count:
                raise forms.ValidationError(
                    "The correspondence table contains "
                    "inconsistent rows."
                )

            if not row[0].strip() or not row[1].strip():
                raise forms.ValidationError(
                    "Plasmid identifiers and part names "
                    "must not be empty."
                )

        return correspondence

    def clean_concentration(self):
        concentration = self.cleaned_data["concentration"]

        # Zero concentration won't get us very far scientifically
        if concentration <= 0:
            raise forms.ValidationError(
                "Plasmid concentration must be greater than zero."
            )

        return concentration

    def clean(self):
        cleaned_data = super().clean()

        # One plasmid source is enough! Let's not confuse the runner
        source = cleaned_data.get("plasmid_source") or "upload"
        cleaned_data["plasmid_source"] = source

        archive = cleaned_data.get("plasmids_zip")
        collection = cleaned_data.get("collection")

        if source == "upload":
            if not archive and "plasmids_zip" not in self.errors:
                self.add_error(
                    "plasmids_zip",
                    "Please upload a GenBank archive.",
                )

            if collection:
                self.add_error(
                    "collection",
                    "Please use only one plasmid source.",
                )

        elif source == "collection":
            if not collection and "collection" not in self.errors:
                self.add_error(
                    "collection",
                    "Please select a collection.",
                )

            if archive:
                self.add_error(
                    "plasmids_zip",
                    "Please use only one plasmid source.",
                )

        # Some parameters can be zero! Others really shouldn't be
        for field in (
            "output_volume",
            "dilution_tip_volume",
            "output_concentration",
        ):
            value = cleaned_data.get(field)

            if value is not None and value <= 0:
                self.add_error(
                    field,
                    "This value must be greater than zero.",
                )

        if (
            cleaned_data.get("primer_pairs")
            and not cleaned_data.get("primers_file")
            and "primers_file" not in self.errors
        ):
            self.add_error(
                "primers_file",
                "Please upload a primer file when using PCR pairs.",
            )

        return cleaned_data

    def get_dilution_parameters(self):
        # Only send what the user actually provided
        # InSillyClo can handle its own defaults, thankfully
        fields = (
            "output_volume",
            "enzyme_buffer_volume",
            "minimal_tip_volume",
            "minimal_remaining_well_volume",
            "dilution_tip_volume",
            "output_concentration",
        )

        return {
            field: self.cleaned_data[field]
            for field in fields
            if self.cleaned_data.get(field) is not None
        }

    # Not every plasmid has the same concentration. Life isn't that easy :)
    concentration_file = forms.FileField(
        label="Individual plasmid concentrations (.csv)",
        required=False,
        help_text="Optional CSV with plasmid IDs and mass concentrations.",
        widget=forms.ClearableFileInput(
            attrs={"accept": ".csv"}
        ),
    )

    def clean_concentration_file(self):
        concentration_file = self.cleaned_data.get(
            "concentration_file"
        )

        if concentration_file is None:
            return None

        if not concentration_file.name.lower().endswith(".csv"):
            raise forms.ValidationError(
                "Please upload a CSV concentration file."
            )

        if concentration_file.size > 5 * 1024 * 1024:
            raise forms.ValidationError(
                "The concentration file must not exceed 5 MB."
            )

        try:
            content = concentration_file.read().decode("utf-8-sig")

            reader = csv.reader(
                io.StringIO(content),
                delimiter=";",
                strict=True,
            )

            rows = [
                row for row in reader
                if any(value.strip() for value in row)
            ]

        except (UnicodeDecodeError, csv.Error):
            raise forms.ValidationError(
                "Invalid concentration CSV file."
            )

        finally:
            concentration_file.seek(0)

        if len(rows) < 2:
            raise forms.ValidationError(
                "The concentration file contains no plasmid data."
            )

        if [value.strip() for value in rows[0]] != [
            "pID", "Mass Concentration"
        ]:
            raise forms.ValidationError(
                "Expected columns: pID;Mass Concentration."
            )

        seen = set()

        for row in rows[1:]:
            if len(row) != 2:
                raise forms.ValidationError(
                    "Each row must contain exactly two columns."
                )

            plasmid_id, concentration = (
                value.strip() for value in row
            )

            if not plasmid_id:
                raise forms.ValidationError(
                    "Plasmid identifiers must not be empty."
                )

            if plasmid_id in seen:
                raise forms.ValidationError(
                    f"Duplicate plasmid identifier: {plasmid_id}."
                )

            seen.add(plasmid_id)

            # Missing concentrations are allowed in the provided examples
            if not concentration:
                continue

            try:
                value = float(concentration)

            except ValueError:
                raise forms.ValidationError(
                    f"Invalid concentration for {plasmid_id}."
                )

            if not math.isfinite(value) or value <= 0:
                raise forms.ValidationError(
                    f"Concentration for {plasmid_id} "
                    "must be a finite positive number."
                )

        return concentration_file

    # More optional settings! At least the science isn't our problem :)
    restriction_enzyme = forms.RegexField(
        regex=r"^[A-Za-z][A-Za-z0-9_-]*$",
        label="Restriction enzyme for gel simulation",
        required=False,
        max_length=50,
        widget=forms.TextInput(
            attrs={"placeholder": "Enzyme name"}
        ),
    )

    primers_file = forms.FileField(
        label="PCR primer sequences (.csv)",
        required=False,
        help_text="CSV with primerId and sequence columns.",
        widget=forms.ClearableFileInput(
            attrs={"accept": ".csv"}
        ),
    )

    primer_pairs = forms.CharField(
        label="PCR primer pairs",
        required=False,
        max_length=1000,
        help_text="Enter one comma-separated pair per line.",
        widget=forms.Textarea(
            attrs={
                "rows": 3,
                "placeholder": "PrimerID1,PrimerID2",
            }
        ),
    )

    def clean_primers_file(self):
        primers_file = self.cleaned_data.get("primers_file")

        if primers_file is None:
            return None

        if not primers_file.name.lower().endswith(".csv"):
            raise forms.ValidationError(
                "Please upload a CSV primer file."
            )

        if primers_file.size > 5 * 1024 * 1024:
            raise forms.ValidationError(
                "The primer file must not exceed 5 MB."
            )

        try:
            content = primers_file.read().decode("utf-8-sig")

            rows = [
                row for row in csv.reader(
                    io.StringIO(content),
                    delimiter=";",
                    strict=True,
                )
                if any(value.strip() for value in row)
            ]

        except (UnicodeDecodeError, csv.Error):
            raise forms.ValidationError(
                "Invalid primer CSV file."
            )

        finally:
            primers_file.seek(0)

        if len(rows) < 2:
            raise forms.ValidationError(
                "The primer file contains no data."
            )

        if rows[0] != ["primerId", "sequence"]:
            raise forms.ValidationError(
                "Expected columns: primerId;sequence."
            )

        seen = set()

        for row in rows[1:]:
            if len(row) != 2 or not all(
                value.strip() for value in row
            ):
                raise forms.ValidationError(
                    "Each row must contain a primer ID "
                    "and a sequence."
                )

            primer_id = row[0].strip()

            if primer_id in seen:
                raise forms.ValidationError(
                    f"Duplicate primer identifier: {primer_id}."
                )

            seen.add(primer_id)

        return primers_file

    def clean_primer_pairs(self):
        raw_pairs = self.cleaned_data.get("primer_pairs", "")
        pairs = []

        # One pair per line. Let's keep things simple for once.
        for line in raw_pairs.splitlines():
            if not line.strip():
                continue

            identifiers = [
                value.strip()
                for value in line.split(",")
            ]

            if len(identifiers) != 2 or not all(identifiers):
                raise forms.ValidationError(
                    "Each line must contain exactly two primer IDs "
                    "separated by a comma."
                )

            pairs.append(",".join(identifiers))

        return pairs