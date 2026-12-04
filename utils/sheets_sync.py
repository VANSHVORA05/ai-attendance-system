# Google Sheets Sync
# AI Attendance System
#
# Pushes newly-marked attendance records to a Google Sheet in real time,
# authenticated via a service account. This is a BEST-EFFORT, NON-BLOCKING
# sync: if the Sheets API is unreachable, slow, misconfigured, or over
# quota, attendance marking itself must still succeed. A broken Sheets
# connection is never allowed to prevent the core attendance function
# from working - callers treat a False return as a soft warning, not an
# error to surface loudly to the person scanning attendance.

import gspread
import streamlit as st
from google.oauth2.service_account import Credentials


SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

DEFAULT_HEADER_ROW = [
    "Name", "Roll Number", "Date", "Time",
    "Subject", "Faculty", "Lecture Time", "Status",
]


def is_configured():
    """True if the secrets needed for Sheets sync are present. Lets the
    UI skip trying (and skip showing sync-related messages) when the
    feature simply hasn't been set up yet, rather than failing noisily."""
    return "gcp_service_account" in st.secrets and "sheets" in st.secrets


@st.cache_resource(show_spinner=False)
def _get_worksheet():
    credentials = Credentials.from_service_account_info(
        dict(st.secrets["gcp_service_account"]), scopes=SCOPES
    )
    client = gspread.authorize(credentials)

    spreadsheet = client.open_by_key(st.secrets["sheets"]["sheet_id"])
    worksheet_name = st.secrets["sheets"].get("worksheet_name", "Attendance")

    try:
        worksheet = spreadsheet.worksheet(worksheet_name)
        _ensure_header(worksheet)
    except gspread.WorksheetNotFound:
        worksheet = spreadsheet.add_worksheet(title=worksheet_name, rows=1000, cols=10)
        worksheet.append_row(DEFAULT_HEADER_ROW)

    return worksheet


def _ensure_header(worksheet):
    """If the sheet already existed (e.g. from an older version of this
    code before a column was added or removed), its header row can go
    stale - the header is normally only written once, when the tab is
    first created. This self-heals it: if row 1 doesn't match the
    current expected header, overwrite it in place. Best-effort - a
    failure here shouldn't block syncing the actual attendance row."""
    try:
        current_header = worksheet.row_values(1)
        if current_header != DEFAULT_HEADER_ROW:
            worksheet.update("A1", [DEFAULT_HEADER_ROW])
    except Exception:  # noqa: BLE001
        pass


def sync_attendance_row(
    student_name, roll_number, date, time_str,
    subject_name, faculty_name, lecture_time, status,
):
    """Best-effort push of one attendance record to Google Sheets.

    Takes only human-readable values - never internal database IDs
    (student_id, subject_id, faculty_id). The attendance sheet is a
    user-facing artifact and must never leak internal identifiers.

    lecture_time is the manually-entered scheduled session time (e.g.
    "10:00 AM - 11:00 AM"), separate from time_str which is when
    attendance was actually marked.

    Returns True on success, False on any failure whatsoever (network,
    auth, quota, missing configuration). Deliberately swallows all
    exceptions - this function must never raise, since callers invoke it
    immediately after a successful database write and a raised exception
    here would incorrectly surface as if attendance marking itself
    failed.
    """
    if not is_configured():
        return False

    try:
        worksheet = _get_worksheet()
        worksheet.append_row([
            student_name,
            roll_number,
            date,
            time_str,
            subject_name or "General Attendance",
            faculty_name or "",
            lecture_time or "",
            status,
        ])
        return True
    except Exception:  # noqa: BLE001
        return False
