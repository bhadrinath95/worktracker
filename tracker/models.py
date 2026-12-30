from django.db import models
from django.core.validators import RegexValidator
from django.utils import timezone
from datetime import timedelta
import os
import re
from urllib.parse import quote_plus, urlsplit, urlunsplit
from datetime import datetime

class TaskType(models.Model):
    name = models.CharField(max_length=50, unique=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name
    
class Task(models.Model):
    STATUS_CHOICES = [
        ('Opened', 'Opened'),
        ('InProgress', 'In Progress'),
        ('Completed', 'Completed'),
        ('Cancelled', 'Cancelled'),
        ('Hold', 'Hold'),
    ]
    name = models.CharField(max_length=200)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Opened')
    task_type = models.ForeignKey(TaskType, on_delete=models.CASCADE)
    started_date = models.DateField(default=timezone.localtime(), null=True, blank=True)
    created_date = models.DateField(auto_now_add=True)
    updated_date = models.DateField(auto_now=True)
    completed_date = models.DateField(null=True, blank=True)
    target_date = models.DateField(default=timezone.localtime(), null=True, blank=True)
    is_bookmark = models.BooleanField(default=False)
    is_private = models.BooleanField(default=False)
    is_important = models.BooleanField(default=False)
    is_template = models.BooleanField(default=False)
    
    def __str__(self):
        return self.name
    
    @property
    def days_till_upcoming(self):
        today = timezone.localdate()
        dates = []

        if self.started_date and self.started_date >= today:
            dates.append(self.started_date)

        if self.target_date and self.target_date >= today:
            dates.append(self.target_date)

        for upd in self.updates.all():
            if upd.status not in ['Completed', 'Cancelled'] and upd.date and upd.date >= today:
                dates.append(upd.date)

        if not dates:
            return None
        
        return (min(dates) - today).days

    def save(self, *args, **kwargs):
        if self.status in ['Completed', 'Cancelled'] and not self.completed_date:
            self.completed_date = timezone.localtime()
        elif self.status != 'Completed':
            self.completed_date = None
        super().save(*args, **kwargs)

class UpdateTemplate(models.Model):
    name = models.CharField(max_length=200)
    description = models.TextField()

    def __str__(self):
        return self.name
    
class Update(models.Model):
    STATUS_CHOICES = [
        ('Opened', 'Opened'),
        ('InProgress', 'In Progress'),
        ('Completed', 'Completed'),
        ('Cancelled', 'Cancelled')
    ]
    REMINDER_CHOICE = [
        ('Days', 'Days'),
        ('Workweek', 'Workweek'),
        ('Weekly', 'Weekly'),
        ('Monthly', 'Monthly'),
        ('Yearly', 'Yearly'),
    ]
    name = models.CharField(max_length=200, null=True, blank=True)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='updates')
    date = models.DateField(default=timezone.localtime(), null=True, blank=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    description = models.TextField()
    is_check_box = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Opened')
    reminder_type = models.CharField(max_length=20, choices=REMINDER_CHOICE, null=True, blank=True)
    can_store_reminder = models.BooleanField(default=False)
    clear_time_on_reminder = models.BooleanField(default=False)
    date_to_remind = models.IntegerField(null=True, blank=True)
    auto_reminder_handle = models.BooleanField(default=True)

    def __str__(self):
        return f"Update on {self.task.name}"
    
    def get_google_calendar_url(self):
        if not self.date:
            return ""

        start_dt = datetime.combine(
            self.date,
            self.start_time or datetime.min.time()
        )

        end_dt = datetime.combine(
            self.date,
            self.end_time or self.start_time or datetime.min.time()
        )

        start_str = timezone.make_aware(start_dt).strftime("%Y%m%dT%H%M%S")
        end_str = timezone.make_aware(end_dt).strftime("%Y%m%dT%H%M%S")

        # "https://calendar.google.com/calendar/render"
        return (
            "https://calendar.google.com/calendar/u/0/r/eventedit"
            f"?action=TEMPLATE"
            f"&text={quote_plus(self.name or self.task.name or '')}"
            f"&dates={start_str}/{end_str}"
            f"&details={quote_plus(self.description or '')}"
            f"&ctz=Asia/Kolkata"
        )
    
class LifePrincipleTopic(models.Model):
    topic = models.CharField(max_length=200, null=True, blank=True)

    def __str__(self):
        return self.topic
    
class LifePrinciple(models.Model):
    
    topic = models.ForeignKey(
        LifePrincipleTopic,
        on_delete=models.CASCADE,
        related_name="principle_topic",
        null=True,
        blank=True
    )
    principle = models.TextField()
    meaning = models.TextField()

    def __str__(self):
        return self.principle

class FileType(models.Model):
    name = models.CharField(max_length=50, unique=True)
    extensions = models.TextField(
        help_text="Comma-separated extensions like .pdf,.docx,.jpg"
    )

    preview_html = models.TextField(
        help_text="""
            Use {{ url }} for file URL
            Use {{ filename }} for file name
        """
    )

    icon_class = models.CharField(
        max_length=100,
        blank=True,
        help_text="Bootstrap icon class. Leave empty to show thumbnail."
    )

    def get_extensions_list(self):
        return [ext.strip().lower() for ext in self.extensions.split(",")]

    def __str__(self):
        return self.name
    
class Document(models.Model):
    update = models.ForeignKey(Update, on_delete=models.CASCADE, related_name='documents')
    filename = models.CharField(max_length=255)
    fileurl = models.CharField(max_length=255)
    filetype = models.ForeignKey(
        FileType,
        null=True,
        blank=True,
        on_delete=models.SET_NULL
    )
    is_web_link = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        self.fileurl = re.sub(
            r'[\u200e\u200f\u202a-\u202e]',
            '',
            self.fileurl
        )
        self.filetype = self.detect_file_type(self.fileurl)
        super().save(*args, **kwargs)

    @staticmethod
    def detect_file_type(path):
        path = urlsplit(str(path)).path.lower()
        matches = []
        for ft in FileType.objects.all():
            for extension in ft.get_extensions_list():
                if path.endswith(extension):
                    matches.append((len(extension), ft))
        if matches:
            return max(matches, key=lambda match: match[0])[1]
        return FileType.objects.filter(name="other").first()

    @property
    def is_encrypted(self):
        path = urlsplit(str(self.fileurl)).path.lower()
        return path.endswith('.enc')

    def github_url(self):
        if self.is_web_link:
            return self.fileurl

        parsed = urlsplit(str(self.fileurl))
        if parsed.scheme in ('http', 'https'):
            if parsed.hostname in ('github.com', 'www.github.com'):
                path_parts = parsed.path.split('/')
                if (
                    len(path_parts) >= 6
                    and path_parts[1]
                    and path_parts[2]
                    and path_parts[3] == 'blob'
                    and all(path_parts[4:])
                ):
                    raw_path = '/' + '/'.join(path_parts[1:3] + path_parts[4:])
                    return urlunsplit(
                        ('https', 'raw.githubusercontent.com', raw_path, parsed.query, '')
                    )
            if parsed.hostname == 'raw.githubusercontent.com':
                return urlunsplit(
                    ('https', parsed.hostname, parsed.path, parsed.query, '')
                )
            return self.fileurl

        if self.filetype and self.filetype.name != "other":
            fileurl = str(self.fileurl).lstrip('/')
            return f"https://raw.githubusercontent.com/tenctech10c/Document/main/{fileurl}"
        return self.fileurl

    def render_preview(self):
        if not self.filetype:
            return "<p>Preview not available.</p>"

        return (
            self.filetype.preview_html
            .replace("{{ github_url }}", self.github_url())
            .replace("{{ filename }}", self.filename)
        )
    
    def __str__(self):
        return self.filename
    
class Prayer(models.Model):
    god_id = models.IntegerField(null=True, blank=True)
    god_name = models.CharField(max_length=100)
    god_photo_url = models.URLField()
    god_audio_url = models.URLField()
    god_icon_url = models.URLField()
    prayer = models.TextField()

    def __str__(self):
        return self.god_name
    
class Todo(models.Model):

    date = models.DateField()
    description = models.TextField()
    is_completed = models.BooleanField(default=False)

    def __str__(self):
        return self.description
    
class Notification(models.Model):
    description = models.TextField()
    date = models.DateField()
    is_completed = models.BooleanField(default=False)

    def __str__(self):
        return self.description

    @property
    def should_display(self):
        today = timezone.localdate()
        start_date = self.date - timedelta(days=7)

        return (
            not self.is_completed and
            start_date <= today <= self.date
        )

class Symbol(models.Model):
    symbol = models.CharField(max_length=10)
    name = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.symbol

class Note(models.Model):
    content = models.TextField(blank=True, default="")
    handwritten_content = models.TextField(blank=True, default="[]")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return "My Note"


class PenColor(models.Model):
    name = models.CharField(max_length=30, unique=True)
    hex_code = models.CharField(
        max_length=7,
        validators=[RegexValidator(r"^#[0-9A-Fa-f]{6}$", "Enter a valid six-digit hex color.")],
    )
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "name"]

    def __str__(self):
        return self.name