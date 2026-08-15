# Django Face-Recognition Attendance System

A web-based attendance system that uses your webcam to recognize registered
students and mark them present. Built with Django + face_recognition.

## Project structure

```
face_attendance_project/
├── manage.py
├── requirements.txt
├── README.md
├── encode_faces.py            <- builds encodings.pickle from known_faces/
├── known_faces/               <- put student photos here
├── attendance_logs/            <- (reserved; CSV now comes from the DB)
├── db.sqlite3                  <- created after `python manage.py migrate`
├── encodings.pickle            <- created by `python encode_faces.py`
├── face_attendance_project/    <- Django project package
│   ├── settings.py
│   └── urls.py
└── attendance/                 <- the attendance app
    ├── models.py               <- AttendanceRecord model
    ├── views.py                <- web views (index, video feed, start/stop, CSV)
    ├── camera.py               <- CameraManager singleton (recognition loop)
    ├── urls.py
    └── templates/attendance/
        └── index.html          <- the web UI
```

## Prerequisites

1. Python 3.8+ (3.10 or 3.11 recommended for dlib build compatibility)
2. A working webcam
3. CMake + C++ compiler (needed to build dlib, which face-recognition depends on)
   - Windows: install Visual Studio Build Tools + CMake
   - macOS: `brew install cmake`
   - Linux: `sudo apt install cmake build-essential`

## Setup

```bash
# 1. Create and activate a virtual environment
python -m venv venv

# Windows:
venv\Scripts\activate
# macOS / Linux:
source venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Add student photos
#    Put clear, front-facing photos in known_faces/
#    Name them: <student_name>.jpg  (e.g. Aman_Sharma.jpg)

# 4. Build the face encodings
python encode_faces.py

# 5. Run database migrations
python manage.py migrate

# 6. Start the development server
python manage.py runserver
```

Open **http://127.0.0.1:8000** in your browser.

## Using the app

1. Click **Start Session** -- the webcam turns on and face recognition begins.
2. Recognized faces get a green box + name; unknown faces get a red box.
3. Each recognized student is automatically marked present (once per session).
4. The attendance table on the right updates live every 2 seconds.
5. Click **Stop Session** to turn off the camera.
6. Click **Download CSV** to export the session's attendance.

## How it works

- **camera.py** is a singleton `CameraManager` that runs the face-recognition
  loop in a background thread -- this is the Django-adapted version of your
  standalone `attendance.py`.
- Instead of `cv2.imshow()`, processed frames are JPEG-encoded and streamed
  to the browser as MJPEG via an `<img>` tag pointing at `/video-feed/`.
- Attendance records are written to the Django database (SQLite) in real time
  as faces are recognized. A `unique_together` constraint prevents duplicates.
- The web page polls `/attendance-list/` every 2 seconds to refresh the table.

## Notes

- If the auto-reloader causes issues with the camera thread, run with
  `python manage.py runserver --noreload`.
- If you add new student photos after the server is running, re-run
  `python encode_faces.py` and restart the server.
- Good lighting and front-facing photos improve accuracy significantly.
- The `tolerance` parameter (default 0.6) controls matching strictness.
  Lower it (e.g. 0.5) for stricter matching, raise it for more leniency.
