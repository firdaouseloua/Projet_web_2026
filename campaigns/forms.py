from django import forms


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

    def clean(self):
        cleaned_data = super().clean()

        # Making sure people upload the right file types.
        # Because apparently we can't just trust file names anymore!!!
        expected_extensions = {
            "template": ".xlsx",
            "plasmids_zip": ".zip",
            "correspondence": ".csv",
        }

        for field, extension in expected_extensions.items():
            uploaded_file = cleaned_data.get(field)

            if uploaded_file and not uploaded_file.name.lower().endswith(extension):
                self.add_error(
                    field,
                    f"Please upload a {extension} file."
                )

        return cleaned_data