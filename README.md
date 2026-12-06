# AI Attendance System

A face-recognition attendance portal built for SASCMA College. Staff register students with a webcam photo, pick a subject and lecture, capture a photo, and the system identifies each student, checks that they belong to that class, and records attendance in a local database and in Google Sheets.

Built end to end by Vansh Vora as a BCA (AI) project.

## Screenshots

**Mark Attendance:** a captured face is matched to a registered student and marked present, with the match score.

![Mark Attendance](docs/screenshots/mark-attendance.png)

| Dashboard (sample data) | Register Student |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Register Student](docs/screenshots/register-student.png) |

Name and roll number in the screenshots are demo values.

## How it works

1. **Login:** An admin signs in with a username or email and password. Credentials are read from `.streamlit/secrets.toml`.
2. **Register students:** Enter name, roll number, department, semester and section, then capture a front-facing photo with the webcam.
3. **Set up the lecture:** Choose subject, division, faculty and lecture number. The start time is filled from the timetable when available, or entered manually.
4. **Scan:** Click "Start New Scan" and capture a photo. Every face in the photo is matched against the registered students.
5. **Checks:** A recognized student is marked only if their semester and division match the selected subject. A student cannot be marked twice for the same subject on the same day.
6. **Save:** Attendance is stored in SQLite and synced to a Google Sheet through the Google Sheets API.
7. **Reports:** View attendance by date and export it as CSV.

## Features

- **Face recognition** using `face_recognition` (dlib). Each registered photo is converted into a face encoding. A scanned face is matched to the closest registered student and accepted when the distance is 0.5 or lower. The match score shown in the app is `(1 - distance) x 100`; it is a similarity score, not an accuracy figure.
- **Multiple faces in one photo** are handled, and each recognized student is processed separately. Faces that match no one are skipped.
- **Eligibility rules** keep recognition and policy separate: a student must belong to the semester and section of the subject being taken.
- **Duplicate protection** at two levels: within a scan session and in the database.
- **Encoding cache:** encodings are cached and rebuilt only when a student's photo changes.
- **Speed:** detection runs on a downscaled copy of the frame.
- **Seven pages:** Dashboard, Register Student, Students, Faculty, Subjects, Mark Attendance, Reports.
- **Google Sheets sync** of every marked attendance row.

## Tech stack

Python, Streamlit, OpenCV, face_recognition (dlib), NumPy, pandas, Pillow, SQLite, gspread / Google Sheets API

## Project structure

```
app.py              Entry point: login, navigation, Faculty / Subjects / Reports pages
views/              Streamlit pages
  dashboard.py
  register_student.py
  students.py
  mark_attendance.py
utils/              Logic kept separate from the UI
  face_engine.py        Encoding and matching
  attendance_rules.py   Semester / section eligibility
  database.py           SQLite persistence
  sheets_sync.py        Google Sheets sync
  student_id.py
  seed_data.py          Sample data for first run
```

## Setup

```bash
pip install -r requirements.txt
pip install face_recognition==1.3.0 --no-deps
pip install face-recognition-models "setuptools<81"
```

`face_recognition` is installed separately with `--no-deps` so pip does not try to build `dlib` from source. This project uses the prebuilt `dlib-bin` from `requirements.txt`. `setuptools<81` is needed because `face-recognition-models` imports `pkg_resources`, which newer setuptools no longer ships.

On Linux (including GitHub Codespaces), OpenCV also needs system libraries:

```bash
sudo apt-get update && sudo apt-get install -y libgl1 libglib2.0-0
```

Create `.streamlit/secrets.toml` from `secrets.toml.example` and fill in the admin login and Google service account details. This file and the service account key are never committed.

```bash
python -m streamlit run app.py
```

## Tested

The face scan flow (capture, recognition, eligibility check, marked present with a match score) was tested end to end in GitHub Codespaces on Python 3.14. Google Sheets sync needs your own service account credentials and was not part of that test.

## Limitations

- No liveness or anti-spoofing check, so a photo of a student could be accepted.
- One photo per student is used to build the encoding.
- Single shared admin account; the password is compared as plain text from secrets. Fine for a demo, not for production.
- If the Google Sheets sync fails, the attendance is still saved locally but the failure is not shown to the user.
- The division list (A to E) is fixed in code.
- Attendance is captured from a single photo, not a live video stream.

## Possible improvements

- Liveness detection
- Multiple photos per student
- Per-faculty accounts with hashed passwords
- Visible error handling for Sheets sync
- Deployment with Docker
