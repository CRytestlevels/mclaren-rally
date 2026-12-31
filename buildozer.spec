[app]
title = McLaren Rally
package.name = mclarenrally
package.domain = org.mclaren
source.dir = .
source.include_exts = py,png,jpg,kv,atlas
version = 0.1
requirements = python3,kivy==2.3.0
orientation = landscape
fullscreen = 1
android.api = 30
android.minapi = 21
android.ndk = 25b
android.archs = arm64-v8a, armeabi-v7a
android.permissions = INTERNET
android.accept_sdk_license = True
android.skip_update = True
p4a.branch = v2024.01.21

[buildozer]
log_level = 2
warn_on_root = 0
