from django.db import models


class AttendanceRecord(models.Model):
    # Backwards-compatible name (kept for existing data)
    name = models.CharField(max_length=200, blank=True, null=True)
    # Link to Student (optional) for richer university use-cases
    student = models.ForeignKey(
        "Student", on_delete=models.SET_NULL, null=True, blank=True,
    )
    course = models.ForeignKey(
        "Course", on_delete=models.SET_NULL, null=True, blank=True,
    )
    timestamp = models.DateTimeField(auto_now_add=True)
    session_id = models.CharField(max_length=50, db_index=True)

    class Meta:
        ordering = ["timestamp"]
        # prefer student+session uniqueness when student exists; keep name fallback
        unique_together = ["name", "session_id"]

    def __str__(self):
        display = self.name or (self.student and self.student.name) or "Unknown"
        return f"{display} - {self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}"


class Course(models.Model):
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=50, blank=True)

    def __str__(self):
        return f"{self.name} ({self.code})" if self.code else self.name


class Student(models.Model):
    name = models.CharField(max_length=200)
    student_id = models.CharField(max_length=64, blank=True)
    photo = models.CharField(max_length=500, blank=True,
                             help_text="Path under known_faces/")
    course = models.ForeignKey(Course, on_delete=models.SET_NULL,
                               null=True, blank=True)

    def __str__(self):
        return f"{self.name} ({self.student_id})" if self.student_id else self.name
