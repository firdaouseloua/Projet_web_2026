import zipfile

from django.test import TestCase

from plasmids.models import Collection, Plasmid, CollectionPlasmid

from .collection_utils import collection_to_zip

import io

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import Workbook

from .forms import CampaignForm

from unittest.mock import patch
from django.urls import reverse


class CollectionExportTests(TestCase):

    def setUp(self):
        self.collection = Collection.objects.create(
            name="Test collection",
            is_public=True,
        )

    def add_plasmid(self, identifier, genbank="LOCUS test"):
        plasmid = Plasmid.objects.create(
            identifier=identifier,
            name=identifier,
            sequence="ATGC",
            genbank=genbank,
        )

        CollectionPlasmid.objects.create(
            collection=self.collection,
            plasmid=plasmid,
            filename=f"{identifier}.gb",
        )

        return plasmid

    def test_valid_collection_export(self):
        self.add_plasmid("pTEST001")
        self.add_plasmid("pTEST002")

        result = collection_to_zip(self.collection)

        with zipfile.ZipFile(result) as archive:
            self.assertIsNone(archive.testzip())

            self.assertCountEqual(
                archive.namelist(),
                ["pTEST001.gb", "pTEST002.gb"],
            )

    def test_genbank_content_preserved(self):
        # Keep the original annotations! No creative rewriting here :)
        content = (
            "LOCUS test\n"
            "FEATURES\n"
            "ORIGIN\n"
            "//\n"
        )

        self.add_plasmid("pTEST001", genbank=content)

        result = collection_to_zip(self.collection)

        with zipfile.ZipFile(result) as archive:
            self.assertEqual(
                archive.read("pTEST001.gb"),
                content.encode("utf-8"),
            )

    def test_empty_collection(self):
        with self.assertRaisesRegex(ValueError, "no plasmids"):
            collection_to_zip(self.collection)

    def test_missing_genbank(self):
        self.add_plasmid("pTEST001", genbank="")

        with self.assertRaisesRegex(ValueError, "Missing GenBank"):
            collection_to_zip(self.collection)

    def test_duplicate_identifiers(self):
        self.add_plasmid("pTEST001")
        self.add_plasmid("pTEST001", genbank="Another GenBank")

        with self.assertRaisesRegex(ValueError, "Duplicate"):
            collection_to_zip(self.collection)

    def test_unsafe_plasmid_identifier(self):
        # Plasmids are not allowed to escape their ZIP :)
        self.add_plasmid("../pTEST001")

        with self.assertRaisesRegex(ValueError, "Invalid plasmid"):
            collection_to_zip(self.collection)
            
            
class CollectionFormTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()

        def create_user(name):
            # Our custom user model deserves some flexibility :)
            model_fields = {
                field.name for field in User._meta.fields
            }

            data = {
                User.USERNAME_FIELD: f"{name}@example.com",
            }

            if "email" in model_fields:
                data["email"] = f"{name}@example.com"

            if "username" in model_fields:
                data["username"] = name

            user = User(**data)
            user.set_unusable_password()
            user.save()

            return user

        cls.owner = create_user("collection_owner")
        cls.other_user = create_user("other_user")

        cls.public_collection = Collection.objects.create(
            name="Public collection",
            is_public=True,
        )

        cls.private_collection = Collection.objects.create(
            name="Private collection",
            is_public=False,
            owner=cls.owner,
        )

    def make_form(self, user=None, collection=None, **overrides):
        # A tiny Excel workbook is enough for form validation
        workbook = Workbook()
        buffer = io.BytesIO()
        workbook.save(buffer)
        workbook.close()

        data = {
            "plasmid_source": "collection",
            "concentration": 200,
        }

        if collection is not None:
            data["collection"] = collection.pk

        data.update(overrides)

        files = {
            "template": SimpleUploadedFile(
                "campaign.xlsx",
                buffer.getvalue(),
            ),
            "correspondence": SimpleUploadedFile(
                "mapping.csv",
                b"pID;name\npTEST001;Part1\n",
            ),
        }

        return CampaignForm(
            data=data,
            files=files,
            user=user,
        )

    def test_public_collection_anonymous(self):
        form = self.make_form(
            user=AnonymousUser(),
            collection=self.public_collection,
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_public_collection_authenticated(self):
        form = self.make_form(
            user=self.other_user,
            collection=self.public_collection,
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_private_collection_owner(self):
        form = self.make_form(
            user=self.owner,
            collection=self.private_collection,
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_private_collection_other_user(self):
        # Nice try, but this collection belongs to someone else :)
        form = self.make_form(
            user=self.other_user,
            collection=self.private_collection,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("collection", form.errors)

    def test_private_collection_anonymous(self):
        form = self.make_form(
            user=AnonymousUser(),
            collection=self.private_collection,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("collection", form.errors)

    def test_missing_collection(self):
        form = self.make_form(user=self.owner)

        self.assertFalse(form.is_valid())
        self.assertIn("collection", form.errors)

    def test_missing_zip_in_upload_mode(self):
        form = self.make_form(
            user=self.owner,
            plasmid_source="upload",
        )

        self.assertFalse(form.is_valid())
        self.assertIn("plasmids_zip", form.errors)

    def test_both_plasmid_sources(self):
        form = self.make_form(
            user=self.owner,
            collection=self.public_collection,
        )

        buffer = io.BytesIO()

        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("pTEST001.gb", "LOCUS test")

        form.files["plasmids_zip"] = SimpleUploadedFile(
            "plasmids.zip",
            buffer.getvalue(),
        )

        self.assertFalse(form.is_valid())
        self.assertIn("plasmids_zip", form.errors)


class CollectionViewTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()

        cls.owner = User.objects.create_user(
            email="owner@example.com",
            password="test-password",
            first_name="Collection",
            last_name="Owner",
        )

        cls.other_user = User.objects.create_user(
            email="other@example.com",
            password="test-password",
            first_name="Other",
            last_name="User",
        )

        cls.public_collection = Collection.objects.create(
            name="Public collection",
            is_public=True,
        )

        cls.private_collection = Collection.objects.create(
            name="Private collection",
            is_public=False,
            owner=cls.owner,
        )

        cls.incomplete_collection = Collection.objects.create(
            name="Incomplete collection",
            is_public=True,
        )

        plasmid = Plasmid.objects.create(
            identifier="pTEST001",
            name="Test plasmid",
            sequence="ATGC",
            genbank="LOCUS test\nFEATURES\nORIGIN\n//\n",
        )

        for collection in (
            cls.public_collection,
            cls.private_collection,
        ):
            CollectionPlasmid.objects.create(
                collection=collection,
                plasmid=plasmid,
                filename="pTEST001.gb",
            )

        missing_genbank = Plasmid.objects.create(
            identifier="pTEST002",
            name="Incomplete plasmid",
            sequence="ATGC",
            genbank="",
        )

        CollectionPlasmid.objects.create(
            collection=cls.incomplete_collection,
            plasmid=missing_genbank,
            filename="pTEST002.gb",
        )

    def campaign_data(self, collection):
        workbook = Workbook()
        buffer = io.BytesIO()

        workbook.save(buffer)
        workbook.close()

        return {
            "plasmid_source": "collection",
            "collection": collection.pk,
            "concentration": "200",
            "template": SimpleUploadedFile(
                "campaign.xlsx",
                buffer.getvalue(),
            ),
            "correspondence": SimpleUploadedFile(
                "mapping.csv",
                b"pID;name\npTEST001;Part1\n",
            ),
        }

    def fake_simulation(self, **kwargs):
        # Check what actually reaches the runner
        # No need to summon InSillyClo for every Django test 

        with zipfile.ZipFile(
            kwargs["plasmids_zip"]
        ) as archive:

            self.assertEqual(
                archive.namelist(),
                ["pTEST001.gb"],
            )

            self.assertEqual(
                archive.read("pTEST001.gb"),
                b"LOCUS test\nFEATURES\nORIGIN\n//\n",
            )

        buffer = io.BytesIO()

        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr(
                "pRESULT001.gb",
                "Generated test plasmid",
            )

        return buffer.getvalue()

    def test_collection_choices_for_owner(self):
        self.client.force_login(self.owner)

        response = self.client.get(
            reverse("campaigns:simulate")
        )

        self.assertEqual(response.status_code, 200)

        queryset = response.context[
            "form"
        ].fields["collection"].queryset

        self.assertIn(self.public_collection, queryset)
        self.assertIn(self.private_collection, queryset)

    @patch("campaigns.views.run_campaign")
    def test_public_collection_simulation(self, mock_run):
        mock_run.side_effect = self.fake_simulation

        response = self.client.post(
            reverse("campaigns:simulate"),
            self.campaign_data(self.public_collection),
        )

        self.assertRedirects(
            response,
            reverse("campaigns:result"),
        )

        mock_run.assert_called_once()

        download = self.client.get(
            reverse("campaigns:download_results")
        )

        self.assertEqual(download.status_code, 200)

        with zipfile.ZipFile(
            io.BytesIO(download.content)
        ) as archive:

            self.assertIn(
                "pRESULT001.gb",
                archive.namelist(),
            )

    @patch("campaigns.views.run_campaign")
    def test_private_collection_owner_simulation(
        self, mock_run
    ):
        self.client.force_login(self.owner)
        mock_run.side_effect = self.fake_simulation

        response = self.client.post(
            reverse("campaigns:simulate"),
            self.campaign_data(self.private_collection),
        )

        self.assertRedirects(
            response,
            reverse("campaigns:result"),
        )

        mock_run.assert_called_once()

    @patch("campaigns.views.run_campaign")
    def test_private_collection_forbidden_other_user(
        self, mock_run
    ):
        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse("campaigns:simulate"),
            self.campaign_data(self.private_collection),
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "collection",
            response.context["form"].errors,
        )

        mock_run.assert_not_called()

    @patch("campaigns.views.run_campaign")
    def test_private_collection_forbidden_anonymous(
        self, mock_run
    ):
        response = self.client.post(
            reverse("campaigns:simulate"),
            self.campaign_data(self.private_collection),
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "collection",
            response.context["form"].errors,
        )

        mock_run.assert_not_called()

    @patch("campaigns.views.run_campaign")
    def test_incomplete_collection_simulation(
        self, mock_run
    ):
        response = self.client.post(
            reverse("campaigns:simulate"),
            self.campaign_data(
                self.incomplete_collection
            ),
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "Missing GenBank",
            str(
                response.context[
                    "form"
                ].non_field_errors()
            ),
        )

        mock_run.assert_not_called()