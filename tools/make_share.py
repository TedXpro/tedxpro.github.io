"""Writes the images that chat apps and search engines show for each page.

    python tools/make_share.py                     (run from the project folder, after npm install)
    python tools/make_share.py --studio <folder>   (the same for the AI Game Studio pages)

Each page gets a wide one for links (1200 by 630) and a square one without words for search results.
"""
import glob
import io
import json
import math
import os
import random
import re
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

FONTS = "node_modules/@fontsource-variable"
S = 2  # drawn at twice the size, then reduced
W, H, SQUARE = 1200 * S, 630 * S, 900 * S
INK, GOLD = (28, 28, 30), (197, 160, 89)


def font(path, weight):
    f = instantiateVariableFont(TTFont(f"{FONTS}/{path}"), {"wght": weight})
    f.flavor = None
    data = io.BytesIO()
    f.save(data)
    return data.getvalue()


CINZEL = font("cinzel/files/cinzel-latin-wght-normal.woff2", 600)
SANS = font("plus-jakarta-sans/files/plus-jakarta-sans-latin-wght-normal.woff2", 500)
SANS_BOLD = font("plus-jakarta-sans/files/plus-jakarta-sans-latin-wght-normal.woff2", 600)


def face(data, px):
    return ImageFont.truetype(io.BytesIO(data), px)


def carve(img, mask, colour=(74, 50, 18)):
    """Cut letters into the stone: a dark gold fill, a shadow above and a lit lip below."""
    d = max(1, img.width // 900)
    soft = mask.filter(ImageFilter.GaussianBlur(d * 0.8))
    lip = ImageChops.subtract(ImageChops.offset(soft, d, d), soft)
    img = Image.composite(Image.new("RGB", img.size, (255, 255, 255)), img, lip.point(lambda v: int(v * 0.8)))
    img = Image.composite(Image.new("RGB", img.size, colour), img, mask)
    inner = ImageChops.multiply(mask, ImageChops.invert(ImageChops.offset(soft, d, d * 2)))
    return Image.composite(Image.new("RGB", img.size, (28, 18, 6)), img, inner.point(lambda v: int(v * 0.75)))


def spaced(f, text, track):
    return sum(f.getlength(c) for c in text) + track * f.size * (len(text) - 1)


def put(draw, x, y, text, f, track, fill=255):
    for c in text:
        draw.text((x, y), c, font=f, fill=fill, anchor="ls")
        x += f.getlength(c) + track * f.size


def wrap(text, width, measure):
    lines = [""]
    for word in text.split():
        longer = f"{lines[-1]} {word}".strip()
        if measure(longer) <= width or not lines[-1]:
            lines[-1] = longer
        else:
            lines.append(word)
    return lines


def balanced(text, width, measure):
    """The same number of lines, as even as possible, so no word is left alone."""
    lines = wrap(text, width, measure)
    while len(tighter := wrap(text, width := width - 4 * S, measure)) == len(lines) and max(map(measure, tighter)) <= width:
        lines = tighter
    return lines


def fit(text, width, height, track=0.03, largest=84):
    """The largest carved size at which a title fits its space."""
    for px in range(largest * S, 30 * S, -S):
        f = face(CINZEL, px)
        measure = lambda t: spaced(f, t, track)
        lines = balanced(text, width, measure)
        if len(lines) * px * 1.16 <= height and max(map(measure, lines)) <= width:
            return f, lines
    raise ValueError(f"no room for {text!r}")


def cover(img, size, centre=(0.5, 0.5)):
    k = max(size[0] / img.width, size[1] / img.height)
    img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
    x, y = (round((img.width - size[0]) * centre[0]), round((img.height - size[1]) * centre[1]))
    return img.crop((x, y, x + size[0], y + size[1]))


def stone(path):
    return Image.open(path).convert("RGB")


# The torn gold leaf of src/scripts/leaf.js, in the same colours.
def sprites(rng, count=18, px=288):
    made = []
    for _ in range(count):
        corners = 9 + rng.randrange(4)
        shape = []
        for i in range(corners):
            a, r = (i + (rng.random() - 0.5) * 0.7) / corners * math.tau, px * (0.33 + rng.random() * 0.14)
            shape.append((px / 2 + math.cos(a) * r, px / 2 + math.sin(a) * r))
        folds = [(rng.random() * px, rng.random() * px, rng.random() * math.pi, (5 + rng.random() * 12) * px / 72, rng.random()) for _ in range(4)]
        tilt = math.degrees(rng.random() * math.pi)

        def paint(stops, light, dark):
            strip = Image.new("RGB", (len(stops), 1))
            strip.putdata([tuple(int(s[i : i + 2], 16) for i in (1, 3, 5)) for s in stops])
            leaf = strip.resize((px * 2, px * 2), Image.BILINEAR).rotate(-tilt, Image.BICUBIC).crop((px // 2, px // 2, px // 2 + px, px // 2 + px)).convert("RGBA")
            for x, y, a, w, k in folds:
                band, dx, dy = Image.new("RGBA", leaf.size), math.cos(a) * px * 2, math.sin(a) * px * 2
                ImageDraw.Draw(band).line((x - dx, y - dy, x + dx, y + dy), fill=light if k > 0.45 else dark, width=round(w))
                leaf = Image.alpha_composite(leaf, band)
            edge = Image.new("RGBA", leaf.size)
            ImageDraw.Draw(edge).line([*shape, shape[0]], fill=dark, width=6)
            leaf = Image.alpha_composite(leaf, edge)
            mask = Image.new("L", leaf.size)
            ImageDraw.Draw(mask).polygon(shape, fill=255)
            leaf.putalpha(mask)
            return leaf

        made.append(
            (
                paint(["#9a7431", "#C5A059", "#ead08f", "#b98f43", "#8E6E3E"], (250, 232, 182, 107), (96, 66, 22, 87)),
                paint(["#8d8880", "#aaa59b", "#98938a", "#7d7870"], (255, 255, 255, 51), (60, 56, 50, 64)),
                paint(["#fff3cf", "#ffffff", "#f6dfa2"], (255, 255, 255, 128), (255, 236, 190, 51)),
            )
        )
    return made


def faded(img, alpha):
    img = img.copy()
    img.putalpha(img.getchannel("A").point(lambda v: round(v * alpha)))
    return img


def gild(img, points, box):
    """Lay a picture of flakes, given in a 560 by 560 space, onto the stone."""
    rng = random.Random(23)
    leaves, k = sprites(rng), box[2] / 560
    layer, shade = Image.new("RGBA", img.size), Image.new("L", img.size)
    draw = ImageDraw.Draw(shade)
    flakes = [(box[0] + x * k, box[1] + y * k, r * k, gold, rng.random() * math.tau) for x, y, r, gold in points]
    for x, y, r, _, _ in flakes:
        draw.ellipse((x - r * 0.82, y - r * 0.68, x + r * 1.38, y + r * 1.52), fill=120)
    img = Image.composite(Image.new("RGB", img.size, (70, 50, 20)), img, shade.filter(ImageFilter.GaussianBlur(3 * k)))
    for i, (x, y, r, gold, turn) in enumerate(flakes):
        size = max(3, round(r * 2.5))
        shine = max(0, math.cos(turn * 2 + points[i][0] / 140 - points[i][1] / 280 + 2.7)) ** 8 * gold * 0.85
        gilt, dull, glint = leaves[i % len(leaves)]
        for leaf, alpha in ((dull, 1 if gold < 0.98 else 0), (gilt, gold), (glint, shine)):
            if alpha > 0.02:
                piece = faded(leaf.resize((size, size), Image.LANCZOS).rotate(math.degrees(turn), Image.BICUBIC, expand=True), alpha)
                layer.alpha_composite(piece, (max(0, round(x - piece.width / 2)), max(0, round(y - piece.height / 2))))
    img = img.convert("RGBA")
    img.alpha_composite(layer)
    return img.convert("RGB")


def calm(img, strength):
    """Fade the veins on the left, so they don't run through the words."""
    fade = Image.linear_gradient("L").rotate(90).resize((W // 4, H))
    veil = Image.new("L", img.size)
    veil.paste(255, (0, 0, W * 3 // 8, H))
    veil.paste(ImageChops.invert(fade), (W * 3 // 8, 0))
    return Image.composite(Image.new("RGB", img.size, (248, 247, 244)), img, veil.point(lambda v: int(v * strength)))


def caption(img, title, line, by="Yohannes Woldeyes", width=540):
    """The title carved on the left, one line of result under it, and whose work it is."""
    left, width = 72 * S, width * S
    f, lines = fit(title.upper(), width, 290 * S)
    small, step = face(SANS, 27 * S), round(f.size * 1.16)
    under = balanced(line, width, small.getlength)
    tall = len(lines) * step + 50 * S + len(under) * 38 * S
    y = (H - 78 * S - tall) // 2 + 20 * S
    mask = Image.new("L", img.size)
    for i, text in enumerate(lines):
        put(ImageDraw.Draw(mask), left, y + round(f.size * 0.86) + i * step, text, f, 0.03)
    img = carve(img, mask)
    draw = ImageDraw.Draw(img)
    y += len(lines) * step + 20 * S
    draw.rectangle((left, y, left + 64 * S, y + 2 * S), fill=GOLD)
    for i, text in enumerate(under):
        draw.text((left, y + (44 + i * 38) * S), text, font=small, fill=INK, anchor="ls")
    seal = Image.open("public/img/seal-white.webp").convert("RGBA").resize((40 * S, 50 * S), Image.LANCZOS)
    img.paste(seal, (left, H - 84 * S), seal)
    put(draw, left + 54 * S, H - 51 * S, by, face(CINZEL, 22 * S), 0.04, INK)
    return img


def save(img, size, path):
    img.resize(size, Image.LANCZOS).save(path, quality=86, optimize=True, progressive=True)
    print(f"{path}  {os.path.getsize(path) // 1024} KB")


def leaf_page(points, title, line, path, by="Yohannes Woldeyes"):
    wall = stone("public/img/wall-baked.webp")
    save(caption(gild(calm(cover(wall, (W, H)), 0.72), points, (632 * S, 42 * S, 546 * S)), title, line, by), (1200, 630), f"{path}.jpg")
    if points:
        save(gild(cover(wall, (SQUARE, SQUARE), (0.42, 0.5)), points, (40 * S, 40 * S, 820 * S)), (900, 900), f"{path}-square.jpg")


def product_page(image, title, line, path):
    plinth = stone(f"public{image}")
    wide = plinth.crop((250, 190, 1810, 1009)).resize((W, H), Image.LANCZOS)
    save(caption(calm(wide, 0.35), title, line, width=440), (1200, 630), f"{path}.jpg")
    save(plinth.crop((840, 200, 1640, 1000)).resize((SQUARE, SQUARE), Image.LANCZOS), (900, 900), f"{path}-square.jpg")


def home(path):
    img = cover(stone("public/img/slab-baked.webp"), (W, H), (0.5, 0.5))
    f = face(CINZEL, 136 * S)
    for i, line in enumerate(("YOHANNES", "WOLDEYES")):
        mask = Image.new("L", img.size)
        put(ImageDraw.Draw(mask), (W - spaced(f, line, 0.06)) / 2, (262 + i * 148) * S, line, f, 0.06)
        img = carve(img, mask)
    draw, sans, text = ImageDraw.Draw(img), face(SANS_BOLD, 30 * S), "Software Engineer · Applied AI & ML"
    half = draw.textlength(text, font=sans) / 2 + 30 * S
    draw.rectangle((W / 2 - half, 486 * S, W / 2 + half, 552 * S), fill=(248, 247, 244), outline=GOLD, width=2 * S)
    draw.text((W / 2, 519 * S), text, font=sans, fill=INK, anchor="mm")
    save(img, (1200, 630), f"{path}.jpg")

    # The portrait in its arch, framed in gold on the same slab.
    img = cover(stone("public/img/slab-baked.webp"), (SQUARE, SQUARE), (0.5, 0.5))
    box = (170 * S, 90 * S, 730 * S, 810 * S)

    def arch(grow):
        mask = Image.new("L", img.size)
        x0, y0, x1, y1 = box[0] - grow, box[1] - grow, box[2] + grow, box[3] + grow
        draw = ImageDraw.Draw(mask)
        draw.ellipse((x0, y0, x1, y0 + x1 - x0), fill=255)
        draw.rectangle((x0, y0 + (x1 - x0) // 2, x1, y1), fill=255)
        return mask

    shadow = ImageChops.offset(arch(12 * S), 8 * S, 14 * S).filter(ImageFilter.GaussianBlur(14 * S)).point(lambda v: int(v * 0.4))
    img = Image.composite(Image.new("RGB", img.size, (50, 36, 14)), img, shadow)
    img.paste((248, 247, 244), mask=arch(12 * S))
    img.paste(GOLD, mask=ImageChops.subtract(arch(12 * S), arch(7 * S)))
    person = Image.new("RGB", img.size)
    person.paste(cover(stone("public/img/yohannes.webp"), (box[2] - box[0], box[3] - box[1]), (0.5, 0)), box[:2])
    img.paste(person, mask=arch(0))
    save(img, (900, 900), f"{path}-square.jpg")


def facts(path):
    """The plain values at the top of a project's Markdown file."""
    top = open(path, encoding="utf-8").read().split("---")[1]
    found = {k: v.strip().strip("\"'") for k, v in re.findall(r"^(title|proof|share|scene):[ ]*(.+)$", top, re.M)}
    image = re.search(r"^image:\s*\n\s+src:[ ]*[\"']?([^\"'\s]+)", top, re.M) or re.search(r"^image:.*?src:[ ]*[\"']?([^\"',\s]+)", top, re.M)
    return found, image and image[1]


def arrow():
    """The studio's mark, filled with leaf."""
    shape, points = [(15, 8), (2, 14), (5, 8), (2, 2)], []
    mask = Image.new("1", (560, 560))
    ImageDraw.Draw(mask).polygon([(x * 34 - 9, y * 34 + 8) for x, y in shape], fill=1)
    for row in range(34):
        for col in range(34):
            x, y = 12 + col * 17 + (row % 2) * 8, 12 + row * 17
            if x < 560 and y < 560 and mask.getpixel((x, y)):
                points.append((x, y, 10.5, 1))
    return points


STUDIO = [
    ("home", "AI Game Studio", "Five games whose characters learn, plan or talk for themselves", None),
    ("hunt", "Outrun the trained pack", "Three hunters that learned to work together", "pack"),
    ("quoridor", "Play Quoridor against a self-taught AI", "It learned from 28,000 games against itself", "board"),
    ("drone", "Race the trained drone", "It taught itself to collect gold and avoid mines", "arena"),
    ("inn", "Mystery at the Grey Heron", "Four suspects played by a small language model", "notebook"),
    ("squad", "Watch a squad plan its attack", "Nobody scripts them: each plans its own actions", "routes"),
]


def jobs():
    points = json.loads(subprocess.run(["node", "tools/leaf_points.mjs", "560", "560"], capture_output=True, text=True, check=True).stdout)
    if "--studio" in sys.argv:
        folder = sys.argv[sys.argv.index("--studio") + 1]
        for page, title, line, scene in STUDIO:
            yield leaf_page, (points[scene] if scene else arrow(), title, line, f"{folder}/{page}", "by Yohannes Woldeyes")
        return
    yield home, ("public/share/home",)
    for path in sorted(glob.glob("src/content/projects/*.md")):
        found, image = facts(path)
        line, out = found.get("share", found["proof"]), f"public/share/{os.path.basename(path)[:-3]}"
        yield (product_page, (image, found["title"], line, out)) if image else (leaf_page, (points[found["scene"]], found["title"], line, out))


if __name__ == "__main__":
    os.makedirs(sys.argv[-1] if "--studio" in sys.argv else "public/share", exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        for done in [pool.submit(make, *details) for make, details in jobs()]:
            done.result()
