"""
Register Student
AI Attendance System

Handles:
    - Student information
    - Face photo capture
    - Face validation
    - Unique student ID generation
    - Database registration
"""

import os
import re
import sqlite3
from datetime import datetime

import face_recognition
import numpy as np
import streamlit as st

from utils.database import (
    insert_student,
    student_exists,
    get_all_students,
)


# ==========================================================================
# Constants
# ==========================================================================

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

STUDENT_PHOTOS_DIR = os.path.join(
    PROJECT_ROOT,
    "data",
    "student_photos",
)

os.makedirs(
    STUDENT_PHOTOS_DIR,
    exist_ok=True,
)


SID, NAME, ROLL, DEPT, SEM, SEC, PHOTO, CREATED = range(8)


# ==========================================================================
# Session State
# ==========================================================================

def _init_state():
    defaults = {
        "register_camera_open": False,
        "register_camera_counter": 0,
        "register_form_counter": 0,
        "register_success_message": None,
    }

    for key, value in defaults.items():

        if key not in st.session_state:
            st.session_state[key] = value


# ==========================================================================
# Header
# ==========================================================================

def _render_header():

    st.markdown(
        """
        <div class="erp-header">
            <div>
                <div class="erp-title">Register Student</div>
                <div class="erp-subtitle">
                    Register a student and capture their face for attendance
                    recognition
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ==========================================================================
# Student ID Generator
# ==========================================================================

def _generate_student_id(students):
    """
    Generate the next STUxxxx style ID.

    Existing IDs are inspected instead of relying on the number
    of students, so deleted records do not cause accidental ID
    collisions.
    """

    highest_number = 0

    for student in students:

        student_id = str(
            student[SID] or ""
        ).strip().upper()

        match = re.fullmatch(
            r"STU(\d+)",
            student_id,
        )

        if match:

            number = int(
                match.group(1)
            )

            highest_number = max(
                highest_number,
                number,
            )

    return f"STU{highest_number + 1:04d}"


# ==========================================================================
# Input Validation
# ==========================================================================

def _validate_name(name):
    """
    Validate a student's full name.
    """

    name = (name or "").strip()

    if not name:
        return False, "Please enter the student's full name."

    if len(name) < 2:
        return False, "Student name must contain at least 2 characters."

    if len(name) > 100:
        return False, "Student name is too long."

    if not re.fullmatch(
        r"[A-Za-z][A-Za-z .'-]*",
        name,
    ):
        return (
            False,
            "Student name contains invalid characters.",
        )

    return True, None


def _validate_roll_number(roll_number):
    """
    Validate roll number.

    Allows common formats such as:
        3185
        BCA3185
        5B3185
    """

    roll_number = (roll_number or "").strip()

    if not roll_number:
        return False, "Please enter the roll number."

    if len(roll_number) > 30:
        return False, "Roll number is too long."

    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9/_-]*",
        roll_number,
    ):
        return (
            False,
            "Roll number contains invalid characters.",
        )

    return True, None


# ==========================================================================
# Face Validation
# ==========================================================================

def _validate_face(captured_photo):
    """
    Validate the captured image.

    Registration is allowed only when exactly one face
    is detectable.
    """

    if captured_photo is None:
        return (
            False,
            "Please capture a face photo before registering.",
            None,
        )

    try:

        image_bytes = np.asarray(
            bytearray(
                captured_photo.getvalue()
            ),
            dtype=np.uint8,
        )

        image = face_recognition.load_image_file(
            captured_photo
        )

        faces = face_recognition.face_locations(
            image
        )

    except Exception as exc:

        return (
            False,
            f"Could not process the captured photo: {exc}",
            None,
        )

    if len(faces) == 0:

        return (
            False,
            (
                "No face detected. "
                "Look directly at the camera and try again "
                "with better lighting."
            ),
            None,
        )

    if len(faces) > 1:

        return (
            False,
            (
                f"{len(faces)} faces detected. "
                "Only one person's face should be visible."
            ),
            None,
        )

    return True, None, image


# ==========================================================================
# Save Photo
# ==========================================================================

def _save_student_photo(
    image,
    student_id,
):
    """
    Save the validated face image.

    Student ID is used for the filename so duplicate names
    cannot overwrite each other's photos.
    """

    filename = f"{student_id}.jpg"

    photo_path = os.path.join(
        STUDENT_PHOTOS_DIR,
        filename,
    )

    try:

        # face_recognition.load_image_file returns RGB.
        from PIL import Image

        pil_image = Image.fromarray(
            image
        )

        pil_image.save(
            photo_path,
            format="JPEG",
            quality=95,
        )

        return photo_path

    except Exception:
        return None


# ==========================================================================
# Camera Controls
# ==========================================================================

def _open_camera():

    st.session_state.register_camera_open = True

    st.session_state.register_camera_counter += 1


def _close_camera():

    st.session_state.register_camera_open = False

    st.session_state.register_camera_counter += 1


# ==========================================================================
# Main Page
# ==========================================================================

def register_student_page():

    _init_state()

    _render_header()

    st.markdown("")

    # ======================================================================
    # Student Information
    # ======================================================================

    st.markdown("### Student Information")

    col1, col2 = st.columns(2)

    with col1:

        student_name = st.text_input(
            "Full Name",
            placeholder="Enter student's full name",
            key=f"register_student_name_{st.session_state.register_form_counter}",
        )

    with col2:

        roll_number = st.text_input(
            "Roll Number",
            placeholder="Enter roll number",
            key=f"register_roll_number_{st.session_state.register_form_counter}",
        )

    col3, col4, col5 = st.columns(3)

    with col3:

        department = st.selectbox(
            "Department",
            [
                "BCA",
            ],
            key="register_department",
        )

    with col4:

        semester = st.selectbox(
            "Semester",
            list(range(1, 9)),
            index=4,
            format_func=lambda value: f"Semester {value}",
            key="register_semester",
        )

    with col5:

        section = st.selectbox(
            "Section",
            [
                "A",
                "B",
                "C",
            ],
            index=1,
            key="register_section",
        )

    st.markdown("")

    # ======================================================================
    # Face Photo
    # ======================================================================

    st.markdown("### Face Photo")

    st.caption(
        "Capture a clear front-facing photo. "
        "Only one face should be visible in the frame."
    )

    # ----------------------------------------------------------------------
    # Camera closed
    # ----------------------------------------------------------------------

    if not st.session_state.register_camera_open:

        if st.button(
            "📷 Open Camera",
            use_container_width=True,
            type="primary",
            key="open_register_camera",
        ):

            _open_camera()

            st.rerun()

        st.info(
            "Camera is closed. Click **Open Camera** to capture "
            "the student's face."
        )

        return

    # ----------------------------------------------------------------------
    # Camera open
    # ----------------------------------------------------------------------

    camera_key = (
        f"register_camera_"
        f"{st.session_state.register_camera_counter}"
    )

    captured_photo = st.camera_input(
        "Capture Student Face",
        key=camera_key,
    )

    col_cancel, col_space = st.columns(
        [1, 3]
    )

    with col_cancel:

        if st.button(
            "Cancel Camera",
            use_container_width=True,
            key="cancel_register_camera",
        ):

            _close_camera()

            st.rerun()

    # ======================================================================
    # Captured Photo Preview + Validation
    # ======================================================================

    if captured_photo is None:

        st.info(
            "Position the student's face clearly inside the camera "
            "and capture the photo."
        )

        return

    st.markdown("---")

    st.markdown("### Captured Photo")

    preview_col, validation_col = st.columns(
        [1, 1]
    )

    with preview_col:

        st.image(
            captured_photo,
            caption="Student face photo",
            use_container_width=True,
        )

    # ----------------------------------------------------------------------
    # Validate face
    # ----------------------------------------------------------------------

    with validation_col:

        with st.spinner(
            "Checking face..."
        ):

            face_valid, face_error, image = _validate_face(
                captured_photo
            )

        if not face_valid:

            st.error(face_error)

            st.warning(
                "Please capture another photo with exactly "
                "one clear face."
            )

            return

        st.success(
            "Face detected successfully."
        )

        st.caption(
            "The photo is valid for face recognition."
        )

    # ======================================================================
    # Registration Button
    # ======================================================================

    st.markdown("---")

    st.markdown("### Complete Registration")

    if st.button(
        "✅ Register Student",
        use_container_width=True,
        type="primary",
        key="register_student_button",
    ):

        # ------------------------------------------------------------------
        # Validate name
        # ------------------------------------------------------------------

        valid, error = _validate_name(
            student_name
        )

        if not valid:

            st.error(error)

            return

        # ------------------------------------------------------------------
        # Validate roll
        # ------------------------------------------------------------------

        valid, error = _validate_roll_number(
            roll_number
        )

        if not valid:

            st.error(error)

            return

        clean_name = student_name.strip()
        clean_roll = roll_number.strip()

        # ------------------------------------------------------------------
        # Duplicate roll number
        # ------------------------------------------------------------------

        if student_exists(
            clean_roll
        ):

            st.error(
                f"Roll number **{clean_roll}** is already registered."
            )

            st.info(
                "Use a different roll number or edit the existing "
                "student from the Students page."
            )

            return

        # ------------------------------------------------------------------
        # Get current students
        # ------------------------------------------------------------------

        students = get_all_students()

        student_id = _generate_student_id(
            students
        )

        # ------------------------------------------------------------------
        # Save photo
        # ------------------------------------------------------------------

        with st.spinner(
            "Saving student photo..."
        ):

            photo_path = _save_student_photo(
                image,
                student_id,
            )

        if not photo_path:

            st.error(
                "Could not save the student photo. "
                "Registration was cancelled."
            )

            return

        # ------------------------------------------------------------------
        # Database registration
        # ------------------------------------------------------------------

        created_at = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        try:

            insert_student(
                student_id=student_id,
                student_name=clean_name,
                roll_number=clean_roll,
                department=department,
                semester=int(semester),
                section=section,
                photo_path=photo_path,
                created_at=created_at,
            )

        except sqlite3.IntegrityError as exc:

            # Remove photo because DB registration failed.
            try:
                if os.path.exists(photo_path):
                    os.remove(photo_path)
            except OSError:
                pass

            message = str(exc).lower()

            if "roll_number" in message:

                st.error(
                    "This roll number is already registered."
                )

            elif "student_id" in message:

                st.error(
                    "A Student ID collision occurred. "
                    "Please try registering again."
                )

            else:

                st.error(
                    "Student registration failed because of a "
                    "database constraint."
                )

            return

        except Exception as exc:

            # Remove photo because DB registration failed.
            try:
                if os.path.exists(photo_path):
                    os.remove(photo_path)
            except OSError:
                pass

            st.error(
                f"Student registration failed: {exc}"
            )

            return

        # ------------------------------------------------------------------
        # Clear face-recognition cache
        # ------------------------------------------------------------------

        try:

            st.cache_resource.clear()

        except Exception:
            pass

        # ------------------------------------------------------------------
        # Success
        # ------------------------------------------------------------------

        st.success(
            f"Student **{clean_name}** registered successfully."
        )

        st.info(
            f"Student ID: **{student_id}**  •  "
            f"Roll Number: **{clean_roll}**  •  "
            f"Semester: **{semester}**  •  "
            f"Section: **{section}**"
        )

        # ------------------------------------------------------------------
        # Reset registration state
        # ------------------------------------------------------------------

        st.session_state.register_camera_open = False
        st.session_state.register_camera_counter += 1

        st.session_state.register_student_name = ""
        st.session_state.register_roll_number = ""

        st.rerun()