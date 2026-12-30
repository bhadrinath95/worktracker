from urllib.parse import urlsplit

from django.db import migrations


def reclassify_encrypted_documents(apps, schema_editor):
    FileType = apps.get_model('tracker', 'FileType')
    Document = apps.get_model('tracker', 'Document')

    file_types = list(FileType.objects.all())
    for document in Document.objects.all().iterator():
        path = urlsplit(str(document.fileurl)).path.lower()
        matches = []
        for file_type in file_types:
            for extension in (
                item.strip().lower()
                for item in file_type.extensions.split(',')
            ):
                if path.endswith(extension):
                    matches.append((len(extension), file_type))

        if matches:
            document.filetype = max(matches, key=lambda match: match[0])[1]
            document.save(update_fields=['filetype'])


class Migration(migrations.Migration):
    dependencies = [
        ('tracker', '0114_alter_task_started_date_alter_task_target_date_and_more'),
    ]

    operations = [
        migrations.RunPython(
            reclassify_encrypted_documents,
            migrations.RunPython.noop,
        ),
    ]
