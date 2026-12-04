import os, sqlite3, uuid
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from passlib.context import CryptContext
from jose import jwt, JWTError
ROOT=Path(__file__).resolve().parent; MEDIA=ROOT/"media"; MEDIA.mkdir(exist_ok=True); DB=ROOT/"pravanshu_tube.db"
SECRET=os.getenv("PT_SECRET_KEY","CHANGE-ME-USE-A-LONG-RANDOM-SECRET"); pwd=CryptContext(schemes=["bcrypt"],deprecated="auto")
app=FastAPI(title="Pravanshu Tube API"); app.add_middleware(CORSMiddleware,allow_origins=["*"],allow_methods=["*"],allow_headers=["*"])
def conn():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
with conn() as c:
 c.executescript("""CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,username TEXT UNIQUE,password TEXT); CREATE TABLE IF NOT EXISTS videos(id TEXT PRIMARY KEY,user_id INTEGER,title TEXT,description TEXT,filename TEXT,mime TEXT,size INTEGER,created TEXT); CREATE TABLE IF NOT EXISTS likes(user_id INTEGER,video_id TEXT,UNIQUE(user_id,video_id));""")
def auth(authorization:Optional[str]=Header(None)):
 if not authorization or not authorization.startswith("Bearer "): raise HTTPException(401,"Login required")
 try:
  d=jwt.decode(authorization[7:],SECRET,algorithms=["HS256"]); return {"id":int(d["sub"]),"username":d["name"]}
 except Exception: raise HTTPException(401,"Invalid login")
def token(uid,name): return jwt.encode({"sub":str(uid),"name":name,"exp":datetime.now(timezone.utc)+timedelta(days=14)},SECRET,algorithm="HS256")
@app.get("/")
def home(): return {"name":"Pravanshu Tube","ads":False,"status":"online"}
@app.post("/auth/register")
def register(username:str=Form(...),password:str=Form(...)):
 username=username.strip()
 if len(username)<3 or len(password)<8: raise HTTPException(400,"Username 3+ chars; password 8+ chars")
 try:
  with conn() as c: cur=c.execute("INSERT INTO users(username,password) VALUES(?,?)",(username,pwd.hash(password))); uid=cur.lastrowid
 except sqlite3.IntegrityError: raise HTTPException(409,"Username exists")
 return {"access_token":token(uid,username)}
@app.post("/auth/login")
def login(username:str=Form(...),password:str=Form(...)):
 with conn() as c: u=c.execute("SELECT * FROM users WHERE username=?",(username.strip(),)).fetchone()
 if not u or not pwd.verify(password,u["password"]): raise HTTPException(401,"Incorrect login")
 return {"access_token":token(u["id"],u["username"])}
@app.post("/videos/upload")
async def upload(title:str=Form(...),description:str=Form(""),video:UploadFile=File(...),u=Depends(auth)):
 if not title.strip(): raise HTTPException(400,"Title required")
 if video.content_type not in {"video/mp4","video/webm","video/quicktime","video/x-matroska"}: raise HTTPException(415,"Upload MP4, WebM, MOV or MKV")
 vid=uuid.uuid4().hex; ext=Path(video.filename or "clip.mp4").suffix or ".mp4"; name=vid+ext; path=MEDIA/name; size=0
 with path.open("wb") as f:
  while chunk:=await video.read(1024*1024):
   size+=len(chunk)
   if size>1024*1024*1024: path.unlink(missing_ok=True); raise HTTPException(413,"Maximum upload is 1 GB")
   f.write(chunk)
 with conn() as c: c.execute("INSERT INTO videos VALUES(?,?,?,?,?,?,?,?)",(vid,u["id"],title.strip(),description,name,video.content_type,size,datetime.now(timezone.utc).isoformat()))
 return {"id":vid,"message":"Uploaded"}
@app.get("/videos")
def feed(q:str="",limit:int=50):
 with conn() as c: rows=c.execute("SELECT v.id,v.title,v.description,v.size,v.created,u.username FROM videos v JOIN users u ON u.id=v.user_id WHERE v.title LIKE ? OR v.description LIKE ? ORDER BY v.created DESC LIMIT ?",(f"%{q}%",f"%{q}%",max(1,min(limit,100)))).fetchall()
 return [dict(r)|{"stream_url":f"/videos/{r['id']}/stream","download_url":f"/videos/{r['id']}/download"} for r in rows]
def get(vid):
 with conn() as c: v=c.execute("SELECT * FROM videos WHERE id=?",(vid,)).fetchone()
 if not v: raise HTTPException(404,"Video not found")
 return v
@app.get("/videos/{vid}/stream")
def stream(vid:str):
 v=get(vid); return FileResponse(MEDIA/v["filename"],media_type=v["mime"])
@app.get("/videos/{vid}/download")
def download(vid:str):
 v=get(vid); return FileResponse(MEDIA/v["filename"],media_type=v["mime"],filename="PravanshuTube_"+v["filename"])
@app.post("/videos/{vid}/like")
def like(vid:str,u=Depends(auth)):
 get(vid)
 with conn() as c:
  c.execute("INSERT OR IGNORE INTO likes VALUES(?,?)",(u["id"],vid)); n=c.execute("SELECT COUNT(*) n FROM likes WHERE video_id=?",(vid,)).fetchone()["n"]
 return {"likes":n}
