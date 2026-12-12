from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Conversation, LunaImagePrompt, Message


class ChatTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("chat", password="StrongPass123!")
        self.client.login(username="chat", password="StrongPass123!")

    def test_conversation_slug_and_unique_duplicate_slugs(self):
        first = Conversation.objects.create(title="Daily Chat")
        second = Conversation.objects.create(title="Daily Chat")
        self.assertEqual(first.slug, "daily-chat")
        self.assertEqual(second.slug, "daily-chat-1")

    def test_conversation_create_and_detail(self):
        response = self.client.post(reverse("chat:conversation_create"), {"title": "Planning"})
        conversation = Conversation.objects.get(title="Planning")
        self.assertRedirects(
            response,
            reverse("chat:conversation_detail", args=[conversation.slug]),
            fetch_redirect_response=False,
        )
        detail = self.client.get(reverse("chat:conversation_detail", args=[conversation.slug]))
        self.assertContains(detail, "Planning")

    def test_conversation_update_changes_slug(self):
        conversation = Conversation.objects.create(title="Old")
        response = self.client.post(
            reverse("chat:conversation_update", args=[conversation.slug]),
            {"title": "New Title"},
        )
        conversation.refresh_from_db()
        self.assertEqual(conversation.title, "New Title")
        self.assertEqual(conversation.slug, "old")
        self.assertRedirects(
            response,
            reverse("chat:conversation_detail", args=[conversation.slug]),
            fetch_redirect_response=False,
        )

    def test_conversation_delete_removes_messages(self):
        conversation = Conversation.objects.create(title="Delete Me")
        Message.objects.create(
            conversation=conversation,
            role="user",
            content="Hello",
        )
        response = self.client.post(
            reverse("chat:conversation_delete", args=[conversation.slug])
        )
        self.assertFalse(Conversation.objects.filter(pk=conversation.pk).exists())
        self.assertRedirects(response, reverse("chat:conversation_list"), fetch_redirect_response=False)

    def test_luna_image_prompt_string_representation(self):
        prompt = LunaImagePrompt.objects.create(
            prompt="A sunrise",
            image_google_id="image-id",
        )
        self.assertEqual(str(prompt), "A sunrise → image-id")
