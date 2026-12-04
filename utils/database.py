import os
import sqlite3
from datetime import datetime, timedelta


# ==========================================================================
# DATABASE PATH
# ==========================================================================

_PROJECT_ROOT = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

DATABASE_PATH = os.path.join(
    _PROJECT_ROOT,
    "data",
    "attendance.db"
)


# ==========================================================================
# DATABASE CONNECTION
# ==========================================================================

def connect_database():
    connection = sqlite3.connect(
        DATABASE_PATH
    )

    connection.execute(
        "PRAGMA foreign_keys = ON"
    )

    return connection


# ==========================================================================
# SCHEMA MIGRATION TRACKING
# ==========================================================================

def _ensure_migrations_table(cursor):

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS schema_migrations(
            name TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL
        )
    """)


def _migration_applied(
    cursor,
    name
):

    cursor.execute(
        """
        SELECT 1
        FROM schema_migrations
        WHERE name = ?
        """,
        (
            name,
        ),
    )

    return cursor.fetchone() is not None


def _record_migration(
    cursor,
    name
):

    cursor.execute(
        """
        INSERT INTO schema_migrations(
            name,
            applied_at
        )
        VALUES (?, ?)
        """,
        (
            name,
            datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
        ),
    )


def _table_columns(
    cursor,
    table_name
):

    cursor.execute(
        f"PRAGMA table_info({table_name})"
    )

    return [
        row[1]
        for row in cursor.fetchall()
    ]


def _verify_row_count_matches(
    cursor,
    old_table,
    new_table,
):

    cursor.execute(
        f"SELECT COUNT(*) FROM {old_table}"
    )

    old_count = cursor.fetchone()[0]

    cursor.execute(
        f"SELECT COUNT(*) FROM {new_table}"
    )

    new_count = cursor.fetchone()[0]

    if old_count != new_count:

        raise RuntimeError(
            f"Migration row count mismatch for "
            f"{old_table}: "
            f"{old_count} -> {new_count}. "
            f"Aborting to protect data integrity."
        )


# ==========================================================================
# STUDENTS
# ==========================================================================

def create_students_table():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students(
            student_id TEXT PRIMARY KEY,

            student_name TEXT NOT NULL,

            roll_number TEXT UNIQUE NOT NULL,

            department TEXT NOT NULL,

            semester INTEGER NOT NULL
                CHECK(semester BETWEEN 1 AND 8),

            section TEXT NOT NULL
                CHECK(section GLOB '[A-Z]'),

            photo_path TEXT NOT NULL,

            created_at TEXT NOT NULL
        )
    """)

    connection.commit()
    connection.close()


def insert_student(
    student_id,
    student_name,
    roll_number,
    department,
    semester,
    section,
    photo_path,
    created_at,
):

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO students(
            student_id,
            student_name,
            roll_number,
            department,
            semester,
            section,
            photo_path,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        student_id,
        student_name,
        roll_number,
        department,
        semester,
        section,
        photo_path,
        created_at,
    ))

    connection.commit()
    connection.close()


def student_exists(
    roll_number
):

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT 1
        FROM students
        WHERE roll_number = ?
        """,
        (
            roll_number,
        ),
    )

    result = cursor.fetchone()

    connection.close()

    return result is not None


def total_students():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT COUNT(*) FROM students"
    )

    total = cursor.fetchone()[0]

    connection.close()

    return total


def get_all_students():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            student_id,
            student_name,
            roll_number,
            department,
            semester,
            section,
            photo_path,
            created_at

        FROM students

        ORDER BY created_at DESC
    """)

    students = cursor.fetchall()

    connection.close()

    return students


# ==========================================================================
# STUDENT-WISE ATTENDANCE
# ==========================================================================

def get_student_attendance(
    student_id
):

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            a.attendance_id,
            a.date,
            a.time,

            COALESCE(
                sub.subject_name,
                'General Attendance'
            ) AS subject_name,

            COALESCE(
                fac.faculty_name,
                '—'
            ) AS faculty_name,

            COALESCE(
                a.lecture_number,
                '—'
            ) AS lecture_number,

            COALESCE(
                a.lecture_start_time,
                '—'
            ) AS lecture_start_time,

            a.status

        FROM attendance AS a

        LEFT JOIN subjects AS sub
            ON a.subject_id = sub.subject_id

        LEFT JOIN faculty AS fac
            ON a.faculty_id = fac.faculty_id

        WHERE a.student_id = ?

        ORDER BY
            a.date DESC,
            a.time DESC,
            a.attendance_id DESC

    """, (
        student_id,
    ))

    rows = cursor.fetchall()

    connection.close()

    return rows


# ==========================================================================
# STUDENT ATTENDANCE SUMMARY
# ==========================================================================

def get_student_attendance_summary(
    student_id
):

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            COUNT(*) AS total_records,

            SUM(
                CASE
                    WHEN status = 'Present'
                    THEN 1
                    ELSE 0
                END
            ) AS present_records

        FROM attendance

        WHERE student_id = ?

    """, (
        student_id,
    ))

    summary_row = cursor.fetchone()

    total_records = (
        summary_row[0]
        or 0
    )

    present_records = (
        summary_row[1]
        or 0
    )

    cursor.execute("""
        SELECT COUNT(
            DISTINCT subject_id
        )

        FROM attendance

        WHERE
            student_id = ?
            AND subject_id IS NOT NULL

    """, (
        student_id,
    ))

    subjects_attended = (
        cursor.fetchone()[0]
        or 0
    )

    cursor.execute("""
        SELECT
            date,
            time

        FROM attendance

        WHERE student_id = ?

        ORDER BY
            date DESC,
            time DESC,
            attendance_id DESC

        LIMIT 1

    """, (
        student_id,
    ))

    last_attendance = cursor.fetchone()

    connection.close()

    return {
        "total_records": total_records,
        "present_records": present_records,
        "subjects_attended": subjects_attended,
        "last_attendance": last_attendance,
    }
# ==========================================================================
# SUBJECT-WISE STUDENT ATTENDANCE
# ==========================================================================

def get_student_subject_attendance(
    student_id
):
    """
    Return subject-wise attendance for one student.

    Returns:
        (
            subject_id,
            subject_name,
            total_lectures,
            present,
            absent,
            attendance_percentage
        )
    """

    connection = connect_database()
    cursor = connection.cursor()

    try:

        # --------------------------------------------------------------
        # Get student's section
        # --------------------------------------------------------------

        cursor.execute("""
            SELECT section
            FROM students
            WHERE student_id = ?
            LIMIT 1
        """, (
            student_id,
        ))

        student_row = cursor.fetchone()

        student_section = (
            student_row[0]
            if student_row
            else None
        )

        # --------------------------------------------------------------
        # Get subjects actually attended by this student
        # --------------------------------------------------------------

        cursor.execute("""
            SELECT DISTINCT
                a.subject_id,

                COALESCE(
                    sub.subject_name,
                    a.subject_id
                ) AS subject_name

            FROM attendance AS a

            LEFT JOIN subjects AS sub
                ON a.subject_id = sub.subject_id

            WHERE
                a.student_id = ?
                AND a.subject_id IS NOT NULL

            ORDER BY subject_name
        """, (
            student_id,
        ))

        subject_rows = cursor.fetchall()

        result = []

        # --------------------------------------------------------------
        # Calculate subject-wise attendance
        # --------------------------------------------------------------

        for subject_id, subject_name in subject_rows:

            # ----------------------------------------------------------
            # Total lectures conducted
            # ----------------------------------------------------------

            if student_section:

                cursor.execute("""
                    SELECT COUNT(*)
                    FROM lecture_sessions

                    WHERE
                        subject_id = ?
                        AND section = ?

                """, (
                    subject_id,
                    student_section,
                ))

            else:

                cursor.execute("""
                    SELECT COUNT(*)
                    FROM lecture_sessions

                    WHERE subject_id = ?

                """, (
                    subject_id,
                ))

            total_lectures = int(
                cursor.fetchone()[0]
                or 0
            )

            # ----------------------------------------------------------
            # Present
            # ----------------------------------------------------------

            cursor.execute("""
                SELECT COUNT(*)
                FROM attendance

                WHERE
                    student_id = ?
                    AND subject_id = ?
                    AND status = 'Present'

            """, (
                student_id,
                subject_id,
            ))

            present = int(
                cursor.fetchone()[0]
                or 0
            )

            # ----------------------------------------------------------
            # Safety:
            # old attendance may exist without lecture_sessions.
            # Never allow total < present.
            # ----------------------------------------------------------

            if total_lectures < present:
                total_lectures = present

            # ----------------------------------------------------------
            # Absent
            # ----------------------------------------------------------

            absent = max(
                total_lectures - present,
                0
            )

            # ----------------------------------------------------------
            # Percentage
            # ----------------------------------------------------------

            if total_lectures > 0:

                attendance_percentage = round(
                    (
                        present
                        / total_lectures
                    ) * 100,
                    2
                )

            else:

                attendance_percentage = 0.0

            result.append(
                (
                    subject_id,
                    subject_name,
                    total_lectures,
                    present,
                    absent,
                    attendance_percentage,
                )
            )

        return result

    finally:

        connection.close()


# ==========================================================================
# UPDATE STUDENT
# ==========================================================================

def update_student(
    student_id,
    student_name,
    roll_number,
    department,
    semester,
    section,
    photo_path,
):

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE students

        SET
            student_name = ?,
            roll_number = ?,
            department = ?,
            semester = ?,
            section = ?,
            photo_path = ?

        WHERE student_id = ?

    """, (
        student_name,
        roll_number,
        department,
        semester,
        section,
        photo_path,
        student_id,
    ))

    connection.commit()
    connection.close()


# ==========================================================================
# DELETE STUDENT
# ==========================================================================

def delete_student(
    student_id
):

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM students
        WHERE student_id = ?
    """, (
        student_id,
    ))

    connection.commit()
    connection.close()


# ==========================================================================
# GET SINGLE STUDENT
# ==========================================================================

def get_student(
    student_id
):

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            student_id,
            student_name,
            roll_number,
            department,
            semester,
            section,
            photo_path,
            created_at

        FROM students

        WHERE student_id = ?

        LIMIT 1

    """, (
        student_id,
    ))

    student = cursor.fetchone()

    connection.close()

    return student


# ==========================================================================
# FACULTY
# ==========================================================================

def create_faculty_table():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS faculty(
            faculty_id TEXT PRIMARY KEY,

            faculty_name TEXT NOT NULL,

            email TEXT,

            department TEXT,

            created_at TEXT NOT NULL
        )
    """)

    connection.commit()
    connection.close()


def insert_faculty(
    faculty_id,
    faculty_name,
    email,
    department,
    created_at,
):

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO faculty(
            faculty_id,
            faculty_name,
            email,
            department,
            created_at
        )
        VALUES (?, ?, ?, ?, ?)

    """, (
        faculty_id,
        faculty_name,
        email,
        department,
        created_at,
    ))

    connection.commit()
    connection.close()


def get_all_faculty():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            faculty_id,
            faculty_name,
            email,
            department,
            created_at

        FROM faculty

        ORDER BY faculty_name
    """)

    faculty = cursor.fetchall()

    connection.close()

    return faculty


def get_faculty(
    faculty_id
):

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            faculty_id,
            faculty_name,
            email,
            department,
            created_at

        FROM faculty

        WHERE faculty_id = ?

        LIMIT 1

    """, (
        faculty_id,
    ))

    faculty = cursor.fetchone()

    connection.close()

    return faculty


# ==========================================================================
# SUBJECTS
# ==========================================================================

def create_subjects_table():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS subjects(
            subject_id TEXT PRIMARY KEY,

            subject_name TEXT NOT NULL,

            semester INTEGER NOT NULL,

            section TEXT,

            department TEXT,

            created_at TEXT NOT NULL
        )
    """)

    connection.commit()
    connection.close()


def insert_subject(
    subject_id,
    subject_name,
    semester,
    section,
    department,
    created_at,
):

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO subjects(
            subject_id,
            subject_name,
            semester,
            section,
            department,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?)

    """, (
        subject_id,
        subject_name,
        semester,
        section,
        department,
        created_at,
    ))

    connection.commit()
    connection.close()


def add_subject_faculty(subject_id, faculty_id):
    """Assign a faculty member to a subject idempotently."""
    connection = connect_database()
    try:
        connection.execute(
            """
            INSERT OR IGNORE INTO subject_faculty(subject_id, faculty_id)
            VALUES (?, ?)
            """,
            (subject_id, faculty_id),
        )
        connection.commit()
    finally:
        connection.close()


def get_all_subjects_with_faculty():
    """Return subjects as dictionaries with their assigned faculty list."""
    connection = connect_database()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT
                s.subject_id,
                s.subject_name,
                s.semester,
                s.section,
                s.department,
                s.created_at
            FROM subjects AS s
            ORDER BY s.semester, s.subject_name
            """
        )
        subjects = []
        for row in cursor.fetchall():
            cursor.execute(
                """
                SELECT f.faculty_id, f.faculty_name
                FROM subject_faculty AS sf
                JOIN faculty AS f ON f.faculty_id = sf.faculty_id
                WHERE sf.subject_id = ?
                ORDER BY f.faculty_name
                """,
                (row[0],),
            )
            faculty_list = [tuple(item) for item in cursor.fetchall()]

            # Compatibility with the legacy subjects table: if its faculty_id
            # column exists and the normalized mapping is empty, use it.
            if not faculty_list:
                columns = set(_table_columns(cursor, "subjects"))
                if "faculty_id" in columns:
                    cursor.execute(
                        "SELECT faculty_id FROM subjects WHERE subject_id = ?",
                        (row[0],),
                    )
                    legacy = cursor.fetchone()
                    if legacy and legacy[0]:
                        cursor.execute(
                            "SELECT faculty_id, faculty_name FROM faculty WHERE faculty_id = ?",
                            (legacy[0],),
                        )
                        f = cursor.fetchone()
                        if f:
                            faculty_list = [tuple(f)]

            subjects.append({
                "subject_id": row[0],
                "subject_name": row[1],
                "semester": row[2],
                "section": row[3],
                "department": row[4],
                "created_at": row[5],
                "faculty_list": faculty_list,
            })
        return subjects
    finally:
        connection.close()


def get_current_timetable_slot(subject_id):
    """Return the active timetable slot for a subject, if one is active now."""
    now = datetime.now()
    day = now.strftime("%A")
    current = now.strftime("%H:%M")

    connection = connect_database()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT timetable_id, subject_id, day, start_time, end_time
            FROM timetable
            WHERE subject_id = ? AND LOWER(day) = LOWER(?)
            ORDER BY start_time
            """,
            (subject_id, day),
        )
        for row in cursor.fetchall():
            start = str(row["start_time"])[:5]
            end = str(row["end_time"])[:5]
            if start <= current <= end:
                return {
                    "timetable_id": row[0],
                    "subject_id": row[1],
                    "day": row[2],
                    "start_time": row[3],
                    "end_time": row[4],
                }
        return None
    finally:
        connection.close()


def get_today_timetable_for_subject(subject_id):
    """Return today's timetable slots for a subject in start-time order."""
    day = datetime.now().strftime("%A")
    connection = connect_database()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT timetable_id, subject_id, day, start_time, end_time
            FROM timetable
            WHERE subject_id = ? AND LOWER(day) = LOWER(?)
            ORDER BY start_time
            """,
            (subject_id, day),
        )
        return [
            {
                "timetable_id": row[0],
                "subject_id": row[1],
                "day": row[2],
                "start_time": row[3],
                "end_time": row[4],
            }
            for row in cursor.fetchall()
        ]
    finally:
        connection.close()


def get_all_subjects():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            subject_id,
            subject_name,
            semester,
            section,
            department,
            created_at

        FROM subjects

        ORDER BY
            semester,
            subject_name
    """)

    subjects = cursor.fetchall()

    connection.close()

    return subjects


def get_subject(
    subject_id
):

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            subject_id,
            subject_name,
            semester,
            section,
            department,
            created_at

        FROM subjects

        WHERE subject_id = ?

        LIMIT 1

    """, (
        subject_id,
    ))

    subject = cursor.fetchone()

    connection.close()

    return subject
# ==========================================================================
# SUBJECT-FACULTY MAPPING
# ==========================================================================

def create_subject_faculty_table():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS subject_faculty(
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            subject_id TEXT NOT NULL,

            faculty_id TEXT NOT NULL,

            UNIQUE(
                subject_id,
                faculty_id
            ),

            FOREIGN KEY(subject_id)
                REFERENCES subjects(subject_id)
                ON DELETE CASCADE,

            FOREIGN KEY(faculty_id)
                REFERENCES faculty(faculty_id)
                ON DELETE CASCADE
        )
    """)

    connection.commit()
    connection.close()


def assign_subject_to_faculty(
    subject_id,
    faculty_id,
):

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT OR IGNORE INTO subject_faculty(
            subject_id,
            faculty_id
        )
        VALUES (?, ?)
    """, (
        subject_id,
        faculty_id,
    ))

    connection.commit()
    connection.close()


def get_subject_faculty(
    subject_id
):

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            f.faculty_id,
            f.faculty_name,
            f.email,
            f.department

        FROM faculty AS f

        INNER JOIN subject_faculty AS sf
            ON f.faculty_id = sf.faculty_id

        WHERE sf.subject_id = ?

        ORDER BY f.faculty_name
    """, (
        subject_id,
    ))

    faculty = cursor.fetchall()

    connection.close()

    return faculty


def get_faculty_subjects(
    faculty_id
):

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            s.subject_id,
            s.subject_name,
            s.semester,
            s.section,
            s.department,
            s.created_at

        FROM subjects AS s

        INNER JOIN subject_faculty AS sf
            ON s.subject_id = sf.subject_id

        WHERE sf.faculty_id = ?

        ORDER BY
            s.semester,
            s.subject_name
    """, (
        faculty_id,
    ))

    subjects = cursor.fetchall()

    connection.close()

    return subjects


# ==========================================================================
# LECTURE SESSIONS
# ==========================================================================

def create_lecture_sessions_table():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS lecture_sessions(
            session_id INTEGER PRIMARY KEY AUTOINCREMENT,

            subject_id TEXT NOT NULL,

            faculty_id TEXT,

            section TEXT NOT NULL,

            date TEXT NOT NULL,

            lecture_number INTEGER NOT NULL,

            lecture_start_time TEXT NOT NULL,

            FOREIGN KEY(subject_id)
                REFERENCES subjects(subject_id),

            FOREIGN KEY(faculty_id)
                REFERENCES faculty(faculty_id),

            UNIQUE(
                subject_id,
                section,
                date,
                lecture_number
            )
        )
    """)

    connection.commit()
    connection.close()


def create_lecture_session(
    subject_id,
    faculty_id=None,
    section=None,
    lecture_number=None,
    lecture_start_time=None,
    session_date=None,
):
    """
    Create or retrieve a lecture session.

    Unique lecture session:

        Subject
        + Section
        + Date
        + Lecture Number
    """

    if not subject_id:
        return None

    if not section:
        return None

    if lecture_number is None:
        return None

    if not lecture_start_time:
        return None

    if session_date is None:

        session_date = datetime.now().strftime(
            "%Y-%m-%d"
        )

    connection = connect_database()
    cursor = connection.cursor()

    try:

        cursor.execute("""
            INSERT INTO lecture_sessions(
                subject_id,
                faculty_id,
                section,
                date,
                lecture_number,
                lecture_start_time
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            subject_id,
            faculty_id,
            section,
            session_date,
            lecture_number,
            lecture_start_time,
        ))

        connection.commit()

        session_id = cursor.lastrowid

    except sqlite3.IntegrityError:

        connection.rollback()

        cursor.execute("""
            SELECT
                session_id

            FROM lecture_sessions

            WHERE
                subject_id = ?
                AND section = ?
                AND date = ?
                AND lecture_number = ?

            LIMIT 1
        """, (
            subject_id,
            section,
            session_date,
            lecture_number,
        ))

        row = cursor.fetchone()

        session_id = (
            row[0]
            if row
            else None
        )

    finally:

        connection.close()

    return session_id


# ==========================================================================
# CROSS-SUBJECT LECTURE DUPLICATE CHECK
# ==========================================================================

def has_student_attendance_for_lecture(
    student_id,
    lecture_number,
    lecture_start_time,
    exclude_subject_id=None,
):
    """
    Check whether a student is already Present
    in the same lecture slot today.

    Same lecture slot:

        student
        + date
        + lecture number
        + lecture start time

    If exclude_subject_id is provided,
    attendance for that subject is ignored.
    """

    if not student_id:
        return False

    if lecture_number is None:
        return False

    if not lecture_start_time:
        return False

    connection = connect_database()
    cursor = connection.cursor()

    today = datetime.now().strftime(
        "%Y-%m-%d"
    )

    try:

        if exclude_subject_id is not None:

            cursor.execute("""
                SELECT 1

                FROM attendance

                WHERE
                    student_id = ?
                    AND date = ?
                    AND lecture_number = ?
                    AND lecture_start_time = ?
                    AND status = 'Present'
                    AND subject_id IS NOT NULL
                    AND subject_id != ?

                LIMIT 1
            """, (
                student_id,
                today,
                lecture_number,
                lecture_start_time,
                exclude_subject_id,
            ))

        else:

            cursor.execute("""
                SELECT 1

                FROM attendance

                WHERE
                    student_id = ?
                    AND date = ?
                    AND lecture_number = ?
                    AND lecture_start_time = ?
                    AND status = 'Present'

                LIMIT 1
            """, (
                student_id,
                today,
                lecture_number,
                lecture_start_time,
            ))

        return cursor.fetchone() is not None

    finally:

        connection.close()


# ==========================================================================
# ATTENDANCE
# ==========================================================================

def create_attendance_table():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS attendance(
            attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,

            student_id TEXT NOT NULL,

            date TEXT NOT NULL,

            time TEXT NOT NULL,

            subject_id TEXT,

            faculty_id TEXT,

            lecture_time TEXT,

            lecture_number INTEGER,

            lecture_start_time TEXT,

            status TEXT NOT NULL,

            FOREIGN KEY(student_id)
                REFERENCES students(student_id),

            FOREIGN KEY(subject_id)
                REFERENCES subjects(subject_id),

            FOREIGN KEY(faculty_id)
                REFERENCES faculty(faculty_id)
        )
    """)

    connection.commit()
    connection.close()


def mark_attendance(
    student_id,
    subject_id=None,
    faculty_id=None,
    lecture_number=None,
    lecture_start_time=None,
):
    """
    Mark a student Present.

    Rules:

    1. Same student + same date + same subject
       cannot be marked twice.

    2. Same student cannot be marked for another
       subject during the same lecture number
       and lecture start time.

    3. Different lecture/time is allowed.

    Returns:

        True  = attendance inserted

        False = duplicate prevented
    """

    if not student_id:
        return False

    connection = connect_database()
    cursor = connection.cursor()

    today = datetime.now().strftime(
        "%Y-%m-%d"
    )

    current_time = datetime.now().strftime(
        "%H:%M:%S"
    )

    try:

        # --------------------------------------------------------------
        # CROSS-SUBJECT DUPLICATE
        # --------------------------------------------------------------

        if (
            subject_id is not None
            and lecture_number is not None
            and lecture_start_time
        ):

            cursor.execute("""
                SELECT 1

                FROM attendance

                WHERE
                    student_id = ?
                    AND date = ?
                    AND lecture_number = ?
                    AND lecture_start_time = ?
                    AND status = 'Present'
                    AND subject_id IS NOT NULL
                    AND subject_id != ?

                LIMIT 1
            """, (
                student_id,
                today,
                lecture_number,
                lecture_start_time,
                subject_id,
            ))

            if cursor.fetchone() is not None:
                return False

        # --------------------------------------------------------------
        # SAME-SUBJECT DUPLICATE
        # --------------------------------------------------------------

        if subject_id is not None:

            cursor.execute("""
                SELECT 1

                FROM attendance

                WHERE
                    student_id = ?
                    AND date = ?
                    AND subject_id = ?
                    AND status = 'Present'

                LIMIT 1
            """, (
                student_id,
                today,
                subject_id,
            ))

            if cursor.fetchone() is not None:
                return False

        # --------------------------------------------------------------
        # GENERAL ATTENDANCE DUPLICATE
        # --------------------------------------------------------------

        else:

            cursor.execute("""
                SELECT 1

                FROM attendance

                WHERE
                    student_id = ?
                    AND date = ?
                    AND subject_id IS NULL
                    AND status = 'Present'

                LIMIT 1
            """, (
                student_id,
                today,
            ))

            if cursor.fetchone() is not None:
                return False

        # --------------------------------------------------------------
        # INSERT
        # --------------------------------------------------------------

        cursor.execute("""
            INSERT INTO attendance(
                student_id,
                date,
                time,
                subject_id,
                faculty_id,
                lecture_number,
                lecture_start_time,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            student_id,
            today,
            current_time,
            subject_id,
            faculty_id,
            lecture_number,
            lecture_start_time,
            "Present",
        ))

        connection.commit()

        return True

    except sqlite3.IntegrityError:

        connection.rollback()

        return False

    finally:

        connection.close()


# ==========================================================================
# RECENT ATTENDANCE
# ==========================================================================

def get_recent_attendance(
    limit=10
):

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            s.student_name,
            s.roll_number,
            a.date,
            a.time,
            sub.subject_name,
            fac.faculty_name,
            a.status

        FROM attendance AS a

        LEFT JOIN students AS s
            ON a.student_id = s.student_id

        LEFT JOIN subjects AS sub
            ON a.subject_id = sub.subject_id

        LEFT JOIN faculty AS fac
            ON a.faculty_id = fac.faculty_id

        ORDER BY
            a.attendance_id DESC

        LIMIT ?
    """, (
        limit,
    ))

    rows = cursor.fetchall()

    connection.close()

    return rows


# ==========================================================================
# TODAY'S ATTENDANCE
# ==========================================================================

def total_today_attendance():

    connection = connect_database()
    cursor = connection.cursor()

    today = datetime.now().strftime(
        "%Y-%m-%d"
    )

    cursor.execute("""
        SELECT COUNT(*)

        FROM attendance

        WHERE date = ?
    """, (
        today,
    ))

    total = cursor.fetchone()[0]

    connection.close()

    return total
# ==========================================================================
# DASHBOARD ANALYTICS
# ==========================================================================


# ==========================================================================
# TOTAL FACULTY
# ==========================================================================

def total_faculty():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT COUNT(*)
        FROM faculty
    """)

    total = cursor.fetchone()[0] or 0

    connection.close()

    return total


# ==========================================================================
# TOTAL SUBJECTS
# ==========================================================================

def total_subjects():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT COUNT(*)
        FROM subjects
    """)

    total = cursor.fetchone()[0] or 0

    connection.close()

    return total


# ==========================================================================
# DAILY ATTENDANCE TREND
# ==========================================================================

def get_daily_attendance_trend(
    days=7
):

    try:

        days = int(days)

    except (
        TypeError,
        ValueError,
    ):

        days = 7

    days = max(
        1,
        min(days, 90)
    )

    start_date = (
        datetime.now().date()
        - timedelta(
            days=days - 1
        )
    )

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            date,
            COUNT(*) AS attendance_count

        FROM attendance

        WHERE date >= ?

        GROUP BY date

        ORDER BY date
    """, (
        start_date.strftime(
            "%Y-%m-%d"
        ),
    ))

    database_rows = cursor.fetchall()

    connection.close()

    counts = {
        row[0]: row[1]
        for row in database_rows
    }

    result = []

    for offset in range(days):

        current_date = (
            start_date
            + timedelta(
                days=offset
            )
        )

        date_string = (
            current_date.strftime(
                "%Y-%m-%d"
            )
        )

        result.append(
            (
                date_string,
                counts.get(
                    date_string,
                    0
                ),
            )
        )

    return result


# ==========================================================================
# SUBJECT ATTENDANCE COUNTS
# ==========================================================================

def get_subject_attendance_counts():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            sub.subject_id,
            sub.subject_name,
            COUNT(*) AS attendance_count

        FROM attendance AS a

        INNER JOIN subjects AS sub
            ON a.subject_id = sub.subject_id

        WHERE
            a.subject_id IS NOT NULL
            AND a.status = 'Present'

        GROUP BY
            sub.subject_id,
            sub.subject_name

        ORDER BY
            attendance_count DESC,
            sub.subject_name
    """)

    rows = cursor.fetchall()

    connection.close()

    return rows


# ==========================================================================
# TODAY'S SUBJECT ATTENDANCE
# ==========================================================================

def get_today_subject_attendance():

    today = datetime.now().strftime(
        "%Y-%m-%d"
    )

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            sub.subject_id,
            sub.subject_name,
            COUNT(*) AS attendance_count

        FROM attendance AS a

        INNER JOIN subjects AS sub
            ON a.subject_id = sub.subject_id

        WHERE
            a.date = ?
            AND a.subject_id IS NOT NULL
            AND a.status = 'Present'

        GROUP BY
            sub.subject_id,
            sub.subject_name

        ORDER BY
            attendance_count DESC,
            sub.subject_name
    """, (
        today,
    ))

    rows = cursor.fetchall()

    connection.close()

    return rows


# ==========================================================================
# ATTENDANCE STATUS SUMMARY
# ==========================================================================

def get_attendance_status_summary():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            status,
            COUNT(*) AS attendance_count

        FROM attendance

        GROUP BY status

        ORDER BY attendance_count DESC
    """)

    rows = cursor.fetchall()

    connection.close()

    return rows


# ==========================================================================
# TODAY UNIQUE STUDENTS
# ==========================================================================

def get_today_unique_students():

    today = datetime.now().strftime(
        "%Y-%m-%d"
    )

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT COUNT(
            DISTINCT student_id
        )

        FROM attendance

        WHERE
            date = ?
            AND status = 'Present'
    """, (
        today,
    ))

    total = (
        cursor.fetchone()[0]
        or 0
    )

    connection.close()

    return total


# ==========================================================================
# TOTAL ATTENDANCE RECORDS
# ==========================================================================

def total_attendance():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT COUNT(*)
        FROM attendance
    """)

    total = cursor.fetchone()[0] or 0

    connection.close()

    return total


# ==========================================================================
# PRESENT ATTENDANCE COUNT
# ==========================================================================

def total_present_attendance():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT COUNT(*)

        FROM attendance

        WHERE status = 'Present'
    """)

    total = cursor.fetchone()[0] or 0

    connection.close()

    return total


# ==========================================================================
# ABSENT ATTENDANCE COUNT
# ==========================================================================

def total_absent_attendance():

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT COUNT(*)

        FROM attendance

        WHERE status = 'Absent'
    """)

    total = cursor.fetchone()[0] or 0

    connection.close()

    return total


# ==========================================================================
# TODAY PRESENT ATTENDANCE
# ==========================================================================

def total_today_present_attendance():

    today = datetime.now().strftime(
        "%Y-%m-%d"
    )

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT COUNT(*)

        FROM attendance

        WHERE
            date = ?
            AND status = 'Present'
    """, (
        today,
    ))

    total = cursor.fetchone()[0] or 0

    connection.close()

    return total


# ==========================================================================
# TODAY ABSENT ATTENDANCE
# ==========================================================================

def total_today_absent_attendance():

    today = datetime.now().strftime(
        "%Y-%m-%d"
    )

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT COUNT(*)

        FROM attendance

        WHERE
            date = ?
            AND status = 'Absent'
    """, (
        today,
    ))

    total = cursor.fetchone()[0] or 0

    connection.close()

    return total


# ==========================================================================
# ATTENDANCE BY DATE
# ==========================================================================

def get_attendance_by_date(
    attendance_date
):

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            a.attendance_id,
            a.student_id,
            s.student_name,
            s.roll_number,
            a.date,
            a.time,
            a.subject_id,
            sub.subject_name,
            a.faculty_id,
            fac.faculty_name,
            a.lecture_number,
            a.lecture_start_time,
            a.status

        FROM attendance AS a

        LEFT JOIN students AS s
            ON a.student_id = s.student_id

        LEFT JOIN subjects AS sub
            ON a.subject_id = sub.subject_id

        LEFT JOIN faculty AS fac
            ON a.faculty_id = fac.faculty_id

        WHERE a.date = ?

        ORDER BY
            a.time DESC,
            a.attendance_id DESC
    """, (
        attendance_date,
    ))

    rows = cursor.fetchall()

    connection.close()

    return rows


# ==========================================================================
# ATTENDANCE BY SUBJECT
# ==========================================================================

def get_attendance_by_subject(
    subject_id
):

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            a.attendance_id,
            a.student_id,
            s.student_name,
            s.roll_number,
            a.date,
            a.time,
            sub.subject_name,
            fac.faculty_name,
            a.lecture_number,
            a.lecture_start_time,
            a.status

        FROM attendance AS a

        LEFT JOIN students AS s
            ON a.student_id = s.student_id

        LEFT JOIN subjects AS sub
            ON a.subject_id = sub.subject_id

        LEFT JOIN faculty AS fac
            ON a.faculty_id = fac.faculty_id

        WHERE a.subject_id = ?

        ORDER BY
            a.date DESC,
            a.time DESC,
            a.attendance_id DESC
    """, (
        subject_id,
    ))

    rows = cursor.fetchall()

    connection.close()

    return rows


# ==========================================================================
# ATTENDANCE BY FACULTY
# ==========================================================================

def get_attendance_by_faculty(
    faculty_id
):

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            a.attendance_id,
            a.student_id,
            s.student_name,
            s.roll_number,
            a.date,
            a.time,
            sub.subject_name,
            fac.faculty_name,
            a.lecture_number,
            a.lecture_start_time,
            a.status

        FROM attendance AS a

        LEFT JOIN students AS s
            ON a.student_id = s.student_id

        LEFT JOIN subjects AS sub
            ON a.subject_id = sub.subject_id

        LEFT JOIN faculty AS fac
            ON a.faculty_id = fac.faculty_id

        WHERE a.faculty_id = ?

        ORDER BY
            a.date DESC,
            a.time DESC,
            a.attendance_id DESC
    """, (
        faculty_id,
    ))

    rows = cursor.fetchall()

    connection.close()

    return rows
# ==========================================================================
# MIGRATION: FACULTY
# ==========================================================================

def _migrate_faculty_structure(cursor):
    """Repair the legacy faculty table without discarding existing data."""
    name = "faculty_structure_v1"

    columns = set(_table_columns(cursor, "faculty"))

    if "email" not in columns:
        cursor.execute("ALTER TABLE faculty ADD COLUMN email TEXT")

    if "created_at" not in columns:
        cursor.execute("ALTER TABLE faculty ADD COLUMN created_at TEXT")

    cursor.execute("""
        UPDATE faculty
        SET created_at = ?
        WHERE created_at IS NULL OR TRIM(created_at) = ''
    """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))

    # The migration marker is intentionally idempotent. Existing installations
    # that already have the columns simply pass through this function.
    if not _migration_applied(cursor, name):
        _record_migration(cursor, name)


# ==========================================================================
# MIGRATION: SUBJECTS
# ==========================================================================

def _migrate_subjects_constraints(cursor):
    """
    Validate the existing subjects table.

    IMPORTANT:
    faculty_id is NOT stored inside subjects.

    Faculty mapping is handled by:
        subject_faculty

    Therefore this migration does NOT rebuild subjects.
    """

    name = (
        "subjects_add_checks_and_fk_v2"
    )

    if _migration_applied(
        cursor,
        name
    ):
        return

    columns = set(
        _table_columns(
            cursor,
            "subjects"
        )
    )

    # Compatibility repair for the earlier working database format.
    # Older databases stored faculty_id directly on subjects and did not
    # yet have department/created_at. Preserve those rows and migrate them
    # in-place instead of forcing the user to delete the database.
    if "department" not in columns:
        cursor.execute(
            "ALTER TABLE subjects ADD COLUMN department TEXT"
        )
        columns.add("department")

    if "created_at" not in columns:
        cursor.execute(
            "ALTER TABLE subjects ADD COLUMN created_at TEXT"
        )
        columns.add("created_at")

    if "faculty_id" in columns:
        cursor.execute("""
            UPDATE subjects
            SET department = COALESCE(
                department,
                (
                    SELECT f.department
                    FROM faculty AS f
                    WHERE f.faculty_id = subjects.faculty_id
                ),
                'BCA (AI)'
            )
            WHERE department IS NULL OR TRIM(department) = ''
        """)

    cursor.execute("""
        UPDATE subjects
        SET created_at = ?
        WHERE created_at IS NULL OR TRIM(created_at) = ''
    """, (
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    ))

    # Backfill the normalized subject-faculty relationship when the legacy
    # subjects table still contains faculty_id. subject_faculty itself is
    # created by the following migration.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS subject_faculty(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id TEXT NOT NULL,
            faculty_id TEXT NOT NULL,
            UNIQUE(subject_id, faculty_id),
            FOREIGN KEY(subject_id) REFERENCES subjects(subject_id) ON DELETE CASCADE,
            FOREIGN KEY(faculty_id) REFERENCES faculty(faculty_id) ON DELETE CASCADE
        )
    """)

    if "faculty_id" in columns:
        cursor.execute("""
            INSERT OR IGNORE INTO subject_faculty(subject_id, faculty_id)
            SELECT subject_id, faculty_id
            FROM subjects
            WHERE faculty_id IS NOT NULL AND TRIM(faculty_id) <> ''
        """)

    columns = set(
        _table_columns(
            cursor,
            "subjects"
        )
    )

    required_columns = {
        "subject_id",
        "subject_name",
        "semester",
        "section",
        "department",
        "created_at",
    }

    missing_columns = (
        required_columns - columns
    )

    if missing_columns:

        raise RuntimeError(
            "Subjects table is missing required columns: "
            + ", ".join(
                sorted(missing_columns)
            )
        )

    _record_migration(
        cursor,
        name
    )


# ==========================================================================
# MIGRATION: STUDENTS
# ==========================================================================

def _migrate_students_constraints(cursor):

    name = (
        "students_add_checks_v1"
    )

    if _migration_applied(
        cursor,
        name
    ):
        return

    existing_columns = set(
        _table_columns(
            cursor,
            "students"
        )
    )

    required_columns = {
        "student_id",
        "student_name",
        "roll_number",
        "department",
        "semester",
        "section",
        "photo_path",
        "created_at",
    }

    missing_columns = (
        required_columns - existing_columns
    )

    if missing_columns:

        raise RuntimeError(
            "Students table is missing required columns: "
            + ", ".join(
                sorted(missing_columns)
            )
        )

    _record_migration(
        cursor,
        name
    )


# ==========================================================================
# MIGRATION: ATTENDANCE TABLE
# ==========================================================================

def _migrate_attendance_constraints(cursor):

    name = (
        "attendance_add_unique_constraints_v2"
    )

    if _migration_applied(
        cursor,
        name
    ):
        return

    existing_columns = set(
        _table_columns(
            cursor,
            "attendance"
        )
    )

    required_columns = {
        "attendance_id",
        "student_id",
        "date",
        "time",
        "subject_id",
        "faculty_id",
        "status",
    }

    missing_columns = (
        required_columns - existing_columns
    )

    if missing_columns:

        raise RuntimeError(
            "Attendance table is missing required columns: "
            + ", ".join(
                sorted(missing_columns)
            )
        )

    # --------------------------------------------------------------
    # Subject-specific duplicate protection.
    #
    # Same student cannot have two Present records
    # for the same subject on the same date.
    # --------------------------------------------------------------

    cursor.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS
        idx_attendance_unique_subject

        ON attendance(
            student_id,
            date,
            subject_id
        )

        WHERE
            subject_id IS NOT NULL
            AND status = 'Present'
    """)

    # --------------------------------------------------------------
    # General attendance duplicate protection.
    # --------------------------------------------------------------

    cursor.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS
        idx_attendance_unique_general

        ON attendance(
            student_id,
            date
        )

        WHERE
            subject_id IS NULL
            AND status = 'Present'
    """)

    _record_migration(
        cursor,
        name
    )


# ==========================================================================
# MIGRATION: OLD LECTURE TIME
# ==========================================================================

def _migrate_attendance_lecture_time(cursor):

    name = (
        "attendance_add_lecture_time_v1"
    )

    if _migration_applied(
        cursor,
        name
    ):
        return

    existing_columns = _table_columns(
        cursor,
        "attendance"
    )

    if "lecture_time" not in existing_columns:

        cursor.execute("""
            ALTER TABLE attendance

            ADD COLUMN lecture_time TEXT
        """)

    _record_migration(
        cursor,
        name
    )


# ==========================================================================
# MIGRATION: LECTURE NUMBER + START TIME
# ==========================================================================

def _migrate_attendance_lecture_details(
    cursor
):

    name = (
        "attendance_add_lecture_number_start_time_v1"
    )

    if _migration_applied(
        cursor,
        name
    ):
        return

    existing_columns = _table_columns(
        cursor,
        "attendance"
    )

    if "lecture_number" not in existing_columns:

        cursor.execute("""
            ALTER TABLE attendance

            ADD COLUMN lecture_number INTEGER
        """)

    if "lecture_start_time" not in existing_columns:

        cursor.execute("""
            ALTER TABLE attendance

            ADD COLUMN lecture_start_time TEXT
        """)

    _record_migration(
        cursor,
        name
    )


# ==========================================================================
# MIGRATION: LECTURE SESSIONS
# ==========================================================================

def _migrate_lecture_sessions(cursor):

    name = (
        "lecture_sessions_v1"
    )

    if _migration_applied(
        cursor,
        name
    ):
        return

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS lecture_sessions(

            session_id INTEGER
                PRIMARY KEY AUTOINCREMENT,

            subject_id TEXT NOT NULL,

            faculty_id TEXT,

            section TEXT NOT NULL,

            date TEXT NOT NULL,

            lecture_number INTEGER NOT NULL,

            lecture_start_time TEXT NOT NULL,

            FOREIGN KEY(subject_id)
                REFERENCES subjects(subject_id),

            FOREIGN KEY(faculty_id)
                REFERENCES faculty(faculty_id),

            UNIQUE(
                subject_id,
                section,
                date,
                lecture_number
            )
        )
    """)

    _record_migration(
        cursor,
        name
    )


# ==========================================================================
# MIGRATION: SUBJECT-FACULTY TABLE
# ==========================================================================

def _migrate_subject_faculty(
    cursor
):

    name = (
        "subject_faculty_v1"
    )

    if _migration_applied(
        cursor,
        name
    ):
        return

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS subject_faculty(

            id INTEGER
                PRIMARY KEY AUTOINCREMENT,

            subject_id TEXT NOT NULL,

            faculty_id TEXT NOT NULL,

            UNIQUE(
                subject_id,
                faculty_id
            ),

            FOREIGN KEY(subject_id)
                REFERENCES subjects(subject_id)
                ON DELETE CASCADE,

            FOREIGN KEY(faculty_id)
                REFERENCES faculty(faculty_id)
                ON DELETE CASCADE
        )
    """)

    _record_migration(
        cursor,
        name
    )


# ==========================================================================
# RUN ALL SCHEMA MIGRATIONS
# ==========================================================================

def run_schema_migrations():

    connection = connect_database()

    cursor = connection.cursor()

    try:

        _ensure_migrations_table(
            cursor
        )

        # ----------------------------------------------------------
        # Faculty structure
        # ----------------------------------------------------------

        _migrate_faculty_structure(
            cursor
        )

        # ----------------------------------------------------------
        # Subject structure
        # ----------------------------------------------------------

        _migrate_subjects_constraints(
            cursor
        )

        # ----------------------------------------------------------
        # Student structure
        # ----------------------------------------------------------

        _migrate_students_constraints(
            cursor
        )

        # ----------------------------------------------------------
        # Subject-faculty relationship
        # ----------------------------------------------------------

        _migrate_subject_faculty(
            cursor
        )

        # ----------------------------------------------------------
        # Attendance structure
        # ----------------------------------------------------------

        _migrate_attendance_constraints(
            cursor
        )

        # ----------------------------------------------------------
        # Lecture information
        # ----------------------------------------------------------

        _migrate_attendance_lecture_time(
            cursor
        )

        _migrate_attendance_lecture_details(
            cursor
        )

        # ----------------------------------------------------------
        # Lecture sessions
        # ----------------------------------------------------------

        _migrate_lecture_sessions(
            cursor
        )

        connection.commit()

    except Exception:

        connection.rollback()

        raise

    finally:

        connection.close()
# ==========================================================================
# FINAL DATABASE INITIALIZATION
# ==========================================================================

def initialize_schema():
    """
    Initialize all required database tables and then
    run safe schema migrations.

    This function is safe to call when the application starts.
    Existing data is preserved.
    """

    # ------------------------------------------------------------------
    # Core tables
    # ------------------------------------------------------------------

    create_students_table()

    create_faculty_table()

    create_subjects_table()

    create_subject_faculty_table()

    create_lecture_sessions_table()

    create_attendance_table()

    # ------------------------------------------------------------------
    # Apply migrations
    # ------------------------------------------------------------------

    run_schema_migrations()


# ==========================================================================
# OPTIONAL STARTUP CHECK
# ==========================================================================

def database_health_check():
    """
    Basic database health check.

    Returns True when the database connection and
    required core tables are available.
    """

    connection = None

    try:

        connection = connect_database()

        cursor = connection.cursor()

        required_tables = [
            "students",
            "faculty",
            "subjects",
            "subject_faculty",
            "lecture_sessions",
            "attendance",
        ]

        for table_name in required_tables:

            cursor.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE
                    type = 'table'
                    AND name = ?
                LIMIT 1
                """,
                (
                    table_name,
                ),
            )

            if cursor.fetchone() is None:
                return False

        return True

    except Exception:

        return False

    finally:

        if connection is not None:
            connection.close()

