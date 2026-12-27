from django import forms

from .models import Comment, DocumentDraft, Like, Member, Post


class MemberChoiceLabelMixin:
    def label_from_instance(self, member):
        if member.personality:
            return f'{member.name} ({member.personality})'
        return member.name


class MemberChoiceField(MemberChoiceLabelMixin, forms.ModelChoiceField):
    pass


class MemberMultipleChoiceField(MemberChoiceLabelMixin, forms.ModelMultipleChoiceField):
    pass


class MemberForm(forms.ModelForm):
    class Meta:
        model = Member
        fields = [
            'name',
            'personality',
            'profile_picture_url',
            'full_size_picture_url',
            'signature_url',
            'characteristics',
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'personality': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'profile_picture_url': forms.URLInput(attrs={'class': 'form-control'}),
            'full_size_picture_url': forms.URLInput(attrs={'class': 'form-control'}),
            'signature_url': forms.URLInput(attrs={'class': 'form-control'}),
            'characteristics': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
        }


class DocumentDraftForm(forms.ModelForm):
    class Meta:
        model = DocumentDraft
        fields = ['name', 'url']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'url': forms.URLInput(attrs={'class': 'form-control'}),
        }


class PostForm(forms.ModelForm):
    member = MemberChoiceField(
        queryset=Member.objects.all(),
        widget=forms.Select(attrs={'class': 'form-select'}),
    ) 
    tagged_members = MemberMultipleChoiceField(
        queryset=Member.objects.all(),
        required=False,
        widget=forms.SelectMultiple(
            attrs={'class': 'form-select social-tagged-members-select'},
        ),
    )
    document_draft = forms.ModelChoiceField(
        queryset=DocumentDraft.objects.all(),
        required=False,
        empty_label='Choose a saved document',
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text='Selecting a saved document fills its URL below.',
    )

    class Meta:
        model = Post
        fields = [
            'description',
            'member',
            'tagged_members',
            'public_view',
            'is_pinned',
            'add_signature',
            'created_at',
            'document_url',
            'document_draft',
        ]
        labels = {
            'public_view': 'Show in All Posts',
            'is_pinned': 'Pin on member profile',
            'add_signature': 'Add member signature',
        }
        widgets = {
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 6}),
            'public_view': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_pinned': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'add_signature': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'created_at': forms.DateTimeInput(
                attrs={'class': 'form-control', 'type': 'datetime-local'},
                format='%Y-%m-%dT%H:%M',
            ),
            'document_url': forms.URLInput(attrs={'class': 'form-control'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        document_draft = cleaned_data.get('document_draft')
        if document_draft:
            cleaned_data['document_url'] = document_draft.url
        return cleaned_data

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['created_at'].input_formats = ['%Y-%m-%dT%H:%M']


class LikeForm(forms.ModelForm):
    class Meta:
        model = Like
        fields = ['member']
        widgets = {'member': forms.Select(attrs={'class': 'form-select'})}


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ['member', 'description']
        widgets = {
            'member': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(
                attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Write a comment'}
            ),
        }
