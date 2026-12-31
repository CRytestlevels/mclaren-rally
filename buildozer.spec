[app]
title = McLaren Rally
package.name = mclarenrally
package.domain = org.mclaren
source.dir = .
source.include_exts = py,png,jpg,kv,atlas
version = 0.1
requirements = python3,kivy==2.2.1
orientation = landscape
fullscreen = 0
android.api = 33
android.minapi = 21
android.build_tools_version = 35.0.0
android.archs = arm64-v8a, armeabi-v7a
android.permissions = INTERNET
android.accept_sdk_license = True
android.allow_backup = True
android.skip_update = True
p4a.branch = v2024.01.21

[buildozer]
log_level = 2
warn_on_root = 1
