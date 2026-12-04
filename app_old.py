from pathlib import Path
import importlib

import streamlit as st

from utils.database import initialize_schema
from utils.seed_data import seed_database

from views.dashboard import dashboard_page
from views.register_student import register_student_page
from views.students import students_page
import views.mark_attendance as mark_attendance_module

st.set_page_config(page_title="SASCMA • AI Attendance", page_icon="S", layout="wide")

def load_css():
    css_file = Path(__file__).parent / "assets" / "css" / "style.css"
    if css_file.exists():
        with open(css_file, "r", encoding="utf-8") as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

@st.cache_resource
def initialize_database():
    initialize_schema(); seed_database(); return True

def run_startup_sequence():
    try:
        initialize_database()
    except Exception as exc:
        st.error("Failed to initialize the database. The app cannot continue until this is resolved.\n\n" + f"Details: {exc}")
        st.stop()

def _get_auth_config():
    if "auth" not in st.secrets:
        return None
    auth = st.secrets["auth"]
    return {"username": str(auth.get("username", "")).strip(), "email": str(auth.get("email", "")).strip().lower(), "password": str(auth.get("password", ""))}

def check_authentication():
    if st.session_state.get("authenticated"):
        return True
    auth = _get_auth_config()
    if not auth or not auth["password"] or not (auth["username"] or auth["email"]):
        st.error("Login is not configured. Add username, email and password under [auth] in .streamlit/secrets.toml.")
        st.stop()
    logo_path = Path(__file__).parent / "assets" / "sascma_brand.png"
    st.markdown('<div class="login-page">', unsafe_allow_html=True)
    _, center, _ = st.columns([1, 1.05, 1])
    with center:
        if logo_path.exists(): st.image(str(logo_path), use_container_width=True)
        st.markdown('<div class="login-heading"><div class="login-kicker">ACADEMIC ATTENDANCE PORTAL</div><h1>SASCMA AI Attendance System</h1><p>Sign in to continue to the attendance management portal.</p></div>', unsafe_allow_html=True)
        with st.form("sascma_login_form", clear_on_submit=False):
            login_id = st.text_input("Username or Email", placeholder="Enter your username or email", key="login_id")
            password = st.text_input("Password", type="password", placeholder="Enter your password", key="login_password")
            submitted = st.form_submit_button("LOGIN", use_container_width=True, type="primary")
        if submitted:
            entered_id = login_id.strip(); id_ok = entered_id == auth["username"] or entered_id.lower() == auth["email"]; password_ok = password == auth["password"]
            if id_ok and password_ok:
                st.session_state.authenticated = True; st.rerun()
            else: st.error("Incorrect username/email or password.")
        st.markdown('<div class="login-footer">SASCMA College • AI Attendance System</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    return False

def render_logout():
    if st.button("Log Out", key="logout_button", use_container_width=True):
        st.session_state.authenticated = False; st.rerun()

def get_pages():
    module = importlib.reload(__import__("views.mark_attendance", fromlist=["mark_attendance_page"]))
    return {"Dashboard": dashboard_page, "Register Student": register_student_page, "Students": students_page, "Mark Attendance": module.mark_attendance_page}

def render_top_navigation():
    pages = get_pages()
    logo_path = Path(__file__).parent / "assets" / "sascma_brand.png"
    # Institutional information strip
    st.markdown('<div class="institution-strip"><span>⌖ &nbsp; DUMAS ROAD, VESU, SURAT - 395007</span><span>◇ &nbsp; AFFILIATED TO VEER NARMAD SOUTH GUJARAT UNIVERSITY</span><span>☎ &nbsp; 88666 61565</span><span>✉ &nbsp; INFO@SASCMA.AC.IN</span><span class="strip-spacer"></span><span>AI ATTENDANCE SYSTEM</span></div>', unsafe_allow_html=True)
    # Brand row
    brand_left, brand_right = st.columns([2.1, 5.9])
    with brand_left:
        if logo_path.exists(): st.image(str(logo_path), width=350)
    with brand_right:
        current = st.session_state.get("selected_page", "Dashboard")
        nav_cols = st.columns(4)
        for col, name in zip(nav_cols, pages.keys()):
            with col:
                active = name == current
                if st.button(name, key=f"nav_{name}", use_container_width=True, type="primary" if active else "secondary"):
                    st.session_state["selected_page"] = name; st.rerun()
        st.markdown('<div class="nav-note">SASCMA COLLEGE • AI ATTENDANCE</div>', unsafe_allow_html=True)
    # Utility row
    st.markdown('<div class="nav-divider"></div>', unsafe_allow_html=True)
    util_left, util_right = st.columns([7, 1])
    with util_right: render_logout()
    return st.session_state.get("selected_page", "Dashboard"), pages

def main():
    load_css()
    if not check_authentication(): st.stop()
    run_startup_sequence()
    selected_page, pages = render_top_navigation()
    pages[selected_page]()

if __name__ == "__main__": main()
