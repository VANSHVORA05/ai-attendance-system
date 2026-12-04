# Testing helper: clears TODAY's attendance records only (keeps all
# older history intact) so you can re-scan a student and verify the
# Google Sheets sync fires. Safe to run repeatedly during testing.
#
# Run with: python clear_today_attendance.py

from datetime import datetime

from utils.database import connect_database


def main():
    today = datetime.now().strftime("%Y-%m-%d")

    connection = connect_database()
    cursor = connection.cursor()

    cursor.execute("SELECT COUNT(*) FROM attendance WHERE date = ?", (today,))
    count = cursor.fetchone()[0]

    cursor.execute("DELETE FROM attendance WHERE date = ?", (today,))
    connection.commit()
    connection.close()

    print(f"Cleared {count} attendance record(s) for today ({today}). "
          "You can now re-scan and test the Sheets sync.")


if __name__ == "__main__":
    main()
