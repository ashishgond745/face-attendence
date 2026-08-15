import os
import cv2
import pickle
import threading
import datetime
import time

import numpy as np
import face_recognition
from django.conf import settings
from django.db import connection
from .models import AttendanceRecord


class CameraManager:
    """Singleton that runs the face-recognition loop in a background thread.

    This is the Django-adapted version of the standalone attendance.py:
      - cv2.imshow() is replaced by JPEG frames served via MJPEG streaming.
      - Attendance records are written to the Django database (SQLite) in
        real time instead of a CSV file at the end.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._frame = None            # latest JPEG-encoded frame
        self._thread = None
        self._running = False
        self._cap = None
        self._known_encodings = []
        self._known_names = []
        self._session_id = None
        self._marked_present = set()
        self._frame_count = 0

        # Tuning parameters (from the standalone attendance.py)
        self.tolerance = 0.6
        self.process_every = 5
        self.scale = 0.5
        self.max_faces = 2
        self.loop_sleep = 0.02

        self._load_encodings()

    # ------------------------------------------------------------------
    # Encoding management
    # ------------------------------------------------------------------
    def _load_encodings(self):
        encodings_path = os.path.join(settings.BASE_DIR, "encodings.pickle")
        if os.path.isfile(encodings_path):
            with open(encodings_path, "rb") as f:
                data = pickle.load(f)
            self._known_encodings = data["encodings"]
            self._known_names = data["names"]
            print(f"[Camera] Loaded {len(self._known_names)} known face(s).")
        else:
            print("[Camera] No encodings.pickle found. "
                  "Run encode_faces.py first.")

    # ------------------------------------------------------------------
    # Session control
    # ------------------------------------------------------------------
    def start_session(self, source=0, session_label=None):
        """Start the recognition loop using the given camera source.

        `source` may be an int device index (0,1,...) or a string URL
        (rtsp://..., http://..., or a filesystem path). `session_label`
        optionally sets a custom session id label.
        """
        with self._lock:
            if self._running:
                return False, "Already running"
            self._running = True
            # session id uses timestamp unless caller provides a label
            self._session_id = (session_label or
                                datetime.datetime.now().strftime(
                                    "%Y%m%d_%H%M%S"))
            self._marked_present.clear()
            self._frame_count = 0

        # Allow numeric string -> int conversion
        try:
            if isinstance(source, str) and source.isdigit():
                source = int(source)
        except Exception:
            pass

        # Open the capture device/URL
        try:
            self._cap = cv2.VideoCapture(source)
        except Exception:
            self._cap = None
        if not self._cap or not self._cap.isOpened():
            with self._lock:
                self._running = False
                self._cap = None
            return False, "Could not open webcam"

        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return True, self._session_id

    def stop_session(self):
        with self._lock:
            self._running = False
            session_id = self._session_id

        if self._thread:
            self._thread.join(timeout=5)
            self._thread = None
        if self._cap:
            self._cap.release()
            self._cap = None

        return session_id

    # ------------------------------------------------------------------
    # Recognition loop (runs in background thread)
    # ------------------------------------------------------------------
    def _loop(self):
        last_locations = []
        last_names = []

        try:
            while self._running:
                ret, frame = self._cap.read()
                if not ret:
                    break

                self._frame_count += 1
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

                # Downscale for recognition
                if self.scale != 1.0:
                    small_rgb = cv2.resize(
                        rgb_frame,
                        (int(rgb_frame.shape[1] * self.scale),
                         int(rgb_frame.shape[0] * self.scale)),
                        interpolation=cv2.INTER_LINEAR,
                    )
                else:
                    small_rgb = rgb_frame

                # Recognition every Nth frame
                if (self._frame_count % self.process_every == 0
                        and self._known_encodings):
                    face_locations_small = \
                        face_recognition.face_locations(small_rgb)

                    if len(face_locations_small) > self.max_faces:
                        face_locations_small = \
                            face_locations_small[:self.max_faces]

                    face_encodings_small = \
                        face_recognition.face_encodings(
                            small_rgb, face_locations_small)

                    face_names = []
                    for face_encoding in face_encodings_small:
                        matches = face_recognition.compare_faces(
                            self._known_encodings, face_encoding,
                            tolerance=self.tolerance,
                        )
                        name = "Unknown"
                        if True in matches:
                            distances = face_recognition.face_distance(
                                self._known_encodings, face_encoding
                            )
                            best_index = distances.argmin()
                            if matches[best_index]:
                                name = self._known_names[best_index]

                        face_names.append(name)

                        if name != "Unknown":
                            self._mark_attendance(name)

                    # Scale locations back to original frame size
                    if self.scale != 1.0:
                        inv = 1.0 / self.scale
                        last_locations = [
                            (int(t * inv), int(r * inv),
                             int(b * inv), int(l * inv))
                            for (t, r, b, l) in face_locations_small
                        ]
                    else:
                        last_locations = list(face_locations_small)
                    last_names = face_names

                # Draw results on original frame
                self._draw_results(frame, last_locations, last_names)

                # Status overlay
                status = (f"Marked: {len(self._marked_present)}  "
                          f"|  Frame: {self._frame_count}")
                cv2.putText(frame, status, (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                            (0, 255, 255), 2)

                # Encode to JPEG and store for the streaming view
                ok, jpeg = cv2.imencode(".jpg", frame)
                if ok:
                    with self._lock:
                        self._frame = jpeg.tobytes()

                time.sleep(self.loop_sleep)
        finally:
            connection.close()

    def _mark_attendance(self, name):
        """Record attendance in the in-memory set AND the database."""
        with self._lock:
            if name in self._marked_present:
                return
            self._marked_present.add(name)

        # DB write (outside the lock to avoid blocking the video loop)
        try:
            AttendanceRecord.objects.get_or_create(
                name=name,
                session_id=self._session_id,
            )
            print(f"[ATTENDANCE] {name} marked present.")
        except Exception as e:
            print(f"[ERROR] DB write failed for {name}: {e}")

    def _draw_results(self, frame, face_locations, face_names):
        for (top, right, bottom, left), name in \
                zip(face_locations, face_names):
            color = (0, 255, 0) if name != "Unknown" else (0, 0, 255)
            cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
            cv2.rectangle(frame, (left, bottom - 35),
                          (right, bottom), color, cv2.FILLED)
            cv2.putText(frame, name, (left + 6, bottom - 6),
                        cv2.FONT_HERSHEY_DUPLEX, 1.0, (255, 255, 255), 1)

    # ------------------------------------------------------------------
    # Frame access for the MJPEG streaming view
    # ------------------------------------------------------------------
    def get_frame(self):
        with self._lock:
            return self._frame

    def get_placeholder(self, text="Camera is off"):
        img = np.zeros((480, 640, 3), dtype=np.uint8)
        cv2.putText(img, text, (140, 230),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (120, 120, 120), 2)
        cv2.putText(img, "Click 'Start Session'", (150, 270),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (120, 120, 120), 1)
        ok, jpeg = cv2.imencode(".jpg", img)
        return jpeg.tobytes() if ok else b""

    # ------------------------------------------------------------------
    # Status properties
    # ------------------------------------------------------------------
    @property
    def is_running(self):
        return self._running

    @property
    def session_id(self):
        return self._session_id

    @property
    def marked_count(self):
        with self._lock:
            return len(self._marked_present)

    @property
    def known_names(self):
        return list(self._known_names)

    @property
    def known_count(self):
        return len(self._known_names)


# Module-level singleton -- imported by views.py
camera = CameraManager()
