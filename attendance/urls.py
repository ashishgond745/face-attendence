from django.urls import path
from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("video-feed/", views.video_feed, name="video_feed"),
    path("start/", views.start_session, name="start_session"),
    path("stop/", views.stop_session, name="stop_session"),
    path("attendance-list/", views.attendance_list, name="attendance_list"),
    path("download-csv/", views.download_csv, name="download_csv"),
    path("status/", views.status, name="status"),
    path("probe-camera/", views.probe_camera, name="probe_camera"),
    path("upload-face/", views.upload_face, name="upload_face"),
]
