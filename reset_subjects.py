"""
One-time helper: clears the faculty and subjects tables so
seed_database() picks up the new data/faculty.csv and
data/subjects.csv on the next app start (seed_database only seeds a
table when it's empty).

Safety check included: if any attendance record already references a
subject or faculty member, this refuses to delete anything rather than
risk breaking a foreign key or silently losing the link between a real
attendance record and who/what it was for.

Run once with: python reset_subjects.py
"""

from utils.database import connect_database


def main():
    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            SUM(CASE WHEN subject_id IS NOT NULL THEN 1 ELSE 0 END),
            SUM(CASE WHEN faculty_id IS NOT NULL THEN 1 ELSE 0 END)
        FROM attendance
    """)
    subject_refs, faculty_refs = cursor.fetchone()
    subject_refs = subject_refs or 0
    faculty_refs = faculty_refs or 0

    if subject_refs > 0 or faculty_refs > 0:
        print(
            f"Refusing to clear: {subject_refs} attendance record(s) reference "
            f"a subject and {faculty_refs} reference a faculty member. "
            "Clearing these tables now would break those links. Resolve "
            "this manually if you really need to replace subjects/faculty "
            "that already have attendance history."
        )
        connection.close()
        return

    cursor.execute("SELECT COUNT(*) FROM subjects")
    subjects_before = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM faculty")
    faculty_before = cursor.fetchone()[0]

    # Subjects first (it has a foreign key pointing at faculty), then
    # faculty, so we never violate the foreign key mid-operation.
    cursor.execute("DELETE FROM subjects")
    cursor.execute("DELETE FROM faculty")
    connection.commit()
    connection.close()

    print(
        f"Cleared {subjects_before} old subject(s) and {faculty_before} old "
        "faculty member(s). Restart the app - it will automatically reseed "
        "from the updated data/subjects.csv and data/faculty.csv."
    )


if __name__ == "__main__":
    main()
