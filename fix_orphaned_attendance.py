# Diagnostic + fix: finds attendance records that reference a student_id
# which no longer exists in the students table (this can happen if a
# student was deleted before the delete-protection logic existed), then
# offers to remove just those orphaned rows so the database passes its
# integrity check.
#
# Run with: python fix_orphaned_attendance.py

import sqlite3

from utils.database import DATABASE_PATH


def main():
    connection = sqlite3.connect(DATABASE_PATH)
    cursor = connection.cursor()

    cursor.execute("""
        SELECT a.attendance_id, a.student_id, a.date, a.time, a.status
        FROM attendance a
        LEFT JOIN students s ON a.student_id = s.student_id
        WHERE s.student_id IS NULL
    """)
    orphaned = cursor.fetchall()

    if not orphaned:
        print("No orphaned attendance records found. Nothing to do.")
        connection.close()
        return

    print(f"Found {len(orphaned)} orphaned attendance record(s):\n")
    for row in orphaned:
        attendance_id, student_id, date, time, status = row
        print(f"  attendance_id={attendance_id}  student_id={student_id!r}  "
              f"date={date}  time={time}  status={status}")

    print(
        "\nThese rows reference a student that no longer exists in the "
        "students table (most likely deleted before duplicate/orphan "
        "protection was added). There is nothing meaningful to link them "
        "to anymore."
    )

    answer = input("\nDelete these orphaned row(s) now? [y/N]: ").strip().lower()

    if answer != "y":
        print("Left untouched. Run this again when you're ready.")
        connection.close()
        return

    ids = [row[0] for row in orphaned]
    placeholders = ",".join("?" * len(ids))
    cursor.execute(f"DELETE FROM attendance WHERE attendance_id IN ({placeholders})", ids)
    connection.commit()
    connection.close()

    print(f"Deleted {len(ids)} orphaned attendance record(s). "
          "You can now start the app normally.")


if __name__ == "__main__":
    main()
