#!/bin/sh
set -eu

# The caller supplies a new directory so existing images cannot be replaced.
mkdir "${1:?Usage: sh masked-edit.sh NEW_OUTPUT_DIR}"
cd "$1"

if command -v magick >/dev/null 2>&1; then
    imagemagick=magick
else
    imagemagick=convert
fi

cat > region.svg <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" width="160" height="80" viewBox="0 0 160 80">
  <rect width="160" height="80" fill="black"/>
  <path d="M68 0 C86 22 86 58 68 80 H160 V0Z" fill="white"/>
</svg>
SVG

"$imagemagick" -size 160x80 gradient:'#ee784d-#2b68b3' \
    -fill '#e8bf4b' -draw 'circle 36,40 54,40' PNG24:source.png
"$imagemagick" region.svg -alpha off -colorspace Gray -blur 0x1 PNG8:mask.png
"$imagemagick" source.png \( +clone -colorspace Gray -colorspace sRGB \) \
    mask.png -compose over -composite PNG24:edited.png
