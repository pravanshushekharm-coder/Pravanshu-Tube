import json, threading, urllib.request, urllib.parse, os, mimetypes
from pathlib import Path
from kivy.app import App
from kivy.lang import Builder
from kivy.clock import Clock
from kivy.uix.screenmanager import Screen
from kivy.uix.popup import Popup
from kivy.uix.label import Label
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from config import API_BASE_URL
KV="""
ScreenManager:
 Login:
 Home:
 Player:
<Login>:
 name:'login'
 BoxLayout:
  orientation:'vertical'; padding:24; spacing:10
  Label:
   text:'[b]PRAVANSHU TUBE[/b]\\nAd-free video community'; markup:True; font_size:24
  TextInput:
   id:user; hint_text:'Username'; multiline:False; size_hint_y:None; height:48
  TextInput:
   id:pw; hint_text:'Password (8+ characters)'; password:True; multiline:False; size_hint_y:None; height:48
  Button:
   text:'Login'; size_hint_y:None; height:48; on_release:app.auth('login')
  Button:
   text:'Create account'; size_hint_y:None; height:48; on_release:app.auth('register')
<Home>:
 name:'home'
 BoxLayout:
  orientation:'vertical'; padding:8; spacing:6
  BoxLayout:
   size_hint_y:None; height:46
   Label:
    text:'[b]PRAVANSHU TUBE[/b]'; markup:True
   Button:
    text:'Upload'; size_hint_x:None; width:90; on_release:app.pick_upload()
   Button:
    text:'Refresh'; size_hint_x:None; width:82; on_release:app.load_feed()
  BoxLayout:
   size_hint_y:None; height:44
   TextInput:
    id:query; hint_text:'Search videos'; multiline:False; on_text_validate:app.load_feed(query.text)
   Button:
    text:'Go'; size_hint_x:None; width:55; on_release:app.load_feed(query.text)
  ScrollView:
   GridLayout:
    id:items; cols:1; spacing:8; size_hint_y:None; height:self.minimum_height
  Label:
   id:status; text:'Welcome'; size_hint_y:None; height:26
<Player>:
 name:'player'
 BoxLayout:
  orientation:'vertical'
  Button:
   text:'← Back'; size_hint_y:None; height:44; on_release:app.root.current='home'
  Video:
   id:vid; state:'stop'; allow_stretch:True
  Label:
   id:title; size_hint_y:None; height:38
  Button:
   text:'Download to device'; size_hint_y:None; height:48; on_release:app.download_current()
"""
class Login(Screen): pass
class Home(Screen): pass
class Player(Screen): pass
class PravanshuTube(App):
 token=''; current=None
 def build(self): self.title='Pravanshu Tube'; return Builder.load_string(KV)
 def popup(self,s): Popup(title='Pravanshu Tube',content=Label(text=str(s)),size_hint=(.85,.35)).open()
 def call(self,path,method='GET',data=None,headers=None):
  h=dict(headers or {}); 
  if self.token:h['Authorization']='Bearer '+self.token
  req=urllib.request.Request(API_BASE_URL.rstrip('/')+path,data=data,headers=h,method=method)
  with urllib.request.urlopen(req,timeout=90) as r:return r.read()
 def form(self,fields,boundary):
  b=[]
  for k,v in fields.items():b.append((f'--{boundary}\\r\\nContent-Disposition: form-data; name="{k}"\\r\\n\\r\\n{v}\\r\\n').encode())
  b.append((f'--{boundary}--\\r\\n').encode()); return b''.join(b)
 def auth(self,mode):
  s=self.root.get_screen('login'); u=s.ids.user.text.strip(); p=s.ids.pw.text
  if len(u)<3 or len(p)<8:self.popup('Username 3+ characters; password 8+ characters');return
  def work():
   try:
    bd='PTAuthBoundary'; data=self.form({'username':u,'password':p},bd); result=json.loads(self.call('/auth/'+mode,'POST',data,{'Content-Type':'multipart/form-data; boundary='+bd})); self.token=result['access_token']; Clock.schedule_once(lambda dt:self.logged(),0)
   except Exception as e:Clock.schedule_once(lambda dt:self.popup('Authentication failed: '+str(e)),0)
  threading.Thread(target=work,daemon=True).start()
 def logged(self):self.root.current='home';self.load_feed()
 def load_feed(self,q=''):
  def work():
   try: data=json.loads(self.call('/videos?'+urllib.parse.urlencode({'q':q}))); Clock.schedule_once(lambda dt:self.render(data),0)
   except Exception as e:Clock.schedule_once(lambda dt:self.popup('Feed error: '+str(e)),0)
  threading.Thread(target=work,daemon=True).start()
 def render(self,data):
  g=self.root.get_screen('home').ids.items;g.clear_widgets()
  for v in data:
   box=BoxLayout(orientation='vertical',size_hint_y=None,height=105,padding=6)
   box.add_widget(Label(text=f"[b]{v['title']}[/b]\\nby {v['username']} • {v['size']//1048576} MB",markup=True))
   btn=Button(text='▶ Watch',size_hint_y=None,height=42);btn.bind(on_release=lambda b,item=v:self.play(item));box.add_widget(btn);g.add_widget(box)
  self.root.get_screen('home').ids.status.text=f'{len(data)} videos'
 def play(self,v):
  self.current=v;p=self.root.get_screen('player');p.ids.title.text=v['title'];p.ids.vid.source=API_BASE_URL.rstrip('/')+v['stream_url'];p.ids.vid.state='play';self.root.current='player'
 def pick_upload(self):
  try:
   from plyer import filechooser
   filechooser.open_file(on_selection=self.upload_selected)
  except Exception as e:self.popup(e)
 def upload_selected(self,selection):
  if not selection:return
  box=BoxLayout(orientation='vertical',padding=8,spacing=8);t=TextInput(hint_text='Video title',size_hint_y=None,height=45);d=TextInput(hint_text='Description',size_hint_y=None,height=70);b=Button(text='Upload',size_hint_y=None,height=45);box.add_widget(t);box.add_widget(d);box.add_widget(b);pop=Popup(title='Upload video',content=box,size_hint=(.9,.55))
  def submit(*a):
   if not t.text.strip():self.popup('Title required');return
   pop.dismiss();threading.Thread(target=self.upload,args=(selection[0],t.text,d.text),daemon=True).start()
  b.bind(on_release=submit);pop.open()
 def upload(self,path,title,desc):
  try:
   bd='PTVideoBoundary';mime=mimetypes.guess_type(path)[0] or 'video/mp4'; chunks=[self.form({'title':title,'description':desc},bd)[:-len((f'--{bd}--\\r\\n').encode())]]
   chunks.append((f'--{bd}\\r\\nContent-Disposition: form-data; name="video"; filename="{os.path.basename(path)}"\\r\\nContent-Type: {mime}\\r\\n\\r\\n').encode());chunks.append(Path(path).read_bytes());chunks.append((f'\\r\\n--{bd}--\\r\\n').encode())
   self.call('/videos/upload','POST',b''.join(chunks),{'Content-Type':'multipart/form-data; boundary='+bd});Clock.schedule_once(lambda dt:(self.popup('Upload successful'),self.load_feed()),0)
  except Exception as e:Clock.schedule_once(lambda dt:self.popup('Upload failed: '+str(e)),0)
 def download_current(self):
  if not self.current:return
  def work():
   try:
    data=self.call(self.current['download_url']);folder=str(Path.home()/'Downloads'/'PravanshuTube');
    try:
     from android.storage import primary_external_storage_path
     folder=os.path.join(primary_external_storage_path(),'Download','PravanshuTube')
    except Exception:pass
    os.makedirs(folder,exist_ok=True);name=''.join(c for c in self.current['title'] if c.isalnum() or c in ' _-')[:60]+'.mp4';path=os.path.join(folder,name);open(path,'wb').write(data);Clock.schedule_once(lambda dt:self.popup('Saved: '+path),0)
   except Exception as e:Clock.schedule_once(lambda dt:self.popup('Download failed: '+str(e)),0)
  threading.Thread(target=work,daemon=True).start()
if __name__=='__main__':PravanshuTube().run()
