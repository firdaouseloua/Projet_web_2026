import io
import zipfile
import subprocess

from pathlib import Path
from unittest.mock import patch

from .runner import run_campaign, format_simulation_error

from django.test import SimpleTestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import Workbook
from django.core.cache import cache
from django.test import Client, TestCase
from django.urls import reverse

from .forms import CampaignForm


# Creating our own test files so we don't depend on the professor's dataset
def make_excel():
    buffer = io.BytesIO()

    workbook = Workbook()
    workbook.active.append(["Test campaign"])
    workbook.save(buffer)
    workbook.close()

    return SimpleUploadedFile(
        "campaign.xlsx",
        buffer.getvalue(),
    )


def make_zip():
    buffer = io.BytesIO()

    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("pYTK002.gb", "Test GenBank content")

    return SimpleUploadedFile(
        "plasmids.zip",
        buffer.getvalue(),
    )


def make_csv(content=b"pID;Name\npYTK002;ConLS\n"):
    return SimpleUploadedFile(
        "correspondence.csv",
        content,
    )


class CampaignFormTests(SimpleTestCase):

    def make_form(self, concentration=200, **overrides):
        files = {
            "template": make_excel(),
            "plasmids_zip": make_zip(),
            "correspondence": make_csv(),
        }

        files.update(overrides)

        return CampaignForm(
            data={"concentration": concentration},
            files=files,
        )

    # First, let's make sure valid inputs are still welcome :)
    def test_valid_simple_form(self):
        form = self.make_form()
        self.assertTrue(form.is_valid(), form.errors)

    def test_valid_typed_form(self):
        form = self.make_form(
            correspondence=make_csv(
                b"pID;Name;Type\npYTK002;ConLS;1\n"
            )
        )
        self.assertTrue(form.is_valid(), form.errors)

    # Someone forgot literally everything
    def test_missing_files(self):
        form = CampaignForm(data={"concentration": 200})

        self.assertFalse(form.is_valid())
        self.assertIn("template", form.errors)
        self.assertIn("plasmids_zip", form.errors)
        self.assertIn("correspondence", form.errors)

    def test_invalid_excel_extension(self):
        form = self.make_form(
            template=SimpleUploadedFile(
                "campaign.txt", b"Not Excel"
            )
        )

        self.assertFalse(form.is_valid())
        self.assertIn("template", form.errors)

    def test_corrupted_excel(self):
        form = self.make_form(
            template=SimpleUploadedFile(
                "campaign.xlsx", b"Definitely not Excel"
            )
        )

        self.assertFalse(form.is_valid())
        self.assertIn(
            "Invalid Excel template",
            str(form.errors["template"]),
        )

    def test_invalid_zip_extension(self):
        form = self.make_form(
            plasmids_zip=SimpleUploadedFile(
                "plasmids.txt", b"Not a ZIP"
            )
        )

        self.assertFalse(form.is_valid())
        self.assertIn("plasmids_zip", form.errors)

    def test_invalid_csv_extension(self):
        form = self.make_form(
            correspondence=SimpleUploadedFile(
                "mapping.txt", b"pID;Name"
            )
        )

        self.assertFalse(form.is_valid())
        self.assertIn("correspondence", form.errors)

    def test_empty_csv(self):
        form = self.make_form(
            correspondence=make_csv(b"")
        )

        self.assertFalse(form.is_valid())
        self.assertIn("correspondence", form.errors)

    def test_csv_without_data(self):
        form = self.make_form(
            correspondence=make_csv(b"pID;Name\n")
        )

        self.assertFalse(form.is_valid())
        self.assertIn("correspondence", form.errors)

    def test_inconsistent_csv_rows(self):
        form = self.make_form(
            correspondence=make_csv(
                b"pID;Name\npYTK002;ConLS;extra\n"
            )
        )

        self.assertFalse(form.is_valid())
        self.assertIn(
            "inconsistent rows",
            str(form.errors["correspondence"]),
        )

    def test_invalid_csv_encoding(self):
        form = self.make_form(
            correspondence=make_csv(b"\xff\xfe\xff")
        )

        self.assertFalse(form.is_valid())
        self.assertIn("correspondence", form.errors)

    def test_missing_plasmid_identifier(self):
        form = self.make_form(
            correspondence=make_csv(
                b"pID;Name\n;ConLS\n"
            )
        )

        self.assertFalse(form.is_valid())
        self.assertIn("correspondence", form.errors)

    def test_invalid_csv_columns(self):
        form = self.make_form(
            correspondence=make_csv(
                b"Something\nSomething else\n"
            )
        )

        self.assertFalse(form.is_valid())
        self.assertIn("correspondence", form.errors)

    def test_zero_concentration(self):
        form = self.make_form(concentration=0)

        self.assertFalse(form.is_valid())
        self.assertIn("concentration", form.errors)

    def test_negative_concentration(self):
        form = self.make_form(concentration=-10)

        self.assertFalse(form.is_valid())
        self.assertIn("concentration", form.errors)

    # Fake oversized uploads without wasting actual memory
    def test_excel_size_limit(self):
        template = make_excel()
        template.size = 10 * 1024 * 1024 + 1

        form = self.make_form(template=template)

        self.assertFalse(form.is_valid())
        self.assertIn("10 MB", str(form.errors["template"]))

    def test_zip_size_limit(self):
        archive = make_zip()
        archive.size = 50 * 1024 * 1024 + 1

        form = self.make_form(plasmids_zip=archive)

        self.assertFalse(form.is_valid())
        self.assertIn("50 MB", str(form.errors["plasmids_zip"]))

    def test_csv_size_limit(self):
        correspondence = make_csv()
        correspondence.size = 5 * 1024 * 1024 + 1

        form = self.make_form(
            correspondence=correspondence
        )

        self.assertFalse(form.is_valid())
        self.assertIn("5 MB", str(form.errors["correspondence"]))

    def test_empty_dilution_parameters(self):
        form = self.make_form()

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.get_dilution_parameters(), {})

    def test_valid_dilution_parameters(self):
        base = self.make_form()

        form = CampaignForm(
            data={
                **base.data,
                "output_volume": "10",
                "minimal_tip_volume": "0",
            },
            files=base.files,
        )

        self.assertTrue(form.is_valid(), form.errors)

        self.assertEqual(
            form.get_dilution_parameters(),
            {
                "output_volume": 10.0,
                "minimal_tip_volume": 0.0,
            },
        )

    def test_zero_output_volume(self):
        base = self.make_form()

        form = CampaignForm(
            data={
                **base.data,
                "output_volume": "0",
            },
            files=base.files,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("output_volume", form.errors)

    def test_negative_dilution_parameter(self):
        base = self.make_form()

        form = CampaignForm(
            data={
                **base.data,
                "minimal_tip_volume": "-1",
            },
            files=base.files,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("minimal_tip_volume", form.errors)

    def test_valid_concentration_file(self):
        base = self.make_form()

        form = CampaignForm(
            data=base.data,
            files={
                **base.files,
                "concentration_file": SimpleUploadedFile(
                    "concentrations.csv",
                    b"pID;Mass Concentration\nexample;100\n",
                ),
            },
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_missing_individual_concentration(self):
        base = self.make_form()

        form = CampaignForm(
            data=base.data,
            files={
                **base.files,
                "concentration_file": SimpleUploadedFile(
                    "concentrations.csv",
                    b"pID;Mass Concentration\nexample;\n",
                ),
            },
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_invalid_individual_concentration(self):
        base = self.make_form()

        form = CampaignForm(
            data=base.data,
            files={
                **base.files,
                "concentration_file": SimpleUploadedFile(
                    "concentrations.csv",
                    b"pID;Mass Concentration\nexample;-5\n",
                ),
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn("concentration_file", form.errors)

    def test_empty_gel_parameters(self):
        form = self.make_form()

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(
            form.cleaned_data["restriction_enzyme"], ""
        )
        self.assertEqual(
            form.cleaned_data["primer_pairs"], []
        )
        self.assertIsNone(
            form.cleaned_data["primers_file"]
        )

    def test_valid_restriction_enzyme_format(self):
        base = self.make_form()

        form = CampaignForm(
            data={
                **base.data,
                "restriction_enzyme": "BsmBI",
            },
            files=base.files,
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_invalid_restriction_enzyme_format(self):
        base = self.make_form()

        form = CampaignForm(
            data={
                **base.data,
                "restriction_enzyme": "Invalid enzyme!",
            },
            files=base.files,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("restriction_enzyme", form.errors)

    def test_primer_pairs_without_file(self):
        base = self.make_form()

        form = CampaignForm(
            data={
                **base.data,
                "primer_pairs": "P1,P2",
            },
            files=base.files,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("primers_file", form.errors)

    def test_invalid_primer_pair(self):
        base = self.make_form()

        form = CampaignForm(
            data={
                **base.data,
                "primer_pairs": "P1,P2,P3",
            },
            files=base.files,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("primer_pairs", form.errors)

    def test_invalid_primers_file(self):
        base = self.make_form()

        form = CampaignForm(
            data=base.data,
            files={
                **base.files,
                "primers_file": SimpleUploadedFile(
                    "primers.csv",
                    b"wrong;header\nP1;example\n",
                ),
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn("primers_file", form.errors)

    def test_valid_primer_pairs_with_file(self):
        base = self.make_form()

        form = CampaignForm(
            data={
                **base.data,
                "primer_pairs": "P1,P2\nP3,P4",
            },
            files={
                **base.files,
                "primers_file": SimpleUploadedFile(
                    "primers.csv",
                    b"primerId;sequence\n"
                    b"P1;ATGC\n"
                    b"P2;CGTA\n"
                    b"P3;GCTA\n"
                    b"P4;TACG\n",
                ),
            },
        )

        self.assertTrue(form.is_valid(), form.errors)

        self.assertEqual(
            form.cleaned_data["primer_pairs"],
            ["P1,P2", "P3,P4"],
        )



class CampaignRunnerTests(SimpleTestCase):

    def make_archive(self, files):
        buffer = io.BytesIO()

        with zipfile.ZipFile(buffer, "w") as archive:
            for filename, content in files.items():
                archive.writestr(filename, content)

        return SimpleUploadedFile(
            "plasmids.zip",
            buffer.getvalue(),
        )

    def run_simulation(self, archive=None):
        if archive is None:
            archive = make_zip()

        return run_campaign(
            template=make_excel(),
            plasmids_zip=archive,
            correspondence=make_csv(),
            concentration=200,
        )

    @patch("campaigns.runner.subprocess.run")
    def test_corrupted_zip(self, mock_run):
        archive = SimpleUploadedFile(
            "invalid.zip",
            b"This is not a ZIP file",
        )

        with self.assertRaisesRegex(
            ValueError, "Invalid ZIP archive"
        ):
            self.run_simulation(archive)

        mock_run.assert_not_called()

    @patch("campaigns.runner.subprocess.run")
    def test_empty_zip(self, mock_run):
        archive = self.make_archive({})

        with self.assertRaisesRegex(
            ValueError, "No GenBank files found"
        ):
            self.run_simulation(archive)

        mock_run.assert_not_called()

    @patch("campaigns.runner.subprocess.run")
    def test_zip_without_genbank(self, mock_run):
        archive = self.make_archive({
            "readme.txt": "No plasmids here :)",
        })

        with self.assertRaisesRegex(
            ValueError, "No GenBank files found"
        ):
            self.run_simulation(archive)

        mock_run.assert_not_called()

    @patch("campaigns.runner.subprocess.run")
    def test_duplicate_genbank_filenames(self, mock_run):
        archive = self.make_archive({
            "folder1/test.gb": "First plasmid",
            "folder2/test.gb": "Second plasmid",
        })

        with self.assertRaisesRegex(
            ValueError, "Duplicate GenBank filenames"
        ):
            self.run_simulation(archive)

        mock_run.assert_not_called()

    @patch("campaigns.runner.subprocess.run")
    def test_too_many_genbank_files(self, mock_run):
        # 2001 plasmids? The archive needs to calm down.
        archive = self.make_archive({
            f"plasmid_{i}.gb": "Test"
            for i in range(2001)
        })

        with self.assertRaisesRegex(
            ValueError, "archive is too large"
        ):
            self.run_simulation(archive)

        mock_run.assert_not_called()

    @patch("campaigns.runner.subprocess.run")
    def test_simulation_timeout(self, mock_run):
        mock_run.side_effect = subprocess.TimeoutExpired(
            cmd="insillyclo",
            timeout=180,
        )

        with self.assertRaisesRegex(
            RuntimeError, "Simulation timed out"
        ):
            self.run_simulation()

    @patch("campaigns.runner.subprocess.run")
    def test_insillyclo_not_installed(self, mock_run):
        mock_run.side_effect = FileNotFoundError()

        with self.assertRaisesRegex(
            RuntimeError, "InSillyClo is not installed"
        ):
            self.run_simulation()

    @patch("campaigns.runner.subprocess.run")
    def test_simulation_without_outputs(self, mock_run):
        mock_run.return_value = subprocess.CompletedProcess(
            args=["insillyclo"],
            returncode=0,
            stdout="",
            stderr="",
        )

        with self.assertRaisesRegex(
            RuntimeError, "Simulation produced no output files"
        ):
            self.run_simulation()

    @patch("campaigns.runner.subprocess.run")
    def test_successful_simulation(self, mock_run):

        def fake_simulation(command, **kwargs):
            output_dir = Path(
                command[command.index("--output-dir") + 1]
            )

            # Fake output files. No actual cloning happening here
            (output_dir / "result.gb").write_text(
                "Generated plasmid"
            )

            (output_dir / "dilution.csv").write_text(
                "plasmid;volume\nresult;10"
            )

            return subprocess.CompletedProcess(
                args=command,
                returncode=0,
                stdout="Simulation completed",
                stderr="",
            )

        mock_run.side_effect = fake_simulation

        results = self.run_simulation()

        with zipfile.ZipFile(io.BytesIO(results)) as archive:
            self.assertIn("result.gb", archive.namelist())
            self.assertIn("dilution.csv", archive.namelist())

        mock_run.assert_called_once()

        command = mock_run.call_args.args[0]

        self.assertIn("insillyclo", command)
        self.assertIn("--fail-on-error", command)
        self.assertIn("--default-mass-concentration", command)
        self.assertIn("200", command)

    @patch("campaigns.runner.subprocess.run")
    def test_safe_archive_extraction(self, mock_run):

        def fake_simulation(command, **kwargs):
            repository = Path(
                command[command.index("--plasmid-repository") + 1]
            )

            # The filename stays inside its assigned workspace
            self.assertTrue(
                (repository / "test.gb").is_file()
            )

            self.assertFalse(
                (repository.parent / "test.gb").exists()
            )

            output_dir = Path(
                command[command.index("--output-dir") + 1]
            )

            (output_dir / "result.gb").write_text("Result")

            return subprocess.CompletedProcess(
                args=command,
                returncode=0,
                stdout="",
                stderr="",
            )

        mock_run.side_effect = fake_simulation

        archive = self.make_archive({
            "../test.gb": "Test GenBank content",
        })

        self.run_simulation(archive)
        mock_run.assert_called_once()

    @patch("campaigns.runner.subprocess.run")
    def test_simulation_failure(self, mock_run):
        mock_run.return_value = subprocess.CompletedProcess(
            args=["insillyclo"],
            returncode=2,
            stdout="",
            stderr=(
                "ERROR:root:[pIB001, ConLS] "
                "Cannot find sequence\n"
                "Traceback (most recent call last):\n"
                "File /private/internal/path.py"
            ),
        )

        with self.assertLogs("campaigns.runner", level="ERROR"):
            with self.assertRaises(RuntimeError) as error:
                self.run_simulation()

        message = str(error.exception)

        self.assertIn("ConLS", message)
        self.assertIn("pIB001", message)
        self.assertNotIn("Traceback", message)
        self.assertNotIn("/private/internal/path.py", message)

    def test_optional_cli_parameters(self):
        import io
        import zipfile

        from pathlib import Path
        from types import SimpleNamespace
        from unittest.mock import patch

        from campaigns.runner import run_campaign

        archive = self.make_archive({
            "example.gb": b"Fake GenBank content",
        })

        # Fake the CLI, not the arguments we want to test :)
        def fake_run(command, **kwargs):
            expected_parameters = {
                "--output-plasmid-expected-volume": "10.0",
                "--minimal-tip-volume": "0.0",
                "--restriction-enzyme-gel": "NotI",
            }

            for flag, value in expected_parameters.items():
                self.assertIn(flag, command)
                self.assertEqual(
                    command[command.index(flag) + 1],
                    value,
                )

            pairs = [
                command[i + 1]
                for i, arg in enumerate(command)
                if arg == "--primer-pair"
            ]

            self.assertEqual(pairs, ["P1,P2", "P3,P4"])
            self.assertEqual(command.count("--plasmid-concentration-file"),1,)

            for flag in (
                "--plasmid-concentration-file",
                "--primers-file",
            ):
                self.assertIn(flag, command)

                path = Path(command[command.index(flag) + 1])

                self.assertTrue(path.is_file())

            output_dir = Path(
                command[command.index("--output-dir") + 1]
            )

            (output_dir / "result.gb").write_text(
                "Fake generated plasmid"
            )

            return SimpleNamespace(
                returncode=0,
                stdout="",
                stderr="",
            )

        with patch(
            "campaigns.runner.subprocess.run",
            side_effect=fake_run,
        ):
            results = run_campaign(
                template=SimpleUploadedFile(
                    "campaign.xlsx", b"test"
                ),
                plasmids_zip=archive,
                correspondence=SimpleUploadedFile(
                    "mapping.csv", b"test"
                ),
                concentration=200,
                dilution_parameters={
                    "output_volume": 10.0,
                    "minimal_tip_volume": 0.0,
                },
                concentration_file=SimpleUploadedFile(
                    "concentrations.csv",
                    b"pID;Mass Concentration\nexample;100\n",
                ),
                restriction_enzyme="NotI",
                primers_file=SimpleUploadedFile(
                    "primers.csv",
                    b"primerId;sequence\nP1;ATGC\n",
                ),
                primer_pairs=["P1,P2", "P3,P4"],
            )

        with zipfile.ZipFile(io.BytesIO(results)) as result:
            self.assertIn("result.gb", result.namelist())
            self.assertIn(
                "input-plasmid-concentrations.csv",
                result.namelist(),
            )

class CampaignErrorTests(SimpleTestCase):

    def test_missing_sequence_message(self):
        details = (
            "ERROR:root:[pIB001, ConLS] Cannot find sequence\n"
            "Traceback (most recent call last):"
        )

        with self.assertLogs("campaigns.runner", level="ERROR"):
            message = format_simulation_error(details)

        self.assertIn("ConLS", message)
        self.assertIn("pIB001", message)
        self.assertNotIn("Traceback", message)

    def test_missing_sequence_exception(self):
        with self.assertLogs("campaigns.runner", level="ERROR"):
            message = format_simulation_error(
                "MissingSequenceForInputPart"
            )

        self.assertIn(
            "A required plasmid sequence could not be found",
            message,
        )

    def test_unknown_error(self):
        with self.assertLogs("campaigns.runner", level="ERROR"):
            message = format_simulation_error(
                "Unexpected error in /private/internal/file.py"
            )

        self.assertIn(
            "InSillyClo could not complete the simulation",
            message,
        )

        self.assertNotIn("/private/internal/file.py", message)

    def test_stdout_error(self):
        with self.assertLogs("campaigns.runner", level="ERROR"):
            message = format_simulation_error(
                "",
                "MissingSequenceForInputPart",
            )

        self.assertIn(
            "A required plasmid sequence could not be found",
            message,
        )



class CampaignViewTests(TestCase):

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

        # A tiny fake campaign result :/ No scientific suffering today
        buffer = io.BytesIO()

        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr(
                "result.gb", "Generated plasmid"
            )
            archive.writestr(
                "dilution.csv", "plasmid;volume\nresult;10"
            )

        self.results = buffer.getvalue()

    def valid_inputs(self):
        return {
            "template": make_excel(),
            "plasmids_zip": make_zip(),
            "correspondence": make_csv(),
            "concentration": 200,
        }

    def save_results(self):
        token = "test-campaign-token"

        cache.set(
            f"campaign:{token}",
            self.results,
            timeout=900,
        )

        session = self.client.session
        session["campaign_result_token"] = token
        session.save()

        return token

    def test_simulation_page(self):
        response = self.client.get(
            reverse("campaigns:simulate")
        )

        self.assertEqual(response.status_code, 200)

        self.assertTemplateUsed(
            response, "campaigns/simulate.html"
        )

        self.assertContains(response, "Run Simulation")

    @patch("campaigns.views.run_campaign")
    def test_missing_inputs(self, mock_run):
        response = self.client.post(
            reverse("campaigns:simulate"),
            {"concentration": 200},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "template", response.context["form"].errors
        )

        mock_run.assert_not_called()

    @patch("campaigns.views.run_campaign")
    def test_successful_campaign(self, mock_run):
        mock_run.return_value = self.results

        response = self.client.post(
            reverse("campaigns:simulate"),
            self.valid_inputs(),
        )

        self.assertRedirects(
            response, reverse("campaigns:result")
        )

        mock_run.assert_called_once()

        token = self.client.session["campaign_result_token"]

        self.assertEqual(
            cache.get(f"campaign:{token}"),
            self.results,
        )

    @patch("campaigns.views.run_campaign")
    def test_simulation_error_display(self, mock_run):
        mock_run.side_effect = RuntimeError(
            "A required plasmid sequence could not be found."
        )

        response = self.client.post(
            reverse("campaigns:simulate"),
            self.valid_inputs(),
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            "A required plasmid sequence could not be found.",
        )

        self.assertNotContains(response, "Traceback")

    def test_result_page(self):
        self.save_results()

        response = self.client.get(
            reverse("campaigns:result")
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.context["plasmid_count"], 1
        )

        self.assertEqual(
            response.context["file_count"], 2
        )

        self.assertContains(response, "result.gb")

    def test_download_complete_zip(self):
        self.save_results()

        response = self.client.get(
            reverse("campaigns:download_results")
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response["Content-Type"], "application/zip"
        )

        self.assertIn(
            "campaign_results.zip",
            response["Content-Disposition"],
        )

        self.assertEqual(response.content, self.results)

    def test_download_individual_plasmid(self):
        self.save_results()

        response = self.client.get(
            reverse(
                "campaigns:download_plasmid",
                args=["result.gb"],
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.content, b"Generated plasmid"
        )

        self.assertIn(
            "result.gb",
            response["Content-Disposition"],
        )

    def test_nonexistent_plasmid(self):
        self.save_results()

        response = self.client.get(
            reverse(
                "campaigns:download_plasmid",
                args=["missing.gb"],
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_invalid_download_filename(self):
        self.save_results()

        # Nice try, but this endpoint is for GenBank files
        response = self.client.get(
            reverse(
                "campaigns:download_plasmid",
                args=["dilution.csv"],
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_missing_session(self):
        response = self.client.get(
            reverse("campaigns:result")
        )

        self.assertEqual(response.status_code, 404)

    def test_expired_results(self):
        token = self.save_results()

        # Simulate cache expiration without waiting 15 minutes
        cache.delete(f"campaign:{token}")

        response = self.client.get(
            reverse("campaigns:result")
        )

        self.assertEqual(response.status_code, 404)

    def test_session_isolation(self):
        self.save_results()

        # Other users' plasmids are none of our business :)
        other_client = Client()

        urls = [
            reverse("campaigns:result"),
            reverse("campaigns:download_results"),
            reverse(
                "campaigns:download_plasmid",
                args=["result.gb"],
            ),
        ]

        for url in urls:
            with self.subTest(url=url):
                response = other_client.get(url)

                self.assertEqual(
                    response.status_code, 404
                )
    @patch("campaigns.views.run_campaign")
    def test_internal_error_is_hidden(self, mock_run):
        mock_run.side_effect = OSError(
            "Permission denied: /private/server/file"
        )

        with self.assertLogs("campaigns.views", level="ERROR"):
            response = self.client.post(
                reverse("campaigns:simulate"),
                self.valid_inputs(),
            )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            "An error occurred while processing your files.",
        )

        self.assertNotContains(
            response,
            "/private/server/file",
        )

    @patch("campaigns.views.run_campaign")
    def test_oversized_results(self, mock_run):
        mock_run.return_value = b"x" * (20 * 1024 * 1024 + 1)

        response = self.client.post(
            reverse("campaigns:simulate"),
            self.valid_inputs(),
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            "The results archive is too large.",
        )

        self.assertNotIn(
            "campaign_result_token",
            self.client.session,
        )