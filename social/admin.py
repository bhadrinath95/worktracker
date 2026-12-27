from django.contrib import admin

from .models import Comment, DocumentDraft, Like, Member, Post


admin.site.register(Member)
admin.site.register(DocumentDraft)
admin.site.register(Post)
admin.site.register(Like)
admin.site.register(Comment)
