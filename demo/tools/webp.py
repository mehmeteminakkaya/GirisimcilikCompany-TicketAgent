"""film/out altındaki render karelerini film/web altına webp olarak yazar (videoların kaynağı)."""
import pathlib
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image, ImageEnhance

src, dst = pathlib.Path("film/out"), pathlib.Path("film/web")
BROWN = np.array([148, 138, 128])


def sea(img, i):
    """Deniz kareleri: ufukta görünen zemin kenarını gökle kapatır, gün ışığını açar (sona doğru etkisi biter)."""
    a = np.asarray(img.convert("RGB")).astype(np.float32).copy()
    if i < 40:
        sky = a[150:200, 1400:].mean((0, 1))
        for x in range(1380, a.shape[1]):
            c = a[:, x]
            top = next((y for y in range(180, 360) if np.abs(c[y] - sky).max() > 12), None)
            if top is None:
                continue
            brown = [y for y in range(top, top + 4) if np.abs(c[y] - BROWN).max() < 18]
            if not brown:
                continue
            y = brown[0]
            while y < 380 and np.abs(c[y] - BROWN).max() < 18:
                y += 1
            a[top - 1:y + 1, x] = sky
    k = max(0.0, 1 - i / 112)
    a = a / 255
    lit = np.clip(a * 1.13, 0, 1)
    lit = np.clip(lit + (lit - 0.5) * 0.06, 0, 1)
    return Image.fromarray(((a + (lit - a) * k) * 255 + 0.5).astype(np.uint8))


def one(p):
    o = dst / p.relative_to(src).with_suffix(".webp")
    o.parent.mkdir(parents=True, exist_ok=True)
    if o.exists() and o.stat().st_mtime > max(p.stat().st_mtime, pathlib.Path(__file__).stat().st_mtime if p.parent.name == "sea" else 0):
        return
    img = Image.open(p)
    if p.parent.name == "sea":
        img = sea(img, int(p.stem))
    if p.parent == src:  # düz bilet: ton ayarı dosyaya işlenir, tarayıcıda filtre çalışmaz
        a = img.split()[-1]
        rgb = ImageEnhance.Color(ImageEnhance.Contrast(ImageEnhance.Brightness(img.convert("RGB")).enhance(1.02)).enhance(1.04)).enhance(1.3)
        img = Image.merge("RGBA", (*rgb.split(), a))
    img.save(o, quality=86 if p.parent != src else 92, method=4)


fs = [p for d in ("sea", "open", "water", "spiral", "duo") for p in (src / d).glob("*.png")] + list(src.glob("flat-*.png"))
with ThreadPoolExecutor(8) as ex:
    list(ex.map(one, fs))
print(len(fs), "kare", sum(f.stat().st_size for f in dst.rglob("*.webp")) // 1024 // 1024, "MB")
