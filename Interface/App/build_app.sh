#!/bin/sh
# AUTONUITY™ HQ · builds "AUTONUITY HQ.app" (your HQ in its own window) from AUTONUITY_HQ.swift, into the folder you name.
# The icon is copied byte for byte from 01_Company_Brain/Brand_Assets/Icons/AUTONUITY_HQ_Night_Sky.icns (since Thu Dec 17, 2026,
# at your request): the official symbol, scaled only, over the HQ's night scenery. make_icon.sh makes it.
# Since Fri Dec 18, 2026 (the founder: "Update our desktop icon and favicon to the attached"): AUTONUITY_HQ_Aurora.icns, the founder's
# own artwork (Originals/Aurora North Star HQ icon.png), scaled only by render_aurora_icon.swift. The Night Sky icon stays in Icons/.
# Since Fri Dec 18, 2026, about 18:30 (the founder: "update the icon and favicon to this"): AUTONUITY_HQ_Refined.icns, from
# Originals/AUTONUITY_HQ_Refined_Icon.png, the same way. The Aurora icon stays in Icons/.
# Since Fri Dec 18, 2026, about 18:45 (the founder: "actually just update it to this and then update it within the HQ too"):
# AUTONUITY_HQ_Midnight.icns, from Originals/Midnight North Star Glass Icon.png. The earlier icons stay in Icons/.
# This only builds. Putting the app on the Desktop is a separate, deliberate step.
# Usage: sh build_app.sh /path/to/an/empty/folder
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
HQ=$(cd "$HERE/../.." && pwd)
OUT=${1:?name an empty folder to build into}
APP="$OUT/AUTONUITY HQ.app"
ICON="$HQ/01_Company_Brain/Brand_Assets/Icons/AUTONUITY_HQ_Midnight_Full.icns"   # full square: macOS 26 rounds it; margins get a grey plate
if [ -e "$APP" ]; then echo "STOP: $APP exists already; choose an empty folder." >&2; exit 1; fi
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
xcrun swiftc -swift-version 5 -O -target arm64-apple-macos13.0 -framework AppKit -framework WebKit -framework UniformTypeIdentifiers -framework PDFKit \
  -o "$APP/Contents/MacOS/AUTONUITY HQ" "$HERE/AUTONUITY_HQ.swift"
cp "$HERE/Info.plist" "$APP/Contents/Info.plist"
printf 'APPL????' > "$APP/Contents/PkgInfo"
cp "$ICON" "$APP/Contents/Resources/AppIcon.icns"
cmp "$ICON" "$APP/Contents/Resources/AppIcon.icns"
plutil -lint "$APP/Contents/Info.plist" >/dev/null
codesign --force --sign - --timestamp=none "$APP"
codesign --verify --strict "$APP"
echo "built $APP"
