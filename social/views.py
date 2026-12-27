from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import CommentForm, DocumentDraftForm, LikeForm, MemberForm, PostForm
from .models import Comment, DocumentDraft, Like, Member, Post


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
        ).prefetch_related('tagged_members')


class PostCreateView(LoginRequiredMixin, CreateView):
    model = Post
    form_class = PostForm
    template_name = 'social/post_form.html'
    success_url = reverse_lazy('social:post_list')


class PostUpdateView(LoginRequiredMixin, UpdateView):
    model = Post
    form_class = PostForm
    template_name = 'social/post_form.html'
    success_url = reverse_lazy('social:post_list')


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
