from pathlib import Path
import importlib
from datetime import date

import pandas as pd
import streamlit as st

from utils.database import (
    initialize_schema,
    total_students,
    total_faculty,
    total_subjects,
    get_all_faculty,
    get_all_subjects_with_faculty,
    get_attendance_by_date,
)

from utils.seed_data import seed_database

from views.dashboard import dashboard_page
from views.register_student import register_student_page
from views.students import students_page
import views.mark_attendance as mark_attendance_module


# =========================================================
# PAGE CONFIG
# =========================================================

st.set_page_config(
    page_title="SASCMA • AI Attendance",
    page_icon="S",
    layout="wide",
)


# =========================================================
# CSS
# =========================================================

def load_css():

    css_file = (
        Path(__file__).parent
        / "assets"
        / "css"
        / "style.css"
    )

    if css_file.exists():

        with open(
            css_file,
            "r",
            encoding="utf-8",
        ) as f:

            st.markdown(
                f"<style>{f.read()}</style>",
                unsafe_allow_html=True,
            )


# =========================================================
# DATABASE
# =========================================================

@st.cache_resource
def initialize_database():

    initialize_schema()
    seed_database()

    return True


def run_startup_sequence():

    try:

        initialize_database()

    except Exception as exc:

        st.error(
            "Failed to initialize the database. "
            "The app cannot continue until this is resolved.\n\n"
            f"Details: {exc}"
        )

        st.stop()


# =========================================================
# AUTHENTICATION
# =========================================================

def _get_auth_config():

    if "auth" not in st.secrets:
        return None

    auth = st.secrets["auth"]

    return {
        "username": str(
            auth.get("username", "")
        ).strip(),

        "email": str(
            auth.get("email", "")
        ).strip().lower(),

        "password": str(
            auth.get("password", "")
        ),
    }


def check_authentication():

    # -----------------------------------------------------
    # Already authenticated
    # -----------------------------------------------------

    if st.session_state.get("authenticated"):
        return True

    # -----------------------------------------------------
    # Read authentication configuration
    # -----------------------------------------------------

    auth = _get_auth_config()

    if (
        not auth
        or not auth["password"]
        or not (
            auth["username"]
            or auth["email"]
        )
    ):

        st.error(
            "Login is not configured. "
            "Add username, email and password under "
            "[auth] in .streamlit/secrets.toml."
        )

        st.stop()

    # -----------------------------------------------------
    # College logo
    # -----------------------------------------------------

    logo_path = (
        Path(__file__).parent
        / "assets"
        / "sascma_brand.png"
    )

    # -----------------------------------------------------
    # Login page
    # -----------------------------------------------------

    st.markdown(
        '<div class="login-page">',
        unsafe_allow_html=True,
    )

    _, center, _ = st.columns(
        [1.1, 1.25, 1.1]
    )

    with center:

        # -------------------------------------------------
        # COLLEGE BRAND
        # -------------------------------------------------

        if logo_path.exists():

            st.image(
                str(logo_path),
                use_container_width=True,
            )

        # -------------------------------------------------
        # LOGIN HEADING
        #
        # IMPORTANT:
        # Do NOT change this to an indented triple-quoted
        # HTML block. The HTML is intentionally kept as
        # concatenated strings so Markdown cannot interpret
        # it as a code block.
        # -------------------------------------------------

        st.markdown(
            '<div class="login-heading">'
            '<div class="login-kicker">ACADEMIC ATTENDANCE PORTAL</div>'
            '<h1>SASCMA AI Attendance System</h1>'
            '<p>Sign in to continue to the attendance management portal.</p>'
            '</div>',
            unsafe_allow_html=True,
        )

        # -------------------------------------------------
        # LOGIN FORM
        # -------------------------------------------------

        with st.form(
            "sascma_login_form",
            clear_on_submit=False,
        ):

            login_id = st.text_input(
                "Username or Email",
                placeholder="Enter your username or email",
                key="login_id",
            )

            password = st.text_input(
                "Password",
                type="password",
                placeholder="Enter your password",
                key="login_password",
            )

            submitted = st.form_submit_button(
                "LOGIN",
                use_container_width=True,
                type="primary",
            )

        # -------------------------------------------------
        # LOGIN VALIDATION
        # -------------------------------------------------

        if submitted:

            entered_id = login_id.strip()

            id_ok = (
                entered_id == auth["username"]
                or entered_id.lower()
                == auth["email"]
            )

            password_ok = (
                password == auth["password"]
            )

            if id_ok and password_ok:

                st.session_state.authenticated = True

                st.rerun()

            else:

                st.error(
                    "Incorrect username/email or password."
                )

        # -------------------------------------------------
        # LOGIN FOOTER
        # -------------------------------------------------

        st.markdown(
            '<div class="login-footer">'
            'SASCMA College • AI Attendance System'
            '</div>',
            unsafe_allow_html=True,
        )

    # -----------------------------------------------------
    # Close login page
    # -----------------------------------------------------

    st.markdown(
        "</div>",
        unsafe_allow_html=True,
    )

    return False


# =========================================================
# LOGOUT
# =========================================================

def render_logout():

    if st.button(
        "Log Out",
        key="logout_button",
    ):

        st.session_state.authenticated = False

        st.session_state.selected_page = (
            "Dashboard"
        )

        st.rerun()


# =========================================================
# FACULTY PAGE
# =========================================================

def faculty_page():

    st.markdown(
        '<div class="page-heading">'
        '<div class="page-kicker">ACADEMIC STAFF</div>'
        '<h1>Faculty</h1>'
        '<p>Faculty records currently available '
        'in the attendance system.</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    rows = get_all_faculty()

    data = [
        {
            "Faculty ID": r[0],
            "Faculty Name": r[1],
            "Email": r[2] or "—",
            "Department": r[3] or "—",
        }
        for r in rows
    ]

    st.dataframe(
        pd.DataFrame(data),
        use_container_width=True,
        hide_index=True,
    )


# =========================================================
# SUBJECTS PAGE
# =========================================================

def subjects_page():

    st.markdown(
        '<div class="page-heading">'
        '<div class="page-kicker">ACADEMIC CATALOGUE</div>'
        '<h1>Subjects</h1>'
        '<p>Subjects, semester and section information '
        'used for attendance.</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    rows = get_all_subjects_with_faculty()

    data = []

    for r in rows:

        faculty = ", ".join(
            item[1]
            for item in r.get(
                "faculty_list",
                [],
            )
        ) or "—"

        data.append(
            {
                "Subject ID": r["subject_id"],
                "Subject": r["subject_name"],
                "Semester": r["semester"],
                "Section": r["section"] or "—",
                "Department": r["department"] or "—",
                "Faculty": faculty,
            }
        )

    st.dataframe(
        pd.DataFrame(data),
        use_container_width=True,
        hide_index=True,
    )


# =========================================================
# REPORTS PAGE
# =========================================================

def reports_page():

    st.markdown(
        '<div class="page-heading">'
        '<div class="page-kicker">ATTENDANCE RECORDS</div>'
        '<h1>Reports</h1>'
        '<p>Review attendance records by date '
        'and export the visible report if required.</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    left, right = st.columns(
        [1, 3]
    )

    with left:

        selected_date = st.date_input(
            "Attendance date",
            value=date.today(),
        )

        st.markdown(
            '<div class="report-note">'
            'Select a date to load the recorded '
            'attendance for that day.'
            '</div>',
            unsafe_allow_html=True,
        )

    rows = get_attendance_by_date(
        selected_date.isoformat()
    )

    data = []

    for r in rows:

        data.append(
            {
                "Student": r[2] or "—",
                "Roll No.": r[3] or "—",
                "Date": r[4] or "—",
                "Time": r[5] or "—",
                "Subject": r[7] or "—",
                "Faculty": r[9] or "—",
                "Lecture": r[10] or "—",
                "Status": r[12] or "—",
            }
        )

    with right:

        st.markdown(
            f'<div class="report-summary">'
            f'<strong>{len(data)}</strong> '
            f'attendance records found'
            f'</div>',
            unsafe_allow_html=True,
        )

        if data:

            df = pd.DataFrame(data)

            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True,
            )

            st.download_button(
                "Download CSV",
                data=df.to_csv(
                    index=False
                ).encode("utf-8"),
                file_name=(
                    f"attendance_"
                    f"{selected_date.isoformat()}.csv"
                ),
                mime="text/csv",
            )

        else:

            st.info(
                "No attendance records found "
                "for the selected date."
            )


# =========================================================
# PAGE ROUTES
# =========================================================

def get_pages():

    module = importlib.reload(
        __import__(
            "views.mark_attendance",
            fromlist=[
                "mark_attendance_page"
            ],
        )
    )

    return {

        "Dashboard":
            dashboard_page,

        "Register Student":
            register_student_page,

        "Students":
            students_page,

        "Faculty":
            faculty_page,

        "Subjects":
            subjects_page,

        "Mark Attendance":
            module.mark_attendance_page,

        "Reports":
            reports_page,
    }


# =========================================================
# TOP NAVIGATION
# =========================================================

def render_top_navigation():

    pages = get_pages()

    logo_path = (
        Path(__file__).parent
        / "assets"
        / "sascma_brand.png"
    )

    # -----------------------------------------------------
    # INSTITUTION STRIP
    # -----------------------------------------------------

    st.markdown(
        '<div class="institution-strip">'
        '<span>'
        '⌖ &nbsp; DUMAS ROAD, VESU, SURAT - 395007'
        '</span>'
        '<span>'
        '◇ &nbsp; AFFILIATED TO VEER NARMAD SOUTH GUJARAT UNIVERSITY'
        '</span>'
        '<span>'
        '☎ &nbsp; 88666 61565'
        '</span>'
        '<span>'
        '✉ &nbsp; INFO@SASCMA.AC.IN'
        '</span>'
        '<span class="strip-spacer"></span>'
        '<span>'
        'AI ATTENDANCE SYSTEM'
        '</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    # -----------------------------------------------------
    # BRAND + ADMIN ROW
    # -----------------------------------------------------

    brand_col, admin_col = st.columns(
        [8.5, 1.5],
        gap="small",
    )

    # -----------------------------------------------------
    # BRAND
    # -----------------------------------------------------

    with brand_col:

        if logo_path.exists():

            st.image(
                str(logo_path),
                width=305,
            )

    # -----------------------------------------------------
    # ADMIN
    # -----------------------------------------------------

    with admin_col:

        st.markdown(
            '<div class="admin-label">ADMIN</div>',
            unsafe_allow_html=True,
        )

        render_logout()

    # -----------------------------------------------------
    # NAVIGATION
    # -----------------------------------------------------

    current = st.session_state.get(
        "selected_page",
        "Dashboard",
    )

    nav_cols = st.columns(
        7,
        gap="small",
    )

    for col, name in zip(
        nav_cols,
        pages.keys(),
    ):

        with col:

            active = (
                name == current
            )

            if st.button(
                name,
                key=f"nav_{name}",
                use_container_width=True,
                type=(
                    "primary"
                    if active
                    else "secondary"
                ),
            ):

                st.session_state[
                    "selected_page"
                ] = name

                st.rerun()

    # -----------------------------------------------------
    # NAVIGATION DIVIDER
    # -----------------------------------------------------

    st.markdown(
        '<div class="nav-divider"></div>',
        unsafe_allow_html=True,
    )

    return (
        st.session_state.get(
            "selected_page",
            "Dashboard",
        ),
        pages,
    )


# =========================================================
# MAIN
# =========================================================

def main():

    # Load CSS
    load_css()

    # Authentication
    if not check_authentication():
        st.stop()

    # Database
    run_startup_sequence()

    # Navigation
    selected_page, pages = (
        render_top_navigation()
    )

    # Selected page
    pages[selected_page]()


# =========================================================
# START APPLICATION
# =========================================================

if __name__ == "__main__":
    main()
    