import csv
import io

from django import forms
from openpyxl import load_workbook

class CampaignForm(forms.Form):
    # The Excel file telling InSillyClo what we're trying to build
    template = forms.FileField(
        label="Campaign template (.xlsx)"
    )

    # All our GenBank files packed together because uploading 100 files individually
    # would be a personal attack!!
    plasmids_zip = forms.FileField(
        label="Plasmid GenBank archive (.zip)"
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

        # A file called Excel isn't necessarily Excel. Trust issues!!
        try:
            workbook = load_workbook(
                template,
                read_only=True,
                data_only=True,
            )

            workbook.close()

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