# database.py
import sqlite3
from datetime import datetime
import json
import os

DB_PATH = "lumora.db"

def get_conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def init_db():
    conn = get_conn()
    c = conn.cursor()

    # users: name unique, role ('student'|'teacher'), password hash, token for simple auth
    c.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE,
        role TEXT,
        password TEXT,
        token TEXT
    )
    """)

    # survey_results: mi_scores as json string, dominant_mi
    c.execute("""
    CREATE TABLE IF NOT EXISTS survey_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        mi_scores TEXT,
        dominant_mi TEXT,
        created_at TEXT
    )
    """)

    # personal lessons
    c.execute("""
    CREATE TABLE IF NOT EXISTS lessons (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        topic TEXT,
        subject TEXT,
        mi_type TEXT,
        content TEXT,
        created_at TEXT
    )
    """)

    # classes and members
    c.execute("""
    CREATE TABLE IF NOT EXISTS classes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        teacher_id INTEGER,
        name TEXT,
        code TEXT UNIQUE,
        created_at TEXT
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS class_members (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        class_id INTEGER,
        student_id INTEGER,
        joined_at TEXT
    )
    """)

    # lessons assigned per student for classes
    c.execute("""
    CREATE TABLE IF NOT EXISTS class_lessons (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        class_id INTEGER,
        student_id INTEGER,
        topic TEXT,
        subject TEXT,
        mi_type TEXT,
        content TEXT,
        created_at TEXT
    )
    """)

    conn.commit()
    conn.close()

# small helpers
def create_user(name, role, password_hashed, token):
    conn = get_conn(); c = conn.cursor()
    try:
        c.execute("INSERT INTO users (name, role, password, token) VALUES (?,?,?,?)", (name, role, password_hashed, token))
        conn.commit()
        uid = c.lastrowid
    except Exception:
        uid = None
    conn.close()
    return uid

def get_user_by_name(name):
    conn = get_conn(); c = conn.cursor()
    c.execute("SELECT id, name, role, password, token FROM users WHERE name=?", (name,))
    r = c.fetchone(); conn.close()
    return r

def get_user_by_token(token):
    conn = get_conn(); c = conn.cursor()
    c.execute("SELECT id, name, role FROM users WHERE token=?", (token,))
    r = c.fetchone(); conn.close()
    return r

def update_user_token(user_id, token):
    conn = get_conn(); c = conn.cursor()
    c.execute("UPDATE users SET token=? WHERE id=?", (token, user_id))
    conn.commit(); conn.close()

def save_survey(user_id, mi_scores: dict, dominant_mi: str):
    conn = get_conn(); c = conn.cursor()
    now = datetime.now().isoformat()
    c.execute("INSERT INTO survey_results (user_id, mi_scores, dominant_mi, created_at) VALUES (?,?,?,?)",
              (user_id, json.dumps(mi_scores), dominant_mi, now))
    conn.commit(); conn.close()

def save_lesson(user_id, topic, subject, mi_type, content):
    conn = get_conn(); c = conn.cursor()
    now = datetime.now().isoformat()
    c.execute("INSERT INTO lessons (user_id, topic, subject, mi_type, content, created_at) VALUES (?,?,?,?,?,?)",
              (user_id, topic, subject, mi_type, content, now))
    lid = c.lastrowid; conn.commit(); conn.close()
    return lid

def get_lessons_by_user(user_id):
    conn = get_conn(); c = conn.cursor()
    c.execute("SELECT id, topic, subject, mi_type, content, created_at FROM lessons WHERE user_id=? ORDER BY id DESC", (user_id,))
    rows = c.fetchall(); conn.close()
    return rows

def create_class(teacher_id, name, code):
    conn = get_conn(); c = conn.cursor()
    now = datetime.now().isoformat()
    c.execute("INSERT INTO classes (teacher_id, name, code, created_at) VALUES (?,?,?,?)",
              (teacher_id, name, code, now))
    conn.commit(); conn.close()

def get_teacher_classes(teacher_id):
    conn = get_conn(); c = conn.cursor()
    c.execute("SELECT id, name, code FROM classes WHERE teacher_id=?", (teacher_id,))
    rows = c.fetchall(); conn.close()
    return rows

def find_class_by_code(code):
    conn = get_conn(); c = conn.cursor()
    c.execute("SELECT id, name, teacher_id FROM classes WHERE code=?", (code,))
    r = c.fetchone(); conn.close()
    return r

def add_student_to_class(class_id, student_id):
    conn = get_conn(); c = conn.cursor()
    # check existing
    c.execute("SELECT id FROM class_members WHERE class_id=? AND student_id=?", (class_id, student_id))
    if c.fetchone():
        conn.close(); return False
    now = datetime.now().isoformat()
    c.execute("INSERT INTO class_members (class_id, student_id, joined_at) VALUES (?,?,?)", (class_id, student_id, now))
    conn.commit(); conn.close(); return True

def get_students_in_class(class_id):
    conn = get_conn(); c = conn.cursor()
    c.execute("""
        SELECT u.id, u.name FROM users u
        JOIN class_members m ON u.id = m.student_id
        WHERE m.class_id = ?
    """, (class_id,))
    rows = c.fetchall(); conn.close()
    return rows

def save_class_lesson(class_id, student_id, topic, subject, mi_type, content):
    conn = get_conn(); c = conn.cursor()
    now = datetime.now().isoformat()
    c.execute("INSERT INTO class_lessons (class_id, student_id, topic, subject, mi_type, content, created_at) VALUES (?,?,?,?,?,?,?)",
              (class_id, student_id, topic, subject, mi_type, content, now))
    conn.commit(); conn.close()

def get_class_lessons_for_student(student_id, class_id):
    conn = get_conn(); c = conn.cursor()
    c.execute("SELECT id, topic, subject, mi_type, content, created_at FROM class_lessons WHERE student_id=? AND class_id=? ORDER BY id DESC", (student_id, class_id))
    rows = c.fetchall(); conn.close()
    return rows
