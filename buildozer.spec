[app]
title = McLaren Rally
package.name = mclarenrally
package.domain = org.mclaren
source.dir = .
source.include_exts = py,png,jpg,kv,atlas
version = 0.1
requirements = python3,kivy
orientation = landscape
fullscreen = 0

[buildozer]
log_level = 2
warn_on_root = 1

[android]
api = 33
minapi = 21
permissions = INTERNET
