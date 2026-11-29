"""Render karelerinden sitenin oynattığı videoları ve durak resimlerini üretir (önce tools/webp.py)."""
import pathlib
import shutil
import subprocess

import imageio_ffmpeg
from PIL import Image, ImageChops

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
WEB, OUT, FILM = pathlib.Path("film/web"), pathlib.Path("public/video"), pathlib.Path("public/film")
ACTS = (("sea", 150), ("open", 120), ("water", 72))
STOPS = (0, 121, 269, 323)  # src/intro.js ile aynı
TALL = (720, 1560)


def smooth(a, b, t):
    x = max(0.0, min(1.0, (t - a) / (b - a)))
    return x * x * (3 - 2 * x)


def tall(img, act, i, n):
    """Dik ekran karesi: bilet sığsın diye küçülür, boşluk karenin kenar rengiyle kapanır."""
    w, h = TALL
    u = i / (n - 1)
    cover, whole = max(w / 1920, h / 1080), w / 1920
    m = 1 if act == "water" else smooth(0.15, 0.7, u) if act == "open" else smooth(0.46, 0.66, u) * (1 - smooth(0.9, 1, u))
    k = cover + (whole - cover) * m
    iw, ih = round(1920 * k), round(1080 * k)
    pic = img.resize((iw, ih), Image.LANCZOS)
    x, y = (w - iw) // 2, (h - ih) // 2
    if y <= 0:
        return pic.crop((-x, -y, -x + w, -y + h))
    edge = lambda row: img.crop((0, row, img.width, row + 8)).resize((1, 1), Image.BOX).getpixel((0, 0))
    top = edge(0)
    low = top if act == "sea" else edge(img.height - 8)
    out = Image.new("RGB", TALL, top)
    out.paste(low, (0, h // 2, w, h))
    e = max(1, round(min(130, ih * 0.28)))
    ramp = Image.linear_gradient("L").resize((1, e))  # 0 -> 255
    mask = Image.new("L", (1, ih), 255)
    mask.paste(ramp, (0, 0))
    mask.paste(ramp.transpose(Image.FLIP_TOP_BOTTOM), (0, ih - e))
    out.paste(pic, (x, y), mask.resize((iw, ih)))
    return out


def encode(path, size, fps, frames, crf):
    cmd = [FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}", "-r", str(fps), "-i", "-",
           "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-c:v", "libx264", "-preset", "slow", "-crf", str(crf), "-profile:v", "main", "-g", "15", "-movflags", "+faststart", "-an", str(path)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(f.tobytes())
    p.stdin.close()
    assert p.wait() == 0, path
    print(path.name, round(path.stat().st_size / 1e6, 1), "MB")


def intro(vertical):
    n = 0
    for act, count in ACTS:
        for i in range(count):
            img = Image.open(WEB / act / f"{i:03d}.webp").convert("RGB")
            img = tall(img, act, i, count) if vertical else img
            if n in STOPS:
                img.save(OUT / f"{'dik' if vertical else 'yatay'}-{STOPS.index(n)}.jpg", quality=90)
            n += 1
            yield img


OUT.mkdir(parents=True, exist_ok=True)
encode(OUT / "yatay.mp4", (1600, 900), 30, intro(False), 22)
encode(OUT / "dik.mp4", TALL, 30, intro(True), 23)
fan = [Image.open(WEB / "spiral" / f"{i:03d}.webp").convert("RGB").resize((1280, 720), Image.LANCZOS) for i in range(96)]
fan[0].save(OUT / "yelpaze.jpg", quality=88)
encode(OUT / "yelpaze.mp4", (1280, 720), 24, fan, 23)
FILM.mkdir(parents=True, exist_ok=True)
shutil.copy(WEB / "duo" / "063.webp", FILM / "masa.webp")
for name in ("flat-full.webp", "flat-blank.webp"):
    shutil.copy(WEB / name, FILM / name)
