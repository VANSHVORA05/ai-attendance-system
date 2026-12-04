import sys
import os

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from datetime import date, timedelta

from utils.database import connect_database


conn = connect_database()
cursor = conn.cursor()

try:

    print()
    print("================================")
    print("SECTION A DEMO DATA")
    print("================================")
    print()

    # ------------------------------------------------------------
    # Section A students
    # ------------------------------------------------------------

    students = cursor.execute(
        """
        SELECT student_id
        FROM students
        WHERE semester = 5
          AND UPPER(TRIM(section)) = 'A'
        ORDER BY student_id
        """
    ).fetchall()

    # ------------------------------------------------------------
    # Semester 5 subjects
    # ------------------------------------------------------------

    subjects = cursor.execute(
        """
        SELECT
            subject_id,
            faculty_id
        FROM subjects
        WHERE semester = 5
        ORDER BY subject_id
        """
    ).fetchall()

    print("Section A students:", len(students))
    print("Semester 5 subjects:", len(subjects))
    print()

    if not students:
        print("ERROR: No Section A students found.")
        sys.exit(1)

    if not subjects:
        print("ERROR: No Semester 5 subjects found.")
        sys.exit(1)

    lecture_times = [
        "09:00",
        "10:00",
        "11:00",
        "12:00",
        "14:00",
    ]

    today = date.today()

    new_sessions = 0
    new_attendance = 0

    # ------------------------------------------------------------
    # Create 5 historical lectures for every subject
    # ------------------------------------------------------------

    for subject_id, faculty_id in subjects:

        for lecture_index in range(5):

            lecture_number = lecture_index + 1
            lecture_start_time = lecture_times[
                lecture_index
            ]

            session_date = (
                today
                - timedelta(
                    days=7 + lecture_index
                )
            ).strftime("%Y-%m-%d")

            # ----------------------------------------------------
            # Section A lecture session
            # ----------------------------------------------------

            cursor.execute(
                """
                INSERT OR IGNORE INTO lecture_sessions(
                    subject_id,
                    faculty_id,
                    section,
                    date,
                    lecture_number,
                    lecture_start_time
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    subject_id,
                    faculty_id,
                    "A",
                    session_date,
                    lecture_number,
                    lecture_start_time,
                ),
            )

            if cursor.rowcount > 0:
                new_sessions += 1

            # ----------------------------------------------------
            # Attendance
            #
            # Most students:
            # 4 Present + 1 Absent
            #
            # Every 5th student:
            # 3 Present + 2 Absent
            # ----------------------------------------------------

            for student_index, (student_id,) in enumerate(
                students
            ):

                is_present = (
                    lecture_index != 4
                )

                if student_index % 5 == 4:

                    is_present = (
                        lecture_index
                        not in (1, 4)
                    )

                if not is_present:
                    continue

                cursor.execute(
                    """
                    INSERT OR IGNORE INTO attendance(
                        student_id,
                        date,
                        time,
                        subject_id,
                        faculty_id,
                        lecture_time,
                        lecture_number,
                        lecture_start_time,
                        status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        student_id,
                        session_date,
                        lecture_start_time,
                        subject_id,
                        faculty_id,
                        f"Lecture {lecture_number}",
                        lecture_number,
                        lecture_start_time,
                        "Present",
                    ),
                )

                if cursor.rowcount > 0:
                    new_attendance += 1

    conn.commit()

    total_sessions = cursor.execute(
        """
        SELECT COUNT(*)
        FROM lecture_sessions
        """
    ).fetchone()[0]

    total_attendance = cursor.execute(
        """
        SELECT COUNT(*)
        FROM attendance
        """
    ).fetchone()[0]

    print()
    print("================================")
    print("SECTION A DATA CREATED")
    print("================================")
    print()
    print(
        "New lecture sessions:",
        new_sessions
    )
    print(
        "New attendance records:",
        new_attendance
    )
    print()
    print(
        "Total lecture sessions:",
        total_sessions
    )
    print(
        "Total attendance:",
        total_attendance
    )
    print()
    print("STATUS: SUCCESS")
    print()

except Exception as error:

    conn.rollback()

    print()
    print("ERROR:", error)
    print()

    raise

finally:

    conn.close()