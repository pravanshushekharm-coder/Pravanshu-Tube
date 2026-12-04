import os
import sqlite3
import uuid
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from passlib.context import CryptContext
from jose import jwt

ROOT = Path(__file__).resolve().parent
MEDIA = ROOT / 'media'
MEDIA.mkdir(exist_ok=True)
DB = ROOT / 'pravanshu_tube.db'
SECRET = os.getenv('PT_SECRET_KEY', 'CHANGE-ME-USE-A-LONG-RANDOM-SECRET-BEFORE-DEPLOY')
pwd = CryptContext(schemes=['bcrypt'], deprecated='auto')
app = FastAPI(title='Pravanshu Tube API')
app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_methods=['*'], allow_headers=['*'])

def conn():
    connection = sqlite3.connect(DB)
    connection.row_factory = sqlite3.Row
    return connection

with conn() as connection:
    connection.executescript('''
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT);
    CREATE TABLE IF NOT EXISTS videos(id TEXT PRIMARY KEY, user_id INTEGER, title TEXT, description TEXT, filename TEXT, mime TEXT, size INTEGER, created TEXT);
    CREATE TABLE IF NOT EXISTS likes(user_id INTEGER, video_id TEXT, UNIQUE(user_id, video_id));
    ''')

def auth(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith('Bearer '):
        raise HTTPException(401, 'Login required')
    try:
        data = jwt.decode(authorization[7:], SECRET, algorithms=['HS256'])
        return {'id': int(data['sub']), 'username': data['name']}
    except Exception:
        raise HTTPException(401, 'Invalid login')

def make_token(user_id, username):
    payload = {'sub': str(user_id), 'name': username, 'exp': datetime.now(timezone.utc) + timedelta(days=14)}
    return jwt.encode(payload, SECRET, algorithm='HS256')

@app.get('/')
def home():
    return {'name': 'Pravanshu Tube', 'ads': False, 'status': 'online'}

@app.post('/auth/register')
def register(username: str = Form(...), password: str = Form(...)):
    username = username.strip()
    if len(username) < 3 or len(password) < 8:
        raise HTTPException(400, 'Username 3+ chars; password 8+ chars')
    try:
        with conn() as connection:
            cursor = connection.execute('INSERT INTO users(username,password) VALUES(?,?)', (username, pwd.hash(password)))
            user_id = cursor.lastrowid
    except sqlite3.IntegrityError:
        raise HTTPException(409, 'Username exists')
    return {'access_token': make_token(user_id, username)}

@app.post('/auth/login')
def login(username: str = Form(...), password: str = Form(...)):
    with conn() as connection:
        user = connection.execute('SELECT * FROM users WHERE username=?', (username.strip(),)).fetchone()
    if not user or not pwd.verify(password, user['password']):
        raise HTTPException(401, 'Incorrect login')
    return {'access_token': make_token(user['id'], user['username'])}

@app.post('/videos/upload')
async def upload(title: str = Form(...), description: str = Form(''), video: UploadFile = File(...), user=Depends(auth)):
    if not title.strip():
        raise HTTPException(400, 'Title required')
    allowed_mimes = {'video/mp4', 'video/webm', 'video/quicktime', 'video/x-matroska', 'application/octet-stream'}
    ext = (Path(video.filename or 'clip.mp4').suffix or '.mp4').lower()
    if video.content_type not in allowed_mimes and ext not in {'.mp4', '.webm', '.mov', '.mkv'}:
        raise HTTPException(415, 'Upload MP4, WebM, MOV or MKV')
    mime = video.content_type if video.content_type in {'video/mp4', 'video/webm', 'video/quicktime', 'video/x-matroska'} else 'video/mp4'
    video_id = uuid.uuid4().hex
    filename = video_id + (ext if ext in {'.mp4', '.webm', '.mov', '.mkv'} else '.mp4')
    path = MEDIA / filename
    size = 0
    with path.open('wb') as output:
        while chunk := await video.read(1024 * 1024):
            size += len(chunk)
            if size > 1024 * 1024 * 1024:
                path.unlink(missing_ok=True)
                raise HTTPException(413, 'Maximum upload is 1 GB')
            output.write(chunk)
    with conn() as connection:
        connection.execute('INSERT INTO videos VALUES(?,?,?,?,?,?,?,?)', (video_id, user['id'], title.strip(), description, filename, mime, size, datetime.now(timezone.utc).isoformat()))
    return {'id': video_id, 'message': 'Uploaded'}

@app.get('/videos')
def feed(q: str = '', limit: int = 50):
    with conn() as connection:
        rows = connection.execute('SELECT v.id,v.title,v.description,v.size,v.created,u.username FROM videos v JOIN users u ON u.id=v.user_id WHERE v.title LIKE ? OR v.description LIKE ? ORDER BY v.created DESC LIMIT ?', (f'%{q}%', f'%{q}%', max(1, min(limit, 100)))).fetchall()
    return [dict(row) | {'stream_url': f"/videos/{row['id']}/stream", 'download_url': f"/videos/{row['id']}/download"} for row in rows]

def get_video(video_id):
    with conn() as connection:
        video = connection.execute('SELECT * FROM videos WHERE id=?', (video_id,)).fetchone()
    if not video:
        raise HTTPException(404, 'Video not found')
    return video

@app.get('/videos/{video_id}/stream')
def stream(video_id: str):
    video = get_video(video_id)
    return FileResponse(MEDIA / video['filename'], media_type=video['mime'])

@app.get('/videos/{video_id}/download')
def download(video_id: str):
    video = get_video(video_id)
    return FileResponse(MEDIA / video['filename'], media_type=video['mime'], filename='PravanshuTube_' + video['filename'])

@app.post('/videos/{video_id}/like')
def like(video_id: str, user=Depends(auth)):
    get_video(video_id)
    with conn() as connection:
        connection.execute('INSERT OR IGNORE INTO likes VALUES(?,?)', (user['id'], video_id))
        count = connection.execute('SELECT COUNT(*) n FROM likes WHERE video_id=?', (video_id,)).fetchone()['n']
    return {'likes': count}
