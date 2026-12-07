[app]
title = Solo System AI
package.name = solosystemai
package.domain = org.solo.system
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json
version = 1.0
requirements = python3,kivy,pillow,google-genai,certifi,urllib3,idna,charset-normalizer
orientation = portrait
fullscreen = 0
android.permissions = INTERNET,SYSTEM_ALERT_WINDOW,RECEIVE_BOOT_COMPLETED,WAKE_LOCK
android.api = 33
android.minapi = 24

[buildozer]
log_level = 2
warn_on_root = 1
