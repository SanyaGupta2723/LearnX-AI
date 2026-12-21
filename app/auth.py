import hashlib
import hmac
import os
import secrets
import time
from fastapi import Depends, HTTPException, Request
from .db import get_db

SESSION_SECONDS = 12*60*60

def hash_password(password):
    salt=secrets.token_hex(16)
    derived=hashlib.pbkdf2_hmac("sha256",password.encode(),bytes.fromhex(salt),600_000)
    return salt+":"+derived.hex()

def check_password(password,stored):
    salt,expected=stored.split(":")
    actual=hashlib.pbkdf2_hmac("sha256",password.encode(),bytes.fromhex(salt),600_000).hex()
    return hmac.compare_digest(actual,expected)

def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()

def set_session(db,user_id,response):
    token=secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires<?",(int(time.time()),))
    db.execute("INSERT INTO sessions VALUES(?,?,?)",(token_hash(token),user_id,int(time.time())+SESSION_SECONDS))
    db.commit()
    response.set_cookie("learnx_session",token,httponly=True,samesite="strict",
                        secure=os.getenv("COOKIE_SECURE","false").lower()=="true",max_age=SESSION_SECONDS,path="/")

def current_user(request: Request, db=Depends(get_db)):
    token=request.cookies.get("learnx_session")
    if token:
        user=db.execute("SELECT u.id,u.name,u.email,u.role FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires>?",
                        (token_hash(token),int(time.time()))).fetchone()
        if user:
            return dict(user)
    raise HTTPException(401,"Please sign in.")

def instructor(user=Depends(current_user)):
    if user["role"]!="instructor":
        raise HTTPException(403,"Instructor access required.")
    return user

def student(user=Depends(current_user)):
    if user["role"]!="student":
        raise HTTPException(403,"Student access required.")
    return user
