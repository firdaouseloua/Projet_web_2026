import io
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django import forms

from campaigns.forms import CampaignForm
from campaigns.runner import run_campaign


def make_zip(files):
    buffer = io.BytesIO()

    with zipfile.ZipFile(
        buffer,
        "w",
        zipfile.ZIP_DEFLATED,
    ) as archive:
        for name, content in files.items():
            archive.writestr(name, content)

    return buffer.getvalue()


class ExcelSecurityTests(SimpleTestCase):

    def test_large_decompressed_excel_rejected(self):
        template = SimpleUploadedFile(
            "campaign.xlsx",
            make_zip({"xl/workbook.xml": b"x" * 100}),
        )

        form = CampaignForm()
        form.cleaned_data = {"template": template}

        # Small test limit, no need to destroy our RAM for a test :)
        with patch(
            "campaigns.forms.MAX_XLSX_UNCOMPRESSED_SIZE",
            50,
        ), patch("campaigns.forms.load_workbook") as loader:

            with self.assertRaisesMessage(
                forms.ValidationError,
                "The decompressed Excel template is too large.",
            ):
                form.clean_template()

            loader.assert_not_called()

    def test_excel_with_too_many_entries_rejected(self):
        template = SimpleUploadedFile(
            "campaign.xlsx",
            make_zip({
                "file1.xml": b"test",
                "file2.xml": b"test",
            }),
        )

        form = CampaignForm()
        form.cleaned_data = {"template": template}

        with patch(
            "campaigns.forms.MAX_XLSX_MEMBERS",
            1,
        ):
            with self.assertRaisesMessage(
                forms.ValidationError,
                "The decompressed Excel template is too large.",
            ):
                form.clean_template()


class ResultCacheSecurityTests(TestCase):

    def test_private_results_are_not_http_cacheable(self):
        token = "test-security-token"
        key = f"campaign:{token}"

        results = make_zip({
            "pTest.gb": b"Example GenBank content",
        })

        cache.set(key, results, timeout=60)
        self.addCleanup(cache.delete, key)

        session = self.client.session
        session["campaign_result_token"] = token
        session.save()

        urls = [
            reverse("campaigns:result"),
            reverse("campaigns:download_results"),
            reverse(
                "campaigns:download_plasmid",
                args=["pTest.gb"],
            ),
        ]

        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)

                self.assertEqual(response.status_code, 200)
                self.assertIn(
                    "no-store",
                    response.headers["Cache-Control"],
                )


class OutputSecurityTests(SimpleTestCase):

    def run_example(self):

        def fake_simulation(command, **kwargs):
            output_dir = Path(
                command[command.index("--output-dir") + 1]
            )

            (output_dir / "pTest.gb").write_bytes(b"x" * 100)

            return SimpleNamespace(
                returncode=0,
                stdout="",
                stderr="",
            )

        with patch(
            "campaigns.runner.subprocess.run",
            side_effect=fake_simulation,
        ):
            return run_campaign(
                template=SimpleUploadedFile(
                    "campaign.xlsx",
                    b"test",
                ),
                plasmids_zip=SimpleUploadedFile(
                    "plasmids.zip",
                    make_zip({"input.gb": b"test"}),
                ),
                correspondence=SimpleUploadedFile(
                    "mapping.csv",
                    b"pID;Name\npTest;Part1\n",
                ),
                concentration=200,
            )

    def test_oversized_uncompressed_results_rejected(self):
        with patch(
            "campaigns.runner.MAX_RESULT_UNCOMPRESSED_SIZE",
            50,
        ):
            with self.assertRaisesMessage(
                ValueError,
                "The simulation produced too much output.",
            ):
                self.run_example()

    def test_oversized_results_zip_rejected(self):
        with patch(
            "campaigns.runner.MAX_RESULT_ARCHIVE_SIZE",
            1,
        ):
            with self.assertRaisesMessage(
                ValueError,
                "The results archive is too large.",
            ):
                self.run_example()
