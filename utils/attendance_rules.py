# Attendance Eligibility Rules
# AI Attendance System
#
# A student being face-recognized is NOT sufficient to mark them present.
# They must actually be eligible for the specific session being taken -
# i.e. their semester/section must match the subject's semester/section.
# This module is the single place that decision is made, kept separate
# from database.py (pure persistence) and the UI layer (orchestration),
# so the rule is easy to find, read, and test in isolation.

# Schema indices matching get_all_students() row shape.
_SID, _NAME, _ROLL, _DEPT, _SEM, _SEC, _PHOTO, _CREATED = range(8)


def check_attendance_eligibility(student, subject):
    """Decide whether `student` may be marked present for `subject`.

    student: a row from get_all_students().
    subject: a dict with at least "subject_name", "semester", "section",
             or None for General Attendance (institution-wide, no
             semester/section restriction - eligibility always passes).

    Returns (eligible: bool, reason: str | None). reason is a clear,
    student-facing explanation, only present when eligible is False.
    """
    if subject is None:
        return True, None

    student_semester = student[_SEM]
    student_section = student[_SEC]

    if student_semester != subject["semester"]:
        return False, (
            f"{student[_NAME]} is in Semester {student_semester}, but "
            f"{subject['subject_name']} is a Semester {subject['semester']} subject."
        )

    if student_section != subject["section"]:
        return False, (
            f"{student[_NAME]} is in Section {student_section}, but "
            f"{subject['subject_name']} is offered to Section {subject['section']}."
        )

    return True, None
