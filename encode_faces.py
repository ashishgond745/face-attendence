"""
encode_faces.py
---------------
Scans the `known_faces/` directory, computes a 128-D face encoding for
each image, and saves the encodings + names to `encodings.pickle`.

Run this ONCE after adding new student images, and again whenever the
images change.

Usage:
    python encode_faces.py

Image naming convention:
    known_faces/<student_name>.jpg      -> one face per image
    Example: known_faces/Aman_Sharma.jpg
"""

import os
import pickle

import face_recognition


def main():
    known_faces_dir = "known_faces"
    encodings_file = "encodings.pickle"

    known_encodings = []
    known_names = []

    if not os.path.isdir(known_faces_dir):
        print(f"[ERROR] Folder '{known_faces_dir}' not found.")
        print("        Create it and drop student images named"
              " <student_name>.jpg")
        return

    for filename in os.listdir(known_faces_dir):
        if not filename.lower().endswith((".jpg", ".jpeg", ".png", ".bmp")):
            continue

        image_path = os.path.join(known_faces_dir, filename)
        student_name = os.path.splitext(filename)[0]

        print(f"[INFO] Processing {filename} ...")

        try:
            image = face_recognition.load_image_file(image_path)
        except Exception as e:
            print(f"   [WARN] Could not read {filename}: {e}")
            continue

        encodings = face_recognition.face_encodings(image)

        if len(encodings) == 0:
            print(f"   [WARN] No face detected in {filename}. Skipping.")
            continue

        if len(encodings) > 1:
            print(f"   [WARN] Multiple faces in {filename}. Using the first.")

        encoding = encodings[0]
        known_encodings.append(encoding)
        known_names.append(student_name)

    if len(known_encodings) == 0:
        print("[ERROR] No valid face encodings were found.")
        print("        Check that your images are clear, front-facing,"
              " and well-lit.")
        return

    data = {"encodings": known_encodings, "names": known_names}
    with open(encodings_file, "wb") as f:
        pickle.dump(data, f)

    print(f"\n[SUCCESS] Encoded {len(known_encodings)} face(s).")
    print(f"          Saved to '{encodings_file}'.")
    print(f"          Students: {known_names}")


if __name__ == "__main__":
    main()
