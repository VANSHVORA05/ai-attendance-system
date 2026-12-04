import os

import pandas as pd
import streamlit as st
from PIL import Image

from utils.database import (
    get_all_students,
    get_student_attendance,
    get_student_attendance_summary,
    get_student_subject_attendance,
    update_student,
    delete_student,
)


# ==========================================================================
# STUDENT ROW INDEXES
# ==========================================================================

SID, NAME, ROLL, DEPT, SEM, SEC, PHOTO, CREATED = range(8)


# ==========================================================================
# IMAGE HELPERS
# ==========================================================================

def _get_photo_path(photo_path):

    if photo_path and os.path.exists(photo_path):
        return photo_path

    return None


def _get_initials(name):

    parts = [
        part
        for part in str(name or "").strip().split()
        if part
    ]

    if not parts:
        return "?"

    if len(parts) == 1:
        return parts[0][:2].upper()

    return (
        parts[0][0] + parts[-1][0]
    ).upper()


# ==========================================================================
# FILTER HELPERS
# ==========================================================================

def _unique_values(values):

    return sorted(
        {
            str(value)
            for value in values
            if value not in (None, "")
        }
    )


def _filter_students(
    students,
    search_query,
    semester_filter,
    department_filter,
):

    query = str(
        search_query or ""
    ).strip().lower()

    filtered = []

    for student in students:

        if (
            semester_filter != "All"
            and str(student[SEM]) != semester_filter
        ):
            continue

        if (
            department_filter != "All"
            and str(student[DEPT]) != department_filter
        ):
            continue

        if query:

            searchable = " ".join(
                str(student[index] or "")
                for index in (
                    NAME,
                    ROLL,
                    DEPT,
                    SEC,
                )
            ).lower()

            if query not in searchable:
                continue

        filtered.append(student)

    return filtered


# ==========================================================================
# ATTENDANCE HISTORY DATAFRAME
# ==========================================================================

def _build_attendance_dataframe(rows):
    """
    Current database row format:

        attendance_id,
        date,
        time,
        subject_name,
        faculty_name,
        lecture_number,
        lecture_start_time,
        status
    """

    columns = [
        "Attendance ID",
        "Date",
        "Marked Time",
        "Subject",
        "Faculty",
        "Lecture Number",
        "Lecture Start Time",
        "Status",
    ]

    if not rows:

        return pd.DataFrame(
            columns=columns
        )

    return pd.DataFrame(
        rows,
        columns=columns,
    )


# ==========================================================================
# SUBJECT-WISE ATTENDANCE DATAFRAME
# ==========================================================================

def _build_subject_attendance_dataframe(rows):
    """
    Current database row format:

        subject_id,
        subject_name,
        total_lectures,
        present,
        absent,
        attendance_percentage
    """

    columns = [
        "Subject ID",
        "Subject",
        "Total Lectures",
        "Present",
        "Absent",
        "Attendance %",
    ]

    if not rows:

        return pd.DataFrame(
            columns=columns
        )

    formatted_rows = []

    for row in rows:

        subject_id = row[0]
        subject_name = row[1]

        total_lectures = int(
            row[2] or 0
        )

        present = int(
            row[3] or 0
        )

        absent = int(
            row[4] or 0
        )

        percentage = float(
            row[5] or 0
        )

        formatted_rows.append(
            [
                subject_id,
                subject_name,
                total_lectures,
                present,
                absent,
                percentage,
            ]
        )

    return pd.DataFrame(
        formatted_rows,
        columns=columns,
    )


# ==========================================================================
# STUDENT VIEW DIALOG
# ==========================================================================

@st.dialog(
    "Student Details",
    width="large",
)
def _view_student_dialog(student):

    # ======================================================================
    # HEADER
    # ======================================================================

    st.subheader(
        student[NAME]
    )

    col_photo, col_details = st.columns(
        [1, 2]
    )

    # ======================================================================
    # PHOTO
    # ======================================================================

    with col_photo:

        photo_path = _get_photo_path(
            student[PHOTO]
        )

        if photo_path:

            st.image(
                photo_path,
                width="stretch",
            )

        else:

            st.info(
                f"No photo available\n\n"
                f"Initials: {_get_initials(student[NAME])}"
            )

    # ======================================================================
    # STUDENT INFORMATION
    # ======================================================================

    with col_details:

        st.write(
            f"**Student ID:** {student[SID]}"
        )

        st.write(
            f"**Name:** {student[NAME]}"
        )

        st.write(
            f"**Roll Number:** {student[ROLL]}"
        )

        st.write(
            f"**Department:** {student[DEPT]}"
        )

        st.write(
            f"**Semester:** {student[SEM]}"
        )

        st.write(
            f"**Section:** {student[SEC]}"
        )

        st.write(
            f"**Registered On:** {student[CREATED]}"
        )

    # ======================================================================
    # ATTENDANCE SUMMARY
    # ======================================================================

    st.divider()

    st.subheader(
        "Attendance Summary"
    )

    summary = get_student_attendance_summary(
        student[SID]
    )

    total_records = int(
        summary.get(
            "total_records",
            0,
        )
        or 0
    )

    present_records = int(
        summary.get(
            "present_records",
            0,
        )
        or 0
    )

    subjects_attended = int(
        summary.get(
            "subjects_attended",
            0,
        )
        or 0
    )

    last_attendance = summary.get(
        "last_attendance"
    )

    # ======================================================================
    # SUMMARY METRICS
    # ======================================================================

    metric1, metric2, metric3, metric4 = (
        st.columns(4)
    )

    with metric1:

        st.metric(
            "Total Attendance",
            total_records,
        )

    with metric2:

        st.metric(
            "Present",
            present_records,
        )

    with metric3:

        st.metric(
            "Subjects Attended",
            subjects_attended,
        )

    with metric4:

        if last_attendance:

            last_value = (
                f"{last_attendance[0]}\n"
                f"{last_attendance[1]}"
            )

        else:

            last_value = "No attendance"

        st.metric(
            "Last Attendance",
            last_value,
        )

    # ======================================================================
    # CLEAR ATTENDANCE EXPLANATION
    # ======================================================================

    if total_records > 0:

        st.success(
            f"{student[NAME]} has been marked present "
            f"{present_records} time(s)."
        )

    else:

        st.info(
            "No attendance has been marked for this student yet."
        )

    # ======================================================================
    # SUBJECT-WISE ATTENDANCE
    # ======================================================================

    st.divider()

    st.subheader(
        "Subject-wise Attendance"
    )

    subject_rows = get_student_subject_attendance(
        student[SID]
    )

    if not subject_rows:

        st.info(
            "No subject-wise attendance records found."
        )

    else:

        subject_df = (
            _build_subject_attendance_dataframe(
                subject_rows
            )
        )

        # --------------------------------------------------------------
        # SUBJECT-WISE TABLE
        # --------------------------------------------------------------

        st.dataframe(
            subject_df[
                [
                    "Subject",
                    "Total Lectures",
                    "Present",
                    "Absent",
                    "Attendance %",
                ]
            ],
            width="stretch",
            hide_index=True,
            column_config={

                "Subject": st.column_config.TextColumn(
                    "Subject"
                ),

                "Total Lectures": st.column_config.NumberColumn(
                    "Total Lectures",
                    format="%d",
                ),

                "Present": st.column_config.NumberColumn(
                    "Present",
                    format="%d",
                ),

                "Absent": st.column_config.NumberColumn(
                    "Absent",
                    format="%d",
                ),

                "Attendance %": st.column_config.NumberColumn(
                    "Attendance %",
                    format="%.2f%%",
                ),
            },
        )

        # --------------------------------------------------------------
        # SUBJECT CARDS
        # --------------------------------------------------------------

        st.subheader(
            "Attendance by Subject"
        )

        subject_columns = st.columns(
            min(3, len(subject_rows))
        )

        for column, row in zip(
            subject_columns,
            subject_rows,
        ):

            subject_name = row[1]

            total_lectures = int(
                row[2] or 0
            )

            present = int(
                row[3] or 0
            )

            absent = int(
                row[4] or 0
            )

            percentage = float(
                row[5] or 0
            )

            with column:

                st.metric(
                    subject_name,
                    f"{percentage:.2f}%",
                )

                st.caption(
                    f"Present: {present} • "
                    f"Absent: {absent} • "
                    f"Total: {total_lectures}"
                )

    # ======================================================================
    # ATTENDANCE HISTORY
    # ======================================================================

    st.divider()

    st.subheader(
        "Attendance History"
    )

    attendance_rows = get_student_attendance(
        student[SID]
    )

    if not attendance_rows:

        st.info(
            "No attendance records found for this student."
        )

    else:

        attendance_df = (
            _build_attendance_dataframe(
                attendance_rows
            )
        )

        # --------------------------------------------------------------
        # SUBJECT FILTER
        # --------------------------------------------------------------

        subjects = sorted(
            attendance_df[
                "Subject"
            ]
            .dropna()
            .astype(str)
            .unique()
            .tolist()
        )

        subject_options = [
            "All Subjects",
            *subjects,
        ]

        selected_subject = st.selectbox(
            "Filter Attendance by Subject",
            subject_options,
            key=(
                f"attendance_filter_"
                f"{student[SID]}"
            ),
        )

        if selected_subject != "All Subjects":

            attendance_df = attendance_df[
                attendance_df["Subject"]
                == selected_subject
            ]

        # --------------------------------------------------------------
        # RESULT COUNT
        # --------------------------------------------------------------

        st.caption(
            f"{len(attendance_df)} attendance record(s)"
        )

        # --------------------------------------------------------------
        # REMOVE INTERNAL ID
        # --------------------------------------------------------------

        display_df = attendance_df.drop(
            columns=[
                "Attendance ID"
            ]
        )

        # --------------------------------------------------------------
        # ATTENDANCE TABLE
        # --------------------------------------------------------------

        st.dataframe(
            display_df,
            width="stretch",
            hide_index=True,
            column_config={

                "Date": st.column_config.TextColumn(
                    "Date"
                ),

                "Marked Time": st.column_config.TextColumn(
                    "Marked Time"
                ),

                "Subject": st.column_config.TextColumn(
                    "Subject"
                ),

                "Faculty": st.column_config.TextColumn(
                    "Faculty"
                ),

                "Lecture Number": st.column_config.NumberColumn(
                    "Lecture No."
                ),

                "Lecture Start Time": st.column_config.TextColumn(
                    "Start Time"
                ),

                "Status": st.column_config.TextColumn(
                    "Status"
                ),
            },
        )

    # ======================================================================
    # CLOSE
    # ======================================================================

    st.divider()

    if st.button(
        "Close",
        use_container_width=True,
        key=f"close_student_view_{student[SID]}",
    ):

        st.rerun()


# ==========================================================================
# EDIT STUDENT DIALOG
# ==========================================================================

@st.dialog(
    "Edit Student",
    width="large",
)
def _edit_student_dialog(student):

    st.subheader(
        f"Edit — {student[NAME]}"
    )

    current_photo = _get_photo_path(
        student[PHOTO]
    )

    if current_photo:

        st.image(
            current_photo,
            width=150,
        )

    new_photo = st.file_uploader(
        "Replace Photo (optional)",
        type=[
            "jpg",
            "jpeg",
            "png",
        ],
        key=f"edit_photo_{student[SID]}",
    )

    with st.form(
        key=f"edit_student_form_{student[SID]}"
    ):

        name = st.text_input(
            "Full Name",
            value=str(
                student[NAME] or ""
            ),
        )

        roll_number = st.text_input(
            "Roll Number",
            value=str(
                student[ROLL] or ""
            ),
        )

        department = st.text_input(
            "Department",
            value=str(
                student[DEPT] or ""
            ),
        )

        semester = st.number_input(
            "Semester",
            min_value=1,
            max_value=8,
            value=(
                int(student[SEM])
                if student[SEM]
                else 1
            ),
            step=1,
        )

        section = st.text_input(
            "Section",
            value=str(
                student[SEC] or ""
            ),
        )

        save_col, cancel_col = st.columns(
            2
        )

        save_clicked = (
            save_col.form_submit_button(
                "Save Changes",
                use_container_width=True,
            )
        )

        cancel_clicked = (
            cancel_col.form_submit_button(
                "Cancel",
                use_container_width=True,
            )
        )

    if cancel_clicked:

        st.rerun()

    if save_clicked:

        if not name.strip():

            st.error(
                "Full Name cannot be empty."
            )

            return

        if not roll_number.strip():

            st.error(
                "Roll Number cannot be empty."
            )

            return

        if not department.strip():

            st.error(
                "Department cannot be empty."
            )

            return

        if not section.strip():

            st.error(
                "Section cannot be empty."
            )

            return

        photo_path = student[PHOTO]

        if new_photo is not None:

            try:

                if not photo_path:

                    photo_path = os.path.join(
                        "images",
                        "students",
                        f"{student[SID]}.jpg",
                    )

                photo_directory = os.path.dirname(
                    photo_path
                )

                if photo_directory:

                    os.makedirs(
                        photo_directory,
                        exist_ok=True,
                    )

                image = (
                    Image.open(
                        new_photo
                    ).convert("RGB")
                )

                image.save(
                    photo_path,
                    "JPEG",
                    quality=95,
                )

            except Exception as exc:

                st.error(
                    f"Could not save the new photo: {exc}"
                )

                return

        try:

            updated = update_student(
                student[SID],
                name.strip(),
                roll_number.strip(),
                department.strip(),
                int(semester),
                section.strip().upper(),
                photo_path,
            )

        except Exception as exc:

            st.error(
                f"Could not update student: {exc}"
            )

            return

        if updated:

            st.success(
                "Student updated successfully."
            )

            st.rerun()

        else:

            st.error(
                "Student update failed."
            )


# ==========================================================================
# DELETE STUDENT DIALOG
# ==========================================================================

@st.dialog(
    "Delete Student"
)
def _delete_student_dialog(student):

    st.warning(
        f"Are you sure you want to delete "
        f"**{student[NAME]}**?"
    )

    st.write(
        f"Roll Number: **{student[ROLL]}**"
    )

    st.caption(
        "This action cannot be undone."
    )

    confirm_col, cancel_col = st.columns(
        2
    )

    with confirm_col:

        if st.button(
            "Delete Student",
            type="primary",
            use_container_width=True,
            key=f"confirm_delete_{student[SID]}",
        ):

            try:

                deleted_student, error = (
                    delete_student(
                        student[SID]
                    )
                )

            except Exception as exc:

                st.error(
                    f"Could not delete student: {exc}"
                )

                return

            if error == "has_attendance_history":

                st.error(
                    "This student cannot be deleted because "
                    "attendance records already exist. "
                    "This protects attendance history."
                )

                return

            if deleted_student:

                photo_path = deleted_student[0]

                if (
                    photo_path
                    and os.path.exists(photo_path)
                ):

                    try:

                        os.remove(
                            photo_path
                        )

                    except OSError:
                        pass

                st.success(
                    "Student deleted successfully."
                )

                st.rerun()

            else:

                st.error(
                    "Student could not be found."
                )

    with cancel_col:

        if st.button(
            "Cancel",
            use_container_width=True,
            key=f"cancel_delete_{student[SID]}",
        ):

            st.rerun()


# ==========================================================================
# HEADER
# ==========================================================================

def _render_header():

    st.title(
        "Student Directory"
    )

    st.caption(
        "Manage registered students and view individual attendance history."
    )


# ==========================================================================
# METRICS
# ==========================================================================

def _render_metrics(students):

    total_students_count = len(
        students
    )

    department_count = len(
        _unique_values(
            student[DEPT]
            for student in students
        )
    )

    semester_count = len(
        _unique_values(
            student[SEM]
            for student in students
        )
    )

    section_count = len(
        _unique_values(
            student[SEC]
            for student in students
        )
    )

    col1, col2, col3, col4 = (
        st.columns(4)
    )

    with col1:

        st.metric(
            "Total Students",
            total_students_count,
        )

    with col2:

        st.metric(
            "Departments",
            department_count,
        )

    with col3:

        st.metric(
            "Semesters",
            semester_count,
        )

    with col4:

        st.metric(
            "Sections",
            section_count,
        )


# ==========================================================================
# FILTERS
# ==========================================================================

def _render_filters(students):

    semester_options = [
        "All",
        *_unique_values(
            student[SEM]
            for student in students
        ),
    ]

    department_options = [
        "All",
        *_unique_values(
            student[DEPT]
            for student in students
        ),
    ]

    search_col, semester_col, department_col = (
        st.columns(
            [3, 1, 1
            ]
        )
    )

    with search_col:

        search_query = st.text_input(
            "Search Students",
            placeholder=(
                "Name, roll number, department or section..."
            ),
            label_visibility="collapsed",
        )

    with semester_col:

        semester_filter = st.selectbox(
            "Semester",
            semester_options,
            label_visibility="collapsed",
        )

    with department_col:

        department_filter = st.selectbox(
            "Department",
            department_options,
            label_visibility="collapsed",
        )

    return (
        search_query,
        semester_filter,
        department_filter,
    )


# ==========================================================================
# STUDENT CARD
# ==========================================================================

def _render_student_card(student):

    with st.container(
        border=True
    ):

        photo_col, info_col = st.columns(
            [1, 3]
        )

        with photo_col:

            photo_path = _get_photo_path(
                student[PHOTO]
            )

            if photo_path:

                st.image(
                    photo_path,
                    width="stretch",
                )

            else:

                st.info(
                    _get_initials(
                        student[NAME]
                    )
                )

        with info_col:

            st.subheader(
                student[NAME]
            )

            st.caption(
                f"Roll No. {student[ROLL]}"
            )

            st.write(
                f"**{student[DEPT]}**"
            )

            st.write(
                f"Semester {student[SEM]} "
                f"• Section {student[SEC]}"
            )

        st.divider()

        view_col, edit_col, delete_col = (
            st.columns(3)
        )

        with view_col:

            if st.button(
                "View",
                use_container_width=True,
                key=f"view_student_{student[SID]}",
            ):

                _view_student_dialog(
                    student
                )

        with edit_col:

            if st.button(
                "Edit",
                use_container_width=True,
                key=f"edit_student_{student[SID]}",
            ):

                _edit_student_dialog(
                    student
                )

        with delete_col:

            if st.button(
                "Delete",
                use_container_width=True,
                key=f"delete_student_{student[SID]}",
            ):

                _delete_student_dialog(
                    student
                )


# ==========================================================================
# STUDENT GRID
# ==========================================================================

def _render_student_grid(students):

    if not students:

        st.info(
            "No students match the selected filters."
        )

        return

    columns_per_row = 3

    for start in range(
        0,
        len(students),
        columns_per_row,
    ):

        row = students[
            start:
            start + columns_per_row
        ]

        cols = st.columns(
            columns_per_row
        )

        for col, student in zip(
            cols,
            row,
        ):

            with col:

                _render_student_card(
                    student
                )


# ==========================================================================
# MAIN PAGE
# ==========================================================================

def students_page():

    _render_header()

    students = get_all_students()

    if not students:

        st.info(
            "No students are registered yet."
        )

        return

    _render_metrics(
        students
    )

    st.divider()

    (
        search_query,
        semester_filter,
        department_filter,
    ) = _render_filters(
        students
    )

    filtered_students = _filter_students(
        students,
        search_query,
        semester_filter,
        department_filter,
    )

    st.caption(
        f"Showing {len(filtered_students)} "
        f"of {len(students)} students"
    )

    _render_student_grid(
        filtered_students
    )