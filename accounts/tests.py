from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .forms import RegisterForm
from plasmids.models import CampaignTemplate, Collection


Utilisateur = get_user_model()


class RegisterFormTests(TestCase):
    def valid_data(self, **overrides):
        data = {
            "email": "alice@example.com",
            "first_name": "Alice",
            "last_name": "Martin",
            "password1": "A-strong-password-749!",
            "password2": "A-strong-password-749!",
        }
        data.update(overrides)
        return data

    def test_valid_registration_data_is_accepted(self):
        form = RegisterForm(data=self.valid_data())

        self.assertTrue(form.is_valid(), form.errors)

    def test_invalid_email_addresses_are_rejected(self):
        for email in ("not-an-email", "alice@", "alice.example.com"):
            with self.subTest(email=email):
                form = RegisterForm(data=self.valid_data(email=email))

                self.assertFalse(form.is_valid())
                self.assertIn("email", form.errors)

    def test_duplicate_email_is_rejected(self):
        Utilisateur.objects.create_user(
            email="alice@example.com",
            password="Existing-password-490!",
            first_name="Existing",
            last_name="User",
        )
        form = RegisterForm(data=self.valid_data())

        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_first_and_last_names_are_required_and_limited_to_100_characters(self):
        for field in ("first_name", "last_name"):
            with self.subTest(field=field, problem="blank"):
                form = RegisterForm(data=self.valid_data(**{field: ""}))

                self.assertFalse(form.is_valid())
                self.assertIn(field, form.errors)

            with self.subTest(field=field, problem="too long"):
                form = RegisterForm(data=self.valid_data(**{field: "a" * 101}))

                self.assertFalse(form.is_valid())
                self.assertIn(field, form.errors)

    def test_password_confirmation_must_match(self):
        form = RegisterForm(
            data=self.valid_data(password2="A-different-password-749!")
        )

        self.assertFalse(form.is_valid())
        self.assertIn("password2", form.errors)

    def test_weak_passwords_are_rejected(self):
        weak_passwords = (
            ("short", "Alice"),
            ("password", "Alice"),
            ("1234567890123456", "Alice"),
            ("VeryLongUserName123!", "VeryLongUserName"),
        )
        for password, first_name in weak_passwords:
            with self.subTest(password=password):
                form = RegisterForm(
                    data=self.valid_data(
                        first_name=first_name,
                        password1=password,
                        password2=password,
                    )
                )

                self.assertFalse(form.is_valid())
                self.assertIn("password2", form.errors)

    def test_required_fields_cannot_be_blank(self):
        for field in ("email", "first_name", "last_name", "password1", "password2"):
            with self.subTest(field=field):
                form = RegisterForm(data=self.valid_data(**{field: ""}))

                self.assertFalse(form.is_valid())
                self.assertIn(field, form.errors)


class RegisterViewTests(TestCase):
    def registration_data(self, **overrides):
        data = {
            "email": "new.user@example.com",
            "first_name": "New",
            "last_name": "User",
            "password1": "A-strong-password-749!",
            "password2": "A-strong-password-749!",
        }
        data.update(overrides)
        return data

    def test_login_page_registration_form_posts_to_register_route(self):
        response = self.client.get(reverse("login"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            f'<form method="post" action="{reverse("register")}">',
        )

    def test_register_page_renders_a_post_form_with_csrf_token(self):
        response = self.client.get(reverse("register"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<form method="post" action="/register/">')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')

    def test_valid_post_creates_user_with_hashed_password_and_logs_them_in(self):
        response = self.client.post(
            reverse("register"), self.registration_data(), follow=True
        )

        self.assertRedirects(response, reverse("welcome"))
        user = Utilisateur.objects.get(email="new.user@example.com")
        self.assertEqual(user.first_name, "New")
        self.assertEqual(user.last_name, "User")
        self.assertNotEqual(user.password, "A-strong-password-749!")
        self.assertTrue(user.check_password("A-strong-password-749!"))
        self.assertEqual(response.wsgi_request.user, user)

    def test_invalid_post_does_not_create_user_and_displays_errors(self):
        response = self.client.post(
            reverse("register"),
            self.registration_data(email="invalid-email", password2="different"),
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Utilisateur.objects.exists())
        self.assertIn("email", response.context["register_form"].errors)
        self.assertIn("password2", response.context["register_form"].errors)

    def test_registration_post_without_csrf_token_is_rejected(self):
        csrf_client = Client(enforce_csrf_checks=True)
        response = csrf_client.post(
            reverse("register"), self.registration_data()
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Utilisateur.objects.exists())

    def test_welcome_and_dashboard_require_authentication(self):
        for url_name in ("welcome", "dashboard"):
            with self.subTest(url_name=url_name):
                response = self.client.get(reverse(url_name))

                self.assertRedirects(
                    response,
                    f"{reverse('login')}?next={reverse(url_name)}",
                )

    def test_authenticated_user_cannot_register_another_account(self):
        user = Utilisateur.objects.create_user(
            email="signed.in@example.com",
            password="Existing-password-490!",
            first_name="Signed",
            last_name="In",
        )
        self.client.force_login(user)

        response = self.client.get(reverse("register"))

        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(Utilisateur.objects.count(), 1)

    def test_duplicate_email_shows_error_and_disables_form(self):
        Utilisateur.objects.create_user(
            email="a@b.com",
            first_name="A",
            last_name="B",
            password="Str0ngPass!123",
        )
        response = self.client.post(reverse("register"), {
            "email": "A@B.com",
            "first_name": "A",
            "last_name": "B",
            "password1": "Str0ngPass!123",
            "password2": "Str0ngPass!123",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This email is already assigned to a user.")
        self.assertContains(response, "<fieldset disabled>")
        self.assertEqual(Utilisateur.objects.filter(email__iexact="a@b.com").count(), 1)    

class LoginLogoutTests(TestCase):
    password = "Existing-password-490!"

    def setUp(self):
        self.user = Utilisateur.objects.create_user(
            email="bob@example.com",
            password=self.password,
            first_name="Bob",
            last_name="Durand",
        )

    def test_valid_credentials_log_the_user_in(self):
        response = self.client.post(
            reverse("login"),
            {"username": self.user.email, "password": self.password},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.session["_auth_user_id"], str(self.user.pk))

    def test_wrong_password(self):
        response = self.client.post(
            reverse("login"),
            {"username": self.user.email, "password": "wrong-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_by_post_ends_the_session(self):
        self.client.force_login(self.user)

        self.client.post(reverse("logout"))

        self.assertNotIn("_auth_user_id", self.client.session)

    def test_authenticated_user_can_open_private_pages(self):
        self.client.force_login(self.user)

        for url_name in ("welcome", "dashboard"):
            with self.subTest(url_name=url_name):
                response = self.client.get(reverse(url_name))

                self.assertEqual(response.status_code, 200)


class UserModelTests(TestCase):
    def test_create_user_is_not_staff_or_superuser(self):
        user = Utilisateur.objects.create_user(
            email="carol@example.com",
            password="Existing-password-490!",
            first_name="Carol",
            last_name="Petit",
        )

        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_create_superuser_has_admin_rights(self):
        admin = Utilisateur.objects.create_superuser(
            email="admin@example.com",
            password="Existing-password-490!",
            first_name="Ada",
            last_name="Admin",
        )

        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)


class MyCreationsTests(TestCase):
    def setUp(self):
        self.user = Utilisateur.objects.create_user(
            email="current@example.com",
            password="Existing-password-490!",
            first_name="Current",
            last_name="User",
        )
        self.other_user = Utilisateur.objects.create_user(
            email="other@example.com",
            password="Existing-password-490!",
            first_name="Other",
            last_name="User",
        )

    def test_account_icon_routes_anonymous_user_to_login_and_shows_menu_when_logged_in(self):
        anonymous_response = self.client.get(reverse("home"))
        self.assertContains(
            anonymous_response,
            f'href="{reverse("login")}" title="Login" aria-label="Login"',
        )

        self.client.force_login(self.user)
        authenticated_response = self.client.get(reverse("home"))
        self.assertContains(authenticated_response, '<details class="account-dropdown">')
        self.assertContains(
            authenticated_response,
            f'href="{reverse("my_creations")}"',
        )

    def test_my_creations_requires_login(self):
        response = self.client.get(reverse("my_creations"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('my_creations')}",
        )

    def test_my_creations_only_lists_collections_and_templates_owned_by_user(self):
        Collection.objects.create(
            name="My collection", owner=self.user, is_public=False
        )
        Collection.objects.create(
            name="Other collection", owner=self.other_user, is_public=True
        )
        CampaignTemplate.objects.create(
            name="My template", owner=self.user, is_public=False
        )
        CampaignTemplate.objects.create(
            name="Other template", owner=self.other_user, is_public=True
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("my_creations"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [collection.name for collection in response.context["collections"]],
            ["My collection"],
        )
        self.assertEqual(
            [
                campaign_template.name
                for campaign_template in response.context["campaign_templates"]
            ],
            ["My template"],
        )
        self.assertNotContains(response, "Other collection")
        self.assertNotContains(response, "Other template")

        