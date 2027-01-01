"""Writes the J seals and favicons. The sharing images come from make_share.py.

    python tools/make_icons.py      (run from the project folder, after npm install)
"""
from PIL import Image

import make_logo

# The J, as a flat transparent vector for the browser tab. Bolder so it survives 16 pixels on light or dark tabs.
points, width = make_logo.outline(weight=1.55)
scale = 0.56
path = make_logo.svg_path((points - [width / 2, 50]) * scale + 32)
open("public/favicon.svg", "w", encoding="utf-8", newline="\n").write(
    f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#a37b36" />
      <stop offset=".5" stop-color="#d9b563" />
      <stop offset="1" stop-color="#f3dca2" />
    </linearGradient>
  </defs>
  <path d="{path}" fill="url(#g)" stroke="#7c5c26" stroke-width="0.9" stroke-linejoin="round" />
</svg>
"""
)

# The marble seals in the header, three times their display size.
for name, dark in (("seal-white", False), ("seal-black", True)):
    make_logo.seal((384, 480), dark, weight=1.45, rim_width=11, fill=0.76).resize((120, 150), Image.LANCZOS).save(f"public/img/{name}.webp", quality=92, method=6)

make_logo.transparent_glyph(512, weight=1.15, fill=0.82).save("public/android-chrome-512x512.png", optimize=True)
make_logo.transparent_glyph(192, weight=1.25, fill=0.84).save("public/android-chrome-192x192.png", optimize=True)
make_logo.transparent_glyph(180, weight=1.25, fill=0.84).save("public/apple-touch-icon.png", optimize=True)
sizes = [make_logo.transparent_glyph(px, weight=w, fill=0.90) for px, w in ((48, 1.45), (32, 1.65), (16, 2.0))]
sizes[0].save("public/favicon.ico", sizes=[(48, 48), (32, 32), (16, 16)], append_images=sizes[1:])
print("icons written")
