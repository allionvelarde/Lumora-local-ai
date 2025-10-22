# main.py
import os, io, hashlib, secrets, traceback
from fastapi import FastAPI, Request, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional
from database import init_db, get_conn, create_user, get_user_by_name, get_user_by_token, update_user_token, save_survey, save_lesson, get_lessons_by_user, create_class, get_teacher_classes, find_class_by_code, add_student_to_class, get_students_in_class, save_class_lesson, get_class_lessons_for_student
from ai_logic import generate_tailored_lesson

# optional file libs
_pdf_available = True
_docx_available = True
try:
    from PyPDF2 import PdfReader
except Exception:
    _pdf_available = False
try:
    from docx import Document
except Exception:
    _docx_available = False

app = FastAPI(title="Lumora Backend")

# CORS - allow all for local dev
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Init DB
init_db()

# -------------------
# Helpers
# -------------------
def hash_pw(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()

def generate_token() -> str:
    return secrets.token_hex(16)

def extract_text_from_pdf_bytes(bytes_data: bytes) -> str:
    if not _pdf_available:
        raise RuntimeError("PyPDF2 not installed.")
    reader = PdfReader(io.BytesIO(bytes_data))
    pages = []
    for p in reader.pages:
        try:
            pages.append(p.extract_text() or "")
        except Exception:
            pages.append("")
    return "\n".join(pages)

def extract_text_from_docx_bytes(bytes_data: bytes) -> str:
    if not _docx_available:
        raise RuntimeError("python-docx not installed.")
    doc = Document(io.BytesIO(bytes_data))
    return "\n".join([p.text for p in doc.paragraphs])

def require_auth_token(token: str):
    if not token:
        raise HTTPException(status_code=401, detail="Missing token")
    u = get_user_by_token(token)
    if not u:
        raise HTTPException(status_code=401, detail="Invalid token")
    return {"id": u[0], "name": u[1], "role": u[2]}

# -------------------
# Routes
# -------------------
@app.get("/")
def root():
    return {"message": "Lumora backend running successfully!"}

@app.get("/ping")
def ping():
    return {"status": "alive"}

# Signup
@app.post("/signup")
async def signup(name: str = Form(...), role: str = Form(...), password: str = Form(...)):
    name = name.strip()
    role = role.strip().lower()
    if role not in ("student", "teacher"):
        raise HTTPException(status_code=400, detail="role must be 'student' or 'teacher'")
    if not name or not password:
        raise HTTPException(status_code=400, detail="name and password required")
    # check exists
    existing = get_user_by_name(name)
    if existing:
        raise HTTPException(status_code=400, detail="User already exists")
    hashed = hash_pw(password)
    token = generate_token()
    uid = create_user(name, role, hashed, token)
    if not uid:
        raise HTTPException(status_code=500, detail="Could not create user")
    return {"message": "account created", "token": token, "user_id": uid, "role": role}

# Login
@app.post("/login")
async def login(name: str = Form(...), password: str = Form(...)):
    row = get_user_by_name(name)
    if not row:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    uid, uname, role, pw_hash, token_existing = row
    if hash_pw(password) != pw_hash:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    # generate new token
    token = generate_token()
    update_user_token(uid, token)
    return {"message": "login ok", "token": token, "user_id": uid, "role": role}

# Survey save (student)
@app.post("/survey")
async def submit_survey(token: str = Form(...), mi_scores: str = Form(...)):
    user = require_auth_token(token)
    # mi_scores expected as JSON string mapping {mi:score}
    try:
        import json
        scores = json.loads(mi_scores)
        # compute dominant
        dominant = max(scores, key=scores.get)
    except Exception:
        raise HTTPException(status_code=400, detail="mi_scores must be JSON string")
    save_survey(user["id"], scores, dominant)
    return {"message": "survey saved", "dominant": dominant}

# generate (personal) - student or teacher (for quick use)
@app.post("/generate")
async def generate_endpoint(token: str = Form(...), mi_type: str = Form("General"), topic: str = Form(""), file: UploadFile = File(None)):
    user = require_auth_token(token)
    text_content = ""
    if file:
        b = await file.read()
        try:
            if file.filename.lower().endswith(".pdf"):
                text_content = extract_text_from_pdf_bytes(b)
            elif file.filename.lower().endswith(".docx"):
                text_content = extract_text_from_docx_bytes(b)
            else:
                try:
                    text_content = b.decode("utf-8", errors="ignore")
                except:
                    text_content = ""
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"File processing error: {e}")
    source = text_content or topic or ""
    if not source:
        raise HTTPException(status_code=400, detail="Provide topic or upload file")
    try:
        tailored = generate_tailored_lesson(source, mi_type)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI error: {e}")
    # save to user's lessons
    save_lesson(user["id"], topic or "Generated", "", mi_type, tailored)
    return {"tailored_lesson": tailored}

# teacher: create class
@app.post("/create_class")
async def create_class_route(token: str = Form(...), class_name: str = Form(...)):
    user = require_auth_token(token)
    if user["role"] != "teacher":
        raise HTTPException(status_code=403, detail="Only teachers can create classes")
    # generate 6-char code
    code = secrets.token_hex(3).upper()
    create_class(user["id"], class_name, code)
    return {"message": "class created", "code": code}

# student: join class
@app.post("/join_class")
async def join_class_route(token: str = Form(...), code: str = Form(...)):
    user = require_auth_token(token)
    if user["role"] != "student":
        raise HTTPException(status_code=403, detail="Only students can join classes")
    class_row = find_class_by_code(code)
    if not class_row:
        raise HTTPException(status_code=404, detail="Invalid code")
    class_id = class_row[0]
    ok = add_student_to_class(class_id, user["id"])
    if not ok:
        return {"message": "already member"}
    return {"message": "joined"}

# teacher: assign uploaded PDF/DOCX to all students in class (will tailor per student's latest dominant MI if any)
@app.post("/assign_class_lesson")
async def assign_class_lesson_route(token: str = Form(...), class_id: int = Form(...), topic: str = Form(""), subject: str = Form(""), file: UploadFile = File(...)):
    user = require_auth_token(token)
    if user["role"] != "teacher":
        raise HTTPException(status_code=403, detail="Only teachers can assign lessons")
    # check teacher owns class
    teacher_classes = get_teacher_classes(user["id"])
    teacher_class_ids = [c[0] for c in teacher_classes]
    if class_id not in teacher_class_ids:
        raise HTTPException(status_code=403, detail="You do not own that class")
    # extract file text
    b = await file.read()
    try:
        if file.filename.lower().endswith(".pdf"):
            text = extract_text_from_pdf_bytes(b)
        elif file.filename.lower().endswith(".docx"):
            text = extract_text_from_docx_bytes(b)
        else:
            try:
                text = b.decode("utf-8", errors="ignore")
            except:
                text = ""
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"File extraction failed: {e}")
    if not text.strip():
        raise HTTPException(status_code=400, detail="No extractable text in the file")
    # get students
    students = get_students_in_class(class_id)
    if not students:
        return {"message": "no students to assign"}
    # For each student, determine their latest MI (quick approach: use survey_results table)
    conn = get_conn(); c = conn.cursor()
    for sid, sname in students:
        c.execute("SELECT dominant_mi FROM survey_results WHERE user_id=? ORDER BY id DESC LIMIT 1", (sid,))
        row = c.fetchone()
        dominant = row[0] if row else "General"
        tailored = generate_tailored_lesson(text, dominant)
        save_class_lesson(class_id, sid, topic or "Assigned", subject or "", dominant, tailored)
    conn.close()
    return {"message": "assigned to students", "count": len(students)}

# student: get class lessons
@app.get("/my_class_lessons")
async def my_class_lessons(token: str, class_id: int):
    user = require_auth_token(token)
    if user["role"] != "student":
        raise HTTPException(status_code=403, detail="Only students")
    lessons = get_class_lessons_for_student(user["id"], class_id)
    out = []
    for lid, topic, subject, mi_type, content, created in lessons:
        out.append({"topic": topic, "subject": subject, "mi_type": mi_type, "content": content, "created": created})
    return {"lessons": out}

# user: get my lessons
@app.get("/my_lessons")
def my_lessons(token: str):
    user = require_auth_token(token)
    rows = get_lessons_by_user(user["id"])
    out = []
    for lid, topic, subject, mi_type, content, created in rows:
        out.append({"id": lid, "topic": topic, "subject": subject, "mi_type": mi_type, "content": content, "created": created})
    return {"lessons": out}

# teacher: get classes
@app.get("/my_classes")
def my_classes(token: str):
    user = require_auth_token(token)
    if user["role"] != "teacher":
        raise HTTPException(status_code=403, detail="Only teachers")
    rows = get_teacher_classes(user["id"])
    out = [{"id": r[0], "name": r[1], "code": r[2]} for r in rows]
    return {"classes": out}

# small test helper
@app.get("/tailor_test")
def tailor_test(text: str = "", mi: str = "General"):
    if not text.strip():
        text = "Sample: The water cycle involves evaporation, condensation and precipitation."
    return {"tailored": generate_tailored_lesson(text, mi)}
