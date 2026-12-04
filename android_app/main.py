import json
import threading
import urllib.request
import urllib.parse
import urllib.error
import os
import mimetypes
from pathlib import Path

from kivy.app import App
from kivy.lang import Builder
from kivy.clock import Clock
from kivy.utils import platform
from kivy.uix.screenmanager import Screen
from kivy.uix.popup import Popup
from kivy.uix.label import Label
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.video import Video
from kivy.factory import Factory
from config import API_BASE_URL

Factory.register('Video', cls=Video)

KV = """
ScreenManager:
    Login:
    Home:
    Player:
<Login>:
    name: 'login'
    BoxLayout:
        orientation: 'vertical'
        padding: 24
        spacing: 12
        Label:
            text: '[b]PRAVANSHU TUBE[/b]\nAd-free video community'
            markup: True
            font_size: 24
            halign: 'center'
        TextInput:
            id: user
            hint_text: 'Username'
            multiline: False
            size_hint_y: None
            height: 48
        TextInput:
            id: pw
            hint_text: 'Password (8+ characters)'
            password: True
            multiline: False
            size_hint_y: None
            height: 48
        Button:
            text: 'Login'
            size_hint_y: None
            height: 48
            on_release: app.auth('login')
        Button:
            text: 'Create account'
            size_hint_y: None
            height: 48
            on_release: app.auth('register')
<Home>:
    name: 'home'
    BoxLayout:
        orientation: 'vertical'
        padding: 8
        spacing: 6
        BoxLayout:
            size_hint_y: None
            height: 46
            spacing: 6
            Label:
                text: '[b]PRAVANSHU TUBE[/b]'
                markup: True
            Button:
                text: 'Upload'
                size_hint_x: None
                width: 90
                on_release: app.pick_upload()
            Button:
                text: 'Refresh'
                size_hint_x: None
                width: 82
                on_release: app.load_feed()
        BoxLayout:
            size_hint_y: None
            height: 44
            spacing: 6
            TextInput:
                id: query
                hint_text: 'Search videos'
                multiline: False
                on_text_validate: app.load_feed(self.text)
            Button:
                text: 'Go'
                size_hint_x: None
                width: 55
                on_release: app.load_feed(query.text)
        ScrollView:
            GridLayout:
                id: items
                cols: 1
                spacing: 8
                size_hint_y: None
                height: self.minimum_height
        Label:
            id: status
            text: 'Welcome'
            size_hint_y: None
            height: 26
<Player>:
    name: 'player'
    BoxLayout:
        orientation: 'vertical'
        spacing: 6
        Button:
            text: '← Back'
            size_hint_y: None
            height: 44
            on_release: app.stop_and_back()
        Video:
            id: vid
            state: 'stop'
            allow_stretch: True
        Label:
            id: title
            size_hint_y: None
            height: 38
        Button:
            text: 'Download to device'
            size_hint_y: None
            height: 48
            on_release: app.download_current()
"""

class Login(Screen):
    pass

class Home(Screen):
    pass

class Player(Screen):
    pass

class PravanshuTube(App):
    token = ''
    current = None

    def build(self):
        self.title = 'Pravanshu Tube'
        if platform == 'android':
            Clock.schedule_once(lambda dt: self.request_android_permissions(), 0.5)
        return Builder.load_string(KV)

    def request_android_permissions(self):
        try:
            from android.permissions import request_permissions, Permission
            perms = [Permission.INTERNET]
            if hasattr(Permission, 'READ_MEDIA_VIDEO'):
                perms.append(Permission.READ_MEDIA_VIDEO)
            if hasattr(Permission, 'READ_EXTERNAL_STORAGE'):
                perms.append(Permission.READ_EXTERNAL_STORAGE)
            if hasattr(Permission, 'WRITE_EXTERNAL_STORAGE'):
                perms.append(Permission.WRITE_EXTERNAL_STORAGE)
            request_permissions(perms)
        except Exception:
            pass

    def popup(self, message):
        lbl = Label(text=str(message), halign='center', valign='middle')
        lbl.bind(size=lambda s, w: setattr(s, 'text_size', (w[0] - 20, None)))
        Popup(title='Pravanshu Tube', content=lbl, size_hint=(.88, .4)).open()

    def call(self, path, method='GET', data=None, headers=None):
        h = dict(headers or {})
        if self.token:
            h['Authorization'] = 'Bearer ' + self.token
        request = urllib.request.Request(API_BASE_URL.rstrip('/') + path, data=data, headers=h, method=method)
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                return response.read()
        except urllib.error.HTTPError as e:
            err_body = e.read().decode('utf-8', errors='replace')
            try:
                detail = json.loads(err_body).get('detail', err_body)
            except Exception:
                detail = err_body
            raise RuntimeError(f"HTTP {e.code}: {detail}")

    @staticmethod
    def multipart(fields, boundary):
        chunks = []
        for key, value in fields.items():
            chunks.append((f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n').encode('utf-8'))
        chunks.append((f'--{boundary}--\r\n').encode('utf-8'))
        return b''.join(chunks)

    def auth(self, mode):
        screen = self.root.get_screen('login')
        username = screen.ids.user.text.strip()
        password = screen.ids.pw.text
        if len(username) < 3 or len(password) < 8:
            self.popup('Username must be 3+ characters and password 8+ characters')
            return
        def work():
            try:
                boundary = 'PTAuthBoundary'
                data = self.multipart({'username': username, 'password': password}, boundary)
                result = json.loads(self.call('/auth/' + mode, 'POST', data, {'Content-Type': 'multipart/form-data; boundary=' + boundary}))
                self.token = result['access_token']
                Clock.schedule_once(lambda dt: self.logged(), 0)
            except Exception as exc:
                Clock.schedule_once(lambda dt: self.popup('Authentication failed: ' + str(exc)), 0)
        threading.Thread(target=work, daemon=True).start()

    def logged(self):
        self.root.current = 'home'
        self.load_feed()

    def load_feed(self, query=''):
        def work():
            try:
                data = json.loads(self.call('/videos?' + urllib.parse.urlencode({'q': query})))
                Clock.schedule_once(lambda dt: self.render(data), 0)
            except Exception as exc:
                Clock.schedule_once(lambda dt: self.popup('Feed error: ' + str(exc)), 0)
        threading.Thread(target=work, daemon=True).start()

    def render(self, videos):
        grid = self.root.get_screen('home').ids.items
        grid.clear_widgets()
        for video in videos:
            item = BoxLayout(orientation='vertical', size_hint_y=None, height=105, padding=6)
            mb = max(1, video['size'] // 1048576) if video['size'] >= 1048576 else 1
            item.add_widget(Label(text=f"[b]{video['title']}[/b]\nby {video['username']} • ~{mb} MB", markup=True))
            button = Button(text='▶ Watch', size_hint_y=None, height=42)
            button.bind(on_release=lambda _button, selected=video: self.play(selected))
            item.add_widget(button)
            grid.add_widget(item)
        self.root.get_screen('home').ids.status.text = f'{len(videos)} videos'

    def play(self, video):
        self.current = video
        player = self.root.get_screen('player')
        player.ids.title.text = video['title']
        player.ids.vid.source = API_BASE_URL.rstrip('/') + video['stream_url']
        player.ids.vid.state = 'play'
        self.root.current = 'player'

    def stop_and_back(self):
        player = self.root.get_screen('player')
        player.ids.vid.state = 'stop'
        player.ids.vid.source = ''
        self.root.current = 'home'

    def pick_upload(self):
        if platform == 'android':
            self.request_android_permissions()
        try:
            from plyer import filechooser
            filechooser.open_file(on_selection=self.upload_selected)
        except Exception as exc:
            self.popup('File picker error: ' + str(exc))

    def upload_selected(self, selection):
        if not selection:
            return
        selected_path = selection[0]
        Clock.schedule_once(lambda dt: self._show_upload_popup(selected_path), 0)

    def _show_upload_popup(self, selected_path):
        box = BoxLayout(orientation='vertical', padding=8, spacing=8)
        title = TextInput(hint_text='Video title', multiline=False, size_hint_y=None, height=45)
        description = TextInput(hint_text='Description', size_hint_y=None, height=70)
        button = Button(text='Upload', size_hint_y=None, height=45)
        box.add_widget(title)
        box.add_widget(description)
        box.add_widget(button)
        popup = Popup(title='Upload video', content=box, size_hint=(.9, .55))
        def submit(*_args):
            if not title.text.strip():
                self.popup('Title required')
                return
            popup.dismiss()
            self.root.get_screen('home').ids.status.text = 'Uploading video...'
            threading.Thread(target=self.upload, args=(selected_path, title.text, description.text), daemon=True).start()
        button.bind(on_release=submit)
        popup.open()

    def upload(self, path, title, description):
        try:
            boundary = 'PTVideoBoundary'
            mime = mimetypes.guess_type(path)[0] or 'video/mp4'
            body = self.multipart({'title': title, 'description': description}, boundary)
            body = body[:-len((f'--{boundary}--\r\n').encode('utf-8'))]
            safe_name = os.path.basename(path) or 'video.mp4'
            body += (f'--{boundary}\r\nContent-Disposition: form-data; name="video"; filename="{safe_name}"\r\nContent-Type: {mime}\r\n\r\n').encode('utf-8')
            body += Path(path).read_bytes()
            body += (f'\r\n--{boundary}--\r\n').encode('utf-8')
            self.call('/videos/upload', 'POST', body, {'Content-Type': 'multipart/form-data; boundary=' + boundary})
            Clock.schedule_once(lambda dt: (self.popup('Upload successful!'), self.load_feed()), 0)
        except Exception as exc:
            Clock.schedule_once(lambda dt: (self.popup('Upload failed: ' + str(exc)), setattr(self.root.get_screen('home').ids.status, 'text', 'Upload failed')), 0)

    def download_current(self):
        if not self.current:
            return
        self.popup('Downloading started...')
        def work():
            try:
                data = self.call(self.current['download_url'])
                folder = str(Path.home() / 'Downloads' / 'PravanshuTube')
                if platform == 'android':
                    try:
                        from android.storage import primary_external_storage_path
                        folder = os.path.join(primary_external_storage_path(), 'Download', 'PravanshuTube')
                    except Exception:
                        if self.user_data_dir:
                            folder = os.path.join(self.user_data_dir, 'Downloads')
                os.makedirs(folder, exist_ok=True)
                clean_title = ''.join(c for c in self.current['title'] if c.isalnum() or c in ' _-').strip()[:60] or 'video'
                path = os.path.join(folder, clean_title + '.mp4')
                with open(path, 'wb') as output:
                    output.write(data)
                Clock.schedule_once(lambda dt: self.popup('Saved to:\n' + path), 0)
            except Exception as exc:
                Clock.schedule_once(lambda dt: self.popup('Download failed: ' + str(exc)), 0)
        threading.Thread(target=work, daemon=True).start()

if __name__ == '__main__':
    PravanshuTube().run()
