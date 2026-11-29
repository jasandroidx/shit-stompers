#!/usr/bin/env python3
"""Split the SHIT icon into an Android adaptive-icon pair.

foreground : the four tiles and their contact shadows, cut to alpha
background : the brown plate with the art filled in by diffusion

Why a fill and not a solid colour: the plate is a soft gradient, so the
background layer has to continue that gradient under the tiles or the
foreground edges show a seam. The fill solves a Laplacian over the hole
using the real plate pixels as boundary, so the gradient is continuous by
construction.

The cut is a difference key against that filled plate, not a brightness
threshold, so the soft shadows come with the tiles instead of being
dropped or left behind as brown smears.
"""
import numpy as np
from PIL import Image, ImageFilter

SRC = "app-icon-shit-512.png"
SIZE = 512
KEYLINE_DP = 66.0         # Android's safe circle, inside a 108dp canvas
T0, T1 = 4.0, 14.0        # difference ramp: below T0 is plate noise, above T1 is art


def polyfit(feats, rgb, keep):
    out = np.empty_like(rgb, dtype=np.float64)
    for c in range(3):
        coef, *_ = np.linalg.lstsq(feats[keep], rgb[..., c][keep], rcond=None)
        out[..., c] = feats @ coef
    return out


def feats_for(h, w):
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float64)
    u = (xs / (w - 1)) * 2 - 1
    v = (ys / (h - 1)) * 2 - 1
    return np.stack([np.ones_like(u), u, v, u * u, u * v, v * v], axis=-1)


def smoothstep(d, t0, t1):
    t = np.clip((d - t0) / (t1 - t0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def main():
    src = Image.open(SRC).convert("RGB")
    if src.size != (SIZE, SIZE):
        src = src.resize((SIZE, SIZE), Image.LANCZOS)
    rgb = np.asarray(src, dtype=np.float64)
    h, w, _ = rgb.shape
    feats = feats_for(h, w)

    # 1. the art: bright cream tiles, grown to swallow their cast shadows
    tiles = rgb.sum(axis=2) > 430
    tile_box = Image.fromarray((tiles * 255).astype(np.uint8)).getbbox()
    hole = np.asarray(
        Image.fromarray((tiles * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(41))
    ) > 127
    print(f"tile bbox {tile_box}  ->  {tile_box[2]-tile_box[0]}x{tile_box[3]-tile_box[1]}px")
    print(f"hole to fill: {hole.sum():,} px ({hole.mean():.1%} of canvas)")

    # 2. background: the real plate, with the hole diffused in from its own boundary
    bg = polyfit(feats, rgb, ~hole)                    # smooth starting guess
    bg[~hole] = rgb[~hole]                             # keep every real pixel outside the hole
    for _ in range(600):
        avg = (np.roll(bg, 1, 0) + np.roll(bg, -1, 0) + np.roll(bg, 1, 1) + np.roll(bg, -1, 1)) / 4
        bg[hole] = avg[hole]
    seam = np.abs(bg - rgb)[np.asarray(
        Image.fromarray(((~hole) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
    ) > 127]
    print(f"fill vs real plate at the boundary: mean {seam.mean():.2f}, p99 {np.percentile(seam, 99):.2f}")

    # 3. difference key -> alpha (shadows are brown, so this keeps them)
    diff = np.abs(rgb - bg).max(axis=2)
    alpha = smoothstep(diff, T0, T1)

    # 4. un-premultiply so the soft edge pixels are not brown-tinted
    a = np.maximum(alpha, 1e-3)[..., None]
    fg_rgb = np.clip(bg + (rgb - bg) / a, 0, 255)
    fg_rgb[alpha < 0.02] = 0
    # at tiny alpha, dividing blows the colour into saturated specks; what actually
    # shows through there is the plate, so keep the pixel's own colour instead
    fg_rgb = np.where((alpha < 0.2)[..., None], rgb, fg_rgb)

    # 5. fidelity check BEFORE anything is moved or scaled
    comp0 = fg_rgb * alpha[..., None] + bg * (1 - alpha[..., None])
    d0 = np.abs(comp0 - rgb)
    print(f"recomposite vs source, pivot untouched: mean {d0.mean():.3f}, max {d0.max():.1f}")

    # 6. feather a hair to kill JPEG jaggies, then drop floating specks
    a_img = Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
    alpha = np.asarray(a_img, dtype=np.float64) / 255.0
    alpha[alpha < 0.06] = 0.0

    fg = Image.fromarray(np.dstack([fg_rgb, alpha * 255]).astype(np.uint8), mode="RGBA")

    # QA before the transform: alpha holes inside the tiles would show the plate through a letter
    inside = np.asarray(
        Image.fromarray((tiles * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(9))
    ) > 127
    holes = inside & (alpha < 0.1)
    print(f"tile interior pixels {int(inside.sum()):,} | transparent holes {int(holes.sum()):,} "
          f"({holes.sum() / max(inside.sum(), 1):.4%})")
    mag = Image.new("RGBA", (SIZE, SIZE), (255, 0, 255, 255))
    mag.alpha_composite(fg)
    mag.convert("RGB").save("qa-magenta.png")

    # 7. roll the art in so the cream tiles sit inside the 66dp keyline
    cut = fg.crop(fg.getbbox())
    tw, th = tile_box[2] - tile_box[0], tile_box[3] - tile_box[1]
    # fit the art's diagonal inside the 66dp safe circle, so no mask clips a tile corner
    scale = (SIZE * (KEYLINE_DP / 108.0)) / (tw * tw + th * th) ** 0.5
    new = (max(1, int(round(cut.width * scale))), max(1, int(round(cut.height * scale))))
    # resize premultiplied: PIL does not premultiply, so a plain resize bleeds the
    # transparent black outside the cut into the cream edge and rims every tile
    arr = np.asarray(cut, dtype=np.float64)
    pm = np.dstack([arr[..., :3] * (arr[..., 3:4] / 255.0), arr[..., 3:4]])
    pm = Image.fromarray(np.clip(pm, 0, 255).astype(np.uint8), mode="RGBA").resize(new, Image.LANCZOS)
    back = np.asarray(pm, dtype=np.float64)
    a2 = np.maximum(back[..., 3:4] / 255.0, 1e-3)
    cut = Image.fromarray(
        np.dstack([np.clip(back[..., :3] / a2, 0, 255), back[..., 3:4]]).astype(np.uint8), mode="RGBA"
    )
    # close 1px alpha pinholes the resample leaves inside the ink; a 3x3 max only
    # grows the silhouette by a pixel, which the contact shadow already covers
    arr_c = np.asarray(cut).copy()
    arr_c[..., 3] = np.asarray(Image.fromarray(arr_c[..., 3]).filter(ImageFilter.MaxFilter(3)))
    cut = Image.fromarray(arr_c, mode="RGBA")
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    canvas.paste(cut, ((SIZE - new[0]) // 2, (SIZE - new[1]) // 2), cut)

    bg_img = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), mode="RGB")

    # 8. proof: fg over bg, the way Android will stack them
    proof = bg_img.convert("RGBA")
    proof.alpha_composite(canvas)

    bg_img.save("adaptive-background.png")
    canvas.save("adaptive-foreground.png")
    proof.convert("RGB").save("adaptive-composite-proof.png")

    a = np.asarray(canvas)[..., 3]
    ys, xs = np.where(a > 8)
    bw, bh = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
    cream = a > 200
    ys2, xs2 = np.where(cream)
    print(f"foreground ink: {bw}x{bh}px = {bw/SIZE*108:.1f}x{bh/SIZE*108:.1f}dp of 108dp")
    print(f"opaque cream inside: {(xs2.max()-xs2.min()+1)/SIZE*108:.1f}dp wide (keyline target 66dp)")


if __name__ == "__main__":
    main()
