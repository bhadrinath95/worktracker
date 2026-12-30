from django import forms
from django.core.exceptions import ValidationError
from django.forms import inlineformset_factory

from .media import media_content_type, media_output_filename
from .models import Comment, DocumentDraft, Like, Member, Post, PostDocument


MAX_ENCRYPTED_MEDIA_SIZE = 20 * 1024 * 1024
MAX_ENCRYPTED_IMAGE_SIZE = MAX_ENCRYPTED_MEDIA_SIZE


def image_content_type(data):
    if data.startswith(b'\xff\xd8\xff'):
        return 'image/jpeg'
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'image/png'
    if data.startswith((b'GIF87a', b'GIF89a')):
        return 'image/gif'
    if data.startswith(b'BM'):
        return 'image/bmp'
    if len(data) >= 12 and data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return 'image/webp'
    return None


class EncryptedMediaUploadForm(forms.Form):
    image = forms.FileField(
        label='Image or video',
        widget=forms.ClearableFileInput(
            attrs={
                'class': 'form-control',
                'accept': '.jpg,.jpeg,.png,.gif,.bmp,.webp,.mp4,.m4v,.webm,.mov,.ogv',
            },
        ),
        help_text='Choose a JPEG, PNG, GIF, BMP, or WebP image, or an MP4, M4V, WebM, MOV, or OGV video up to 20 MB. It is encrypted in memory and downloaded, not saved here.',
    )
    output_filename = forms.CharField(
        label='Download filename',
        max_length=255,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
        help_text='Enter the filename to use for the encrypted download (extension optional). The original uploaded file extension is used.',
    )

    def clean_image(self):
        image = self.cleaned_data['image']
        if image.size > MAX_ENCRYPTED_MEDIA_SIZE:
            raise ValidationError('The file must be no larger than 20 MB.')
        header = image.read(12)
        image.seek(0)
        self.image_header = header
        return image

    def clean(self):
        cleaned_data = super().clean()
        filename = cleaned_data.get('output_filename')
        image = cleaned_data.get('image')
        if not filename or not image:
            return cleaned_data

        download_filename = media_output_filename(filename, getattr(image, 'name', ''))
        content_type = media_content_type(download_filename)
        if content_type is None:
            self.add_error(
                'output_filename',
                'Use a supported image or video extension: .jpg, .jpeg, .png, .gif, .bmp, .webp, .mp4, .m4v, .webm, .mov, or .ogv.',
            )
        elif content_type.startswith('image/'):
            if image_content_type(getattr(self, 'image_header', b'')) != content_type:
                self.add_error(
                    'image',
                    'Choose an image whose content matches the filename extension.',
                )
        return cleaned_data

    def clean_output_filename(self):
        filename = self.cleaned_data['output_filename']
        if (
            any(separator in filename for separator in ('/', '\\'))
            or any(ord(character) < 32 or ord(character) == 127 for character in filename)
        ):
            raise ValidationError('Enter a filename without directory separators or control characters.')
        return filename


class MemberChoiceLabelMixin:
    def label_from_instance(self, member):
        if member.personality:
            return f'{member.name} ({member.personality})'
        return member.name


class MemberChoiceField(MemberChoiceLabelMixin, forms.ModelChoiceField):
    pass


class MemberMultipleChoiceField(MemberChoiceLabelMixin, forms.ModelMultipleChoiceField):
    pass


class DocumentDraftSelect(forms.Select):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(
            name,
            value,
            label,
            selected,
            index,
            subindex=subindex,
            attrs=attrs,
        )
        draft = getattr(value, 'instance', None)
        if draft:
            option['attrs']['data-url'] = draft.url
        return option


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
        widget=DocumentDraftSelect(
            attrs={
                'class': 'form-select social-document-draft',
            },
        ),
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
            'document_url': forms.URLInput(
                attrs={'class': 'form-control social-document-url'},
            ),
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


class PostDocumentForm(forms.ModelForm):
    document_draft = forms.ModelChoiceField(
        queryset=DocumentDraft.objects.all(),
        required=False,
        empty_label='Enter a URL instead',
        widget=DocumentDraftSelect(
            attrs={
                'class': 'form-select social-document-draft',
            },
        ),
    )
    url = forms.URLField(
        required=False,
        widget=forms.URLInput(
            attrs={
                'class': 'form-control social-document-url',
                'placeholder': 'https://github.com/...',
            },
        ),
    )

    class Meta:
        model = PostDocument
        fields = ['document_draft', 'url']

    def clean(self):
        cleaned_data = super().clean()
        document_draft = cleaned_data.get('document_draft')
        if document_draft:
            cleaned_data['url'] = document_draft.url
        return cleaned_data


PostDocumentFormSet = inlineformset_factory(
    Post,
    PostDocument,
    form=PostDocumentForm,
    extra=1,
    can_delete=True,
)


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
