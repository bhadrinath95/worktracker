from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import UserProfile


class AuthenticationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="alice",
            password="StrongPass123!",
        )

    def test_login_redirects_authenticated_user_to_home(self):
        response = self.client.post(
            reverse("login"),
            {"username": "alice", "password": "StrongPass123!"},
        )
        self.assertRedirects(response, reverse("tracker:home"), fetch_redirect_response=False)
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

    def test_login_rejects_invalid_credentials(self):
        response = self.client.post(
            reverse("login"),
            {"username": "alice", "password": "wrong"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Incorrect username or password")

    def test_register_creates_user_and_redirects_to_login(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "bob",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertRedirects(response, reverse("login"), fetch_redirect_response=False)
        self.assertTrue(User.objects.filter(username="bob").exists())

    def test_logout_requires_post_and_clears_session(self):
        self.client.login(username="alice", password="StrongPass123!")
        get_response = self.client.get(reverse("logout"))
        self.assertEqual(get_response.status_code, 200)

        post_response = self.client.post(reverse("logout"))
        self.assertRedirects(post_response, reverse("login"), fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_private_access_unlocks_session_with_profile_password(self):
        UserProfile.objects.create(
            user=self.user,
            special_privilege_password="secret",
        )
        self.client.login(username="alice", password="StrongPass123!")
        response = self.client.post(
            reverse("private_access", args=["tracker:task_list"]),
            {"password": "secret"},
        )
        self.assertRedirects(
            response,
            reverse("tracker:task_list") + "?view=private",
            fetch_redirect_response=False,
        )
        self.assertTrue(self.client.session["private_access"])
