"""Draws YGOMath's app icons (an original emblem: a gold-framed card with rising profit bars and a sparkle) into web/.

    python tools/make_icons.py

Needs Pillow (a developer tool only: the app itself runs on the standard library). Writes icon-180.png (iPhone home
screen), icon-192.png, icon-512.png (app manifest) and icon-maskable.png (Android-style safe zone). Re-run after
changing the drawing; the PNGs are committed.

    python tools/make_icons.py --art specs/logo/real/Pot_of_Greed.jpg

makes the owner's own icons from a card picture instead (Konami's art, so never committed): the same four PNGs plus
ygomath.ico (desktop shortcut) and a copy of the picture go to data/brand/, which the server serves in place of the
web/ ones, and data/ygomath.ico is replaced so the shortcuts show it too. --remove goes back to the drawn emblem.
"""
import math
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFilter
except ImportError:
    sys.exit("Pillow is needed for this tool: python -m pip install pillow")

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
BRAND = ROOT / "data" / "brand"   # gitignored with data/
S = 1024                      # drawn big, then shrunk (smooth edges)


def lerp(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def radial_bg(size, inner, outer, center=(0.5, 0.38)):
    img = Image.new("RGB", (size, size), outer)
    px = img.load()
    cx, cy = center[0] * size, center[1] * size
    r = size * 0.78
    for y in range(size):
        for x in range(size):
            d = min(1.0, math.hypot(x - cx, y - cy) / r)
            px[x, y] = lerp(inner, outer, d ** 1.4)
    return img


def vertical(size, top, bottom):
    img = Image.new("RGB", size, top)
    d = ImageDraw.Draw(img)
    for y in range(size[1]):
        d.line([(0, y), (size[0], y)], fill=lerp(top, bottom, y / max(1, size[1] - 1)))
    return img


def star(d, cx, cy, r, fill):
    """A four-point sparkle."""
    pts = []
    for i in range(8):
        a = math.pi / 4 * i - math.pi / 2
        rr = r if i % 2 == 0 else r * 0.22
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=fill)


def emblem(scale=1.0):
    """The full-bleed icon at S x S. scale < 1 shrinks the emblem (not the background) for the maskable safe zone."""
    img = radial_bg(S, (58, 30, 110), (7, 6, 14)).convert("RGBA")
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    c = S / 2

    def sc(v):
        return c + (v - c) * scale

    # magic circle: two thin gold rings and twelve tick marks
    for rad, w, alpha in ((0.43, 6, 150), (0.395, 3, 110)):
        R = S * rad * scale
        d.ellipse([c - R, c - R, c + R, c + R], outline=(232, 186, 74, alpha), width=max(2, round(w * scale)))
    for i in range(12):
        a = math.tau * i / 12
        r1, r2 = S * 0.395 * scale, S * 0.43 * scale
        d.line([(c + r1 * math.cos(a), c + r1 * math.sin(a)), (c + r2 * math.cos(a), c + r2 * math.sin(a))],
               fill=(232, 186, 74, 140), width=max(2, round(4 * scale)))

    # the card: gold frame (vertical gradient), dark art window
    cw, ch = S * 0.46, S * 0.64
    x0, y0 = sc(c - cw / 2), sc(c - ch / 2 + S * 0.01)
    x1, y1 = sc(c + cw / 2), sc(c + ch / 2 + S * 0.01)
    frame = vertical((round(x1 - x0), round(y1 - y0)), (255, 226, 140), (170, 112, 24)).convert("RGBA")
    mask = Image.new("L", frame.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, frame.size[0] - 1, frame.size[1] - 1], radius=round(34 * scale), fill=255)
    # soft glow behind the card
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(glow).rounded_rectangle([x0 - 18, y0 - 18, x1 + 18, y1 + 18], radius=round(50 * scale),
                                           fill=(255, 196, 80, 120))
    glow = glow.filter(ImageFilter.GaussianBlur(round(38 * scale)))
    img = Image.alpha_composite(img, glow)
    img.paste(frame, (round(x0), round(y0)), mask)

    d2 = ImageDraw.Draw(img)
    pad = 22 * scale
    wx0, wy0, wx1, wy1 = x0 + pad, y0 + pad, x1 - pad, y1 - pad
    win = vertical((round(wx1 - wx0), round(wy1 - wy0)), (36, 20, 72), (10, 10, 24)).convert("RGBA")
    wm = Image.new("L", win.size, 0)
    ImageDraw.Draw(wm).rounded_rectangle([0, 0, win.size[0] - 1, win.size[1] - 1], radius=round(18 * scale), fill=255)
    img.paste(win, (round(wx0), round(wy0)), wm)

    # three rising bars (cyan, violet, gold) on a base line
    ww, wh = wx1 - wx0, wy1 - wy0
    base = wy0 + wh * 0.84
    bw = ww * 0.19
    gap = ww * 0.085
    left = wx0 + (ww - (3 * bw + 2 * gap)) / 2
    for i, (hfrac, top, bot) in enumerate(((0.30, (120, 226, 255), (30, 120, 220)),
                                            (0.48, (196, 160, 255), (110, 70, 220)),
                                            (0.68, (255, 230, 140), (225, 150, 30)))):
        bx = left + i * (bw + gap)
        by = base - wh * hfrac
        bar = vertical((round(bw), round(base - by)), top, bot).convert("RGBA")
        bm = Image.new("L", bar.size, 0)
        ImageDraw.Draw(bm).rounded_rectangle([0, 0, bar.size[0] - 1, bar.size[1] - 1], radius=round(10 * scale), fill=255)
        img.paste(bar, (round(bx), round(by)), bm)
    d2.line([(wx0 + ww * 0.1, base + 6 * scale), (wx1 - ww * 0.1, base + 6 * scale)], fill=(232, 186, 74, 255),
            width=max(2, round(6 * scale)))

    # sparkle above the tallest bar, and a small one
    sx = left + 2 * (bw + gap) + bw / 2
    star(d2, sx, wy0 + wh * 0.13, 58 * scale, (255, 250, 230, 255))
    star(d2, wx0 + ww * 0.22, wy0 + wh * 0.22, 26 * scale, (200, 230, 255, 230))

    # holo sheen: one diagonal light band across the card
    sheen = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(sheen).polygon([(x0 + cw * 0.05, y1), (x0 + cw * 0.35, y1), (x1, y0 + ch * 0.25), (x1, y0 - ch * 0.05)],
                                  fill=(255, 255, 255, 34))
    cardmask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(cardmask).rounded_rectangle([x0, y0, x1, y1], radius=round(34 * scale), fill=255)
    sheen.putalpha(Image.composite(sheen.getchannel("A"), Image.new("L", (S, S), 0), cardmask))
    img = Image.alpha_composite(img, sheen)
    return Image.alpha_composite(img, layer)


def art_icon(src, size, frame=True):
    """A card picture as a full-bleed square icon. frame: a gold bevel that follows the iPhone's rounded mask (the
    corners outside it are cut off by the phone, so they stay art, never transparent: iOS fills those black)."""
    art = Image.open(src).convert("RGB")
    w, h = art.size
    s = min(w, h)
    img = art.crop(((w - s) // 2, (h - s) // 2, (w + s) // 2, (h + s) // 2)).resize((size, size), Image.LANCZOS)
    if not frame:
        return img
    img = img.convert("RGBA")
    r, t = round(size * 0.2237), max(3, size // 34)
    shade = Image.new("L", (size, size), 0)
    ImageDraw.Draw(shade).rounded_rectangle((0, 0, size - 1, size - 1), r, outline=150, width=t * 2)
    img.paste((0, 0, 0), (0, 0), shade.filter(ImageFilter.GaussianBlur(t)))
    d = ImageDraw.Draw(img)
    for i, col in enumerate([(120, 78, 18), (255, 226, 140), (214, 160, 50), (255, 240, 190), (150, 100, 25)]):
        k = i * t // 5
        d.rounded_rectangle((k, k, size - 1 - k, size - 1 - k), r - k, outline=col, width=max(1, t // 5 + 1))
    return img.convert("RGB")


def rounded(img):
    """The icon with its corners see-through, for the Windows shortcut."""
    img = img.convert("RGBA")
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.width - 1, img.height - 1), round(img.width * 0.2237), fill=255)
    img.putalpha(mask)
    return img


def from_art(src):
    import shutil
    src = Path(src)
    if not src.is_file():
        sys.exit("No such picture: %s" % src)
    BRAND.mkdir(parents=True, exist_ok=True)
    big = art_icon(src, S)
    for n in (180, 192, 512):
        big.resize((n, n), Image.LANCZOS).save(BRAND / ("icon-%d.png" % n), optimize=True)
    art_icon(src, 512, frame=False).save(BRAND / "icon-maskable.png", optimize=True)   # Android cuts its own shape
    ico = rounded(big.resize((256, 256), Image.LANCZOS))
    # plain bitmaps, not PNG inside the .ico: parts of Windows draw small PNG frames wrong or not at all
    ico.save(BRAND / "ygomath.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
             bitmap_format="bmp")
    shutil.copyfile(BRAND / "ygomath.ico", ROOT / "data" / "ygomath.ico")
    shutil.copyfile(src, BRAND / ("source" + src.suffix.lower()))
    print("Wrote the app icons from %s into %s (not committed)." % (src.name, BRAND))
    print("Restart YGOMath to serve them. On the iPhone, remove the home-screen icon and add it again: iOS keeps the old one.")


def main():
    if "--art" in sys.argv:
        return from_art(sys.argv[sys.argv.index("--art") + 1])
    if "--remove" in sys.argv:
        import shutil
        shutil.rmtree(BRAND, ignore_errors=True)
        (ROOT / "data" / "ygomath.ico").unlink(missing_ok=True)
        print("Removed data/brand: the drawn emblem is back after a restart. Run tools/install.py for the shortcut icon.")
        return
    full = emblem(1.0).convert("RGB")
    for n in (180, 192, 512):
        full.resize((n, n), Image.LANCZOS).save(WEB / ("icon-%d.png" % n), optimize=True)
    emblem(0.78).convert("RGB").resize((512, 512), Image.LANCZOS).save(WEB / "icon-maskable.png", optimize=True)
    print("Wrote icon-180.png, icon-192.png, icon-512.png, icon-maskable.png in", WEB)


if __name__ == "__main__":
    main()
