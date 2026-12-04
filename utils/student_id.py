from utils.database import connect_database


def generate_student_id():

    connection = connect_database()

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT student_id
        FROM students
        ORDER BY student_id DESC
        LIMIT 1
        """
    )

    last_student = cursor.fetchone()

    connection.close()

    if last_student is None:
        return "STU0001"

    last_number = int(last_student[0].replace("STU", ""))

    new_number = last_number + 1

    return f"STU{new_number:04d}"