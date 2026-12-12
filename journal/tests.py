from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Story, Topic
from .rendering import render_story_markdown


class JournalModelTests(TestCase):
    def test_topic_absolute_url_and_string(self):
        topic = Topic.objects.create(name="Travel")
        self.assertEqual(str(topic), "Travel")
        self.assertEqual(topic.get_absolute_url(), reverse("journal:view_story", args=[topic.pk]))

    def test_story_absolute_url_and_string(self):
        topic = Topic.objects.create(name="Travel")
        story = Story.objects.create(topic=topic, heading="A Trip", description="Details")
        self.assertEqual(str(story), "A Trip")
        self.assertEqual(story.get_absolute_url(), reverse("journal:detail_story", args=[story.pk]))


class JournalViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("journal", password="StrongPass123!")
        self.client.login(username="journal", password="StrongPass123!")
        self.topic = Topic.objects.create(name="Learning")

    def test_topic_create_redirects_to_topic_stories(self):
        response = self.client.post(
            reverse("journal:create_topic"),
            {"name": "Ideas", "order_no": 1, "desktop_background_url": "", "mobile_background_url": ""},
        )
        topic = Topic.objects.get(name="Ideas")
        self.assertRedirects(
            response,
            reverse("journal:view_story", args=[topic.pk]),
            fetch_redirect_response=False,
        )

    def test_story_create_and_delete(self):
        create_response = self.client.post(
            reverse("journal:create_story"),
            {
                "topic": self.topic.pk,
                "heading": "First Story",
                "description": "# Heading",
                "order_no": 1,
                "story_datetime": "2026-12-12T06:00",
            },
        )
        story = Story.objects.get(heading="First Story")
        self.assertRedirects(
            create_response,
            reverse("journal:detail_story", args=[story.pk]),
            fetch_redirect_response=False,
        )
        delete_response = self.client.post(reverse("journal:delete_story", args=[story.pk]))
        self.assertFalse(Story.objects.filter(pk=story.pk).exists())
        self.assertRedirects(
            delete_response,
            reverse("journal:view_story", args=[self.topic.pk]),
            fetch_redirect_response=False,
        )

    def test_delete_topic_requires_post(self):
        response = self.client.get(reverse("journal:delete_topic", args=[self.topic.pk]))
        self.assertEqual(response.status_code, 405)
        self.assertTrue(Topic.objects.filter(pk=self.topic.pk).exists())


class JournalRenderingTests(TestCase):
    def test_markdown_renderer_supports_tables_and_images(self):
        html = render_story_markdown(
            "| Name |\n| --- |\n| Ada |\n\n<img src=\"portrait.png\">"
        )
        self.assertIn("<table>", html)
        self.assertIn("<img", html)