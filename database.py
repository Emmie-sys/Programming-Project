# attendance-system/database.py
import sqlite3
from datetime import datetime

DB_FILE = 'attendance.db'

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db_connection() as conn:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                user_handle TEXT NOT NULL,
                credential_id TEXT,
                public_key TEXT,
                sign_count INTEGER DEFAULT 0
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course TEXT NOT NULL,
                date TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT,
                is_active BOOLEAN NOT NULL DEFAULT 0
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                session_id INTEGER NOT NULL,
                timestamp TEXT NOT NULL,
                status TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(id),
                FOREIGN KEY (student_id) REFERENCES students(student_id)
            )
        """)
        conn.commit()

def add_student(student_id, name, user_handle, credential_id, public_key, sign_count):
    with get_db_connection() as conn:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO students (student_id, name, user_handle, credential_id, public_key, sign_count)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (student_id, name, user_handle, credential_id, public_key, sign_count))
        conn.commit()

def get_student_by_credential_id(credential_id):
    with get_db_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM students WHERE credential_id = ?", (credential_id,))
        return cur.fetchone()

def get_student_by_student_id(student_id):
    with get_db_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM students WHERE student_id = ?", (student_id,))
        return cur.fetchone()

def update_sign_count(credential_id, new_sign_count):
    with get_db_connection() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE students SET sign_count = ? WHERE credential_id = ?", (new_sign_count, credential_id))
        conn.commit()

def get_active_session():
    with get_db_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM sessions WHERE is_active = 1 LIMIT 1")
        return cur.fetchone()

def start_session(course):
    now = datetime.now()
    date = now.strftime("%Y-%m-%d")
    start_time = now.strftime("%H:%M:%S")
    with get_db_connection() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE sessions SET is_active = 0 WHERE is_active = 1")
        cur.execute("""
            INSERT INTO sessions (course, date, start_time, is_active)
            VALUES (?, ?, ?, 1)
        """, (course, date, start_time))
        conn.commit()
        return cur.lastrowid

def end_session():
    now = datetime.now()
    end_time = now.strftime("%H:%M:%S")
    with get_db_connection() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE sessions SET is_active = 0, end_time = ? WHERE is_active = 1", (end_time,))
        conn.commit()

def add_attendance(student_id, session_id, timestamp, status='present'):
    with get_db_connection() as conn:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO attendance (student_id, session_id, timestamp, status)
            VALUES (?, ?, ?, ?)
        """, (student_id, session_id, timestamp, status))
        conn.commit()

def get_attendance_for_session(session_id):
    with get_db_connection() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT s.name, a.student_id, a.timestamp
            FROM attendance a
            JOIN students s ON a.student_id = s.student_id
            WHERE a.session_id = ?
        """, (session_id,))
        return cur.fetchall()