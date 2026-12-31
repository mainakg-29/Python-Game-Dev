[app]
title = Gravity Flip Runner
package.name = gravityfliprunner
package.domain = org.gamedev
source.dir = app_src
source.include_exts = py,png,jpg,ico,json
version = 1.0.0
requirements = python3,pygame-ce
orientation = landscape
fullscreen = 1

# Android settings
android.api = 33
android.minapi = 21
android.archs = arm64-v8a
android.allow_backup = True
android.accept_sdk_license = True
android.skip_update = True

[buildozer]
log_level = 2
warn_on_root = 1
