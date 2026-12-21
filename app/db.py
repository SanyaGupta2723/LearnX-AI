import os
import sqlite3
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
DATA = Path(os.getenv("DATA_DIR") or ROOT/"data").resolve()
UPLOADS = DATA/"uploads"
DB = DATA/"learnx.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, password TEXT NOT NULL,
 role TEXT NOT NULL CHECK(role IN ('instructor','student'))
);
CREATE TABLE IF NOT EXISTS sessions (
 token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS courses (
 id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES users(id), title TEXT NOT NULL,
 description TEXT NOT NULL, category TEXT NOT NULL, published INTEGER NOT NULL DEFAULT 0, created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS materials (
 id INTEGER PRIMARY KEY, course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
 filename TEXT NOT NULL, storage_name TEXT NOT NULL UNIQUE, text TEXT NOT NULL, size INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS quizzes (
 id INTEGER PRIMARY KEY, course_id INTEGER NOT NULL REFERENCES courses(id), title TEXT NOT NULL,
 duration INTEGER NOT NULL, published INTEGER NOT NULL DEFAULT 0, created_at INTEGER NOT NULL, origin TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS questions (
 id INTEGER PRIMARY KEY, quiz_id INTEGER NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
 question TEXT NOT NULL, options TEXT NOT NULL, correct_index INTEGER NOT NULL,
 material_id INTEGER NOT NULL REFERENCES materials(id), evidence TEXT NOT NULL, approved INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS enrollments (
 user_id INTEGER NOT NULL REFERENCES users(id), course_id INTEGER NOT NULL REFERENCES courses(id),
 created_at INTEGER NOT NULL, PRIMARY KEY(user_id,course_id)
);
CREATE TABLE IF NOT EXISTS attempts (
 id TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), quiz_id INTEGER NOT NULL REFERENCES quizzes(id),
 started_at INTEGER NOT NULL, expires_at INTEGER NOT NULL, snapshot TEXT NOT NULL,
 submitted_at INTEGER, score INTEGER, total INTEGER, answers TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_pending_attempt ON attempts(user_id,quiz_id) WHERE submitted_at IS NULL;
"""
def init():
    DATA.mkdir(parents=True,exist_ok=True)
    UPLOADS.mkdir(exist_ok=True)
    with connect() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(SCHEMA)

def connect():
    db = sqlite3.connect(DB,timeout=15,check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    # Each request owns its connection; caller closes it.
    return db

def get_db():
    db=connect()
    try:
        yield db
    finally:
        db.close()
