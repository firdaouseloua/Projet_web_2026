from django.test import TestCase
from django.urls import reverse


class CampaignTutorialTests(TestCase):

    # A tutorial that doesn't load isn't particularly helpful :)

    def test_simulation_tutorial_page(self):
        response = self.client.get(
            reverse("tutorial:step3")
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "step3.html")

    def test_simulation_tutorial_content(self):
        response = self.client.get(
            reverse("tutorial:step3")
        )

        self.assertContains(response, "Starter files")
        self.assertContains(response, "Configure your campaign")
        self.assertContains(response, "Dilution parameters")
        self.assertContains(response, "Individual plasmid concentrations")
        self.assertContains(response, "PCR primer pairs")

    def test_results_tutorial_page(self):
        response = self.client.get(
            reverse("tutorial:step4")
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "step4.html")

    def test_results_tutorial_content(self):
        response = self.client.get(
            reverse("tutorial:step4")
        )

        self.assertContains(response, "GenBank files")
        self.assertContains(response, "Dilution tables")
        self.assertContains(response, "Complete results")
        self.assertContains(response, "15 minutes")

    def test_simulation_link(self):
        response = self.client.get(
            reverse("tutorial:step3")
        )

        self.assertContains(
            response,
            reverse("campaigns:simulate"),
        )

    def test_run_another_simulation_link(self):
        response = self.client.get(
            reverse("tutorial:step4")
        )

        self.assertContains(
            response,
            reverse("campaigns:simulate"),
        )

    def test_tutorial_navigation(self):
        step3 = self.client.get(
            reverse("tutorial:step3")
        )

        step4 = self.client.get(
            reverse("tutorial:step4")
        )

        self.assertContains(
            step3,
            reverse("tutorial:step4"),
        )

        self.assertContains(
            step4,
            reverse("tutorial:step3"),
        )