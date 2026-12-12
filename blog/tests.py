from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Blog, Word


class BlogTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("reader", password="StrongPass123!")

    def test_blog_slug_is_generated_and_unique(self):
        first = Blog.objects.create(title="Hello World", content="First")
        second = Blog.objects.create(title="Hello World", content="Second")
        self.assertEqual(first.slug, "hello-world")
        self.assertEqual(second.slug, "hello-world-1")

    def test_public_blog_detail_is_visible_without_login(self):
        blog = Blog.objects.create(title="Public", content="Visible", public=True)
        response = self.client.get(reverse("blogs:blog_detail", args=[blog.slug]))
        self.assertEqual(response.status_code, 200)

    def test_private_blog_detail_redirects_anonymous_user(self):
        blog = Blog.objects.create(title="Private", content="Hidden", public=False)
        response = self.client.get(reverse("blogs:blog_detail", args=[blog.slug]))
        self.assertEqual(response.status_code, 302)

    def test_authenticated_user_can_create_blog(self):
        self.client.login(username="reader", password="StrongPass123!")
        response = self.client.post(
            reverse("blogs:blog_create"),
            {"title": "Created", "content": "Body", "pin": False, "public": True, "personal": False},
        )
        self.assertRedirects(response, reverse("blogs:blog_list"), fetch_redirect_response=False)
        self.assertTrue(Blog.objects.filter(title="Created").exists())

    def test_word_list_separates_words_and_phases(self):
        self.client.login(username="reader", password="StrongPass123!")
        Word.objects.create(word="Alpha", meaning="One")
        Word.objects.create(word="Beta", meaning="Two", is_phase=True)
        response = self.client.get(reverse("blogs:word_list"))
        self.assertContains(response, "Alpha")
        self.assertContains(response, "Beta")
