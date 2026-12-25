from django.db import migrations


def update_white_pen_color(apps, schema_editor):
    PenColor = apps.get_model("tracker", "PenColor")
    PenColor.objects.filter(name="White", hex_code="#ffffff").update(hex_code="#fffffa")


def restore_white_pen_color(apps, schema_editor):
    PenColor = apps.get_model("tracker", "PenColor")
    PenColor.objects.filter(name="White", hex_code="#fffffa").update(hex_code="#ffffff")


class Migration(migrations.Migration):

    dependencies = [
        ("tracker", "0105_pencolor"),
    ]

    operations = [
        migrations.RunPython(update_white_pen_color, restore_white_pen_color),
    ]
