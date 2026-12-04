"""
Face Recognition Engine
AI Attendance System

Pure recognition logic - no Streamlit, no UI. Responsible for:
    1. Building a face encoding for every registered student (cached,
       auto-invalidated when student photos change).
    2. Matching a freshly captured face against those known encodings.

Kept separate from any view module so the matching algorithm stays
testable and reusable (see test_face.py for a standalone manual test).
"""

import os

import cv2
import face_recognition
import numpy as np
import streamlit as st

from utils.database import get_all_students


# Lower tolerance = stricter matching = fewer false positives, more false
# rejections. 0.5 is a reasonable default for an attendance system where a
# false "present" is worse than asking someone to rescan.
FACE_MATCH_TOLERANCE = 0.5

SID, NAME, ROLL, DEPT, SEM, SEC, PHOTO, CREATED = range(8)


def _students_fingerprint(students):
    """Build a hashable fingerprint of (student_id, photo_path, mtime) for
    every student. Used as the cache key for _build_known_encodings so the
    expensive encoding step only reruns when a photo actually changes."""
    fingerprint = []
    for student in students:
        student_id = student[SID]
        photo_path = student[PHOTO]
        mtime = os.path.getmtime(photo_path) if photo_path and os.path.exists(photo_path) else 0
        fingerprint.append((student_id, photo_path, mtime))
    return tuple(fingerprint)


@st.cache_resource(show_spinner=False)
def _build_known_encodings(fingerprint):
    """Compute one face encoding per registered student photo. This is the
    expensive step (loading + running the face detector/encoder on every
    registered photo) and is cached against the fingerprint above."""
    encodings = {}
    skipped = []

    for student_id, photo_path, _mtime in fingerprint:
        if not photo_path or not os.path.exists(photo_path):
            skipped.append(student_id)
            continue

        try:
            image = face_recognition.load_image_file(photo_path)
            faces = face_recognition.face_encodings(image)
        except Exception:  # noqa: BLE001
            skipped.append(student_id)
            continue

        if not faces:
            skipped.append(student_id)
            continue

        encodings[student_id] = faces[0]

    return encodings, tuple(skipped)


def get_known_encodings():
    """Public entry point. Returns (encodings_dict, skipped_student_ids)
    for every currently registered student. Auto-invalidates when any
    student's photo changes, since the cache key is derived from live
    database state on every call."""
    students = get_all_students()
    fingerprint = _students_fingerprint(students)
    return _build_known_encodings(fingerprint)


def recognize_faces_in_frame(frame_bgr, known_encodings, tolerance=FACE_MATCH_TOLERANCE, downscale=0.25):
    """Detect and recognize every face in a BGR frame (as returned by
    cv2.VideoCapture.read()).

    Performance note: face detection/encoding is run on a downscaled copy
    of the frame (25% size by default) since detection cost scales with
    pixel count and attendance-scan use cases don't need full-resolution
    accuracy. Detected box coordinates are scaled back up to match the
    original frame before being returned, so callers can draw directly
    on the full-resolution frame.

    Returns a list of dicts, one per detected face:
        {"box": (top, right, bottom, left), "student_id": str|None, "confidence": float|None}
    student_id/confidence are None when the face doesn't match any known
    encoding within tolerance (i.e. "Unknown Person").
    """
    small_frame = cv2.resize(frame_bgr, (0, 0), fx=downscale, fy=downscale)
    # face_recognition/dlib expects RGB; cv2 frames are BGR. The slice
    # reverses the channel order; ascontiguousarray is required because
    # dlib needs a C-contiguous array and the reversed slice isn't one.
    rgb_small_frame = np.ascontiguousarray(small_frame[:, :, ::-1])

    face_locations = face_recognition.face_locations(rgb_small_frame)

    if not face_locations:
        return []

    face_encodings = face_recognition.face_encodings(rgb_small_frame, face_locations)

    known_ids = list(known_encodings.keys())
    known_vectors = [known_encodings[sid] for sid in known_ids] if known_ids else []

    scale = 1.0 / downscale
    results = []

    for (top, right, bottom, left), encoding in zip(face_locations, face_encodings):
        box = (int(top * scale), int(right * scale), int(bottom * scale), int(left * scale))

        student_id = None
        confidence = None

        if known_vectors:
            distances = face_recognition.face_distance(known_vectors, encoding)
            best_index = int(np.argmin(distances))
            best_distance = float(distances[best_index])

            if best_distance <= tolerance:
                student_id = known_ids[best_index]
                confidence = round((1 - best_distance) * 100, 1)

        results.append({"box": box, "student_id": student_id, "confidence": confidence})

    return results
