import logging
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from cryptography.fernet import Fernet, InvalidToken
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db.models import Q
from django.http import HttpResponse, HttpResponseServerError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.http import content_disposition_header
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import (
    MAX_ENCRYPTED_MEDIA_SIZE,
    CommentForm,
    DocumentDraftForm,
    EncryptedMediaUploadForm,
    LikeForm,
    MemberForm,
    PostForm,
    PostDocumentFormSet,
    image_content_type,
)
from .media import media_content_type, media_output_filename
from .models import Comment, DocumentDraft, Like, Member, Post


logger = logging.getLogger(__name__)
MAX_ENCRYPTED_MEDIA_BYTES = MAX_ENCRYPTED_MEDIA_SIZE * 4 // 3 + 1024


def _image_cipher():
    key = getattr(settings, 'IMAGE_ENCRYPTION_KEY', None)
    if not key:
        raise ImproperlyConfigured('Set IMAGE_ENCRYPTION_KEY in the external config file.')
    try:
        return Fernet(key.encode('ascii') if isinstance(key, str) else key)
    except (TypeError, ValueError, UnicodeEncodeError) as error:
        raise ImproperlyConfigured('IMAGE_ENCRYPTION_KEY is not a valid Fernet key.') from error


@login_required
def encrypt_image(request):
    form = EncryptedMediaUploadForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        try:
            cipher = _image_cipher()
        except ImproperlyConfigured:
            logger.exception('Image encryption is unavailable because its key is misconfigured.')
            return HttpResponseServerError('Image encryption is not configured on this server.')

        media = form.cleaned_data['image']
        media.seek(0)
        media_bytes = media.read()
        encrypted_media = cipher.encrypt(media_bytes)
        filename = form.cleaned_data['output_filename']
        download_filename = media_output_filename(filename, getattr(media, 'name', ''))
        response = HttpResponse(encrypted_media, content_type='application/octet-stream')
        response['Content-Disposition'] = content_disposition_header(
            as_attachment=True,
            filename=f'{download_filename}.enc',
        )
        response['Cache-Control'] = 'no-store'
        response['X-Content-Type-Options'] = 'nosniff'
        return response

    return render(request, 'social/encrypt_image.html', {'form': form})


class _DenyRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, new_url):
        return None


def _fetch_encrypted_image(url):
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError:
        return None, HttpResponse('The encrypted image URL is invalid.', status=400)

    if (
        parsed.scheme != 'https'
        or parsed.hostname != 'raw.githubusercontent.com'
        or port not in (None, 443)
        or parsed.username
        or parsed.password
        or not parsed.path.lower().endswith('.enc')
        or media_content_type(parsed.path) is None
    ):
        return None, HttpResponse(
            'Only supported encrypted media on raw.githubusercontent.com is allowed.',
            status=400,
        )

    opener = build_opener(_DenyRedirects)
    request = Request(url, headers={'User-Agent': 'BhadriTracker image decryptor'})
    try:
        with opener.open(request, timeout=15) as remote_response:
            if remote_response.status != 200:
                return None, HttpResponse(
                    'The encrypted image host returned an error.',
                    status=502,
                )
            content_length = remote_response.headers.get('Content-Length')
            if content_length and int(content_length) > MAX_ENCRYPTED_MEDIA_BYTES:
                return None, HttpResponse('The encrypted media is too large.', status=413)
            encrypted = remote_response.read(MAX_ENCRYPTED_MEDIA_BYTES + 1)
    except (HTTPError, URLError, TimeoutError, ValueError):
        logger.exception('Unable to fetch encrypted media from GitHub.')
        return None, HttpResponse('The encrypted media could not be fetched.', status=502)

    if len(encrypted) > MAX_ENCRYPTED_MEDIA_BYTES:
        return None, HttpResponse('The encrypted media is too large.', status=413)
    return encrypted, None


@login_required
def decrypt_image(request):
    url = request.GET.get('url', '')
    encrypted, error_response = _fetch_encrypted_image(url)
    if error_response is not None:
        return error_response

    try:
        plaintext = _image_cipher().decrypt(encrypted)
    except ImproperlyConfigured:
        logger.exception('Media decryption is unavailable because its key is misconfigured.')
        return HttpResponseServerError('Media decryption is not configured on this server.')
    except InvalidToken:
        return HttpResponse('The file is not valid encrypted media.', status=422)

    content_type = media_content_type(url)
    if content_type.startswith('image/'):
        if image_content_type(plaintext[:12]) != content_type:
            return HttpResponse('The decrypted file does not match its image extension.', status=422)

    response = HttpResponse(plaintext, content_type=content_type)
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    return response


class PostListView(LoginRequiredMixin, ListView):
    model = Post
    template_name = 'social/post_list.html'
    context_object_name = 'posts'

    def get_queryset(self):
        return Post.objects.filter(public_view=True).select_related(
            'member',
            'filetype',
            'document_draft',
        ).prefetch_related(
            'likes__member',
            'comments__member',
            'tagged_members',
            'documents__filetype',
            'documents__document_draft',
        ).order_by('-created_at', '-pk')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['members'] = Member.objects.all()
        context['like_form'] = LikeForm()
        context['comment_form'] = CommentForm()
        return context


class PostDetailView(LoginRequiredMixin, DetailView):
    model = Post
    template_name = 'social/post_detail.html'
    context_object_name = 'post'

    def get_queryset(self):
        return Post.objects.select_related(
            'member',
            'filetype',
            'document_draft',
        ).prefetch_related(
            'tagged_members',
            'documents__filetype',
            'documents__document_draft',
        )


class PostCreateView(LoginRequiredMixin, CreateView):
    model = Post
    form_class = PostForm
    template_name = 'social/post_form.html'
    success_url = reverse_lazy('social:post_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if 'document_formset' not in context:
            post_data = (
                self.request.POST
                if 'documents-TOTAL_FORMS' in self.request.POST
                else None
            )
            context['document_formset'] = PostDocumentFormSet(
                post_data,
                instance=self.object,
            )
        return context

    def form_valid(self, form):
        document_formset = self.get_context_data()['document_formset']
        if document_formset.is_bound and not document_formset.is_valid():
            return self.form_invalid(form)

        response = super().form_valid(form)
        if document_formset.is_bound:
            document_formset.instance = self.object
            document_formset.save()
        return response


class PostUpdateView(LoginRequiredMixin, UpdateView):
    model = Post
    form_class = PostForm
    template_name = 'social/post_form.html'
    success_url = reverse_lazy('social:post_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if 'document_formset' not in context:
            post_data = (
                self.request.POST
                if 'documents-TOTAL_FORMS' in self.request.POST
                else None
            )
            context['document_formset'] = PostDocumentFormSet(
                post_data,
                instance=self.object,
            )
        return context

    def form_valid(self, form):
        document_formset = self.get_context_data()['document_formset']
        if document_formset.is_bound and not document_formset.is_valid():
            return self.form_invalid(form)

        response = super().form_valid(form)
        if document_formset.is_bound:
            document_formset.instance = self.object
            document_formset.save()
        return response


class PostDeleteView(LoginRequiredMixin, DeleteView):
    model = Post
    template_name = 'social/post_confirm_delete.html'
    success_url = reverse_lazy('social:post_list')


class DocumentDraftListView(LoginRequiredMixin, ListView):
    model = DocumentDraft
    template_name = 'social/document_draft_list.html'
    context_object_name = 'document_drafts'


class DocumentDraftCreateView(LoginRequiredMixin, CreateView):
    model = DocumentDraft
    form_class = DocumentDraftForm
    template_name = 'social/document_draft_form.html'
    success_url = reverse_lazy('social:document_draft_list')


class DocumentDraftUpdateView(LoginRequiredMixin, UpdateView):
    model = DocumentDraft
    form_class = DocumentDraftForm
    template_name = 'social/document_draft_form.html'
    success_url = reverse_lazy('social:document_draft_list')


class DocumentDraftDeleteView(LoginRequiredMixin, DeleteView):
    model = DocumentDraft
    template_name = 'social/document_draft_confirm_delete.html'
    success_url = reverse_lazy('social:document_draft_list')


class MemberListView(LoginRequiredMixin, ListView):
    model = Member
    template_name = 'social/member_list.html'
    context_object_name = 'members'


class MemberProfileView(LoginRequiredMixin, DetailView):
    model = Member
    template_name = 'social/member_profile.html'
    context_object_name = 'member'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['posts'] = Post.objects.filter(
            Q(member=self.object) | Q(tagged_members=self.object),
        ).select_related(
            'member',
            'filetype',
            'document_draft',
        ).prefetch_related(
            'tagged_members',
            'documents__filetype',
            'documents__document_draft',
        ).distinct().order_by(
            '-is_pinned',
            '-created_at',
            '-pk',
        )
        return context


class MemberCreateView(LoginRequiredMixin, CreateView):
    model = Member
    form_class = MemberForm
    template_name = 'social/member_form.html'
    success_url = reverse_lazy('social:member_list')


class MemberUpdateView(LoginRequiredMixin, UpdateView):
    model = Member
    form_class = MemberForm
    template_name = 'social/member_form.html'
    success_url = reverse_lazy('social:member_list')


class MemberDeleteView(LoginRequiredMixin, DeleteView):
    model = Member
    template_name = 'social/member_confirm_delete.html'
    success_url = reverse_lazy('social:member_list')


@login_required
@require_POST
def like_post(request, pk):
    post = get_object_or_404(Post, pk=pk)
    form = LikeForm(request.POST)
    if form.is_valid():
        like, created = Like.objects.get_or_create(
            post=post,
            member=form.cleaned_data['member'],
        )
        if created:
            messages.success(request, 'Like added.')
        else:
            like.delete()
            messages.success(request, 'Like removed.')
    else:
        messages.error(request, form.errors.as_text())
    return redirect('social:post_list')


@login_required
@require_POST
def comment_post(request, pk):
    post = get_object_or_404(Post, pk=pk)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.save()
        messages.success(request, 'Comment added.')
    else:
        messages.error(request, form.errors.as_text())
    return redirect('social:post_list')


@login_required
@require_POST
def comment_delete(request, pk):
    comment = get_object_or_404(Comment, pk=pk)
    comment.delete()
    messages.success(request, 'Comment deleted.')
    return redirect('social:post_list')
