#!/usr/bin/env python3
"""Muddy work-boot print over the SHIT tiles — DRAFT ONLY.

v6 changes that came out of looking at v5:
  * the sole is built from three rounded rectangles (forefoot, waist, heel), not a
    smooth width profile.  A work boot's print is angular; the smooth profile read
    as a peanut.
  * the print is smaller (62% of the block's diagonal) so the whole outline sits
    on cream and the shape can be read; at 88% the tile edges cut it apart.
  * the tile mask now includes the letter strokes (flood-filled), so mud over ink
    is multiplied and the letters stay darker than the mud on them.

Draft only: writes stomp-*.png here.  Nothing ships until Jason says yes.
"""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SRC = "shit-icon-source.jpg"
S, K = 512, 4
N = S * K
MUD_ON_INK = 0.74

# (t0, t1, half-width as a fraction of the print width, corner radius / length)
PARTS = [
    (0.020, 0.605, 0.490, 0.055),
    (0.500, 0.800, 0.312, 0.050),
    (0.720, 0.995, 0.396, 0.090),
]
BARS_FORE = [0.085, 0.190, 0.295, 0.400, 0.505]
BARS_HEEL = [0.775, 0.865, 0.950]


def fbm(h, w, seed, base=5, octaves=5, persistence=0.55):
    r = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32)
    amp, norm, gh = 1.0, 0.0, base
    for _ in range(octaves):
        gw = max(2, int(round(gh * w / h)))
        small = r.random((gh, gw)).astype(np.float32)
        up = np.asarray(
            Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC),
            np.float32) / 255.0
        out += up * amp
        norm += amp
        amp *= persistence
        gh *= 2
    return out / norm


def block_corners(tiles):
    ys, xs = np.where(tiles)
    x, y = xs.astype(np.float32), ys.astype(np.float32)
    out = {}
    for name, f in (("UR", x - y), ("LL", -(x - y)), ("LR", x + y), ("UL", -(x + y))):
        i = int(np.argmax(f))
        out[name] = (float(x[i]), float(y[i]))
    return out


def tiles_with_letters(tiles):
    """The cream plus the letters engraved in it: flood the outside, keep what's enclosed."""
    img = Image.fromarray((tiles * 255).astype(np.uint8), "L")
    pad = Image.new("L", (img.width + 2, img.height + 2), 0)
    pad.paste(img, (1, 1))
    ImageDraw.floodfill(pad, (0, 0), 128)
    filled = np.asarray(pad, np.uint8)[1:-1, 1:-1]
    return tiles | (filled == 0)


def main():
    src_img = Image.open(SRC).convert("RGB")
    if src_img.size != (S, S):
        src_img = src_img.resize((S, S), Image.LANCZOS)
    src_s = np.asarray(src_img, np.float32)
    src = np.asarray(src_img.resize((N, N), Image.LANCZOS), np.float32)

    tiles_s = src_s.sum(axis=2) > 430
    quad_s = tiles_with_letters(tiles_s)
    print(f"tile quad {quad_s.mean():.1%} of canvas vs cream {tiles_s.mean():.1%}")

    quad2 = np.asarray(Image.fromarray((quad_s * 255).astype(np.uint8)).resize(
        (N, N), Image.NEAREST), np.float32) > 127
    tm = np.asarray(Image.fromarray((quad_s * 255).astype(np.uint8)).resize(
        (N, N), Image.BILINEAR).filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255.0

    c = block_corners(tiles_s)
    (ux, uy), (lx, ly) = c["UR"], c["LL"]
    cx, cy = (ux + lx) / 2 * K, (uy + ly) / 2 * K
    diag = float(np.hypot(ux - lx, uy - ly))
    ROT = float(np.degrees(np.arctan2(-(uy - ly), ux - lx)))
    L = 0.62 * diag * K
    W = 0.44 * L
    print(f"block centre ({cx/K:.0f},{cy/K:.0f}) diagonal {diag:.0f}px at {ROT:.1f}deg "
          f"-> print {L/K:.0f}x{W/K:.0f}px")

    th = np.deg2rad(ROT)
    ux_, uy_ = float(np.cos(th)), float(-np.sin(th))
    vx_, vy_ = float(-np.sin(th)), float(-np.cos(th))
    Y, X = np.mgrid[0:N, 0:N].astype(np.float32)
    dx, dy = X - cx, Y - cy
    along = dx * ux_ + dy * uy_
    across = dx * vx_ + dy * vy_
    t = 0.5 - along / L
    u = across / W
    tl = np.clip(t, 0.0, 1.0)

    low = fbm(N, N, 23, base=6, octaves=4)
    grain = fbm(N, N, 11, base=44, octaves=4)
    speck = fbm(N, N, 33, base=170, octaves=3)

    # --- sole: union of rounded rectangles, then a small wobble -------------------
    def sdf_rect(t0, t1, wf, rf):
        ac = (0.5 - (t0 + t1) / 2) * L
        hx = (t1 - t0) / 2 * L
        wy = wf * W
        r = rf * L
        qx = np.abs(along - ac) - (hx - r)
        qy = np.abs(across) - (wy - r)
        return (np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2)
                + np.minimum(np.maximum(qx, qy), 0) - r)

    sdf = sdf_rect(*PARTS[0])
    for p in PARTS[1:]:
        sdf = np.minimum(sdf, sdf_rect(*p))
    sdf = sdf - (low - 0.5) * 0.012 * L
    inside = (sdf < 0) & (t >= 0) & (t <= 1)
    dist = -sdf

    a = inside.astype(np.float32)

    def bar(tc, curl, width):
        d = np.abs(t - (tc + curl * np.abs(u))) * L
        d /= np.sqrt(1.0 + (curl * 2.0 * u) ** 2)
        return np.clip(1.0 - d / width, 0.0, 1.0)

    gw = 0.0135 * L
    lug = np.zeros_like(t)
    for tc in BARS_FORE:
        lug = np.maximum(lug, bar(tc, 0.085, gw))
    for tc in BARS_HEEL:
        lug = np.maximum(lug, bar(tc, 0.040, gw))
    a *= (1.0 - 0.90 * lug)
    a *= np.clip(dist / (0.0030 * L), 0, 1)
    np.clip(a, 0, 1, out=a)

    # --- drips ------------------------------------------------------------------
    drip_img = Image.new("L", (N, N), 0)
    dd = ImageDraw.Draw(drip_img)
    r = np.random.default_rng(77)
    for p_t, p_u, run in ((0.24, -0.47, 0.115), (0.55, -0.42, 0.070),
                          (0.86, -0.10, 0.135), (0.70, -0.34, 0.050)):
        aa = (0.5 - p_t) * L
        ac = p_u * W
        x = cx + aa * ux_ + ac * vx_
        y = cy + aa * uy_ + ac * vy_
        ln = run * L
        w0 = r.uniform(0.010, 0.017) * L
        dd.polygon([(x - w0, y), (x + w0, y), (x + w0 * 0.4, y + ln),
                    (x - w0 * 0.4, y + ln)], fill=255)
        dd.ellipse([x - w0 * 0.6, y + ln - w0 * 0.6,
                    x + w0 * 0.6, y + ln + w0 * 0.6], fill=255)
    drip = np.asarray(drip_img.filter(ImageFilter.GaussianBlur(0.8)), np.float32) / 255.0
    drip = np.where(a > 0.2, 0.0, drip) * 0.90

    # --- spatter ----------------------------------------------------------------
    sp_img = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(sp_img)
    for _ in range(46):
        p_t = r.uniform(0.02, 0.98)
        p_u = r.choice([-1, 1]) * r.uniform(0.46, 0.60)
        aa = (0.5 - p_t) * L
        ac = p_u * W
        x = cx + aa * ux_ + ac * vx_
        y = cy + aa * uy_ + ac * vy_
        rad = r.uniform(16.0, 38.0) if r.random() < 0.18 else r.uniform(5.0, 14.0)
        d.ellipse([x - rad, y - rad * r.uniform(0.5, 1.0),
                   x + rad, y + rad * r.uniform(0.5, 1.0)], fill=255)
    sp = np.asarray(sp_img, np.float32) / 255.0
    sp = np.where((a > 0.1) | (drip > 0.2), 0.0, sp) * 0.9

    # --- colour ------------------------------------------------------------------
    mix = 0.22 * low + 0.52 * grain + 0.26 * speck
    mud = np.stack([88 + 56 * mix, 56 + 42 * mix, 28 + 32 * mix], axis=-1).astype(np.float32)
    mud_plate = np.stack([96 + 40 * mix, 64 + 30 * mix, 38 + 24 * mix],
                         axis=-1).astype(np.float32)

    ink = (src.sum(axis=2) < 300) & (a > 0.01) & quad2
    a_in = a * np.where(ink, MUD_ON_INK, 1.0)

    m = a_in[..., None]
    tm3 = tm[..., None]
    out = ((src * (1.0 - m) + src * (mud / 255.0) * m) * tm3
           + (src * (1.0 - m) + mud_plate * m) * (1.0 - tm3))

    crm = np.clip((0.008 * L - dist) / (0.008 * L), 0, 1) * inside * 0.13
    out *= (1.0 - crm[..., None])

    drip_col = np.array([94, 62, 36], np.float32)
    out = out * (1.0 - drip[..., None]) + drip_col * drip[..., None]
    sp_col = np.array([118, 78, 44], np.float32)
    out = out * (1.0 - sp[..., None]) + sp_col * sp[..., None]
    np.clip(out, 0, 255, out=out)

    # --- flat RGBA layer reproducing this composite with a plain over blend --------
    A = a_in + drip * (1 - a_in) + sp * (1 - a_in) * (1 - drip)
    safe = A > 4e-3
    num = out - src * (1.0 - A[..., None])
    C = np.zeros_like(num)
    np.divide(num, np.where(safe, A, 1.0)[..., None], out=C)
    A = np.where(safe, A, 0.0)
    C = np.clip(C, 0, 255)
    Image.fromarray(np.dstack([C, np.clip(A, 0, 1) * 255]).astype(np.uint8),
                    "RGBA").save("stomp-layer.png")
    err = np.abs(src * (1 - A[..., None]) + C * A[..., None] - out)
    print(f"layer reconstruction: mean {err.mean():.3f}, max {err.max():.2f}")

    full = Image.fromarray(out.astype(np.uint8), "RGB")
    full.save("stomp-2048.png")
    for size in (512, 192, 48):
        im = full.resize((size, size), Image.LANCZOS)
        im.save(f"stomp-{size}.png")
        print(f"stomp-{size}.png  {os.path.getsize(f'stomp-{size}.png'):,} B")

    ink_2 = (src.sum(axis=2) < 300) & quad2
    print(f"mud on tiles {(a_in[quad2] > 0.3).mean():.1%} | on letters "
          f"{(a_in[ink_2] > 0.3).mean():.1%} | print on tiles {quad2[a_in > 0.1].mean():.1%}")
    cream = quad2 & (src.sum(axis=2) > 560)
    print(f"cream under mud RGB {out[cream & (a_in > 0.55)].mean(axis=0).round(1)} | "
          f"letter under mud RGB {out[ink_2 & (a_in > 0.55)].mean(axis=0).round(1)} | "
          f"bare cream {out[cream & (a_in < 0.01)].mean(axis=0).round(1)}")

    def cell(im, w, bg=(22, 18, 15)):
        c_ = Image.new("RGB", (w + 24, w + 24), bg)
        c_.paste(im if im.size == (w, w) else im.resize((w, w), Image.LANCZOS), (12, 12))
        return c_

    s192 = Image.open("stomp-192.png")
    s48x = Image.open("stomp-48.png").resize((288, 288), Image.NEAREST)
    crop = full.crop((96, 116, 416, 436)).resize((288, 288), Image.LANCZOS)
    sheet = Image.new("RGB", (4 * 312 + 12, 336), (22, 18, 15))
    for i, im in enumerate([full.resize((288, 288), Image.LANCZOS), s192, s48x, crop]):
        sheet.paste(cell(im, 288), (12 + i * 312, 12))
    sheet.save("stomp-sheet.png")
    print("stomp-sheet.png: 512 at 288 | 192 1:1 | 48 at 6x | detail")


if __name__ == "__main__":
    main()
