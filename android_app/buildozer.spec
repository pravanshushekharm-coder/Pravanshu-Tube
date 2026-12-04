[app]
title = Pravanshu Tube
package.name = pravanshutube
package.domain = com.pravanshu
source.dir = .
source.include_exts = py,kv,png,jpg,json
version = 0.1.0
requirements = python3,kivy,requests,plyer,pyjnius
orientation = portrait
fullscreen = 0
android.permissions = INTERNET,READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,READ_MEDIA_VIDEO
android.api = 24
android.minapi = 24
android.archs = arm64-v8a
android.accept_sdk_license = True
p4a.bootstrap = sdl2
[buildozer]
log_level = 2
warn_on_root = 1
