from io import StringIO

from Bio import SeqIO
from Bio.Seq import Seq
from Bio.SeqFeature import FeatureLocation, SeqFeature
from Bio.SeqRecord import SeqRecord
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import AnonymousUser

from plasmids.models import Plasmid, Collection, CollectionPlasmid
from .filters import ALL_ENZYMES, RESTRICTION_ENZYMES, search_plasmids
from .forms import PlasmidSearchForm
from .genbank_info import parse_genbank, sequence_stats
from .views import RESULTS_PER_PAGE


class PlasmidTestMixin:
    def create_plasmid(self, name, sequence="", plasmid_type="", collection=None):
        plasmid = Plasmid.objects.create(identifier=f"id-{name}", name=name,
                                     sequence=sequence, plasmid_type=plasmid_type)
        if collection is None:
            collection, _ = Collection.objects.get_or_create(name="Public test", is_public=True)
        CollectionPlasmid.objects.create(collection=collection, plasmid=plasmid)
        return plasmid


class PlasmidSearchFormTests(PlasmidTestMixin, TestCase):
    def test_empty_form_is_valid_and_leaves_filters_unset(self):
        form = PlasmidSearchForm(data={}, user=AnonymousUser())

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["motif"], "")
        self.assertEqual(form.cleaned_data["restriction_sites"], [])

    def test_motif_is_trimmed_and_normalized_to_uppercase(self):
        form = PlasmidSearchForm(data={"motif": " ac gt "}, user=AnonymousUser())

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["motif"], "ACGT")

    def test_non_dna_motifs_are_rejected(self):
        for motif in ("ACNT", "ACGU", "123", "A-G"):
            with self.subTest(motif=motif):
                form = PlasmidSearchForm(data={"motif": motif}, user=AnonymousUser())

                self.assertFalse(form.is_valid())
                self.assertIn("motif", form.errors)

    def test_type_choices_include_existing_non_empty_types_only(self):
        self.create_plasmid("one", plasmid_type="Assembly")
        self.create_plasmid("two", plasmid_type="Cloning")
        self.create_plasmid("three", plasmid_type="Assembly")
        self.create_plasmid("four", plasmid_type="")

        form = PlasmidSearchForm(user=AnonymousUser())

        self.assertEqual(
            form.fields["plasmid_type"].choices,
            [("", "All types"), ("Assembly", "Assembly"), ("Cloning", "Cloning")],
        )

    def test_unknown_type_and_restriction_enzyme_choices_are_rejected(self):
        for data, field in (
            ({"plasmid_type": "Unknown"}, "plasmid_type"),
            ({"restriction_sites": ["Unknown"]}, "restriction_sites"),
        ):
            with self.subTest(field=field):
                form = PlasmidSearchForm(data=data, user=AnonymousUser())

                self.assertFalse(form.is_valid())
                self.assertIn(field, form.errors)

    def test_each_configured_restriction_enzyme_is_a_valid_choice(self):
        for enzyme in RESTRICTION_ENZYMES:
            with self.subTest(enzyme=enzyme):
                form = PlasmidSearchForm(data={"restriction_sites": [enzyme]}, user=AnonymousUser())

                self.assertTrue(form.is_valid(), form.errors)

        all_form = PlasmidSearchForm(data={"restriction_sites": [ALL_ENZYMES]}, user=AnonymousUser())
        self.assertTrue(all_form.is_valid(), all_form.errors)


class PlasmidSearchFilterTests(PlasmidTestMixin, TestCase):
    def setUp(self):
        self.alpha = self.create_plasmid(
            "Alpha pYTK", "AAAAAAGCTTGAATTC", "Assembly"
        )
        self.beta = self.create_plasmid(
            "Beta", "AAAAGGTCTCCCC", "Cloning"
        )
        self.gamma = self.create_plasmid("Gamma", "CCCCCCCC", "Assembly")

    def run_search(self, **filters):
        data = {
            "name": "",
            "motif": "",
            "plasmid_type": "",
            "restriction_sites": [],
        }
        data.update(filters)
        user = AnonymousUser()
        form = PlasmidSearchForm(data=data, user=user)
        self.assertTrue(form.is_valid(), form.errors)
        return list(search_plasmids(form.cleaned_data, user=user))

    def test_no_filters_returns_all_plasmids_in_name_order(self):
        self.assertEqual(
            [plasmid.name for plasmid in self.run_search()],
            ["Alpha pYTK", "Beta", "Gamma"],
        )

    def test_name_filter_is_partial_and_case_insensitive(self):
        self.assertEqual(
            [plasmid.pk for plasmid in self.run_search(name="alpha py")],
            [self.alpha.pk],
        )

    def test_motif_matches_forward_and_reverse_complement_strands(self):
        self.assertEqual(
            [plasmid.pk for plasmid in self.run_search(motif="AAGC")],
            [self.alpha.pk],
        )

    def test_plasmid_type_filter_matches_exact_type(self):
        self.assertEqual(
            {plasmid.pk for plasmid in self.run_search(plasmid_type="Assembly")},
            {self.alpha.pk, self.gamma.pk},
        )

    def test_restriction_site_filter_matches_selected_enzymes(self):
        cases = (
            (["EcoRI"], {self.alpha.pk}),
            (["BsaI"], {self.beta.pk}),
            (["EcoRI", "BsaI"], {self.alpha.pk, self.beta.pk}),
            ([ALL_ENZYMES], {self.alpha.pk, self.beta.pk}),
        )
        for enzymes, expected_ids in cases:
            with self.subTest(enzymes=enzymes):
                results = self.run_search(restriction_sites=enzymes)

                self.assertEqual({plasmid.pk for plasmid in results}, expected_ids)

    def test_multiple_filters_are_combined_with_and(self):
        results = self.run_search(
            name="alpha",
            motif="AAGC",
            plasmid_type="Assembly",
            restriction_sites=["EcoRI"],
        )

        self.assertEqual([plasmid.pk for plasmid in results], [self.alpha.pk])
        self.assertEqual(
            self.run_search(name="alpha", plasmid_type="Cloning"),
            [],
        )


class PlasmidSearchViewTests(PlasmidTestMixin, TestCase):
    def setUp(self):
        self.alpha = self.create_plasmid("Alpha", "AAAA", "A")
        self.beta = self.create_plasmid("Beta", "AAAGG", "Z")
        self.gamma = self.create_plasmid("Gamma", "GGGGGG", "A")

    def result_names(self, **params):
        response = self.client.get(reverse("search:results"), params)
        self.assertEqual(response.status_code, 200)
        return response, [plasmid.name for plasmid in response.context["page"].object_list]

    def test_search_page_renders_search_form(self):
        response = self.client.get(reverse("search:search"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'action="/search/results/"')
        self.assertContains(response, 'name="motif"')

    def test_results_page_without_filters_returns_all_results(self):
        response, names = self.result_names()

        self.assertEqual(names, ["Alpha", "Beta", "Gamma"])
        self.assertEqual(response.context["total"], 3)
        self.assertEqual(response.context["sort"], "name")
        self.assertEqual(response.context["direction"], "asc")

    def test_invalid_motif_returns_form_errors_without_running_search(self):
        response = self.client.get(
            reverse("search:results"), {"motif": "ACNX"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("motif", response.context["form"].errors)
        self.assertNotIn("page", response.context)
        self.assertContains(response, "The motif must contain only A, C, G, and T.")

    def test_invalid_choice_returns_form_errors(self):
        response = self.client.get(
            reverse("search:results"),
            {"plasmid_type": "not-a-type", "restriction_sites": "not-an-enzyme"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("plasmid_type", response.context["form"].errors)
        self.assertIn("restriction_sites", response.context["form"].errors)
        self.assertNotIn("page", response.context)

    def test_sorting_supports_each_sort_field_and_direction(self):
        expected = {
            ("name", "asc"): ["Alpha", "Beta", "Gamma"],
            ("name", "desc"): ["Gamma", "Beta", "Alpha"],
            ("type", "asc"): ["Alpha", "Gamma", "Beta"],
            ("type", "desc"): ["Beta", "Alpha", "Gamma"],
            ("length", "asc"): ["Alpha", "Beta", "Gamma"],
            ("length", "desc"): ["Gamma", "Beta", "Alpha"],
            ("gc", "asc"): ["Alpha", "Beta", "Gamma"],
            ("gc", "desc"): ["Gamma", "Beta", "Alpha"],
        }
        for (sort, direction), names_expected in expected.items():
            with self.subTest(sort=sort, direction=direction):
                response, names = self.result_names(sort=sort, dir=direction)

                self.assertEqual(names, names_expected)
                self.assertEqual(response.context["sort"], sort)
                self.assertEqual(response.context["direction"], direction)

    def test_invalid_sort_and_direction_fall_back_to_name_ascending(self):
        response, names = self.result_names(sort="sql-injection", dir="sideways")

        self.assertEqual(names, ["Alpha", "Beta", "Gamma"])
        self.assertEqual(response.context["sort"], "name")
        self.assertEqual(response.context["direction"], "asc")

    def test_page_parameter_handles_non_numeric_and_out_of_range_values(self):
        self.create_plasmid("Delta", "AAAAAAA", "A")
        response, names = self.result_names(page="not-a-number")
        self.assertEqual(names, ["Alpha", "Beta", "Delta", "Gamma"])
        self.assertEqual(response.context["page"].number, 1)

        response, names = self.result_names(page="999")
        self.assertEqual(names, ["Alpha", "Beta", "Delta", "Gamma"])
        self.assertEqual(response.context["page"].number, 1)

    def test_pagination_limits_results_and_preserves_filters(self):
        for index in range(RESULTS_PER_PAGE + 1):
            self.create_plasmid(f"Item {index:02}", "AAAA", "Paged")

        response = self.client.get(
            reverse("search:results"),
            {"plasmid_type": "Paged", "sort": "name", "page": "2"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total"], RESULTS_PER_PAGE + 1)
        self.assertEqual(len(response.context["page"].object_list), 1)
        self.assertEqual(response.context["page"].number, 2)
        self.assertIn("plasmid_type=Paged", response.context["querystring"])
        self.assertNotIn("page=", response.context["querystring"])

    def test_empty_search_result_displays_no_results(self):
        response = self.client.get(
            reverse("search:results"), {"name": "does-not-exist"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total"], 0)
        self.assertContains(response, "No results found.")


class PlasmidDetailAndFastaViewTests(PlasmidTestMixin, TestCase):
    def test_detail_page_handles_sequence_and_missing_genbank(self):
        plasmid = self.create_plasmid("Detailed", "acgt" * 17, "Assembly")

        response = self.client.get(
            reverse("search:plasmid_detail", args=[plasmid.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["length"], 68)
        self.assertEqual(response.context["gc"], 50.0)
        self.assertEqual(response.context["lines"][0], (1, "ACGT" * 15))
        self.assertEqual(response.context["lines"][1], (61, "ACGT" * 2))
        self.assertEqual(response.context["general"], {})
        self.assertEqual(response.context["features"], [])
        self.assertEqual(response.context["sites"], [])

    def test_detail_page_handles_empty_sequence_and_invalid_genbank(self):
        plasmid = self.create_plasmid("Empty", "", "Unknown")
        plasmid.genbank = "not a GenBank record"
        plasmid.save()

        response = self.client.get(
            reverse("search:plasmid_detail", args=[plasmid.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["length"], 0)
        self.assertIsNone(response.context["gc"])
        self.assertEqual(response.context["lines"], [])
        self.assertEqual(response.context["general"], {})

    def test_detail_and_fasta_return_404_for_unknown_plasmid(self):
        for url_name in ("search:plasmid_detail", "search:plasmid_fasta"):
            with self.subTest(url_name=url_name):
                response = self.client.get(reverse(url_name, args=[999999]))

                self.assertEqual(response.status_code, 404)

    def test_fasta_download_has_header_content_type_and_wrapped_sequence(self):
        sequence = "A" * 60 + "CGT"
        plasmid = self.create_plasmid("FASTA plasmid", sequence)

        response = self.client.get(
            reverse("search:plasmid_fasta", args=[plasmid.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/plain")
        self.assertEqual(
            response["Content-Disposition"],
            'attachment; filename="FASTA plasmid.fasta"',
        )
        self.assertEqual(
            response.content.decode(),
            f">FASTA plasmid\n{'A' * 60}\nCGT\n",
        )


class GenbankInfoTests(TestCase):
    def test_sequence_stats_handles_empty_and_non_empty_sequences(self):
        self.assertEqual(sequence_stats(""), (0, None, []))

        length, gc, sites = sequence_stats("GAATTC")

        self.assertEqual(length, 6)
        self.assertEqual(gc, 33.3)
        self.assertIn(("EcoRI", 1), sites)

    def test_parse_genbank_returns_none_for_malformed_input(self):
        self.assertIsNone(parse_genbank("not a GenBank record"))

    def test_parse_genbank_extracts_record_and_feature_metadata(self):
        record = SeqRecord(
            Seq("GAATTCGCGT"),
            id="TEST001",
            name="TEST001",
            description="Test plasmid",
        )
        record.annotations["molecule_type"] = "DNA"
        record.annotations["topology"] = "circular"
        record.annotations["date"] = "01-JAN-2020"
        record.features = [
            SeqFeature(
                FeatureLocation(0, 6, strand=1),
                type="gene",
                qualifiers={"label": ["test gene"]},
            )
        ]
        handle = StringIO()
        SeqIO.write(record, handle, "genbank")

        parsed = parse_genbank(handle.getvalue())

        self.assertIsNotNone(parsed)
        general, features, sites = parsed
        self.assertEqual(general["molecule_type"], "DNA")
        self.assertEqual(general["topology"], "circular")
        self.assertEqual(
            features,
            [{
                "type": "gene",
                "label": "test gene",
                "start": 1,
                "end": 6,
                "length": 6,
                "strand": "+",
            }],
        )
        self.assertTrue(any(site["enzyme"] == "EcoRI" for site in sites))


class PrivacyTests(PlasmidTestMixin, TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        User = get_user_model()
        self.owner = User.objects.create_user(email="o@x.fr", password="pw", first_name="Owner", last_name="Test")
        self.other = User.objects.create_user(email="t@x.fr", password="pw", first_name="Other", last_name="User")
        private = Collection.objects.create(name="Mine", is_public=False, owner=self.owner)
        self.secret = self.create_plasmid("Secret", "AAAA", "Z", collection=private)

    def names(self):
        r = self.client.get(reverse("search:results"))
        return [p.name for p in r.context["page"].object_list]

    def test_anonymous_cannot_see_private_plasmid(self):
        self.assertNotIn("Secret", self.names())
        r = self.client.get(reverse("search:plasmid_detail", args=[self.secret.pk]))
        self.assertEqual(r.status_code, 404)
        r = self.client.get(reverse("search:plasmid_fasta", args=[self.secret.pk]))
        self.assertEqual(r.status_code, 404)

    def test_other_user_cannot_see_private_plasmid(self):
        self.client.force_login(self.other)
        self.assertNotIn("Secret", self.names())

    def test_owner_sees_private_plasmid(self):
        self.client.force_login(self.owner)
        self.assertIn("Secret", self.names())