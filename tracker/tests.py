from datetime import timedelta
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (
    Document,
    FileType,
    Notification,
    Note,
    PenColor,
    Task,
    TaskType,
    Todo,
    Update,
)


class TaskModelTests(TestCase):
    def setUp(self):
        self.task_type = TaskType.objects.create(name="Work")

    def test_completed_task_sets_completed_date(self):
        task = Task.objects.create(name="Finish", task_type=self.task_type)
        task.status = "Completed"
        task.save()
        self.assertIsNotNone(task.completed_date)

    def test_non_completed_task_clears_completed_date(self):
        task = Task.objects.create(
            name="Resume",
            task_type=self.task_type,
            status="Completed",
            completed_date=timezone.localdate(),
        )
        task.status = "InProgress"
        task.save()
        self.assertIsNone(task.completed_date)

    def test_days_till_upcoming_uses_nearest_future_date(self):
        today = timezone.localdate()
        task = Task.objects.create(
            name="Upcoming",
            task_type=self.task_type,
            started_date=today,
            target_date=today + timedelta(days=5),
        )
        Update.objects.create(
            task=task,
            date=today + timedelta(days=2),
            description="Next update",
        )
        self.assertEqual(task.days_till_upcoming, 0)


class TrackerViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("tracker", password="StrongPass123!")
        self.client.login(username="tracker", password="StrongPass123!")
        self.task_type = TaskType.objects.create(name="Personal")

    def test_task_list_requires_authentication(self):
        self.client.logout()
        response = self.client.get(reverse("tracker:task_list"))
        self.assertEqual(response.status_code, 302)

    def test_encrypted_document_thumbnail_uses_decrypt_endpoint(self):
        task = Task.objects.create(name="Documents", task_type=self.task_type)
        update = Update.objects.create(task=task, description="Encrypted image")
        FileType.objects.create(
            name="encrypt",
            extensions=".enc",
            preview_html="",
        )
        Document.objects.create(
            update=update,
            filename="photo.jpg.enc",
            fileurl="Folder/photo.jpg.enc",
        )

        response = self.client.get(reverse("tracker:update_list", args=[task.pk]))

        self.assertContains(
            response,
            f'<img src="{reverse("social:decrypt_image")}?url=',
        )
        self.assertContains(response, "photo.jpg.enc")

    def test_create_and_toggle_todo(self):
        create_response = self.client.post(
            reverse("tracker:todo_list"),
            {"date": timezone.localdate(), "description": "Buy groceries", "is_completed": False},
        )
        todo = Todo.objects.get(description="Buy groceries")
        self.assertRedirects(create_response, reverse("tracker:todo_list"), fetch_redirect_response=False)

        toggle_response = self.client.post(reverse("tracker:todo_toggle", args=[todo.pk]))
        todo.refresh_from_db()
        self.assertTrue(todo.is_completed)
        self.assertRedirects(toggle_response, reverse("tracker:todo_list"), fetch_redirect_response=False)

    def test_save_note_creates_and_updates_note(self):
        response = self.client.post(reverse("tracker:save_note"), {"content": "# Hello"})
        self.assertContains(response, "Saved")
        note_response = self.client.get(reverse("tracker:note"))
        self.assertContains(note_response, "Hello")

    def test_save_note_persists_handwritten_drawing_separately(self):
        drawing = '[{"color":"#dc3545","size":4,"erase":false,"points":[{"x":0.1,"y":0.2}]}]'
        response = self.client.post(reverse("tracker:save_note"), {"drawing": drawing})
        note = Note.objects.get()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(note.handwritten_content, drawing)
        self.assertEqual(note.content, "")

    def test_handwritten_note_has_white_pen(self):
        PenColor.objects.create(name="Teal", hex_code="#008080", display_order=10)
        response = self.client.get(reverse("tracker:note"))
        self.assertContains(response, 'data-color="#ffffff"')
        self.assertContains(response, 'aria-label="White pen"')
        self.assertContains(response, 'data-color="#008080"')
        self.assertContains(response, 'aria-label="Teal pen"')
        self.assertContains(response, 'id="download-image"')

    def test_save_note_rejects_invalid_drawing_json(self):
        response = self.client.post(reverse("tracker:save_note"), {"drawing": "not-json"})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Note.objects.exists())

    def test_mark_task_complete_updates_status(self):
        task = Task.objects.create(name="Complete me", task_type=self.task_type)
        response = self.client.post(reverse("tracker:mark_task_complete", args=[task.pk]))
        task.refresh_from_db()
        self.assertEqual(task.status, "Completed")
        self.assertEqual(task.completed_date, timezone.localdate())
        self.assertRedirects(response, reverse("tracker:task_list"), fetch_redirect_response=False)

    def test_notification_should_display_only_in_window(self):
        today = timezone.localdate()
        notification = Notification.objects.create(
            description="Reminder",
            date=today + timedelta(days=3),
        )
        self.assertTrue(notification.should_display)
        notification.is_completed = True
        notification.save()
        self.assertFalse(notification.should_display)


class DocumentTests(TestCase):
    def setUp(self):
        self.task_type = TaskType.objects.create(name="Work")
        self.task = Task.objects.create(name="Task", task_type=self.task_type)
        self.update = Update.objects.create(task=self.task, description="Update")

    def test_document_detects_extension_and_preview_renders(self):
        pdf_type = FileType.objects.create(
            name="pdf",
            extensions=".pdf,.PDF",
            preview_html='<a href="{{ github_url }}">{{ filename }}</a>',
        )
        document = Document(
            update=self.update,
            filename="report.pdf",
            fileurl="Folder/report.pdf",
        )
        document.save()
        self.assertEqual(document.filetype, pdf_type)
        self.assertIn("report.pdf", document.render_preview())

    def test_document_detects_encrypted_image_extension_suffix(self):
        image_type = FileType.objects.create(
            name=".jpg.enc,.jpeg.enc,.png.enc,.gif.enc",
            extensions=".jpg.enc,.jpeg.enc,.png.enc,.gif.enc",
            preview_html='<img src="/social/images/decrypt/?url={{ github_url }}">',
        )
        Document.objects.create(
            update=self.update,
            filename="Post15a.jpeg.enc",
            fileurl="Post15a.jpeg.enc",
        )
        document = Document.objects.get(filename="Post15a.jpeg.enc")

        self.assertEqual(document.filetype, image_type)
        self.assertTrue(document.is_encrypted)
        self.assertIn("/social/images/decrypt/?url=", document.render_preview())

    def test_document_converts_github_blob_url_to_raw_url(self):
        video_type = FileType.objects.create(
            name="encryptvideo",
            extensions=".mp4.enc",
            preview_html='<source src="/social/images/decrypt/?url={{ github_url }}" type="video/mp4">',
        )
        document = Document.objects.create(
            update=self.update,
            filename="testvc.mp4.enc",
            fileurl="https://github.com/tenctech10c/Document/blob/main/testvc.mp4.enc",
        )

        self.assertEqual(document.filetype, video_type)
        self.assertEqual(
            document.github_url(),
            "https://raw.githubusercontent.com/tenctech10c/Document/main/testvc.mp4.enc",
        )

    def test_document_save_removes_bidi_control_characters(self):
        document = Document(
            update=self.update,
            filename="file",
            fileurl="folder/\u202efile.pdf",
        )
        document.save()
        self.assertNotIn("\u202e", document.fileurl)
