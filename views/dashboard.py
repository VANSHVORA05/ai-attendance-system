"""SASCMA AI Attendance System - Dashboard."""
from datetime import datetime
import pandas as pd
import streamlit as st
from utils.database import (
    total_students, total_faculty, total_subjects, total_today_attendance,
    get_today_subject_attendance, get_today_unique_students, get_recent_attendance,
)

def _render_header():
    st.markdown("""
    <div class="erp-header"><div>
      <div class="erp-title">Dashboard</div>
      <div class="erp-subtitle">SASCMA academic attendance overview</div>
    </div></div>
    """, unsafe_allow_html=True)

def _render_top_statistics():
    students, faculty, subjects = total_students(), total_faculty(), total_subjects()
    records, unique_today = total_today_attendance(), get_today_unique_students()
    rate = (unique_today / students * 100) if students else 0
    cards = [
        ("Students", students, "Registered students"),
        ("Faculty", faculty, "Active faculty records"),
        ("Subjects", subjects, "Available subjects"),
        ("Today's attendance", f"{rate:.1f}%", f"{records} records today"),
    ]
    cols = st.columns(4)
    for col, (label, value, note) in zip(cols, cards):
        with col:
            st.markdown(
                f'<div class="kpi-card"><div class="kpi-label">{label}</div>'
                f'<div class="kpi-value">{value}</div><div class="kpi-note">{note}</div></div>',
                unsafe_allow_html=True)

def _render_today_snapshot():
    unique_students = get_today_unique_students()
    total_count = total_students()
    total_records = total_today_attendance()
    rate = (unique_students / total_count * 100) if total_count else 0
    not_marked = max(total_count - unique_students, 0)
    st.markdown("### Today's attendance")
    left, right = st.columns([1.55, 1])
    with left:
        st.markdown(
            f'<div class="attendance-card">'
            f'<div class="section-kicker">LIVE SNAPSHOT</div>'
            f'<div class="attendance-number">{unique_students} <span>/ {total_count}</span></div>'
            f'<div class="attendance-label">students marked present today</div>'
            f'<div class="attendance-track"><div style="width:{min(rate,100):.1f}%"></div></div>'
            f'<div class="attendance-meta"><span>{rate:.1f}% attendance</span>'
            f'<span>{not_marked} not yet marked</span></div></div>',
            unsafe_allow_html=True)
    with right:
        st.markdown(
            f'<div class="status-card"><div class="section-kicker">SYSTEM STATUS</div>'
            f'<div class="status-row"><span>Database</span><strong><span class="status-dot"></span>Connected</strong></div>'
            f'<div class="status-row"><span>Attendance records</span><strong>{total_records}</strong></div>'
            f'<div class="status-row"><span>System</span><strong><span class="status-dot"></span>Online</strong></div></div>',
            unsafe_allow_html=True)

def _render_today_subjects():
    st.markdown("### Today's subject activity")
    rows = get_today_subject_attendance()
    if not rows:
        st.info("No subject attendance has been recorded today.")
        return
    data = []
    for row in rows:
        subject = row[1] if len(row) > 1 and row[1] else "General Attendance"
        present = row[2] if len(row) > 2 else 0
        data.append({"Subject": subject, "Present": present})
    st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)

def _render_recent_activity():
    st.markdown("### Recent attendance")
    rows = get_recent_attendance(limit=8)
    if not rows:
        st.info("No attendance activity available yet.")
        return
    for row in rows:
        student_name, roll_number, attendance_date, attendance_time, subject_name, faculty_name, status = row
        subject_display = subject_name or "General Attendance"
        status_display = status or "Recorded"
        status_class = "activity-present" if status_display == "Present" else "activity-other"
        st.markdown(
            f'<div class="activity-row"><div class="activity-main">'
            f'<div class="activity-name">{student_name}</div>'
            f'<div class="activity-sub">{roll_number} &nbsp;•&nbsp; {subject_display}</div></div>'
            f'<div class="activity-time">{attendance_date}<br><span>{attendance_time}</span></div>'
            f'<div class="activity-status {status_class}">{status_display}</div></div>',
            unsafe_allow_html=True)

def _render_quick_actions():
    st.markdown("### Quick actions")
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("＋ Register student", use_container_width=True):
            st.session_state["selected_page"] = "Register Student"; st.rerun()
    with col2:
        if st.button("✓ Mark attendance", use_container_width=True):
            st.session_state["selected_page"] = "Mark Attendance"; st.rerun()
    with col3:
        if st.button("≡ View students", use_container_width=True):
            st.session_state["selected_page"] = "Students"; st.rerun()

def dashboard_page():
    _render_header(); st.markdown(""); _render_top_statistics(); st.markdown("")
    _render_today_snapshot(); st.markdown("")
    left, right = st.columns([1.55, 1])
    with left: _render_today_subjects()
    with right: _render_quick_actions()
    st.markdown(""); _render_recent_activity(); st.markdown("")
    st.caption(f"SASCMA • AI Attendance • {datetime.now().strftime('%d %B %Y')}")
