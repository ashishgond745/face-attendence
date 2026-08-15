import csv
import time

from django.http import StreamingHttpResponse, JsonResponse, HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
 
from .camera import camera
from .models import AttendanceRecord
from .models import Student, Course
import os
import pickle
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt


@csrf_exempt
def upload_face(request):
    """Handle uploading a student's photo and add/update encodings.pickle.

    POST fields: name (required), course (optional), photo (file)
    Returns JSON {success: bool, message: str}
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    try:
        if request.method != 'POST':
            return JsonResponse({'error': 'POST required'}, status=405)

        name = request.POST.get('name')
        course_name = request.POST.get('course')
        photo = request.FILES.get('photo')

        if not name or not photo:
            return JsonResponse({'success': False, 'message': 'name and photo required'})

        # Ensure known_faces directory
        known_dir = os.path.join(settings.BASE_DIR, 'known_faces')
        os.makedirs(known_dir, exist_ok=True)

        # Save uploaded file
        ext = os.path.splitext(photo.name)[1] or '.jpg'
        safe_name = "".join(c if c.isalnum() or c in (' ', '_', '-') else '_' for c in name).strip()
        filename = f"{safe_name}{ext}"
        file_path = os.path.join(known_dir, filename)
        with open(file_path, 'wb') as f:
            for chunk in photo.chunks():
                f.write(chunk)

        # Compute encoding
        try:
            image = __import__('face_recognition').load_image_file(file_path)
            encs = __import__('face_recognition').face_encodings(image)
        except Exception as e:
            return JsonResponse({'success': False, 'message': f'face_recognition error: {e}'})

        if not encs:
            return JsonResponse({'success': False, 'message': 'No face detected in the photo.'})
        if len(encs) > 1:
            # proceed but warn
            message = 'Multiple faces detected; first face will be used.'
        else:
            message = 'Face encoded.'

        encoding = encs[0]

        # Update or create encodings.pickle
        enc_path = os.path.join(settings.BASE_DIR, 'encodings.pickle')
        data = {'encodings': [], 'names': []}
        if os.path.isfile(enc_path):
            try:
                with open(enc_path, 'rb') as f:
                    data = pickle.load(f)
            except Exception:
                data = {'encodings': [], 'names': []}

        # Append encoding and name
        data['encodings'].append(encoding)
        data['names'].append(name)
        try:
            with open(enc_path, 'wb') as f:
                pickle.dump(data, f)
        except Exception as e:
            return JsonResponse({'success': False, 'message': f'Could not save encodings: {e}'})

        # Create or update Course/Student
        course = None
        if course_name:
            course, _ = Course.objects.get_or_create(name=course_name)

        student, _ = Student.objects.get_or_create(name=name)
        student.photo = filename
        if course:
            student.course = course
        student.save()

        return JsonResponse({'success': True, 'message': message})
    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        return JsonResponse({'success': False, 'message': str(e), 'trace': tb})


def index(request):
    return render(request, "attendance/index.html", {
        "known_count": camera.known_count,
    })

def video_feed(request):
    """Stream MJPEG frames to the browser via multipart/x-mixed-replace."""

    def generate():
        try:
            while True:
                if camera.is_running:
                    frame = camera.get_frame()
                    if frame is None:
                        frame = camera.get_placeholder("Starting camera...")
                else:
                    frame = camera.get_placeholder()

                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"
                )
                time.sleep(0.03)
        except (ConnectionError, BrokenPipeError):
            pass

    return StreamingHttpResponse(
        generate(),
        content_type="multipart/x-mixed-replace; boundary=frame",
    )


@csrf_exempt
def start_session(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    # Accept optional camera source and session label from the client
    source = request.POST.get('source') or request.body and None
    session_label = request.POST.get('session_label')

    # If JSON body provided, try to parse source/session_label
    if not source and request.content_type == 'application/json':
        try:
            import json
            body = json.loads(request.body.decode('utf-8') or '{}')
            source = body.get('source')
            session_label = session_label or body.get('session_label')
        except Exception:
            pass

    # Default source is 0 (system default camera)
    if source is None:
        source = 0

    success, info = camera.start_session(source=source, session_label=session_label)
    return JsonResponse({
        "success": success,
        "session_id": camera.session_id,
        "message": info,
    })


@csrf_exempt
def stop_session(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    session_id = camera.stop_session()
    return JsonResponse({
        "success": True,
        "session_id": session_id,
        "message": "Session stopped",
    })


def attendance_list(request):
    session_id = camera.session_id
    if not session_id:
        return JsonResponse({"records": [], "count": 0, "running": False})

    records = (
        AttendanceRecord.objects
        .filter(session_id=session_id)
        .values("name", "timestamp")
    )

    records_list = [
        {
            "name": r["name"],
            "time": timezone.localtime(r["timestamp"]).strftime(
                "%Y-%m-%d %H:%M:%S"),
        }
        for r in records
    ]
    return JsonResponse({
        "records": records_list,
        "count": len(records_list),
        "running": camera.is_running,
    })


def download_csv(request):
    session_id = request.GET.get("session_id") or camera.session_id
    if not session_id:
        return HttpResponse("No session found", status=404)

    records = AttendanceRecord.objects.filter(session_id=session_id)

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = (
        f'attachment; filename="attendance_{session_id}.csv"'
    )

    writer = csv.writer(response)
    writer.writerow(["Name", "Time"])
    for r in records:
        writer.writerow([
            r.name,
            timezone.localtime(r.timestamp).strftime("%Y-%m-%d %H:%M:%S"),
        ])
    return response


def status(request):
    return JsonResponse({
        "running": camera.is_running,
        "session_id": camera.session_id,
        "marked_count": camera.marked_count,
        "known_count": camera.known_count,
    })


def probe_camera(request):
    """Probe a numeric camera index on the server to see if it opens.

    Query param: index (int)
    Returns JSON: {available: true/false}
    """
    idx = request.GET.get('index')
    try:
        idx_int = int(idx)
    except Exception:
        return JsonResponse({'available': False})

    import cv2
    cap = None
    try:
        cap = cv2.VideoCapture(idx_int)
        available = cap.isOpened()
        if available:
            # try to capture a single frame
            ret, _ = cap.read()
            available = available and ret
    except Exception:
        available = False
    finally:
        try:
            if cap:
                cap.release()
        except Exception:
            pass

    return JsonResponse({'available': bool(available)})
