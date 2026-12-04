from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import SimpleTestCase, TestCase

from .models import Collection, Plasmid
from .template_description import parse_template
from .views import is_visible


class ParseTemplateTests(SimpleTestCase):
    def test_parse_template_extracts_settings_parts_and_construct_ids(self):
        rows = [
            ["Restriction enzyme", "BsaI"],
            ["Name", "MoClo level 1"],
            ["Output separator", ";"],
            ["", "Part name ->", "Promoter", "Coding sequence"],
            ["Output plasmid id ↓", "Output type ↓"],
            ["p001", "Level 1"],
            ["p002", "Level 2"],
        ]

        result = parse_template(rows)

        self.assertEqual(
            result,
            {
                "template_name": "MoClo level 1",
                "restriction_enzyme": "BsaI",
                "separator": ";",
                "parts": ["Promoter", "Coding sequence"],
                "output_plasmid_id": ["p001", "p002"],
            },
        )

    def test_unrecognized_template_rows_raise_validation_error(self):
        with self.assertRaises(ValidationError):
            parse_template([["Unrecognized field", "value"]])


class PlasmidModelTests(SimpleTestCase):
    def test_plasmid_string_is_its_name(self):
        plasmid = Plasmid(name="Test plasmid")

        self.assertEqual(str(plasmid), "Test plasmid")

    def test_collection_string_is_its_name(self):
        collection = Collection(name="Test collection")

        self.assertEqual(str(collection), "Test collection")


class CollectionVisibilityTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(
            email="owner@example.com",
            password="test-password",
            first_name="Collection",
            last_name="Owner",
        )
        self.otter_supremacist = user_model.objects.create_user(
            email="otter_supremacist@example.com",
            password="test-password",
            first_name="Otter",
            last_name="Supremacist",
        )
        Collection.objects.create(name="Public", is_public=True)
        Collection.objects.create(
            name="Owner private", owner=self.owner, is_public=False
        )
        Collection.objects.create(
            name="Otter private", owner=self.otter_supremacist, is_public=False
        )

    def visible_collection_names(self, user):
        return set(
            Collection.objects.filter(is_visible(user)).values_list("name", flat=True)
        )

    def test_owner_and_otter_supremacist_only_see_their_own_private_collections(self):
        self.assertEqual(
            self.visible_collection_names(self.owner),
            {"Public", "Owner private"},
        )
        self.assertEqual(
            self.visible_collection_names(self.otter_supremacist),
            {"Public", "Otter private"},
        )

    def test_anonymous_user_only_sees_public_collections(self):
        self.assertEqual(
            self.visible_collection_names(AnonymousUser()),
            {"Public"},
        )
