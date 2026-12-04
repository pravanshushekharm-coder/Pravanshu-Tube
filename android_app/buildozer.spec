[app]
title = Pravanshu Tube
package.name = pravanshutube
package.domain = com.pravanshu
source.dir = .
source.include_exts = py,kv,png,jpg,json
version = 0.1.3

# Fixed: Removed ffpyplayer (incompatible with FFmpeg 7 / libavcodec/avfft.h removal).
# Kivy uses Android native MediaPlayer via pyjnius on Android automatically!
requirements = python3,kivy==2.3.0,requests,urllib3,charset-normalizer,idna,certifi,plyer,pyjnius,openssl,sdl2_ttf,sdl2_image,sdl2_mixer

orientation = portrait
fullscreen = 0

# Permissions (including Android 13+ READ_MEDIA_VIDEO and Cleartext HTTP support)
android.permissions = INTERNET,ACCESS_NETWORK_STATE,READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,READ_MEDIA_VIDEO

# Stable SDK / NDK versions compatible with python-for-android
android.api = 34
android.minapi = 24
android.ndk_api = 24
android.ndk = 25b
android.archs = arm64-v8a
android.accept_sdk_license = True
android.allow_backup = True
android.enable_androidx = True

p4a.bootstrap = sdl2
p4a.branch = master

[buildozer]
log_level = 2
warn_on_root = 1
