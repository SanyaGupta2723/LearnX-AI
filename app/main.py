import json
import os
import secrets
import sqlite3
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit
from fastapi import FastAPI, Depends, HTTPException, Request, Response, UploadFile, File
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from . import ai, documents
from .db import ROOT, UPLOADS, init, get_db
from .auth import hash_password, check_password, set_session, token_hash, current_user, instructor, student

@asynccontextmanager
async def lifespan(app):
    init()
    yield

app=FastAPI(title="LearnX AI",version="1.0.0",lifespan=lifespan)
app.mount("/static",StaticFiles(directory=ROOT/"app"/"static"),name="static")

@app.middleware("http")
async def security(request:Request,call_next):
    if request.method not in {"GET","HEAD","OPTIONS"} and request.url.path.startswith("/api/"):
        origin=request.headers.get("origin")
        if origin and urlsplit(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail":"Cross-origin request blocked."},status_code=403)
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["Referrer-Policy"]="same-origin"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"]="no-store"
    return response

def now(): return int(time.time())
def rows(db,sql,args=()): return [dict(r) for r in db.execute(sql,args).fetchall()]
def need(db,sql,args=(),message="Not found."):
    r=db.execute(sql,args).fetchone()
    if not r: raise HTTPException(404,message)
    return dict(r)
def owned(db,cid,user):
    return need(db,"SELECT * FROM courses WHERE id=? AND owner_id=?",(cid,user["id"]),"Course not found.")
def student_course(db,cid,user,enrolled=False):
    course=need(db,"SELECT * FROM courses WHERE id=? AND published=1",(cid,),"Published course not found.")
    if enrolled and not db.execute("SELECT 1 FROM enrollments WHERE user_id=? AND course_id=?",(user["id"],cid)).fetchone():
        raise HTTPException(403,"Enroll in this course first.")
    return course
def own_quiz(db,qid,user):
    return need(db,"SELECT q.* FROM quizzes q JOIN courses c ON c.id=q.course_id WHERE q.id=? AND c.owner_id=?",(qid,user["id"]),"Quiz not found.")
def draft(db,qid,user):
    quiz=own_quiz(db,qid,user)
    if quiz["published"]: raise HTTPException(409,"Published quizzes are immutable; create a new quiz.")
    return quiz
def material_list(db,cid):
    return rows(db,"SELECT id,filename,size FROM materials WHERE course_id=? ORDER BY id",(cid,))
def questions(db,qid):
    items=rows(db,"SELECT * FROM questions WHERE quiz_id=? ORDER BY id",(qid,))
    for q in items: q["options"]=json.loads(q["options"])
    return items
def insert_question(db,qid,q):
    return db.execute("INSERT INTO questions(quiz_id,question,options,correct_index,material_id,evidence) VALUES(?,?,?,?,?,?)",
            (qid,q.question,json.dumps(q.options),q.correct_index,q.material_id,q.evidence)).lastrowid
def sources(db,cid):
    return {r["id"]:r["text"] for r in rows(db,"SELECT id,text FROM materials WHERE course_id=?",(cid,))}
def ensure_grounded(db,cid,q):
    if not ai.verify_question(q,sources(db,cid)):
        raise HTTPException(422,"Evidence must be an exact source excerpt containing the correct answer. Suspicious instructions are not allowed.")

class Input(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
class Login(Input):
    email:str=Field(min_length=5,max_length=254)
    password:str=Field(min_length=8,max_length=128)
class Register(Login):
    name:str=Field(min_length=2,max_length=80)
    role:str=Field(pattern="^(student|instructor)$")
class Course(Input):
    title:str=Field(min_length=3,max_length=100)
    description:str=Field(min_length=10,max_length=1500)
    category:str=Field(min_length=2,max_length=60)
class Quiz(Input):
    title:str=Field(min_length=3,max_length=100)
    duration:int=Field(ge=1,le=120)
class Generate(Quiz):
    count:int=Field(ge=1,le=15)
class Approval(Input):
    approved:bool
class Submission(Input):
    answers:dict[str,str]=Field(default_factory=dict,max_length=50)

@app.get("/")
def index(): return FileResponse(ROOT/"app"/"static"/"index.html")

@app.get("/api/health")
def health(): return {"status":"ok"}

@app.post("/api/register",status_code=201)
def register(data:Register,response:Response,db=Depends(get_db)):
    email=data.email.lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(422,"Enter a valid email address.")
    try:
        uid=db.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",
                       (data.name,email,hash_password(data.password),data.role)).lastrowid
        db.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(409,"An account with this email already exists.")
    return {"id":uid,"name":data.name,"email":email,"role":data.role}

@app.post("/api/login")
def login(data:Login,response:Response,db=Depends(get_db)):
    row=db.execute("SELECT * FROM users WHERE email=?",(data.email.lower(),)).fetchone()
    if not row or not check_password(data.password,row["password"]):
        raise HTTPException(401,"Invalid email or password.")
    set_session(db,row["id"],response)
    return {k:row[k] for k in ("id","name","email","role")}

@app.post("/api/logout")
def logout(request:Request,response:Response,db=Depends(get_db)):
    if token:=request.cookies.get("learnx_session"):
        db.execute("DELETE FROM sessions WHERE token_hash=?",(token_hash(token),))
        db.commit()
    response.delete_cookie("learnx_session",path="/")
    return {"ok":True}

@app.get("/api/me")
def me(user=Depends(current_user)): return user

@app.get("/api/instructor/courses")
def my_courses(user=Depends(instructor),db=Depends(get_db)):
    return rows(db,"""SELECT c.*, (SELECT COUNT(*) FROM materials WHERE course_id=c.id) materials,
        (SELECT COUNT(*) FROM quizzes WHERE course_id=c.id) quizzes,
        (SELECT COUNT(*) FROM enrollments WHERE course_id=c.id) students
        FROM courses c WHERE owner_id=? ORDER BY c.id DESC""",(user["id"],))

@app.post("/api/instructor/courses",status_code=201)
def create_course(data:Course,user=Depends(instructor),db=Depends(get_db)):
    cid=db.execute("INSERT INTO courses(owner_id,title,description,category,created_at) VALUES(?,?,?,?,?)",
                   (user["id"],data.title,data.description,data.category,now())).lastrowid
    db.commit()
    return {"id":cid}

@app.get("/api/instructor/courses/{cid}")
def course_detail(cid:int,user=Depends(instructor),db=Depends(get_db)):
    c=owned(db,cid,user)
    c["materials"]=material_list(db,cid)
    c["quizzes"]=rows(db,"""SELECT q.*,(SELECT COUNT(*) FROM questions WHERE quiz_id=q.id) question_count,
            (SELECT COUNT(*) FROM questions WHERE quiz_id=q.id AND approved=1) approved_count
            FROM quizzes q WHERE course_id=? ORDER BY q.id DESC""",(cid,))
    c["students"]=db.execute("SELECT COUNT(*) FROM enrollments WHERE course_id=?",(cid,)).fetchone()[0]
    return c

@app.post("/api/instructor/courses/{cid}/publish")
def publish_course(cid:int,user=Depends(instructor),db=Depends(get_db)):
    owned(db,cid,user)
    if not material_list(db,cid): raise HTTPException(422,"Upload at least one study material first.")
    db.execute("UPDATE courses SET published=1 WHERE id=?",(cid,)); db.commit()
    return {"published":True}

@app.post("/api/instructor/courses/{cid}/materials",status_code=201)
def upload(cid:int,file:UploadFile=File(...),user=Depends(instructor),db=Depends(get_db)):
    owned(db,cid,user)
    original=(file.filename or "document").replace("\\","/").split("/")[-1][:180]
    ext=Path(original).suffix.lower()
    if ext not in {".pdf",".docx",".doc"}: raise HTTPException(415,"Upload PDF, DOCX or DOC.")
    data=file.file.read(documents.MAX_UPLOAD+1)
    if len(data)>documents.MAX_UPLOAD: raise HTTPException(413,"File exceeds 10 MB.")
    try:
        text=documents.extract(data,ext)
    except ValueError as e: raise HTTPException(422,str(e))
    except Exception: raise HTTPException(422,"Could not extract text from this file. Check the format and try again.")
    storage=uuid.uuid4().hex+ext
    target=UPLOADS/storage
    target.write_bytes(data)
    try:
        mid=db.execute("INSERT INTO materials(course_id,filename,storage_name,text,size) VALUES(?,?,?,?,?)",
                        (cid,original,storage,text,len(data))).lastrowid
        db.commit()
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return {"id":mid,"filename":original,"size":len(data)}

@app.get("/api/materials/{mid}/download")
def download(mid:int,user=Depends(current_user),db=Depends(get_db)):
    m=need(db,"SELECT m.*,c.owner_id,c.published FROM materials m JOIN courses c ON c.id=m.course_id WHERE m.id=?",(mid,))
    if user["role"]=="instructor":
        allowed=m["owner_id"]==user["id"]
    else:
        allowed=m["published"] and db.execute("SELECT 1 FROM enrollments WHERE course_id=? AND user_id=?",(m["course_id"],user["id"])).fetchone()
    if not allowed: raise HTTPException(403,"You do not have access to this document.")
    path=UPLOADS/m["storage_name"]
    if not path.is_file(): raise HTTPException(404,"Document missing.")
    return FileResponse(path,filename=m["filename"],media_type="application/octet-stream")

@app.get("/api/instructor/materials/{mid}/text")
def material_text(mid:int,user=Depends(instructor),db=Depends(get_db)):
    m=need(db,"SELECT m.text FROM materials m JOIN courses c ON c.id=m.course_id WHERE m.id=? AND c.owner_id=?",(mid,user["id"]))
    return m

@app.post("/api/instructor/courses/{cid}/generate",status_code=201)
def generate_quiz(cid:int,data:Generate,user=Depends(instructor),db=Depends(get_db)):
    owned(db,cid,user)
    materials=rows(db,"SELECT id,text FROM materials WHERE course_id=? ORDER BY id",(cid,))
    if not materials: raise HTTPException(422,"Upload a study document first.")
    try: accepted,rejected=ai.generate(materials,data.count)
    except RuntimeError as exc: raise HTTPException(502,str(exc))
    if not accepted: raise HTTPException(422,"No grounded questions passed validation. Try fewer questions or a clearer document.")
    qid=db.execute("INSERT INTO quizzes(course_id,title,duration,created_at,origin) VALUES(?,?,?,?,?)",
                   (cid,data.title,data.duration,now(),"gemini")).lastrowid
    for q in accepted: insert_question(db,qid,q)
    db.commit()
    return {"id":qid,"accepted":len(accepted),"rejected":rejected,"requested":data.count}

@app.post("/api/instructor/courses/{cid}/quizzes",status_code=201)
def manual_quiz(cid:int,data:Quiz,user=Depends(instructor),db=Depends(get_db)):
    owned(db,cid,user)
    if not material_list(db,cid): raise HTTPException(422,"Upload at least one material first.")
    qid=db.execute("INSERT INTO quizzes(course_id,title,duration,created_at,origin) VALUES(?,?,?,?,?)",
                   (cid,data.title,data.duration,now(),"manual")).lastrowid
    db.commit(); return {"id":qid}

@app.get("/api/instructor/quizzes/{qid}")
def quiz_detail(qid:int,user=Depends(instructor),db=Depends(get_db)):
    q=own_quiz(db,qid,user); q["questions"]=questions(db,qid)
    q["materials"]=material_list(db,q["course_id"]); return q

@app.post("/api/instructor/quizzes/{qid}/questions",status_code=201)
def add_question(qid:int,data:ai.Question,user=Depends(instructor),db=Depends(get_db)):
    quiz=draft(db,qid,user); ensure_grounded(db,quiz["course_id"],data)
    if len(questions(db,qid))>=50: raise HTTPException(422,"Maximum 50 questions per quiz.")
    id=insert_question(db,qid,data); db.commit(); return {"id":id}

@app.put("/api/instructor/quizzes/{qid}/questions/{qid2}")
def edit_question(qid:int,qid2:int,data:ai.Question,user=Depends(instructor),db=Depends(get_db)):
    quiz=draft(db,qid,user); ensure_grounded(db,quiz["course_id"],data)
    need(db,"SELECT id FROM questions WHERE id=? AND quiz_id=?",(qid2,qid))
    db.execute("UPDATE questions SET question=?,options=?,correct_index=?,material_id=?,evidence=?,approved=0 WHERE id=?",
       (data.question,json.dumps(data.options),data.correct_index,data.material_id,data.evidence,qid2))
    db.commit(); return {"ok":True}

@app.patch("/api/instructor/quizzes/{qid}/questions/{qid2}")
def approve_question(qid:int,qid2:int,data:Approval,user=Depends(instructor),db=Depends(get_db)):
    quiz=draft(db,qid,user)
    q=need(db,"SELECT * FROM questions WHERE id=? AND quiz_id=?",(qid2,qid))
    if data.approved:
        ensure_grounded(db,quiz["course_id"],ai.Question(**{**{k:q[k] for k in ("question","correct_index","material_id","evidence")},"options":json.loads(q["options"])}))
    db.execute("UPDATE questions SET approved=? WHERE id=?",(int(data.approved),qid2)); db.commit()
    return {"ok":True}

@app.delete("/api/instructor/quizzes/{qid}/questions/{qid2}")
def delete_question(qid:int,qid2:int,user=Depends(instructor),db=Depends(get_db)):
    draft(db,qid,user)
    if not db.execute("DELETE FROM questions WHERE id=? AND quiz_id=?",(qid2,qid)).rowcount:
        raise HTTPException(404,"Question not found.")
    db.commit(); return {"ok":True}

@app.post("/api/instructor/quizzes/{qid}/publish")
def publish_quiz(qid:int,user=Depends(instructor),db=Depends(get_db)):
    draft(db,qid,user)
    qs=questions(db,qid)
    if not qs or not all(q["approved"] for q in qs):
        raise HTTPException(422,"Every question must be approved before publishing.")
    db.execute("UPDATE quizzes SET published=1 WHERE id=?",(qid,)); db.commit()
    return {"published":True}

@app.get("/api/student/courses")
def catalog(user=Depends(student),db=Depends(get_db)):
    return rows(db,"""SELECT c.id,c.title,c.description,c.category,u.name instructor,
        (SELECT COUNT(*) FROM materials WHERE course_id=c.id) materials,
        (SELECT COUNT(*) FROM quizzes WHERE course_id=c.id AND published=1) quizzes,
        EXISTS(SELECT 1 FROM enrollments WHERE course_id=c.id AND user_id=?) enrolled
        FROM courses c JOIN users u ON c.owner_id=u.id WHERE c.published=1 ORDER BY c.id DESC""",(user["id"],))

@app.post("/api/student/courses/{cid}/enroll")
def enroll(cid:int,user=Depends(student),db=Depends(get_db)):
    student_course(db,cid,user)
    db.execute("INSERT OR IGNORE INTO enrollments VALUES(?,?,?)",(user["id"],cid,now()))
    db.commit(); return {"enrolled":True}

@app.get("/api/student/courses/{cid}")
def learning(cid:int,user=Depends(student),db=Depends(get_db)):
    c=student_course(db,cid,user,True)
    c["materials"]=material_list(db,cid)
    c["quizzes"]=rows(db,"""SELECT q.id,q.title,q.duration,
        (SELECT COUNT(*) FROM questions WHERE quiz_id=q.id) question_count,
        (SELECT MAX(score) FROM attempts WHERE quiz_id=q.id AND user_id=? AND submitted_at IS NOT NULL) best_score
        FROM quizzes q WHERE course_id=? AND published=1 ORDER BY q.id DESC""",(user["id"],cid))
    return c

def public_attempt(a):
    snap=json.loads(a["snapshot"])
    return {"id":a["id"],"quiz_id":a["quiz_id"],"expires_at":a["expires_at"],"server_time":now(),
            "questions":[{"id":q["id"],"question":q["question"],"options":q["options"]} for q in snap]}

@app.post("/api/student/quizzes/{qid}/start",status_code=201)
def start(qid:int,user=Depends(student),db=Depends(get_db)):
    quiz=need(db,"SELECT q.* FROM quizzes q JOIN courses c ON c.id=q.course_id WHERE q.id=? AND q.published=1 AND c.published=1",(qid,))
    student_course(db,quiz["course_id"],user,True)
    db.execute("BEGIN IMMEDIATE")
    active=db.execute("SELECT * FROM attempts WHERE user_id=? AND quiz_id=? AND submitted_at IS NULL",(user["id"],qid)).fetchone()
    if active and active["expires_at"]>now():
        db.commit(); return public_attempt(dict(active))
    if active:
        db.execute("UPDATE attempts SET submitted_at=?,score=0,total=?,answers='{}' WHERE id=?",(now(),len(json.loads(active["snapshot"])),active["id"]))
    qs=questions(db,qid)
    rng=secrets.SystemRandom(); rng.shuffle(qs)
    snapshot=[]
    for q in qs:
        opts=[{"id":secrets.token_urlsafe(10),"text":v} for v in q["options"]]
        correct=opts[q["correct_index"]]["id"]; rng.shuffle(opts)
        snapshot.append({"id":str(q["id"]),"question":q["question"],"options":opts,"correct":correct})
    if not snapshot: raise HTTPException(422,"Quiz has no questions.")
    attempt=uuid.uuid4().hex; t=now(); deadline=t+quiz["duration"]*60
    db.execute("INSERT INTO attempts(id,user_id,quiz_id,started_at,expires_at,snapshot) VALUES(?,?,?,?,?,?)",
       (attempt,user["id"],qid,t,deadline,json.dumps(snapshot)))
    db.commit()
    return public_attempt(need(db,"SELECT * FROM attempts WHERE id=?",(attempt,)))

@app.get("/api/student/attempts/{aid}")
def resume(aid:str,user=Depends(student),db=Depends(get_db)):
    a=need(db,"SELECT * FROM attempts WHERE id=? AND user_id=?",(aid,user["id"]))
    if a["submitted_at"] is not None: return {"submitted":True,"score":a["score"],"total":a["total"]}
    return public_attempt(a)

@app.post("/api/student/attempts/{aid}/submit")
def submit(aid:str,payload:Submission,user=Depends(student),db=Depends(get_db)):
    db.execute("BEGIN IMMEDIATE")
    a=need(db,"SELECT * FROM attempts WHERE id=? AND user_id=?",(aid,user["id"]))
    if a["submitted_at"] is not None:
        return {"score":a["score"],"total":a["total"],"already_submitted":True,"expired":a["submitted_at"]>=a["expires_at"]}
    snap=json.loads(a["snapshot"])
    valid={q["id"]:{opt["id"] for opt in q["options"]} for q in snap}
    if any(q not in valid or opt not in valid[q] for q,opt in payload.answers.items()):
        raise HTTPException(422,"Unknown question or answer option.")
    t=now(); expired=t>=a["expires_at"]
    score=0 if expired else sum(payload.answers.get(q["id"])==q["correct"] for q in snap)
    db.execute("UPDATE attempts SET submitted_at=?,score=?,total=?,answers=? WHERE id=?",
               (t,score,len(snap),json.dumps(payload.answers if not expired else {}),aid))
    db.commit()
    return {"score":score,"total":len(snap),"expired":expired}

@app.get("/api/student/progress")
def progress(user=Depends(student),db=Depends(get_db)):
    return rows(db,"""SELECT a.id,q.title quiz,c.title course,a.score,a.total,a.submitted_at,
      CASE WHEN a.submitted_at>=a.expires_at THEN 1 ELSE 0 END expired
      FROM attempts a JOIN quizzes q ON a.quiz_id=q.id JOIN courses c ON q.course_id=c.id
      WHERE a.user_id=? AND a.submitted_at IS NOT NULL ORDER BY a.submitted_at DESC""",(user["id"],))
