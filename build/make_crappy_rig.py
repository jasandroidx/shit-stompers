"""Split each Crappy state into an animation rig.

The game shows Crappy as one flat PNG per state, so his eyes cannot move and he
cannot blink. This takes the same art the build already uses and cuts it into
aligned layers at the same 200px crop `build.py` makes:

  <state>_body.png  - Crappy with blank (sclera-white) eyes, eye rims intact
  <state>_iris.png  - irises, pupils and highlights, transparent elsewhere
  <state>_lid.png   - eyelids shaped to the eye, skin sampled from just above it

Layers are shaped from the eye's real outline (the white sclera blob plus
everything it encloses), not a bounding box, so a moved iris never shows a white
rectangle and a blink never pastes a square onto his forehead.

`sleepy` has his eyes closed already: there is no iris to move and no lid to
close, so it ships as a body only and the page gives it a breathing loop.

Run: python3 build/make_crappy_rig.py   (writes assets/sprites/rig/)
"""
import json
import os
from collections import deque

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPRITES = os.path.join(ROOT, "assets", "sprites")
OUT_DIR = os.path.join(SPRITES, "rig")
SIZE = 200
CLIP_RADIUS = 0.72      # share of the eye radius the moving iris may occupy

STATES = [
    ("plain", "media-generation-crappy-tile-plain-0-"),
    ("excited", "media-generation-crappy-tile-excited-0-"),
    ("sleepy", "media-generation-crappy-tile-sleepy-0-"),
]


def load_like_build(prefix):
    """Exactly the crop build.py's cutout() produces for these tiles."""
    hits = [f for f in os.listdir(SPRITES) if f.startswith(prefix)]
    im = Image.open(os.path.join(SPRITES, hits[0])).convert("RGBA")
    for xy in [(0, 0), (im.width - 1, 0), (0, im.height - 1), (im.width - 1, im.height - 1)]:
        ImageDraw.floodfill(im, xy, (0, 0, 0, 0), thresh=40)
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    im.thumbnail((SIZE, SIZE), Image.LANCZOS)
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    canvas.paste(im, ((SIZE - im.width) // 2, (SIZE - im.height) // 2))
    return canvas


def is_sclera(px):
    r, g, b, a = px
    return a > 200 and r > 196 and g > 196 and b > 196 and abs(r - b) < 26


def components(im, pred):
    w, h = im.size
    seen = [[False] * w for _ in range(h)]
    px = im.load()
    out = []
    for y in range(h):
        for x in range(w):
            if seen[y][x] or not pred(px[x, y]):
                continue
            q = deque([(x, y)])
            seen[y][x] = True
            pts = []
            while q:
                cx, cy = q.popleft()
                pts.append((cx, cy))
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < w and 0 <= ny < h and not seen[ny][nx] and pred(px[nx, ny]):
                        seen[ny][nx] = True
                        q.append((nx, ny))
            out.append(pts)
    return out


def fill_holes(mask, w, h):
    """Everything not reachable from the border counts as inside."""
    outside = [[False] * w for _ in range(h)]
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if not mask[y][x] and not outside[y][x]:
                outside[y][x] = True
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if not mask[y][x] and not outside[y][x]:
                outside[y][x] = True
                q.append((x, y))
    while q:
        cx, cy = q.popleft()
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if 0 <= nx < w and 0 <= ny < h and not mask[ny][nx] and not outside[ny][nx]:
                outside[ny][nx] = True
                q.append((nx, ny))
    return [[not outside[y][x] for x in range(w)] for y in range(h)]


def erode(mask, w, h, n=2):
    m = mask
    for _ in range(n):
        nxt = [[False] * w for _ in range(h)]
        for y in range(1, h - 1):
            for x in range(1, w - 1):
                if m[y][x] and m[y - 1][x] and m[y + 1][x] and m[y][x - 1] and m[y][x + 1]:
                    nxt[y][x] = True
        m = nxt
    return m


def split(prefix, name):
    art = load_like_build(prefix)
    w, h = art.size
    px = art.load()
    art.save(os.path.join(OUT_DIR, name + "_body.png"), optimize=True)

    blobs = [b for b in components(art, is_sclera) if len(b) > 120]
    if len(blobs) != 2:
        print("%s: %d open eyes, shipping the body alone" % (name, len(blobs)))
        return None
    blobs.sort(key=lambda b: sum(p[0] for p in b) / len(b))

    body = art.copy()
    iris = Image.new("RGBA", art.size, (0, 0, 0, 0))
    lid = Image.new("RGBA", art.size, (0, 0, 0, 0))
    bp, ip, lp = body.load(), iris.load(), lid.load()

    # A circle fitted inside the white, rather than the sclera's own outline:
    # the excited eyes are a thin white crescent around a big iris, so a ring
    # mask leaves almost nothing after erosion (measured: 31 px of 199).
    boxes = []
    for blob in blobs:
        xs = [p[0] for p in blob]
        ys = [p[1] for p in blob]
        cx = (min(xs) + max(xs)) / 2.0
        cy = (min(ys) + max(ys)) / 2.0
        rad = max(max(xs) - min(xs), max(ys) - min(ys)) / 2.0 * 0.92

        mask = [[False] * w for _ in range(h)]
        for y in range(h):
            for x in range(w):
                if (x - cx) ** 2 + (y - cy) ** 2 <= rad * rad:
                    mask[y][x] = True

        holes, irises = [], []
        for y in range(h):
            for x in range(w):
                if not mask[y][x]:
                    continue
                p = px[x, y]
                if p[3] < 40:
                    continue
                holes.append((x, y))
                if not is_sclera(p):
                    irises.append((x, y))

        white = sorted(px[x, y][0] for (x, y) in holes if is_sclera(px[x, y])) or [255]
        fill = (white[len(white) // 2],) * 3 + (255,)
        for (x, y) in holes:
            bp[x, y] = fill
        for (x, y) in irises:
            ip[x, y] = px[x, y]

        # The lid is the skin from just above the eye, mirrored downward around the
        # eye's top edge. Sampling straight down would pull in the body's blanked
        # white sclera for the lower half; mirroring is always outside the eye and
        # its gradient is continuous at the seam.
        top, bottom = int(cy - rad), int(cy + rad)
        for y in range(max(0, top), min(h, bottom + 1)):
            # start clear of the rim and drift gently upward: mirrored rows near
            # top-1 pick up the eye's own dark rim and blue sclera shading
            sy = max(0, top - 4 - int((y - top) * 0.5))
            for x in range(w):
                if mask[y][x]:
                    lp[x, y] = px[x, sy]

        # Only the bottom arc gets a crease. A full outline around the eye reads
        # as goggles rather than a closed eyelid.
        ld_pre = ImageDraw.Draw(lid)
        ld_pre.arc([cx - rad, cy - rad, cx + rad, cy + rad], 18, 162,
                   fill=(74, 42, 20, 235), width=2)
        boxes.append([int(cx - rad), int(cy - rad), int(rad * 2), int(rad * 2)])

    body.save(os.path.join(OUT_DIR, name + "_body.png"), optimize=True)
    iris.save(os.path.join(OUT_DIR, name + "_iris.png"), optimize=True)
    lid.save(os.path.join(OUT_DIR, name + "_lid.png"), optimize=True)
    meta = {"top": min(b[1] for b in boxes), "size": SIZE, "boxes": boxes}
    print("%s: eyes %s" % (name, boxes))
    return meta


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    states = {}
    for name, prefix in STATES:
        states[name] = split(prefix, name)
    with open(os.path.join(OUT_DIR, "eyes.json"), "w") as fh:
        json.dump({"size": SIZE, "states": states}, fh, indent=1)
    for f in sorted(os.listdir(OUT_DIR)):
        p = os.path.join(OUT_DIR, f)
        print("  %-18s %s" % (f, str(os.path.getsize(p) // 1024) + " KB"))


if __name__ == "__main__":
    main()
