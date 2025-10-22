// static/app.js - frontend logic to call your FastAPI backend
const base = "http://127.0.0.1:8000"; // backend

// helpers
function el(id){ return document.getElementById(id); }
function show(id){ el(id).classList.remove("hidden"); }
function hide(id){ el(id).classList.add("hidden"); }
function setText(id, txt){ el(id).innerText = txt; }

// initial wiring
document.addEventListener("DOMContentLoaded", ()=> {
  // landing buttons
  el("cta-login").onclick = ()=> openAuth("login");
  el("cta-signup").onclick = ()=> openAuth("signup");
  el("btn-login").onclick = ()=> openAuth("login");
  el("btn-signup").onclick = ()=> openAuth("signup");

  el("auth-back").onclick = ()=> { hide("auth"); show("landing"); }
  el("auth-submit").onclick = authSubmit;

  // dashboard actions
  el("btn-logout").onclick = logout;
  el("open-generate").onclick = openGenerateUI;
  el("open-classes").onclick = openMyClasses;
  el("open-survey").onclick = openSurveyUI;

  el("create-class-btn").onclick = createClassUI;
  el("assign-lesson-btn").onclick = assignLessonUI;
  el("teacher-classes-btn").onclick = teacherClassesUI;
});

// state
let STATE = { token: null, user_id: null, role: null, name: null };

// NAV helpers
function openAuth(mode){
  hide("landing"); show("auth");
  el("auth-action").value = mode;
  el("auth-title").innerText = (mode === "login") ? "Log in" : "Sign up";
  setText("auth-msg", "");
}

function authSubmit(){
  const action = el("auth-action").value;
  const role = el("auth-role").value;
  const name = el("auth-name").value.trim();
  const pw = el("auth-password").value;
  if(!name || !pw){ setText("auth-msg","Enter name and password."); return; }

  if(action === "signup"){
    // form data
    const fd = new FormData();
    fd.append("name", name);
    fd.append("role", role);
    fd.append("password", pw);
    fetch(base + "/signup", { method:"POST", body: fd })
      .then(r=>r.json()).then(handleAuthResponse).catch(e=>setText("auth-msg","Error: "+e));
  } else {
    const fd = new FormData();
    fd.append("name", name);
    fd.append("password", pw);
    fetch(base + "/login", { method:"POST", body: fd })
      .then(r=>r.json()).then(handleAuthResponse).catch(e=>setText("auth-msg","Error: "+e));
  }
}

function handleAuthResponse(resp){
  if(resp.detail || resp.error){ setText("auth-msg", JSON.stringify(resp)); return; }
  if(resp.token){
    STATE.token = resp.token; STATE.user_id = resp.user_id; STATE.role = resp.role; STATE.name = document.getElementById("auth-name").value.trim();
    // go to dashboard
    hide("auth"); show("dashboard");
    setText("profile-name", STATE.name);
    setText("profile-role", STATE.role);
    if(STATE.role === "student"){ show("student-actions"); hide("teacher-actions"); show("student-actions"); } 
    else { show("teacher-actions"); hide("student-actions"); }
    // clear UI area
    el("work-area").innerHTML = "<p class='muted'>Choose an action on the left.</p>";
  } else {
    setText("auth-msg", JSON.stringify(resp));
  }
}

function logout(){
  STATE = { token: null, user_id:null, role:null, name:null };
  hide("dashboard"); show("landing");
  el("auth-name").value = ""; el("auth-password").value = "";
}

/* ---------- Student UI ---------- */

function openGenerateUI(){
  el("work-area").innerHTML = `
    <h3>Generate Lesson</h3>
    <div class="row"><label>MI Type</label><input id="g_mi" placeholder="Musical / Visual-Spatial / etc." /></div>
    <div class="row"><label>Topic (optional)</label><input id="g_topic" placeholder="Photosynthesis" /></div>
    <div class="row"><label>Or upload PDF/DOCX</label><input id="g_file" type="file" /></div>
    <div class="row"><button id="g_submit" class="btn primary">Generate & Save</button></div>
    <pre id="g_output" class="muted"></pre>
  `;
  el("g_submit").onclick = async ()=>{
    const mi = el("g_mi").value.trim() || "General";
    const topic = el("g_topic").value.trim();
    const fileInput = el("g_file");
    const fd = new FormData();
    fd.append("token", STATE.token);
    fd.append("mi_type", mi);
    fd.append("topic", topic);
    if(fileInput.files.length > 0) fd.append("file", fileInput.files[0]);
    setText("g_output", "Generating...");
    const res = await fetch(base + "/generate", { method:"POST", body: fd });
    const j = await res.json();
    if(j.tailored_lesson || j.tailored_lesson === "") {
      setText("g_output", j.tailored_lesson || JSON.stringify(j));
    } else if (j.tailored_lesson === undefined && j.detail) {
      setText("g_output", JSON.stringify(j));
    } else if (j.tailored_lesson === undefined && j.error) {
      setText("g_output", JSON.stringify(j));
    } else if (j.tailored_lesson === undefined && j.tailored) {
      setText("g_output", j.tailored);
    } else {
      // fallback
      setText("g_output", JSON.stringify(j));
    }
  };
}

function openSurveyUI(){
  el("work-area").innerHTML = `
    <h3>MI Survey (quick)</h3>
    <p class="muted">This is a simplified survey: give each a score 1-5</p>
    <div class="row"><label>Musical (1-5)</label><input id="s_mus" type="number" min="1" max="5" value="3" /></div>
    <div class="row"><label>Visual (1-5)</label><input id="s_vis" type="number" min="1" max="5" value="3" /></div>
    <div class="row"><label>Logical (1-5)</label><input id="s_log" type="number" min="1" max="5" value="3" /></div>
    <div class="row"><button id="s_submit" class="btn primary">Submit Survey</button></div>
    <div id="s_msg" class="muted"></div>
  `;
  el("s_submit").onclick = async ()=>{
    const scores = {
      "Musical": parseInt(el("s_mus").value || 3),
      "Visual-Spatial": parseInt(el("s_vis").value || 3),
      "Logical-Mathematical": parseInt(el("s_log").value || 3)
    };
    const fd = new FormData();
    fd.append("token", STATE.token);
    fd.append("mi_scores", JSON.stringify(scores));
    const res = await fetch(base + "/survey", { method:"POST", body: fd });
    const j = await res.json();
    el("s_msg").innerText = j.dominant ? ("Dominant: "+ j.dominant) : JSON.stringify(j);
  };
}

async function openMyClasses(){
  el("work-area").innerHTML = `<h3>Join Class</h3>
    <div class="row"><label>Enter class code</label><input id="join_code" /></div>
    <div class="row"><button id="join_btn" class="btn primary">Join</button></div>
    <div id="join_msg" class="muted"></div>
    <hr/>
    <h3>Your Classes & Lessons</h3>
    <div id="list_classes" class="muted">Loading...</div>
  `;
  el("join_btn").onclick = async ()=>{
    const code = el("join_code").value.trim();
    const fd = new FormData(); fd.append("token", STATE.token); fd.append("code", code || "");
    const r = await fetch(base + "/join_class", { method:"POST", body: fd }); const j = await r.json();
    setText("join_msg", j.message || JSON.stringify(j));
    loadStudentClasses();
  };
  await loadStudentClasses();
}

async function loadStudentClasses(){
  // show classes from server by requesting /my_lessons? (we don't have get classes for student endpoint)
  // we'll read class lessons by asking user for class id - but for simplicity, show saved personal lessons:
  const r = await fetch(base + `/my_lessons?token=${STATE.token}`);
  const j = await r.json();
  if(j.lessons){
    let html = "";
    for(const l of j.lessons){
      html += `<div style="margin-bottom:12px;padding:8px;border-radius:8px;background:rgba(255,255,255,0.02)"><strong>${l.topic}</strong><div style="color:#cfe7ff;font-size:13px">${l.content}</div></div>`;
    }
    el("list_classes").innerHTML = html || "<div class='muted'>No personal lessons yet.</div>";
  } else {
    el("list_classes").innerText = JSON.stringify(j);
  }
}

/* ---------- Teacher UI ---------- */

function createClassUI(){
  el("work-area").innerHTML = `
    <h3>Create Class</h3>
    <div class="row"><label>Class name</label><input id="class_name" /></div>
    <div class="row"><button id="class_create_btn" class="btn primary">Create</button></div>
    <div id="class_msg" class="muted"></div>
  `;
  el("class_create_btn").onclick = async ()=>{
    const name = el("class_name").value.trim();
    const fd = new FormData(); fd.append("token", STATE.token); fd.append("class_name", name);
    const r = await fetch(base + "/create_class", { method:"POST", body: fd }); const j = await r.json();
    setText("class_msg", j.code ? ("Created. Code: "+j.code) : JSON.stringify(j));
  };
}

function assignLessonUI(){
  el("work-area").innerHTML = `
    <h3>Assign Lesson to Class</h3>
    <div class="row"><label>Class ID (from My Classes)</label><input id="assign_class_id" /></div>
    <div class="row"><label>Topic</label><input id="assign_topic" /></div>
    <div class="row"><label>Subject</label><input id="assign_subject" /></div>
    <div class="row"><label>Upload PDF / DOCX</label><input id="assign_file" type="file" /></div>
    <div class="row"><button id="assign_btn" class="btn primary">Assign</button></div>
    <div id="assign_msg" class="muted"></div>
  `;
  el("assign_btn").onclick = async ()=>{
    const cid = el("assign_class_id").value.trim();
    const topic = el("assign_topic").value.trim();
    const subject = el("assign_subject").value.trim();
    const fileInput = el("assign_file");
    if(!cid || !fileInput.files.length){ setText("assign_msg", "Provide class id and file."); return; }
    const fd = new FormData(); fd.append("token", STATE.token); fd.append("class_id", cid); fd.append("topic", topic); fd.append("subject", subject); fd.append("file", fileInput.files[0]);
    const r = await fetch(base + "/assign_class_lesson", { method:"POST", body: fd }); const j = await r.json(); setText("assign_msg", j.message || JSON.stringify(j));
  };
}

async function teacherClassesUI(){
  el("work-area").innerHTML = `<h3>My Classes</h3><div id="teacher_classes_list" class="muted">Loading...</div>`;
  const r = await fetch(base + `/my_classes?token=${STATE.token}`);
  const j = await r.json();
  if(j.classes){
    let html = "";
    for(const c of j.classes){
      html += `<div style="margin-bottom:10px;padding:8px;border-radius:8px;background:rgba(255,255,255,0.02)"><strong>${c.name}</strong><div>Code: ${c.code}</div><div>Id: ${c.id}</div></div>`;
    }
    el("teacher_classes_list").innerHTML = html;
  } else {
    el("teacher_classes_list").innerText = JSON.stringify(j);
  }
}
