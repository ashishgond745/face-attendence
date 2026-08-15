from django.contrib import admin
from .models import AttendanceRecord, Course, Student


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('name', 'code')


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ('name', 'student_id', 'course')
    search_fields = ('name', 'student_id')


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'student', 'course', 'session_id')
    list_filter = ('course',)

