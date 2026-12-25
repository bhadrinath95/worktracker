from django.contrib import admin
from .models import Task, Update, TaskType, LifePrincipleTopic, LifePrinciple, Document, UpdateTemplate, FileType, Prayer, Notification, Symbol, Note, PenColor


class LifePrincipleTopicAdmin(admin.ModelAdmin):
    list_display = ('id', 'topic')

class DocumentAdmin(admin.ModelAdmin):
    list_display = ('id', 'filename', 'fileurl', 'filetype')
    list_editable = ('filename', 'fileurl', 'filetype')
    list_filter = ('filetype',)


class LifePrincipleAdmin(admin.ModelAdmin):
    list_display = ('id', 'topic', 'principle_short', 'meaning_short')
    list_filter = ('topic',)
    search_fields = ('principle', 'meaning')

    def principle_short(self, obj):
        return (obj.principle[:50] + '...') if len(obj.principle) > 50 else obj.principle
    principle_short.short_description = "Principle"

    def meaning_short(self, obj):
        return (obj.meaning[:50] + '...') if len(obj.meaning) > 50 else obj.meaning
    meaning_short.short_description = "Meaning"

class NotificationAdmin(admin.ModelAdmin):
    list_display = ('description', 'date', 'is_completed')
    list_filter = ('is_completed', 'date')
    search_fields = ('description',)
    ordering = ('date',)
    
# Register your models here.
admin.site.register(TaskType)
admin.site.register(Task)
admin.site.register(Update)
admin.site.register(LifePrincipleTopic, LifePrincipleTopicAdmin)
admin.site.register(LifePrinciple, LifePrincipleAdmin)
admin.site.register(FileType)
admin.site.register(Document, DocumentAdmin)
admin.site.register(UpdateTemplate)
admin.site.register(Prayer)
admin.site.register(Notification, NotificationAdmin)
admin.site.register(Symbol)
admin.site.register(Note)


@admin.register(PenColor)
class PenColorAdmin(admin.ModelAdmin):
    list_display = ("name", "hex_code", "display_order", "is_active")
    list_editable = ("hex_code", "display_order", "is_active")
    ordering = ("display_order", "name")