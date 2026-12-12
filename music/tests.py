from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Artist, Category, Music


class MusicTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("music", password="StrongPass123!")
        self.client.login(username="music", password="StrongPass123!")
        self.category = Category.objects.create(name="Rock")
        self.artist = Artist.objects.create(name="The Artist")

    def test_music_github_url(self):
        song = Music.objects.create(
            title="Song",
            category=self.category,
            fileurl="songs/song.mp3",
        )
        self.assertIn("tenctech10c/Audio/main/songs/song.mp3", song.github_url())

    def test_music_create_with_artist(self):
        response = self.client.post(
            reverse("music:music_create"),
            {
                "title": "New Song",
                "artists": [self.artist.pk],
                "category": self.category.pk,
                "fileurl": "new-song.mp3",
                "description": "Test",
            },
        )
        song = Music.objects.get(title="New Song")
        self.assertRedirects(response, reverse("music:music_list"), fetch_redirect_response=False)
        self.assertEqual(list(song.artists.all()), [self.artist])

    def test_music_filter_by_category(self):
        other_category = Category.objects.create(name="Jazz")
        Music.objects.create(title="Rock Song", category=self.category, fileurl="rock.mp3")
        Music.objects.create(title="Jazz Song", category=other_category, fileurl="jazz.mp3")
        response = self.client.get(reverse("music:music_list"), {"category": self.category.pk})
        self.assertContains(response, "Rock Song")
        self.assertNotContains(response, "Jazz Song")

    def test_artist_delete(self):
        response = self.client.post(reverse("music:artist_delete", args=[self.artist.pk]))
        self.assertRedirects(response, reverse("music:artist_list"), fetch_redirect_response=False)
        self.assertFalse(Artist.objects.filter(pk=self.artist.pk).exists())
