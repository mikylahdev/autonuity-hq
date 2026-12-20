#!/bin/sh
# AUTONUITY™ HQ · makes the HQ app icon, AUTONUITY_HQ_Night_Sky.icns.
# Thu Dec 17, 2026, at your request: "make me a new desktop shortcut icon for HQ and update it so it has
# the logo and beautiful mountains or stars".
#
# The picture is one full-bleed square; macOS rounds it into the app-icon shape itself.
#   Behind:   the HQ night scenery, the lowest square of Brand_Assets/Scenery/landscape-mobile-863.jpg
#             (aurora, mountains and the lake), with a few faint stars added to its sky.
#   In front: the official symbol file, Brand_Assets/Originals/Luminous Cyan Star Compass Emblem.png,
#             scaled only and kept square on its own navy-to-blue background (Brand_Identity.md: never
#             redrawn, recoloured or cropped), with the HQ Today header's halo, glow and 1 px line around it.
# The 16 and 32 pixel sizes show the symbol larger, so it can still be seen.
#
# This only makes the icon file. Copying it into Brand_Assets/Icons and rebuilding the app are separate,
# deliberate steps (build_app.sh copies Brand_Assets/Icons/AUTONUITY_HQ_Night_Sky.icns byte for byte).
# Usage: sh make_icon.sh /path/to/an/empty/folder
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
HQ=$(cd "$HERE/../.." && pwd)
OUT=${1:?name an empty folder to make the icon in}
B="$HQ/01_Company_Brain/Brand_Assets"
SYM="$B/Originals/Luminous Cyan Star Compass Emblem.png"
SC="$B/Scenery/landscape-mobile-863.jpg"
if [ -e "$OUT/HQ.iconset" ]; then echo "STOP: $OUT/HQ.iconset exists already; choose an empty folder." >&2; exit 1; fi
mkdir -p "$OUT/HQ.iconset"
xcrun swiftc -O -swift-version 5 -o "$OUT/render_icon" "$HERE/render_icon.swift"
FULL="--crop 0,909,863 --tile 0.45 --cy 0.385 --halo 1.35 --stars 70"
SMALL="--crop 0,909,863 --tile 0.64 --cy 0.44 --halo 1.2 --stars 0"
r() { "$OUT/render_icon" --scenery "$SC" --symbol "$SYM" --size "$1" --out "$OUT/HQ.iconset/$2" $3 >/dev/null; }
r 16 icon_16x16.png "$SMALL"
r 32 icon_16x16@2x.png "$SMALL"
r 32 icon_32x32.png "$SMALL"
r 64 icon_32x32@2x.png "$FULL"
r 128 icon_128x128.png "$FULL"
r 256 icon_128x128@2x.png "$FULL"
r 256 icon_256x256.png "$FULL"
r 512 icon_256x256@2x.png "$FULL"
r 512 icon_512x512.png "$FULL"
r 1024 icon_512x512@2x.png "$FULL"
iconutil -c icns "$OUT/HQ.iconset" -o "$OUT/AUTONUITY_HQ_Night_Sky.icns"
echo "made $OUT/AUTONUITY_HQ_Night_Sky.icns"
