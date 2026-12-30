from io import BytesIO
from datetime import timedelta
from unittest.mock import patch
from urllib.parse import urlencode

from cryptography.fernet import Fernet
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from tracker.models import FileType
from .models import Comment, DocumentDraft, Like, Member, Post, PostDocument


class SocialTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('social-user', password='StrongPass123!')
        self.client.login(username='social-user', password='StrongPass123!')
        self.member = Member.objects.create(name='A Member')
        self.post = Post.objects.create(
            member=self.member,
            document_url='https://example.com/image.jpg',
        )

    def test_encrypt_page_returns_encrypted_image_without_saving_it(self):
        key = Fernet.generate_key()
        image_bytes = b'\x89PNG\r\n\x1a\nimage-data'

        with override_settings(IMAGE_ENCRYPTION_KEY=key.decode('ascii')):
            response = self.client.post(
                reverse('social:encrypt_image'),
                {
                    'image': SimpleUploadedFile('photo', image_bytes),
                    'output_filename': 'img1.png',
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/octet-stream')
        self.assertIn('img1.png.enc', response['Content-Disposition'])
        self.assertEqual(Fernet(key).decrypt(response.content), image_bytes)
        self.assertNotEqual(response.content, image_bytes)
        self.assertEqual(
            self.client.get(reverse('social:encrypt_image')).status_code,
            200,
        )

    def test_image_encryption_rejects_output_filenames_with_path_separators(self):
        response = self.client.post(
            reverse('social:encrypt_image'),
            {
                'image': SimpleUploadedFile('photo.png', b'\x89PNG\r\n\x1a\nimage-data'),
                'output_filename': '..\\img1.png',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Enter a filename without directory separators or control characters.')

    def test_image_encryption_page_rejects_non_image_uploads(self):
        response = self.client.post(
            reverse('social:encrypt_image'),
            {
                'image': SimpleUploadedFile('notes.txt', b'not an image'),
                'output_filename': 'output.png',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Choose an image whose content matches the filename extension.')

    def test_video_encryption_uses_output_extension_and_encrypts_upload(self):
        key = Fernet.generate_key()
        video_bytes = b'video content'

        with override_settings(IMAGE_ENCRYPTION_KEY=key.decode('ascii')):
            response = self.client.post(
                reverse('social:encrypt_image'),
                {
                    'image': SimpleUploadedFile('clip', video_bytes),
                    'output_filename': 'clip.webm',
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn('clip.webm.enc', response['Content-Disposition'])
        self.assertEqual(Fernet(key).decrypt(response.content), video_bytes)

    def test_image_encryption_uses_original_extension_with_given_filename(self):
        key = Fernet.generate_key()
        image_bytes = b'\x89PNG\r\n\x1a\nimage-data'

        with override_settings(IMAGE_ENCRYPTION_KEY=key.decode('ascii')):
            response = self.client.post(
                reverse('social:encrypt_image'),
                {
                    'image': SimpleUploadedFile('original-name.png', image_bytes),
                    'output_filename': 'given-name',
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn('given-name.png.enc', response['Content-Disposition'])
        self.assertEqual(Fernet(key).decrypt(response.content), image_bytes)

    def test_image_encryption_ignores_supplied_extension_and_uses_original_extension(self):
        key = Fernet.generate_key()
        image_bytes = b'\x89PNG\r\n\x1a\nimage-data'

        with override_settings(IMAGE_ENCRYPTION_KEY=key.decode('ascii')):
            response = self.client.post(
                reverse('social:encrypt_image'),
                {
                    'image': SimpleUploadedFile('original-name.png', image_bytes),
                    'output_filename': 'given-name.jpg',
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn('given-name.png.enc', response['Content-Disposition'])

    def test_image_encryption_preserves_dots_in_given_filename(self):
        key = Fernet.generate_key()
        image_bytes = b'\x89PNG\r\n\x1a\nimage-data'

        with override_settings(IMAGE_ENCRYPTION_KEY=key.decode('ascii')):
            response = self.client.post(
                reverse('social:encrypt_image'),
                {
                    'image': SimpleUploadedFile('original-name.png', image_bytes),
                    'output_filename': 'Post.14a',
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn('Post.14a.png.enc', response['Content-Disposition'])

    def test_encryption_rejects_unsupported_output_extensions(self):
        response = self.client.post(
            reverse('social:encrypt_image'),
            {
                'image': SimpleUploadedFile('video', b'video content'),
                'output_filename': 'video.avi',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Use a supported image or video extension')

    def test_image_encryption_endpoints_require_login(self):
        self.client.logout()

        for endpoint in ('social:encrypt_image', 'social:decrypt_image'):
            response = self.client.get(reverse(endpoint))
            self.assertEqual(response.status_code, 302)
            self.assertIn('/accounts/login/', response['Location'])

    def test_decrypt_image_is_authenticated_and_only_fetches_github_raw_urls(self):
        with patch('social.views.build_opener') as opener_builder:
            response = self.client.get(
                reverse('social:decrypt_image'),
                {'url': 'https://127.0.0.1/private.png.enc'},
            )
        self.assertEqual(response.status_code, 400)
        opener_builder.assert_not_called()

        image_bytes = b'\x89PNG\r\n\x1a\nimage-data'
        key = Fernet.generate_key()
        encrypted = Fernet(key).encrypt(image_bytes)
        remote_response = BytesIO(encrypted)
        remote_response.status = 200
        remote_response.headers = {}

        with patch('social.views.build_opener') as opener_builder:
            opener_builder.return_value.open.return_value = remote_response
            with override_settings(IMAGE_ENCRYPTION_KEY=key.decode('ascii')):
                response = self.client.get(
                    reverse('social:decrypt_image'),
                    {'url': 'https://raw.githubusercontent.com/user/repo/main/photo.png.enc'},
                )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'image/png')
        self.assertEqual(response['Cache-Control'], 'private, no-store')
        self.assertEqual(response.content, image_bytes)
        opener_builder.return_value.open.assert_called_once()

    def test_encrypted_image_urls_render_through_authenticated_decrypt_endpoint(self):
        image_type = FileType.objects.create(
            name='image',
            extensions='.jpg,.png',
            preview_html='',
        )
        self.post.document_url = (
            'https://github.com/user/repo/blob/main/photo.jpg.enc'
        )
        self.post.save()

        response = self.client.get(reverse('social:post_list'))
        raw_url = 'https://raw.githubusercontent.com/user/repo/main/photo.jpg.enc'
        decrypt_url = f'{reverse("social:decrypt_image")}?{urlencode({"url": raw_url})}'

        self.assertEqual(self.post.preview_kind, 'image')
        self.assertEqual(self.post.filetype, image_type)
        self.assertContains(response, f'<img src="{decrypt_url}"')

    def test_encrypted_post_document_renders_as_image_without_filetype_record(self):
        self.post.document_url = ''
        self.post.save()
        document = PostDocument.objects.create(
            post=self.post,
            url='https://raw.githubusercontent.com/user/repo/main/photo.png.enc',
        )

        response = self.client.get(reverse('social:post_list'))
        decrypt_url = (
            f'{reverse("social:decrypt_image")}?'
            f'{urlencode({"url": document.url})}'
        )

        self.assertIsNone(document.filetype)
        self.assertEqual(document.preview_kind, 'image')
        self.assertContains(response, f'<img src="{decrypt_url}"')
        self.assertNotContains(response, 'Document preview unavailable')
        self.assertNotContains(response, '>Open</a>')

    def test_encrypted_video_uses_video_preview_and_extension_content_type(self):
        self.post.document_url = 'https://raw.githubusercontent.com/user/repo/main/clip.webm.enc'
        self.post.save()

        response = self.client.get(reverse('social:post_list'))

        self.assertEqual(self.post.preview_kind, 'video')
        self.assertContains(
            response,
            '<source src="',
        )
        self.assertContains(response, 'type="video/webm">')

    def test_decrypt_encrypted_video_serves_content_type_from_extension(self):
        video_bytes = b'webm video bytes'
        key = Fernet.generate_key()
        remote_response = BytesIO(Fernet(key).encrypt(video_bytes))
        remote_response.status = 200
        remote_response.headers = {}

        with patch('social.views.build_opener') as opener_builder:
            opener_builder.return_value.open.return_value = remote_response
            with override_settings(IMAGE_ENCRYPTION_KEY=key.decode('ascii')):
                response = self.client.get(
                    reverse('social:decrypt_image'),
                    {'url': 'https://raw.githubusercontent.com/user/repo/main/clip.webm.enc'},
                )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'video/webm')
        self.assertEqual(response.content, video_bytes)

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
        self.assertTrue(post.public_view)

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

    def test_member_profile_orders_pinned_posts_first_and_shows_pin_badge(self):
        now = timezone.now()
        newer_post = Post.objects.create(
            member=self.member,
            created_at=now + timedelta(days=1),
        )
        pinned_post = Post.objects.create(
            member=self.member,
            created_at=now - timedelta(days=1),
            is_pinned=True,
        )

        response = self.client.get(
            reverse('social:member_profile', args=[self.member.pk]),
        )

        self.assertEqual(
            list(response.context['posts']),
            [pinned_post, newer_post, self.post],
        )
        self.assertContains(
            response,
            '<i class="bi bi-pin-angle-fill" aria-hidden="true"></i>',
        )

    def test_post_form_can_pin_a_post_on_its_member_profile(self):
        response = self.client.post(
            reverse('social:post_update', args=[self.post.pk]),
            {
                'description': 'Pinned post',
                'member': self.member.pk,
                'public_view': 'on',
                'is_pinned': 'on',
                'add_signature': '',
                'created_at': timezone.now().strftime('%Y-%m-%dT%H:%M'),
                'document_url': '',
                'document_draft': '',
            },
        )

        self.assertRedirects(response, reverse('social:post_list'))
        self.post.refresh_from_db()
        self.assertTrue(self.post.is_pinned)

    def test_post_descriptions_render_on_separate_lines_in_list_and_detail(self):
        self.post.description = 'First line\n\nSecond line'
        self.post.document_url = ''
        self.post.save()

        list_response = self.client.get(reverse('social:post_list'))
        detail_response = self.client.get(
            reverse('social:post_detail', args=[self.post.pk]),
        )

        self.assertContains(list_response, 'social-post-description')
        self.assertContains(detail_response, 'social-post-description')
        self.assertContains(list_response, 'First line<br><br>Second line')
        self.assertContains(detail_response, 'Second line')

    def test_private_posts_are_hidden_from_all_posts_but_visible_on_member_profile(self):
        self.post.description = 'A public post'
        self.post.save()
        private_post = Post.objects.create(
            member=self.member,
            description='A private post',
            public_view=False,
        )

        all_posts_response = self.client.get(reverse('social:post_list'))
        profile_response = self.client.get(
            reverse('social:member_profile', args=[self.member.pk]),
        )

        self.assertContains(all_posts_response, 'A public post')
        self.assertNotContains(all_posts_response, 'A private post')
        self.assertContains(profile_response, 'A private post')
        self.assertContains(
            profile_response,
            '<span class="badge text-bg-warning">Private post</span>',
        )
        private_detail_response = self.client.get(
            reverse('social:post_detail', args=[private_post.pk]),
        )
        self.assertContains(
            private_detail_response,
            '<span class="badge text-bg-warning">Private post</span>',
        )
        self.assertEqual(
            list(profile_response.context['posts']),
            [private_post, self.post],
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
        self.assertContains(create_response, 'name="public_view"')
        self.assertContains(create_response, 'Show in All Posts')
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
        self.member.signature_url = (
            'https://github.com/tenctech10c/Social/blob/main/Member/signature.png'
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
        member_form_response = self.client.get(
            reverse('social:member_update', args=[self.member.pk]),
        )
        self.assertContains(member_form_response, 'name="signature_url"')
        self.assertNotContains(response, 'github.com/tenctech10c/Social/blob/')
        self.assertNotContains(response, 'target="_blank"')

    def test_post_detail_shows_signature_only_when_enabled_and_available(self):
        self.member.signature_url = (
            'https://github.com/tenctech10c/Social/blob/main/Member/signature.png'
        )
        self.member.save()
        self.post.description = 'Post content'
        self.post.add_signature = True
        self.post.save()

        response = self.client.get(
            reverse('social:post_detail', args=[self.post.pk]),
        )

        self.assertContains(
            response,
            '<img src="https://raw.githubusercontent.com/tenctech10c/Social/main/Member/signature.png" '
            'alt="A Member\'s signature">',
        )
        self.assertLess(
            response.content.index(b'Post content'),
            response.content.index(b'social-post-signature'),
        )

        self.post.add_signature = False
        self.post.save()
        response = self.client.get(
            reverse('social:post_detail', args=[self.post.pk]),
        )
        self.assertNotContains(response, 'social-post-signature')

        self.post.add_signature = True
        self.post.save()
        self.member.signature_url = ''
        self.member.save()
        response = self.client.get(
            reverse('social:post_detail', args=[self.post.pk]),
        )
        self.assertNotContains(response, 'social-post-signature')

    def test_member_personality_is_displayed_next_to_name(self):
        self.member.personality = 'Thoughtful'
        self.member.save()

        response = self.client.get(reverse('social:member_list'))

        self.assertContains(
            response,
            f'<a class="social-profile-name" href="{reverse("social:member_profile", args=[self.member.pk])}">A Member</a>',
        )
        self.assertContains(
            response,
            '<small class="text-muted fst-italic">(Thoughtful)</small>',
        )

    def test_member_profile_shows_details_and_only_their_posts(self):
        FileType.objects.create(
            name='image',
            extensions='.jpg,.png',
            preview_html='',
        )
        self.member.personality = 'Thoughtful'
        self.member.characteristics = 'Enjoys reading'
        self.member.profile_picture_url = 'https://example.com/profile.jpg'
        self.member.save()
        self.post.description = 'A post by this member'
        self.post.save()
        another_member = Member.objects.create(name='Another Member')
        tagged_post = Post.objects.create(
            member=another_member,
            description='A post tagging this member',
            document_url='https://example.com/tagged.jpg',
        )
        tagged_post.tagged_members.add(self.member)
        Post.objects.create(
            member=another_member,
            description='A post by another member',
        )

        response = self.client.get(
            reverse('social:member_profile', args=[self.member.pk]),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Thoughtful')
        self.assertContains(response, 'Enjoys reading')
        self.assertContains(response, 'A post by this member')
        self.assertContains(response, 'A post tagging this member')
        self.assertContains(
            response,
            '<span class="badge text-bg-secondary">Tagged</span>',
        )
        self.assertContains(
            response,
            'class="social-tagged-member-avatar"',
        )
        self.assertContains(
            response,
            f'href="{reverse("social:member_profile", args=[self.member.pk])}"',
        )
        self.assertContains(
            response,
            f'href="{reverse("social:post_update", args=[tagged_post.pk])}"',
        )
        self.assertContains(
            response,
            f'href="{reverse("social:post_delete", args=[tagged_post.pk])}"',
        )
        self.assertContains(response, 'js/social_tagged_members.js')
        self.assertNotContains(response, 'A post by another member')

    def test_post_previews_link_to_full_detail_from_all_posts_and_profile(self):
        words = [f'word{index}' for index in range(35)]
        self.post.description = ' '.join(words)
        self.post.save()
        tagged_member = Member.objects.create(name='Tagged Person')
        self.post.tagged_members.add(tagged_member)
        detail_url = reverse('social:post_detail', args=[self.post.pk])

        list_response = self.client.get(reverse('social:post_list'))
        profile_response = self.client.get(
            reverse('social:member_profile', args=[self.member.pk]),
        )
        detail_response = self.client.get(detail_url)

        for response in (list_response, profile_response):
            self.assertContains(response, f'href="{detail_url}">View</a>')
            self.assertContains(response, f'href="{detail_url}">Read more</a>')
            self.assertNotContains(response, words[-1])

        self.assertEqual(detail_response.status_code, 200)
        self.assertContains(detail_response, ' '.join(words))
        self.assertContains(
            detail_response,
            f'href="{reverse("social:post_update", args=[self.post.pk])}">Edit</a>',
        )
        self.assertContains(
            detail_response,
            f'href="{reverse("social:post_delete", args=[self.post.pk])}">Delete</a>',
        )
        self.assertContains(detail_response, 'Tagged people:')
        self.assertContains(
            detail_response,
            f'<a href="{reverse("social:member_profile", args=[tagged_member.pk])}">Tagged Person</a>',
        )

    def test_member_profile_picture_links_to_profile(self):
        self.member.profile_picture_url = 'https://example.com/profile.jpg'
        self.member.save()

        response = self.client.get(reverse('social:member_list'))
        profile_url = reverse('social:member_profile', args=[self.member.pk])

        self.assertContains(response, f'href="{profile_url}"', count=2)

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
        self.assertContains(response, 'A Member (Thoughtful)', count=2)
        self.assertContains(
            response,
            'class="form-select social-tagged-members-select"',
        )
        self.assertContains(response, 'js/social_post_form.js')

    def test_post_can_be_tagged_with_multiple_members(self):
        tagged_members = [
            Member.objects.create(name='Tagged Member One'),
            Member.objects.create(name='Tagged Member Two'),
        ]
        response = self.client.post(
            reverse('social:post_create'),
            {
                'description': 'A post with tagged members',
                'member': self.member.pk,
                'tagged_members': [member.pk for member in tagged_members],
                'created_at': '2026-03-11T09:30',
                'document_url': 'https://example.com/photo.jpg',
            },
        )

        self.assertRedirects(
            response,
            reverse('social:post_list'),
            fetch_redirect_response=False,
        )
        post = Post.objects.get(description='A post with tagged members')
        self.assertEqual(
            set(post.tagged_members.all()),
            set(tagged_members),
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
        tagged_member = Member.objects.create(
            name='Tagged Member',
            profile_picture_url=(
                'https://github.com/tenctech10c/Social/blob/main/Member/tagged.jpg'
            ),
        )
        second_tagged_member = Member.objects.create(
            name='Second Tagged Member',
            profile_picture_url='https://example.com/second-tagged.jpg',
        )
        self.post.tagged_members.add(tagged_member, second_tagged_member)

        response = self.client.get(reverse('social:post_list'))

        self.assertContains(
            response,
            '<img src="https://raw.githubusercontent.com/tenctech10c/Social/main/Posts/photo.jpg" '
            'alt="https://github.com/tenctech10c/Social/blob/main/Posts/photo.jpg">',
        )
        self.assertContains(
            response,
            'src="https://raw.githubusercontent.com/tenctech10c/Social/main/Member/tagged.jpg"',
        )
        self.assertContains(
            response,
            'src="https://example.com/second-tagged.jpg"',
        )
        self.assertContains(response, 'alt="Tagged Member"')
        self.assertContains(response, 'title="Tagged Member"')
        self.assertContains(
            response,
            'class="social-tagged-member-avatar"',
            count=2,
        )
        self.assertContains(response, 'js/social_tagged_members.js')
        self.assertContains(
            response,
            f'href="{reverse("social:member_profile", args=[tagged_member.pk])}"',
        )

    def test_tagged_member_avatars_are_shown_on_each_document_preview(self):
        pdf_type = FileType.objects.create(
            name='pdf',
            extensions='.pdf',
            preview_html='',
        )
        self.post.document_url = 'https://example.com/document.pdf'
        self.post.filetype = pdf_type
        self.post.save()
        tagged_member = Member.objects.create(
            name='Tagged Member',
            profile_picture_url='https://example.com/profile.jpg',
        )
        self.post.tagged_members.add(tagged_member)

        response = self.client.get(reverse('social:post_list'))

        self.assertContains(response, 'social-tagged-member-avatar')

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
                'add_signature': 'on',
            },
        )
        self.assertRedirects(
            create_response,
            reverse('social:post_list'),
            fetch_redirect_response=False,
        )
        post = Post.objects.get(description='A new post')
        self.assertTrue(post.add_signature)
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
        self.assertFalse(post.add_signature)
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

    def test_saved_document_can_be_selected_for_a_post(self):
        document = DocumentDraft.objects.create(
            name='Project brief',
            url='https://example.com/brief.pdf',
        )

        response = self.client.post(
            reverse('social:post_create'),
            {
                'description': 'A post with a saved document',
                'member': self.member.pk,
                'created_at': '2026-03-11T09:30',
                'document_url': '',
                'document_draft': document.pk,
                'public_view': 'on',
            },
        )

        self.assertRedirects(
            response,
            reverse('social:post_list'),
            fetch_redirect_response=False,
        )
        post = Post.objects.get(description='A post with a saved document')
        self.assertEqual(post.document_url, document.url)
        self.assertEqual(post.document_draft, document)

    def test_post_can_add_multiple_documents_from_drafts_and_github_urls(self):
        self.post.public_view = False
        self.post.save()
        image_type = FileType.objects.create(
            name='image',
            extensions='.jpg,.png',
            preview_html='',
        )
        draft = DocumentDraft.objects.create(
            name='Saved image',
            url='https://github.com/user/repo/blob/main/saved.png',
        )
        tagged_member = Member.objects.create(
            name='Tagged person',
            profile_picture_url='https://example.com/tagged.png',
        )

        response = self.client.post(
            reverse('social:post_create'),
            {
                'description': 'Post with multiple documents',
                'member': self.member.pk,
                'tagged_members': [tagged_member.pk],
                'created_at': '2026-03-11T09:30',
                'public_view': 'on',
                'document_url': '',
                'document_draft': '',
                'documents-TOTAL_FORMS': '2',
                'documents-INITIAL_FORMS': '0',
                'documents-MIN_NUM_FORMS': '0',
                'documents-MAX_NUM_FORMS': '1000',
                'documents-0-document_draft': draft.pk,
                'documents-0-url': '',
                'documents-0-id': '',
                'documents-0-DELETE': '',
                'documents-1-document_draft': '',
                'documents-1-url': 'https://github.com/user/repo/blob/main/encrypted.jpg.enc',
                'documents-1-id': '',
                'documents-1-DELETE': '',
            },
        )

        self.assertRedirects(
            response,
            reverse('social:post_list'),
            fetch_redirect_response=False,
        )
        post = Post.objects.get(description='Post with multiple documents')
        documents = list(post.documents.select_related('filetype', 'document_draft'))
        self.assertEqual(len(documents), 2)
        self.assertEqual(documents[0].url, draft.url)
        self.assertEqual(documents[0].document_draft, draft)
        self.assertEqual(documents[0].filetype, image_type)
        self.assertEqual(documents[1].preview_kind, 'image')

        list_response = self.client.get(reverse('social:post_list'))
        self.assertContains(
            list_response,
            'https://raw.githubusercontent.com/user/repo/main/saved.png',
        )
        self.assertContains(
            list_response,
            f'{reverse("social:decrypt_image")}?url=https%3A%2F%2Fraw.githubusercontent.com%2Fuser%2Frepo%2Fmain%2Fencrypted.jpg.enc',
        )
        self.assertContains(list_response, 'class="social-document-track"')
        self.assertContains(list_response, 'class="social-document-slide"', count=2)
        self.assertContains(list_response, 'social-tagged-member-avatar', count=2)
        self.assertContains(list_response, 'js/social_document_gallery.js')

    def test_document_draft_can_be_managed_and_deleted_without_losing_post_url(self):
        create_response = self.client.post(
            reverse('social:document_draft_create'),
            {'name': 'Reference', 'url': 'https://example.com/reference.pdf'},
        )
        self.assertRedirects(
            create_response,
            reverse('social:document_draft_list'),
            fetch_redirect_response=False,
        )
        document = DocumentDraft.objects.get(name='Reference')
        post = Post.objects.create(
            member=self.member,
            document_url=document.url,
            document_draft=document,
        )

        update_response = self.client.post(
            reverse('social:document_draft_update', args=[document.pk]),
            {'name': 'Updated reference', 'url': 'https://example.com/updated.pdf'},
        )
        self.assertRedirects(
            update_response,
            reverse('social:document_draft_list'),
            fetch_redirect_response=False,
        )
        document.refresh_from_db()
        self.assertEqual(document.name, 'Updated reference')

        self.client.post(reverse('social:document_draft_delete', args=[document.pk]))
        post.refresh_from_db()
        self.assertIsNone(post.document_draft)
        self.assertEqual(post.document_url, 'https://example.com/reference.pdf')
