"""Bilet dokuları: gofre (kabartma), mürekkep, hologram ve filigran haritaları."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter
from pathlib import Path

T = Path(__file__).parent / "tex"
W, H = 6000, 2500
rng = np.random.default_rng(1453)
_fonts = {}


def font(sub, w, s):
    k = (sub, w, s)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(str(T / f"hg-{sub}-{w}.ttf"), s)
    return _fonts[k]


def cmap(sub, w, _c={}):
    if (sub, w) not in _c:
        from fontTools.ttLib import TTFont
        _c[(sub, w)] = set(TTFont(T / f"hg-{sub}-{w}.ttf").getBestCmap())
    return _c[(sub, w)]


def text(d, xy, s, size, w=400, track=0.0, fill=255):
    """Latin ve latin-ext alt kümelerinden harf harf yazar."""
    x, y = xy
    for ch in s:
        f = font("latin" if ord(ch) in cmap("latin", w) else "latin-ext", w, size)
        d.text((x, y), ch, font=f, fill=fill, anchor="ls")
        x += f.getlength(ch) + track * size
    return x


def canvas():
    im = Image.new("L", (W, H), 0)
    return im, ImageDraw.Draw(im)


def rotated(s, size, w=400, track=0.0):
    im = Image.new("L", (2400, size * 2), 0)
    end = text(ImageDraw.Draw(im), (10, int(size * 1.4)), s, size, w, track)
    return im.crop((0, 0, int(end) + 20, size * 2)).rotate(90, expand=True)


# ---------------------------------------------------------------- kör gofre kelime
blind, d = canvas()
text(d, (170, 1800), "Köprü", 1560, 600, -0.045)
blind_a = np.asarray(blind, np.float32) / 255

# ---------------------------------------------------------------- giyoş: iç içe epitrokoid eğriler
S = 2
gim = Image.new("L", (W * S // 2, H * S // 2), 0)
gd = ImageDraw.Draw(gim)
cx, cy = 3900 * S // 2, 1250 * S // 2
t = np.linspace(0, 2 * np.pi, 9000)
for k in range(64):
    r0 = (170 + k * 17.5) * S / 2
    amp = (46 + 34 * np.sin(k * 0.21)) * S / 2
    r = r0 + amp * np.sin(18 * t + k * 0.115) + amp * 0.45 * np.sin(7 * t - k * 0.2)
    pts = list(zip(cx + r * np.cos(t), cy + r * np.sin(t)))
    gd.line(pts, fill=235, width=2)
guil = np.asarray(gim.resize((W, H), Image.LANCZOS), np.float32) / 255
xx, yy = np.meshgrid(np.arange(W), np.arange(H))
guil *= (xx < 4560) * np.clip((xx - 2300) / 900, 0, 1)

# ---------------------------------------------------------------- mürekkep
ink, d = canvas()
text(d, (190, 300), "Girişimciler Global Connect", 118, 600, -0.015)
text(d, (190, 2270), "İstanbul", 118, 600, -0.015)
text(d, (860, 2270), "15–16 Mayıs 2027", 118, 400, -0.01)
def stamp(im, x, bottom):
    from PIL import ImageChops
    layer = Image.new("L", (W, H), 0); layer.paste(im, (x, bottom - im.height)); ink.paste(ImageChops.lighter(ink, layer))


bare = ink.copy()
stamp(rotated("Founder Pass", 170, 600, -0.02), 4890, 2330)
stamp(rotated("$231.20", 270, 600, -0.04), 5110, 2330)
d = ImageDraw.Draw(ink); d2 = ImageDraw.Draw(bare)
x = 5680
y = 190
while y < 2310:
    h = int(rng.choice([8, 8, 14, 22, 30]))
    d.rectangle([x, y, x + 190, y + h], fill=255); d2.rectangle([x, y, x + 190, y + h], fill=255)
    y += h + int(rng.choice([9, 12, 18, 26]))
for row in range(3):  # mikro yazı
    xx0 = 190
    while xx0 < 4200:
        xx0 = text(d, (xx0, 2400 + row * 24), "kaniti olmayan cumle gecemez  ", 20, 400, 0.02)
ink_a = np.asarray(ink, np.float32) / 255
ink_a = np.clip(ink_a * (0.93 + 0.07 * rng.random(ink_a.shape, np.float32)), 0, 1)

# ---------------------------------------------------------------- hologram şeridi
holo = np.maximum(blind_a, ((xx > 4400) & (xx < 4470)).astype(np.float32))
him, d = canvas()
for i in range(0, 40):
    d.polygon([(4330, i * 130 - 400), (4560, i * 130 - 270), (4560, i * 130 - 205), (4330, i * 130 - 335)], fill=255)
pat = np.asarray(him, np.float32) / 255
micro = 0.5 + 0.5 * np.sin(xx * 0.16 + 2.5 * np.sin(yy * 0.011)) * np.sin(yy * 0.13)
thick = 0.18 + 0.5 * (yy / H) + 0.17 * np.sin(yy * 0.004 + xx * 0.012) + 0.13 * pat + 0.05 * micro

# ---------------------------------------------------------------- filigran: askı köprüsü ve sözler
wim = Image.new("L", (W, H), 0)
d = ImageDraw.Draw(wim)
deck = 1560
tl, tr, top = 760, 3680, 560
u = np.linspace(0, 1, 400)
cab = lambda f: (tl + (tr - tl) * f, top + (deck - 130 - top) * (1 - (2 * f - 1) ** 2))
d.line([cab(f) for f in u], fill=255, width=30, joint="curve")
d.line([(tl, top), (80, deck)], fill=255, width=24)
d.line([(tr, top), (4300, deck)], fill=255, width=24)
for f in np.linspace(0.03, 0.97, 46):
    p = cab(f)
    d.line([p, (p[0], deck)], fill=190, width=9)
for tx in (tl, tr):
    d.rectangle([tx - 34, top - 60, tx + 34, 2080], fill=255)
d.rectangle([60, deck, 4310, deck + 62], fill=255)
for i in range(7):
    xs = np.linspace(60, 4300, 300)
    d.line([(a, 1760 + i * 66 + 22 * np.sin(a * 0.0075 + i * 1.3) + 10 * np.sin(a * 0.021 - i)) for a in xs], fill=150 - i * 12, width=14)
water = gaussian_filter(np.asarray(wim, np.float32) / 255, 7)
cloudy = gaussian_filter(rng.random((H // 10, W // 10)), 5)
cloudy = (cloudy - cloudy.min()) / (cloudy.max() - cloudy.min())
cloudy = np.asarray(Image.fromarray((cloudy * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255

# ---------------------------------------------------------------- kağıt yüzeyi: lif ve keçe izi
fib = np.zeros((H, W), np.float32)
fi = Image.new("F", (W, H), 0)
fd = ImageDraw.Draw(fi)
for _ in range(26000):
    x0, y0, a, n = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(0, 6.28), rng.uniform(30, 130)
    b = a + rng.normal(0, 0.5)
    m = (x0 + np.cos(a) * n / 2, y0 + np.sin(a) * n / 2)
    fd.line([(x0, y0), m, (m[0] + np.cos(b) * n / 2, m[1] + np.sin(b) * n / 2)], fill=float(rng.uniform(0.25, 1)), width=int(rng.integers(2, 5)))
fib = gaussian_filter(np.asarray(fi), 1.4)
n1 = gaussian_filter(rng.standard_normal((H, W)).astype(np.float32), 3)
n2 = gaussian_filter(rng.standard_normal((H, W)).astype(np.float32), 14)
paper = 0.5 + 0.07 * fib + 0.035 * n1 / n1.std() + 0.045 * n2 / n2.std()

press = gaussian_filter(blind_a, 6)
ink_press = gaussian_filter(ink_a, 2.5)
height = paper - 0.0
relief = 1.0 - 0.82 * press - 0.16 * ink_press + 0.22 * gaussian_filter(guil, 1.4)
paper_in = paper * (1 - 0.62 * press)  # baskı altında lif ezilir


def save(name, a, bits=16):
    a = np.clip(a, 0, 1)
    if bits == 16:
        Image.fromarray((a * 65535).astype(np.uint16)).save(T / name)
    else:
        Image.fromarray((a * 255).astype(np.uint8)).save(T / name)


save("relief.png", relief)
save("paper.png", paper_in)
save("ink.png", ink_a, 8)
save("ink2.png", np.asarray(bare, np.float32) / 255, 8)
save("guil.png", guil * (1 - blind_a), 8)
save("holo.png", holo, 8)
save("thick.png", thick)
save("water.png", 0.16 + 0.70 * water + 0.14 * cloudy, 8)
save("blind.png", press, 8)
print("ok")
