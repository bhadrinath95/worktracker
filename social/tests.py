from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from tracker.models import FileType
from .models import Comment, Like, Member, Post


class SocialTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('social-user', password='StrongPass123!')
        self.client.login(username='social-user', password='StrongPass123!')
        self.member = Member.objects.create(name='A Member')
        self.post = Post.objects.create(
            member=self.member,
            document_url='https://example.com/image.jpg',
        )

    def test_post_detects_file_type_from_url_path(self):
        image_type = FileType.objects.create(
            name='image',
            extensions='.jpg,.png',
            preview_html='',
        )
        post = Post.objects.create(
            member=self.member,
            document_url='https://example.com/photo.jpg?download=1',
        )
        self.assertEqual(post.filetype, image_type)
        self.assertEqual(post.preview_kind, 'image')

    def test_post_list_orders_newest_created_first(self):
        now = timezone.now()
        older_post = Post.objects.create(
            member=self.member,
            created_at=now - timedelta(days=1),
            document_url='',
        )
        newer_post = Post.objects.create(
            member=self.member,
            created_at=now + timedelta(days=1),
            document_url='',
        )

        response = self.client.get(reverse('social:post_list'))

        self.assertEqual(
            list(response.context['posts']),
            [newer_post, self.post, older_post],
        )

    def test_like_is_attributed_to_selected_member_and_toggles(self):
        response = self.client.post(
            reverse('social:like_post', args=[self.post.pk]),
            {'member': self.member.pk},
        )
        self.assertRedirects(
            response,
            reverse('social:post_list'),
            fetch_redirect_response=False,
        )
        self.assertEqual(Like.objects.filter(post=self.post, member=self.member).count(), 1)

        self.client.post(
            reverse('social:like_post', args=[self.post.pk]),
            {'member': self.member.pk},
        )
        self.assertFalse(Like.objects.filter(post=self.post, member=self.member).exists())

    def test_comment_uses_selected_member(self):
        self.client.post(
            reverse('social:comment_post', args=[self.post.pk]),
            {'member': self.member.pk, 'description': 'Nice post'},
        )
        self.assertTrue(Comment.objects.filter(post=self.post, member=self.member).exists())

    def test_post_and_member_forms_are_available(self):
        create_response = self.client.get(reverse('social:post_create'))
        self.assertEqual(
            create_response.status_code,
            200,
        )
        self.assertContains(create_response, 'type="datetime-local"')
        self.assertContains(
            create_response,
            timezone.localdate().strftime('%Y-%m-%d'),
        )
        self.assertEqual(
            self.client.get(reverse('social:member_list')).status_code,
            200,
        )
        post_list_response = self.client.get(reverse('social:post_list'))
        self.assertEqual(post_list_response.status_code, 200)
        self.assertContains(
            post_list_response,
            f'data-bs-target="#post-actions-{self.post.pk}"',
        )
        self.assertContains(
            post_list_response,
            f'class="collapse mb-3" id="post-actions-{self.post.pk}"',
        )

    def test_member_github_blob_image_urls_render_as_raw_urls(self):
        self.member.profile_picture_url = (
            'https://github.com/tenctech10c/Social/blob/main/Member/profile.jpg'
        )
        self.member.full_size_picture_url = (
            'https://github.com/tenctech10c/Social/blob/main/Member/full-size.png'
        )
        self.member.save()

        response = self.client.get(reverse('social:member_list'))

        self.assertContains(
            response,
            'https://raw.githubusercontent.com/tenctech10c/Social/main/Member/profile.jpg',
        )
        self.assertContains(
            response,
            'https://raw.githubusercontent.com/tenctech10c/Social/main/Member/full-size.png',
        )
        self.assertContains(
            response,
            f'data-bs-target="#member-picture-{self.member.pk}"',
        )
        self.assertContains(
            response,
            f'<img class="img-fluid social-member-full-size-image" '
            f'src="https://raw.githubusercontent.com/tenctech10c/Social/main/Member/full-size.png" '
            f'alt="A Member">',
        )
        self.assertNotContains(response, 'github.com/tenctech10c/Social/blob/')
        self.assertNotContains(response, 'target="_blank"')

    def test_member_personality_is_displayed_next_to_name(self):
        self.member.personality = 'Thoughtful'
        self.member.save()

        response = self.client.get(reverse('social:member_list'))

        self.assertContains(
            response,
            '<h2 class="h5">\n            A Member\n            '
            '<small class="text-muted fst-italic">(Thoughtful)</small>',
        )

    def test_interaction_member_choices_include_personality(self):
        self.member.personality = 'Thoughtful'
        self.member.save()

        response = self.client.get(reverse('social:post_list'))

        self.assertContains(
            response,
            f'<option value="{self.member.pk}">A Member (Thoughtful)</option>',
            count=2,
        )

    def test_post_form_member_choices_include_personality(self):
        self.member.personality = 'Thoughtful'
        self.member.save()

        response = self.client.get(reverse('social:post_create'))

        self.assertContains(
            response,
            f'<option value="{self.member.pk}">A Member (Thoughtful)</option>',
        )

    def test_post_github_blob_image_url_renders_as_raw_url(self):
        image_type = FileType.objects.create(
            name='image',
            extensions='.jpg',
            preview_html='',
        )
        self.post.document_url = (
            'https://github.com/tenctech10c/Social/blob/main/Posts/photo.jpg'
        )
        self.post.filetype = image_type
        self.post.save()

        response = self.client.get(reverse('social:post_list'))

        self.assertContains(
            response,
            '<img src="https://raw.githubusercontent.com/tenctech10c/Social/main/Posts/photo.jpg" '
            'alt="https://github.com/tenctech10c/Social/blob/main/Posts/photo.jpg">',
        )

    def test_video_preserves_social_repository_and_post_path(self):
        video_type = FileType.objects.create(
            name='video',
            extensions='.mp4',
            preview_html='',
        )
        self.post.document_url = (
            'https://github.com/tenctech10c/Social/blob/main/Post/Post2.mp4'
        )
        self.post.filetype = video_type
        self.post.save()

        response = self.client.get(reverse('social:post_list'))

        self.assertContains(
            response,
            '<source src="https://raw.githubusercontent.com/tenctech10c/Social/main/Post/Post2.mp4" '
            'type="video/mp4">',
        )

    def test_comment_shows_member_profile_picture(self):
        self.member.profile_picture_url = (
            'https://github.com/tenctech10c/Social/blob/main/Member/profile.jpg'
        )
        self.member.save()
        Comment.objects.create(
            post=self.post,
            member=self.member,
            description='A comment with an avatar',
        )

        response = self.client.get(reverse('social:post_list'))

        self.assertContains(
            response,
            '<img src="https://raw.githubusercontent.com/tenctech10c/Social/main/Member/profile.jpg" '
            'alt="A Member" class="social-comment-avatar">',
        )

    def test_post_create_update_and_delete(self):
        created_at = timezone.localtime().replace(
            year=2026,
            month=3,
            day=11,
            hour=9,
            minute=30,
            second=0,
            microsecond=0,
        )
        create_response = self.client.post(
            reverse('social:post_create'),
            {
                'description': 'A new post',
                'member': self.member.pk,
                'created_at': created_at.strftime('%Y-%m-%dT%H:%M'),
                'document_url': 'https://example.com/new.pdf',
            },
        )
        self.assertRedirects(
            create_response,
            reverse('social:post_list'),
            fetch_redirect_response=False,
        )
        post = Post.objects.get(description='A new post')
        self.assertEqual(
            timezone.localtime(post.created_at).strftime('%Y-%m-%d %H:%M'),
            '2026-03-11 09:30',
        )

        self.client.post(
            reverse('social:post_update', args=[post.pk]),
            {
                'description': 'Updated post',
                'member': self.member.pk,
                'created_at': '2026-03-12T10:45',
                'document_url': 'https://example.com/updated.pdf',
            },
        )
        post.refresh_from_db()
        self.assertEqual(post.description, 'Updated post')
        self.assertEqual(
            timezone.localtime(post.created_at).strftime('%Y-%m-%d %H:%M'),
            '2026-03-12 10:45',
        )

        self.client.post(reverse('social:post_delete', args=[post.pk]))
        self.assertFalse(Post.objects.filter(pk=post.pk).exists())

    def test_post_document_can_be_empty(self):
        self.post.document_url = ''
        self.post.save()

        response = self.client.post(
            reverse('social:post_create'),
            {
                'description': 'Text-only post',
                'member': self.member.pk,
                'created_at': '2026-03-11T09:30',
                'document_url': '',
            },
        )

        self.assertRedirects(
            response,
            reverse('social:post_list'),
            fetch_redirect_response=False,
        )
        post = Post.objects.get(description='Text-only post')
        self.assertEqual(post.document_url, '')

        list_response = self.client.get(reverse('social:post_list'))
        self.assertNotContains(list_response, 'File type not supported for preview.')
        self.assertNotContains(list_response, 'href=""')
