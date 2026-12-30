import os
import re
from urllib.parse import urlsplit

from django.db import models
from django.utils import timezone

from tracker.models import Document, FileType

from .media import media_kind


def _document_preview_kind(url, filetype):
    if urlsplit(url).path.lower().endswith('.enc'):
        return media_kind(url) or 'image'
    return filetype.name.lower() if filetype else 'other'


class Member(models.Model):
    ## 3D Stylized Game Character / 3D Cartoon Avatar.
    name = models.CharField(max_length=150)
    personality = models.TextField(blank=True)
    profile_picture_url = models.URLField(max_length=1000, blank=True)
    full_size_picture_url = models.URLField(max_length=1000, blank=True)
    signature_url = models.URLField(max_length=1000, blank=True)
    characteristics = models.TextField(blank=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class DocumentDraft(models.Model):
    name = models.CharField(max_length=255)
    url = models.URLField(max_length=1000)

    class Meta:
        ordering = ['name', 'pk']

    def __str__(self):
        return self.name


class Post(models.Model):
    description = models.TextField(blank=True)
    member = models.ForeignKey(
        Member,
        on_delete=models.CASCADE,
        related_name='posts',
    )
    tagged_members = models.ManyToManyField(
        Member,
        blank=True,
        related_name='tagged_posts',
    )
    created_at = models.DateTimeField(default=timezone.now)
    document_url = models.URLField(max_length=1000, blank=True)
    document_draft = models.ForeignKey(
        DocumentDraft,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='posts',
    )
    public_view = models.BooleanField(default=True)
    is_pinned = models.BooleanField(default=False)
    add_signature = models.BooleanField(default=False)
    filetype = models.ForeignKey(
        FileType,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='social_posts',
    )

    class Meta:
        ordering = ['-created_at', '-pk']

    def save(self, *args, **kwargs):
        self.document_url = re.sub(
            r'[\u200e\u200f\u202a-\u202e]',
            '',
            self.document_url,
        )
        extension = os.path.splitext(urlsplit(self.document_url).path)[1].lower()
        if extension == '.enc':
            image_path = os.path.splitext(urlsplit(self.document_url).path)[0]
            extension = os.path.splitext(image_path)[1].lower()
        self.filetype = Document.detect_file_type(extension)

        update_fields = kwargs.get('update_fields')
        if update_fields is not None:
            kwargs['update_fields'] = set(update_fields) | {'filetype'}

        super().save(*args, **kwargs)

    @property
    def preview_kind(self):
        return _document_preview_kind(self.document_url, self.filetype)

    @property
    def document_items(self):
        documents = []
        if self.document_url:
            documents.append({
                'url': self.document_url,
                'draft': self.document_draft,
                'preview_kind': self.preview_kind,
            })
        documents.extend(
            {
                'url': document.url,
                'draft': document.document_draft,
                'preview_kind': document.preview_kind,
            }
            for document in self.documents.all()
        )
        return documents

    def __str__(self):
        return f"Post by {self.member}: {self.description[:50]}"


class PostDocument(models.Model):
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name='documents',
    )
    document_draft = models.ForeignKey(
        DocumentDraft,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='post_documents',
    )
    url = models.URLField(max_length=1000)
    filetype = models.ForeignKey(
        FileType,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='social_post_documents',
    )

    class Meta:
        ordering = ['pk']

    def save(self, *args, **kwargs):
        self.url = re.sub(r'[\u200e\u200f\u202a-\u202e]', '', self.url)
        extension = os.path.splitext(urlsplit(self.url).path)[1].lower()
        if extension == '.enc':
            image_path = os.path.splitext(urlsplit(self.url).path)[0]
            extension = os.path.splitext(image_path)[1].lower()
        self.filetype = Document.detect_file_type(extension)

        update_fields = kwargs.get('update_fields')
        if update_fields is not None:
            kwargs['update_fields'] = set(update_fields) | {'filetype'}

        super().save(*args, **kwargs)

    @property
    def preview_kind(self):
        return _document_preview_kind(self.url, self.filetype)


class Like(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='likes')
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='likes')
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['post', 'member'],
                name='social_unique_like_per_member',
            ),
        ]
        ordering = ['created_at']

    def __str__(self):
        return f"{self.member} likes {self.post}"


class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='comments')
    member = models.ForeignKey(
        Member,
        on_delete=models.CASCADE,
        related_name='comments',
    )
    description = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['created_at', 'pk']

    def __str__(self):
        return f"Comment by {self.member} on {self.post}"


