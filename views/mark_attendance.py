import time
from datetime import datetime

import cv2
import numpy as np
import streamlit as st
from PIL import Image

from utils.database import (
    get_all_students,
    get_all_subjects_with_faculty,
    get_current_timetable_slot,
    get_today_timetable_for_subject,
    mark_attendance,
)

from utils.face_engine import (
    get_known_encodings,
    recognize_faces_in_frame,
)

from utils.sheets_sync import (
    sync_attendance_row,
    is_configured,
)

from utils.attendance_rules import (
    check_attendance_eligibility,
)


# ==========================================================================
# CONSTANTS
# ==========================================================================

DIVISIONS = [
    "A",
    "B",
    "C",
    "D",
    "E",
]

LECTURE_NUMBERS = list(range(1, 9))


# ==========================================================================
# SESSION STATE
# ==========================================================================

def _initialize_session_state():

    defaults = {
        "attendance_subject": None,
        "attendance_division": None,
        "attendance_faculty": None,
        "attendance_lecture_number": 1,
        "attendance_lecture_start_time": "",
        "attendance_scan_ready": False,
        "attendance_camera_key_counter": 0,
        "attendance_session_log": [],
        "attendance_scan_marked_ids": set(),
        "attendance_last_result": None,
        "attendance_previous_subject": None,
        "attendance_previous_division": None,
        "attendance_previous_faculty": None,
    }

    for key, value in defaults.items():

        if key not in st.session_state:
            st.session_state[key] = value


# ==========================================================================
# HELPERS
# ==========================================================================

def _format_time_for_display(time_string):
    """
    Convert HH:MM / HH:MM:SS into 12-hour display format.
    """

    if not time_string:
        return ""

    value = str(time_string).strip()

    for fmt in (
        "%H:%M",
        "%H:%M:%S",
    ):

        try:

            parsed = datetime.strptime(
                value,
                fmt,
            )

            return parsed.strftime(
                "%I:%M %p"
            )

        except ValueError:
            continue

    return value


def _normalize_time_input(value):
    """
    Normalize manually typed lecture start time.

    Accepted examples:

        09:00
        9:00
        09:00 AM
        9:00 AM
        14:30
        02:30 PM
    """

    value = str(value or "").strip()

    if not value:
        return ""

    formats = [
        "%H:%M",
        "%H:%M:%S",
        "%I:%M %p",
        "%I:%M%p",
        "%I:%M:%S %p",
        "%I:%M:%S%p",
    ]

    for fmt in formats:

        try:

            parsed = datetime.strptime(
                value.upper(),
                fmt,
            )

            return parsed.strftime(
                "%H:%M"
            )

        except ValueError:
            continue

    return value


def _time_is_valid(value):
    """
    Validate manually entered time.
    """

    normalized = _normalize_time_input(
        value
    )

    if not normalized:
        return False

    try:

        datetime.strptime(
            normalized,
            "%H:%M",
        )

        return True

    except ValueError:

        return False


def _get_subject_display(subject):
    """
    Subject dropdown label.

    IMPORTANT:
    Only subject name is shown.
    Semester / Division are NOT included.
    """

    return str(
        subject["subject_name"]
    )


def _get_subject_by_index(
    subjects,
    index,
):

    if not subjects:
        return None

    if index < 0 or index >= len(subjects):
        return None

    return subjects[index]


# ==========================================================================
# SESSION CHANGE HANDLING
# ==========================================================================

def _handle_session_change(
    subject_id,
    division,
    faculty_id,
):

    previous_subject = (
        st.session_state.get(
            "attendance_previous_subject"
        )
    )

    previous_division = (
        st.session_state.get(
            "attendance_previous_division"
        )
    )

    previous_faculty = (
        st.session_state.get(
            "attendance_previous_faculty"
        )
    )

    changed = (
        previous_subject != subject_id
        or previous_division != division
        or previous_faculty != faculty_id
    )

    if not changed:
        return

    # --------------------------------------------------------------
    # Save current selection
    # --------------------------------------------------------------

    st.session_state.attendance_previous_subject = (
        subject_id
    )

    st.session_state.attendance_previous_division = (
        division
    )

    st.session_state.attendance_previous_faculty = (
        faculty_id
    )

    # --------------------------------------------------------------
    # Force fresh camera session
    # --------------------------------------------------------------

    st.session_state.attendance_camera_key_counter += 1

    st.session_state.attendance_scan_ready = False

    st.session_state.attendance_session_log = []

    st.session_state.attendance_scan_marked_ids = set()

    st.session_state.attendance_last_result = None


# ==========================================================================
# LECTURE START TIME
# ==========================================================================

def _get_automatic_start_time(
    subject_id,
):

    if not subject_id:
        return ""

    # --------------------------------------------------------------
    # First preference:
    # Current timetable slot
    # --------------------------------------------------------------

    try:

        current_slot = (
            get_current_timetable_slot(
                subject_id
            )
        )

    except Exception:

        current_slot = None

    if current_slot:

        return str(
            current_slot.get(
                "start_time",
                "",
            )
        )

    # --------------------------------------------------------------
    # Second preference:
    # Today's subject timetable
    # --------------------------------------------------------------

    try:

        today_slots = (
            get_today_timetable_for_subject(
                subject_id
            )
        )

    except Exception:

        today_slots = []

    if today_slots:

        return str(
            today_slots[0].get(
                "start_time",
                "",
            )
        )

    return ""


def _render_lecture_details(
    subject_id,
):

    st.subheader(
        "Lecture Details"
    )

    col_number, col_start = st.columns(
        [1, 1]
    )

    # ======================================================================
    # LECTURE NUMBER
    # ======================================================================

    with col_number:

        lecture_number = st.selectbox(
            "Lecture Number",
            LECTURE_NUMBERS,
            index=(
                LECTURE_NUMBERS.index(
                    st.session_state.get(
                        "attendance_lecture_number",
                        1,
                    )
                )
                if st.session_state.get(
                    "attendance_lecture_number",
                    1,
                ) in LECTURE_NUMBERS
                else 0
            ),
            key="attendance_lecture_number",
        )

    # ======================================================================
    # AUTOMATIC START TIME
    # ======================================================================

    automatic_time = (
        _get_automatic_start_time(
            subject_id
        )
    )

    # --------------------------------------------------------------
    # Fill automatic time only when:
    #
    # 1. timetable has a value
    # 2. current field is empty
    #
    # This means the user can manually change/type the time.
    # --------------------------------------------------------------

    if (
        automatic_time
        and not st.session_state.get(
            "attendance_lecture_start_time",
            "",
        ).strip()
    ):

        st.session_state.attendance_lecture_start_time = (
            automatic_time
        )

    with col_start:

        lecture_start = st.text_input(
            "Lecture Start Time",
            value=st.session_state.get(
                "attendance_lecture_start_time",
                "",
            ),
            placeholder="e.g. 09:00 AM",
            key="attendance_lecture_start_time",
        )

    # ======================================================================
    # TIME VALIDATION / INFORMATION
    # ======================================================================

    normalized_start = (
        _normalize_time_input(
            lecture_start
        )
    )

    if lecture_start:

        if _time_is_valid(
            lecture_start
        ):

            st.caption(
                "Start Time: "
                f"{_format_time_for_display(normalized_start)}"
            )

        else:

            st.warning(
                "Enter a valid time, for example "
                "`09:00 AM` or `14:30`."
            )

    elif automatic_time:

        st.caption(
            "Start time automatically loaded from today's timetable."
        )

    else:

        st.caption(
            "No timetable start time found. "
            "Enter the lecture start time manually."
        )

    return (
        int(lecture_number),
        normalized_start,
    )


# ==========================================================================
# STUDENT LOOKUP
# ==========================================================================

def _student_map():

    students = get_all_students()

    return {
        student[0]: student
        for student in students
    }


# ==========================================================================
# ATTENDANCE DISPLAY
# ==========================================================================

def _render_student_result(
    student,
    confidence,
    marked,
    already_marked,
    reason=None,
):

    if student is None:

        st.error(
            "Student could not be identified."
        )

        return

    student_id = student[0]
    student_name = student[1]
    roll_number = student[2]
    department = student[3]
    semester = student[4]
    section = student[5]
    photo_path = student[6]

    st.divider()

    if marked:

        st.success(
            f"{student_name} marked Present successfully."
        )

    elif already_marked:

        st.warning(
            f"{student_name} is already marked for this subject today."
        )

    else:

        st.error(
            reason
            or "Attendance could not be marked."
        )

    col_photo, col_details = st.columns(
        [1, 2]
    )

    with col_photo:

        if (
            photo_path
            and isinstance(
                photo_path,
                str,
            )
        ):

            try:

                st.image(
                    photo_path,
                    width="stretch",
                )

            except Exception:

                st.info(
                    "Registered photo unavailable."
                )

        else:

            st.info(
                "Registered photo unavailable."
            )

    with col_details:

        st.subheader(
            student_name
        )

        st.write(
            f"**Roll Number:** {roll_number}"
        )

        st.write(
            f"**Department:** {department}"
        )

        st.write(
            f"**Semester:** {semester}"
        )

        st.write(
            f"**Division:** {section}"
        )

        st.write(
            f"**Match Score:** {confidence:.2f}%"
        )


# ==========================================================================
# PROCESS RECOGNIZED STUDENT
# ==========================================================================

def _process_student_attendance(
    student_id,
    confidence,
    students_by_id,
    selected_subject,
    selected_division,
    selected_faculty,
    lecture_number,
    lecture_start_time,
):

    student = students_by_id.get(
        student_id
    )

    if student is None:

        return {
            "student": None,
            "marked": False,
            "already_marked": False,
            "reason": "Recognized student record was not found.",
            "confidence": confidence,
        }

    # ======================================================================
    # SESSION DUPLICATE CHECK
    # ======================================================================

    session_key = (
        student_id,
        selected_subject["subject_id"],
    )

    if (
        session_key
        in st.session_state.attendance_scan_marked_ids
    ):

        return {
            "student": student,
            "marked": False,
            "already_marked": True,
            "reason": (
                "This student has already been processed "
                "for the selected subject in this scan session."
            ),
            "confidence": confidence,
        }

    # ======================================================================
    # ELIGIBILITY
    # ======================================================================

    subject_for_rule = dict(
        selected_subject
    )

    subject_for_rule["section"] = (
        selected_division
    )

    eligible, reason = (
        check_attendance_eligibility(
            student,
            subject_for_rule,
        )
    )

    if not eligible:

        return {
            "student": student,
            "marked": False,
            "already_marked": False,
            "reason": reason,
            "confidence": confidence,
        }

    # ======================================================================
    # DATABASE MARK
    # ======================================================================

    faculty_list = (
        selected_subject.get(
            "faculty_list",
            [],
        )
    )

    faculty_id = None
    faculty_name = ""

    for item in faculty_list:

        if item[0] == selected_faculty:

            faculty_id = item[0]
            faculty_name = item[1]
            break

    if not faculty_id and faculty_list:

        faculty_id = faculty_list[0][0]
        faculty_name = faculty_list[0][1]

    marked = mark_attendance(
        student_id=student_id,
        subject_id=selected_subject[
            "subject_id"
        ],
        faculty_id=faculty_id,
        lecture_number=lecture_number,
        lecture_start_time=lecture_start_time,
    )

    # ======================================================================
    # DUPLICATE
    # ======================================================================

    if not marked:

        return {
            "student": student,
            "marked": False,
            "already_marked": True,
            "reason": (
                "Attendance is already marked for "
                "this student in this subject today."
            ),
            "confidence": confidence,
        }

    # ======================================================================
    # SAVE SESSION KEY
    # ======================================================================

    st.session_state.attendance_scan_marked_ids.add(
        session_key
    )

    # ======================================================================
    # GOOGLE SHEETS
    # ======================================================================

    if is_configured():

        display_subject = selected_subject[
            "subject_name"
        ]

        display_faculty = faculty_name

        display_lecture_time = (
            f"Lecture {lecture_number}"
        )

        if lecture_start_time:

            display_lecture_time += (
                f" - "
                f"{_format_time_for_display(lecture_start_time)}"
            )

        try:

            now = datetime.now()

            sync_attendance_row(
                student_name=student[1],
                roll_number=student[2],
                date=now.strftime(
                    "%Y-%m-%d"
                ),
                time_str=now.strftime(
                    "%H:%M:%S"
                ),
                subject_name=display_subject,
                faculty_name=display_faculty,
                lecture_time=display_lecture_time,
                status="Present",
            )

        except Exception:
            pass

    return {
        "student": student,
        "marked": True,
        "already_marked": False,
        "reason": None,
        "confidence": confidence,
    }


# ==========================================================================
# CAMERA PROCESSING
# ==========================================================================

def _process_camera_image(
    captured_image,
    selected_subject,
    selected_division,
    selected_faculty,
    lecture_number,
    lecture_start_time,
):

    if captured_image is None:

        return

    # ======================================================================
    # IMAGE READ
    # ======================================================================

    try:

        image_bytes = (
            captured_image.getvalue()
        )

        image_array = np.frombuffer(
            image_bytes,
            dtype=np.uint8,
        )

        frame = cv2.imdecode(
            image_array,
            cv2.IMREAD_COLOR,
        )

    except Exception as exc:

        st.error(
            f"Could not read camera image: {exc}"
        )

        return

    if frame is None:

        st.error(
            "Could not decode the captured image."
        )

        return

    # ======================================================================
    # FACE RECOGNITION
    # ======================================================================

    try:

        known_encodings, skipped_students = get_known_encodings()

        results = recognize_faces_in_frame(
            frame,
            known_encodings,
        )

    except Exception as exc:

        st.error(
            f"Face recognition failed: {exc}"
        )

        return

    if not results:

        st.warning(
            "No recognized face found. "
            "Please position the face clearly and scan again."
        )

        return

    # ======================================================================
    # STUDENTS
    # ======================================================================

    students_by_id = _student_map()

    # ======================================================================
    # PROCESS EACH RECOGNIZED FACE
    # ======================================================================

    processed_results = []

    for result in results:

        # recognize_faces_in_frame() returns dictionaries:
        # {"box": ..., "student_id": ..., "confidence": ...}
        # Keep tuple support as a compatibility fallback for older
        # recognition-engine implementations.
        try:
            if isinstance(result, dict):
                box = result.get("box")
                student_id = result.get("student_id")
                confidence = result.get("confidence")
            else:
                box = result[0]
                student_id = result[1]
                confidence = result[2]

            if student_id is None:
                continue

            confidence = float(confidence) if confidence is not None else 0.0

        except (TypeError, ValueError, IndexError, KeyError):
            continue

        processed = (
            _process_student_attendance(
                student_id=student_id,
                confidence=confidence,
                students_by_id=students_by_id,
                selected_subject=selected_subject,
                selected_division=selected_division,
                selected_faculty=selected_faculty,
                lecture_number=lecture_number,
                lecture_start_time=lecture_start_time,
            )
        )

        processed_results.append(
            processed
        )

    if not processed_results:

        st.warning(
            "No valid recognized student result was produced."
        )

        return

    # ======================================================================
    # RENDER RESULTS
    # ======================================================================

    for processed in processed_results:

        _render_student_result(
            student=processed["student"],
            confidence=processed["confidence"],
            marked=processed["marked"],
            already_marked=processed[
                "already_marked"
            ],
            reason=processed["reason"],
        )

        st.session_state.attendance_session_log.append(
            {
                "student_id": (
                    processed["student"][0]
                    if processed["student"]
                    else None
                ),
                "student_name": (
                    processed["student"][1]
                    if processed["student"]
                    else "Unknown"
                ),
                "marked": processed["marked"],
                "already_marked": processed[
                    "already_marked"
                ],
                "confidence": processed[
                    "confidence"
                ],
            }
        )


# ==========================================================================
# LIVE SESSION ACTIVITY
# ==========================================================================

def _render_session_activity():

    st.divider()

    st.subheader(
        "Live Session Activity"
    )

    activity = (
        st.session_state.get(
            "attendance_session_log",
            [],
        )
    )

    if not activity:

        st.caption(
            "Marked students will appear here as they're scanned."
        )

        return

    # --------------------------------------------------------------
    # Show newest first
    # --------------------------------------------------------------

    for item in reversed(activity):

        name = item.get(
            "student_name",
            "Unknown",
        )

        confidence = item.get(
            "confidence",
            0,
        )

        if item.get("marked"):

            st.success(
                f"✓ {name} — Present "
                f"({confidence:.2f}% match)"
            )

        elif item.get(
            "already_marked"
        ):

            st.warning(
                f"Already Marked — {name}"
            )

        else:

            st.error(
                f"{name} — Attendance not marked"
            )


# ==========================================================================
# MAIN PAGE
# ==========================================================================

def mark_attendance_page():

    _initialize_session_state()

    # ======================================================================
    # HEADER
    # ======================================================================

    st.title(
        "Mark Attendance"
    )

    st.caption(
        "Select subject and lecture details, then scan the student's face."
    )

    # ======================================================================
    # LOAD SUBJECTS
    # ======================================================================

    try:

        subjects = (
            get_all_subjects_with_faculty()
        )

    except Exception as exc:

        st.error(
            f"Could not load subjects: {exc}"
        )

        return

    if not subjects:

        st.warning(
            "No subjects are available. "
            "Please configure subjects first."
        )

        return

    # ======================================================================
    # SUBJECT
    # ======================================================================

    subject_labels = [
        _get_subject_display(
            subject
        )
        for subject in subjects
    ]

    current_subject_id = (
        st.session_state.get(
            "attendance_subject"
        )
    )

    default_subject_index = 0

    if current_subject_id:

        for index, subject in enumerate(
            subjects
        ):

            if (
                subject["subject_id"]
                == current_subject_id
            ):

                default_subject_index = index
                break

    selected_subject_index = st.selectbox(
        "Subject",
        range(len(subjects)),
        index=default_subject_index,
        format_func=lambda index: subject_labels[
            index
        ],
        key="attendance_subject_selector",
    )

    selected_subject = (
        _get_subject_by_index(
            subjects,
            selected_subject_index,
        )
    )

    if selected_subject is None:
        return

    subject_id = selected_subject[
        "subject_id"
    ]

    subject_name = selected_subject[
        "subject_name"
    ]

    subject_semester = selected_subject[
        "semester"
    ]

    # ======================================================================
    # DIVISION
    # ======================================================================

    selected_division = st.selectbox(
        "Division",
        DIVISIONS,
        key="attendance_division_selector",
    )

    # ======================================================================
    # FACULTY
    # ======================================================================

    faculty_list = selected_subject.get(
        "faculty_list",
        [],
    )

    faculty_ids = [
        item[0]
        for item in faculty_list
    ]

    faculty_names = [
        item[1]
        for item in faculty_list
    ]

    if faculty_names:

        selected_faculty_index = st.selectbox(
            "Faculty",
            range(len(faculty_names)),
            format_func=lambda index: faculty_names[
                index
            ],
            key=f"faculty_selector_{subject_id}",
        )

        selected_faculty_id = faculty_ids[
            selected_faculty_index
        ]

        selected_faculty_name = faculty_names[
            selected_faculty_index
        ]

    else:

        selected_faculty_id = None
        selected_faculty_name = ""

        st.info(
            "No faculty is assigned to this subject."
        )

    # ======================================================================
    # SUBJECT INFORMATION
    # ======================================================================

    st.info(
        f"Semester {subject_semester} • "
        f"Division {selected_division}"
    )

    # ======================================================================
    # SESSION CHANGE
    # ======================================================================

    _handle_session_change(
        subject_id=subject_id,
        division=selected_division,
        faculty_id=selected_faculty_id,
    )

    # ======================================================================
    # LECTURE DETAILS
    # ======================================================================

    lecture_number, lecture_start_time = (
        _render_lecture_details(
            subject_id
        )
    )

    # ======================================================================
    # VALIDATION
    # ======================================================================

    valid_start_time = _time_is_valid(
        lecture_start_time
    )

    if not valid_start_time:

        st.warning(
            "Enter a valid Lecture Start Time before starting the scan."
        )

    # ======================================================================
    # SEPARATOR
    # ======================================================================

    st.divider()

    # ======================================================================
    # START NEW SCAN
    # ======================================================================

    st.subheader(
        "Scan Your Face"
    )

    start_scan_clicked = st.button(
        "Start New Scan",
        use_container_width=True,
        disabled=not valid_start_time,
        key="start_new_attendance_scan",
    )

    if start_scan_clicked:

        st.session_state.attendance_scan_ready = True

        st.session_state.attendance_session_log = []

        st.session_state.attendance_scan_marked_ids = set()

        st.session_state.attendance_last_result = None

        st.session_state.attendance_camera_key_counter += 1

        st.rerun()

    # ======================================================================
    # CAMERA
    # ======================================================================

    if not st.session_state.attendance_scan_ready:

        st.info(
            "Click Start New Scan to activate the camera."
        )

    else:

        camera_key = (
            f"attendance_camera_"
            f"{st.session_state.attendance_camera_key_counter}"
        )

        captured_image = st.camera_input(
            "Capture student face",
            key=camera_key,
        )

        if captured_image is not None:

            _process_camera_image(
                captured_image=captured_image,
                selected_subject=selected_subject,
                selected_division=selected_division,
                selected_faculty=selected_faculty_id,
                lecture_number=lecture_number,
                lecture_start_time=lecture_start_time,
            )

            st.session_state.attendance_scan_ready = False

            # Small delay prevents accidental immediate reprocessing
            # of the same browser camera state.
            time.sleep(0.15)

    # ======================================================================
    # LIVE SESSION
    # ======================================================================

    _render_session_activity()