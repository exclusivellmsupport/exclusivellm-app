"""Ana sayfanın üstündeki telefonda dönen gerçek oynanış klipleri (29.12.2026).
Ham kayıt: hero_capture.ps1 (oyunlar geçici kopyada Godot film kaydıyla çekilir). Bu betik kesitleri çapraz geçişle
birleştirir: img/hero/<oyun>-<dil>.mp4 (sessiz, H.264) + aynı adla .webp (ilk kare, yüklenene kadar görünen resim).
usage: python hero_clips.py <ham klasör> <çıktı klasörü> [oyun ...]"""
import glob
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

RAW, OUT = sys.argv[1], sys.argv[2]
ONLY = sys.argv[3:]
FADE = 0.3
# oyun: (genişlik, yükseklik, diller, [(kaynak, başlangıç, bitiş)])  başlangıç/bitiş saniye ya da markers.txt etiketi+kayma
GAMES = {
    "topple": (552, 1200, "tr en es", [("video", "lv27_start+0.2", "lv27_after0+1.3"), ("video", "lv121_start+0.2", "lv121_after0+1.4"),
                                       ("video", "lv88_start+0.2", "lv88_after0+1.4")]),
    "quizmora": (552, 1196, "tr en", [("an003/f.avi", 0.9, 4.6), ("an022/f.avi", 0.5, 4.9)]),
    "cooktour": (1200, 552, "tr en es", [("istanbul/v", 0.2, 4.7), ("newyork/v", 0.2, 4.7)]),
    "wordsky": (552, 1200, "tr en", [("video", "lv3_start+0.2", "lv3_win+-0.2")]),
    "sudora": (552, 1200, "tr en es", [("hero/v", 0.3, 4.3), ("finale/v", 0.6, 6.4)]),
}


def marks(folder):
    p = os.path.join(folder, "markers.txt")
    if not os.path.exists(p):
        return {}
    return {t: float(s) for s, t in (ln.split() for ln in open(p, encoding="utf-8") if ln.strip())}


def sec(v, m):
    if isinstance(v, str):
        tag, _, add = v.partition("+")
        return m[tag] + float(add or 0)
    return float(v)


def build(game, lang):
    w, h, _, parts = GAMES[game]
    base = os.path.join(RAW, game, lang)
    m, cmd, flt, durs = marks(base), ["ffmpeg", "-v", "error", "-y"], [], []
    for i, (src, a, b) in enumerate(parts):
        a, b = sec(a, m), sec(b, m)
        path = os.path.join(base, src)
        if os.path.isdir(path):
            first = int(os.path.basename(min(glob.glob(os.path.join(path, "*.jpg"))))[:5])
            # markers oyunun kare sayacıyla aynı saatte; klip klasörlerinde (v) süre ilk kareden sayılır
            n0 = round(a * 30) if m else first + round(a * 30)
            cmd += ["-framerate", "30", "-start_number", str(n0), "-t", f"{b - a:.3f}", "-i", os.path.join(path, "%05d.jpg")]
        else:
            cmd += ["-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", path]
        durs.append(b - a)
        flt.append(f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h},setsar=1,fps=30,format=yuv420p[s{i}]")
    last, t = "s0", durs[0]
    for i in range(1, len(parts)):
        flt.append(f"[{last}][s{i}]xfade=transition=fade:duration={FADE}:offset={t - FADE:.3f}[x{i}]")
        last, t = f"x{i}", t + durs[i] - FADE
    out = os.path.join(OUT, f"{game}-{lang}")
    subprocess.run(cmd + ["-filter_complex", ";".join(flt), "-map", f"[{last}]", "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "27",
                          "-profile:v", "high", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out + ".mp4"], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out + ".mp4", "-frames:v", "1", "-c:v", "libwebp", "-quality", "80", out + ".webp"], check=True)
    return f"{game}-{lang}: {t:.1f} sn, {os.path.getsize(out + '.mp4') // 1024} KB, kapak {os.path.getsize(out + '.webp') // 1024} KB"


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    jobs = [(g, l) for g in GAMES if not ONLY or g in ONLY for l in GAMES[g][2].split() if os.path.isdir(os.path.join(RAW, g, l))]
    with ThreadPoolExecutor(3) as ex:
        for r in ex.map(lambda j: build(*j), jobs):
            print(r)
