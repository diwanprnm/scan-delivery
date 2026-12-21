"""Rasterise the supplied logo into app icons. No redrawing: the source image is
used as-is, only cropped, trimmed and scaled.

Source: static/logo.png — the user's own file (mark + PERSPIC wordmark on white).
The app is called "Rekap Dokumen", so the wordmark is cropped away for the icon
and only the mark is kept; the full file stays untouched for the login panel.

Run from the repo root: python tools/genicon.py
"""
import os

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC = os.path.join(ROOT, "static")
SRC = os.path.join(STATIC, "logo.png")

# Measured on the 2000x2000 source: the mark occupies y 564..1126, the wordmark
# starts around y 1240. Cropping to the mark box plus a little air keeps the
# icon legible at 16px.
MARK_BOX = (596, 564, 1402, 1126)
PAD = 40


def load_mark():
    img = Image.open(SRC).convert("RGBA")
    x0, y0, x1, y1 = MARK_BOX
    mark = img.crop((x0 - PAD, y0 - PAD, x1 + PAD, y1 + PAD))
    # The source sits on white; make that white transparent so the mark can go
    # on the blue plate and on the login panel without a visible square.
    px = mark.load()
    w, h = mark.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if r > 238 and g > 238 and b > 238:
                px[x, y] = (r, g, b, 0)
    return mark


def square(img, size, bg=None, scale=0.72):
    """Centre the mark on a square canvas, optionally on a filled plate."""
    canvas = Image.new("RGBA", (size, size), bg or (0, 0, 0, 0))
    target = int(size * scale)
    w, h = img.size
    s = target / max(w, h)
    art = img.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
    canvas.alpha_composite(art, ((size - art.width) // 2, (size - art.height) // 2))
    return canvas


def plate(size, radius=0.22, scale=0.66):
    """Blue rounded plate with the white mark, for the launcher icon."""
    from PIL import ImageDraw
    ss = 8
    s = size * ss
    bg = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, s - 1, s - 1],
                                           radius=int(s * radius), fill=255)
    bg.paste(Image.new("RGBA", (s, s), (39, 113, 236, 255)), (0, 0), mask)

    white = load_mark()
    w, h = white.size
    px = white.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a:
                px[x, y] = (255, 255, 255, a)

    target = int(s * scale)
    k = target / max(w, h)
    art = white.resize((int(w * k), int(h * k)), Image.LANCZOS)
    bg.alpha_composite(art, ((s - art.width) // 2, (s - art.height) // 2))
    return bg.resize((size, size), Image.LANCZOS)


def load_full():
    """The whole supplied file (mark + wordmark), white background removed."""
    img = Image.open(SRC).convert("RGBA")
    px = img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if r > 238 and g > 238 and b > 238:
                px[x, y] = (r, g, b, 0)
    return img


def whiten(img):
    """Recolour the blue ink to white, leaving the cyan rule alone.

    Needed because the login panel is the same blue as the mark: on it the mark
    would be invisible. Cyan is kept so the rule still reads as the accent.
    """
    out = img.copy()
    px = out.load()
    w, h = out.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a and b > 150 and g < 170:      # blue ink, not the cyan rule
                px[x, y] = (255, 255, 255, a)
    return out


mark = load_mark()
plate(192).save(os.path.join(STATIC, "icon-192.png"))
plate(512).save(os.path.join(STATIC, "icon-512.png"))
plate(512, radius=0, scale=0.50).save(os.path.join(STATIC, "icon-maskable.png"))
square(mark, 512).save(os.path.join(STATIC, "logo-mark.png"))
square(mark, 1024).save(os.path.join(STATIC, "logo-mark@2x.png"))
# Full lockup (mark + wordmark), for the login page. Nothing is redrawn: the
# supplied file is only background-removed and, for the blue panel, whitened.
# Rendered at ~280px on screen; 900px keeps it crisp on retina without shipping
# a 400 KB PNG to a login page.
full = load_full()
def fit(img, edge=900):
    w, h = img.size
    if max(w, h) <= edge:
        return img
    k = edge / max(w, h)
    return img.resize((int(w * k), int(h * k)), Image.LANCZOS)

fit(full).save(os.path.join(STATIC, "logo-full.png"), optimize=True)
fit(whiten(full)).save(os.path.join(STATIC, "logo-full-white.png"), optimize=True)
print("wrote icons + logo-mark + logo-full from static/logo.png")
