from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="AttendanceRecord",
            fields=[
                ("id", models.BigAutoField(
                    auto_created=True, primary_key=True,
                    serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=200)),
                ("timestamp", models.DateTimeField(auto_now_add=True)),
                ("session_id", models.CharField(
                    db_index=True, max_length=50)),
            ],
            options={
                "ordering": ["timestamp"],
                "unique_together": {("name", "session_id")},
            },
        ),
    ]
