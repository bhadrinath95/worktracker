from django.db import migrations


def restore_white_pen_color(apps, schema_editor):
    PenColor = apps.get_model("tracker", "PenColor")
    PenColor.objects.filter(name="White", hex_code="#fffffa").update(hex_code="#ffffff")


def reapply_white_pen_color(apps, schema_editor):
    PenColor = apps.get_model("tracker", "PenColor")
    PenColor.objects.filter(name="White", hex_code="#ffffff").update(hex_code="#fffffa")


class Migration(migrations.Migration):

    dependencies = [
        ("tracker", "0106_change_white_pen_hex"),
    ]

    operations = [
        migrations.RunPython(restore_white_pen_color, reapply_white_pen_color),
    ]
