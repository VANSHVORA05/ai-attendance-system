import csv
import os
from datetime import datetime

from utils.database import connect_database

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DATA_DIR = os.path.join(_PROJECT_ROOT, "data")


def seed_database():
    """Seed reference data on a fresh database without overwriting user data."""
    connection = connect_database()
    cursor = connection.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    try:
        # -----------------------------
        # Seed Faculty
        # -----------------------------
        cursor.execute("SELECT COUNT(*) FROM faculty")

        if cursor.fetchone()[0] == 0:
            with open(
                os.path.join(_DATA_DIR, "faculty.csv"),
                newline="",
                encoding="utf-8",
            ) as file:
                reader = csv.DictReader(file)
                for row in reader:
                    cursor.execute(
                        """
                        INSERT INTO faculty(
                            faculty_id,
                            faculty_name,
                            email,
                            department,
                            created_at
                        )
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            row["faculty_id"],
                            row["faculty_name"],
                            row.get("email") or None,
                            row["department"],
                            now,
                        ),
                    )

        # -----------------------------
        # Seed Subjects
        # -----------------------------
        cursor.execute("SELECT COUNT(*) FROM subjects")

        if cursor.fetchone()[0] == 0:
            with open(
                os.path.join(_DATA_DIR, "subjects.csv"),
                newline="",
                encoding="utf-8",
            ) as file:
                reader = csv.DictReader(file)
                for row in reader:
                    # Derive the subject department from its faculty so the
                    # normalized schema remains internally consistent.
                    cursor.execute(
                        "SELECT department FROM faculty WHERE faculty_id = ? LIMIT 1",
                        (row["faculty_id"],),
                    )
                    faculty_row = cursor.fetchone()
                    department = (
                        faculty_row[0]
                        if faculty_row and faculty_row[0]
                        else "BCA (AI)"
                    )

                    cursor.execute(
                        """
                        INSERT INTO subjects(
                            subject_id,
                            subject_name,
                            semester,
                            section,
                            department,
                            created_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            row["subject_id"],
                            row["subject_name"],
                            int(row["semester"]),
                            row["section"],
                            department,
                            now,
                        ),
                    )

                    # Keep the normalized subject-faculty relationship in sync.
                    cursor.execute(
                        """
                        INSERT OR IGNORE INTO subject_faculty(
                            subject_id,
                            faculty_id
                        )
                        VALUES (?, ?)
                        """,
                        (row["subject_id"], row["faculty_id"]),
                    )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
