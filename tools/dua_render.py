#!/usr/bin/env python3
"""قالب فيديو آيات/أدعية بتلاوة قارئ — نافذة المعرفة (استُعمل في نفحات إيمانية 9: دعاء خشوع).
خلفيات طبيعية متحركة مرسومة: بحيرة ليلية ومسجد، فجر وجبال، شروق فوق البحر، غروب الصحراء.
الاستعمال: VERSES_JSON=verses.json python3 tools/dua_render.py out.mp4   (أو أضف t1,t2 للمعاينة)
ملف verses.json: [{"source": "الأعراف: 23", "text": "...من alquran.cloud...", "dur": 15.29, "file": "audio/007023.mp3"}, ...]
بعدها يُركّب الصوت بـffmpeg (adelay لكل آية، بداية 1.6 ث، فاصل 0.45 ث)."""
import math, subprocess, sys, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
w, h = 540, 960
FPS = 30
TOTAL = 60.0
import os
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets') + '/'
OUT_VIDEO = sys.argv[1] if len(sys.argv) > 1 else 'video_noaudio.mp4'
PREVIEW = [float(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 else None

SERIES_PILL = 'نفحات إيمانية | الحلقة 9'
TITLE_PILL = 'دعاء خشوع'
RECITER = 'بصوت الشيخ ياسر الدوسري'
NEXT_TITLE = 'أدعية نبوية'

LEAD = 1.6
GAP = 0.45
VERSES = json.load(open(os.environ.get('VERSES_JSON', 'verses.json'), encoding='utf-8'))
t = LEAD
for v in VERSES:
    v['start'] = t
    t += v['dur'] + GAP
END_START = VERSES[-1]['start'] + VERSES[-1]['dur'] + 0.45
for i, v in enumerate(VERSES):
    v['show_from'] = v['start'] - (0.15 if i else 0.0)
    v['show_to'] = VERSES[i + 1]['start'] - 0.2 if i + 1 < len(VERSES) else END_START


def F(weight, size):
    return ImageFont.truetype(ASSETS + f'fonts/ReadexPro-{weight}.ttf', size,
                              layout_engine=ImageFont.Layout.RAQM)


def hexc(s):
    s = s.lstrip('#')
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


def vgrad(stops, n):
    ys = np.linspace(0, 1, n)
    pos = [p for p, _ in stops]
    cols = [hexc(c) for _, c in stops]
    out = np.zeros((n, 3), np.float32)
    for ch in range(3):
        out[:, ch] = np.interp(ys, pos, [c[ch] for c in cols])
    return out


def noise2d(hh, ww, octaves=5, base=3, seed=0):
    r = np.random.default_rng(seed)
    acc = np.zeros((hh, ww), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        gw = max(2, int(base * 2 ** o))
        gh = max(2, int(gw * hh / ww))
        g = r.random((gh, gw)).astype(np.float32)
        im = Image.fromarray((g * 255).astype(np.uint8)).resize((ww, hh), Image.BICUBIC)
        acc += np.asarray(im, np.float32) / 255 * amp
        tot += amp
        amp *= 0.5
    return acc / tot


def noise1d(n, octaves=5, base=3, seed=0):
    return noise2d(2, n, octaves, base, seed)[0]


def smooth(a, b, x):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


XX, YY = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
VIGN = (1 - 0.35 * (((XX - w / 2) / (w * 0.75)) ** 2 + ((YY - h / 2) / (h * 0.75)) ** 2)).clip(0.55, 1)[..., None]


def radial(cx, cy, rad):
    return np.exp(-(((XX - cx) ** 2 + (YY - cy) ** 2) / (rad * rad)))


def add(img, mask, col, k=1.0):
    img += mask[..., None] * hexc(col) * k


def over(img, mask, col):
    m = mask[..., None]
    img *= (1 - m)
    img += m * hexc(col)


# ---------------------------------------------------------------- scenes
class NightLake:
    """هلال ونجوم فوق بحيرة ساكنة، ومسجد بفوانيس على الضفة."""
    def __init__(self):
        r = np.random.default_rng(11)
        self.yh = 600
        sky = vgrad([(0, '#030817'), (0.55, '#0b1638'), (1, '#26355f')], self.yh)
        self.sky = np.repeat(sky[:, None, :], w, axis=1)
        n = 230
        self.sx = r.integers(0, w, n); self.sy = r.integers(0, self.yh - 90, n)
        self.sb = r.uniform(0.35, 1.0, n); self.sf = r.uniform(0.4, 1.8, n); self.sp = r.uniform(0, 6.28, n)
        self.big = r.random(n) < 0.18
        self.moon = (112, 200, 33)
        cx, cy, rr = self.moon
        d1 = np.hypot(XX - cx, YY - cy); d2 = np.hypot(XX - (cx + 13), YY - (cy - 9))
        self.crescent = (smooth(rr + 1, rr - 1, d1) * smooth(rr * 0.9 - 1, rr * 0.9 + 1, d2))
        self.glow = radial(cx, cy, 95) * 0.33 + radial(cx, cy, 230) * 0.10
        self.cloud = noise2d(320, 1500, 6, 3, seed=5)
        # shore + mosque silhouette
        sil = Image.new('L', (w, h), 0)
        d = ImageDraw.Draw(sil)
        ridge = self.yh - 18 - 26 * noise1d(w, 4, 2, seed=3)
        for x in range(w):
            d.line([(x, int(ridge[x])), (x, self.yh + 2)], fill=255)
        mx, base = 395, self.yh
        d.rectangle([mx - 70, base - 70, mx + 70, base], fill=255)
        d.ellipse([mx - 52, base - 140, mx + 52, base - 40], fill=255)
        d.rectangle([mx - 3, base - 160, mx + 3, base - 136], fill=255)
        for ox in (-98, 98):
            d.rectangle([mx + ox - 7, base - 175, mx + ox + 7, base], fill=255)
            d.rectangle([mx + ox - 10, base - 120, mx + ox + 10, base - 112], fill=255)
            d.polygon([(mx + ox - 8, base - 175), (mx + ox + 8, base - 175), (mx + ox, base - 205)], fill=255)
        d.ellipse([mx - 125, base - 62, mx - 75, base - 20], fill=255)
        d.rectangle([mx - 125, base - 42, mx - 75, base], fill=255)
        self.sil = np.asarray(sil, np.float32) / 255
        self.lights = [(mx - 40, base - 30), (mx, base - 30), (mx + 40, base - 30), (mx - 100, base - 18),
                       (mx - 98, base - 140), (mx + 98, base - 140)]
        self.lake_base = vgrad([(0, '#101c44'), (1, '#02050d')], h - self.yh)
        ys = np.arange(self.yh, h, dtype=np.float32)
        self.ly = ys
        self.refl_src = self.sky[::-1][:h - self.yh] if self.yh >= h - self.yh else None

    def frame(self, t):
        img = self.sky.copy()
        img = np.concatenate([img, np.zeros((h - self.yh, w, 3), np.float32)], 0)
        # stars
        tw = self.sb * (0.55 + 0.45 * np.sin(self.sf * t * 2 + self.sp))
        for big in (False, True):
            sel = self.big == big
            ys, xs, b = self.sy[sel], self.sx[sel], tw[sel]
            img[ys, xs] += b[:, None] * hexc('#fff6dd')
            if big:
                for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                    img[(ys + dy).clip(0, h - 1), (xs + dx).clip(0, w - 1)] += (b * 0.45)[:, None] * hexc('#fff6dd')
        # thin clouds drifting
        off = int(20 + t * 9)
        c = self.cloud[:, off:off + w]
        cm = np.clip((c - 0.53) * 2.6, 0, 1) * 0.42
        band = np.zeros((h, w), np.float32); band[110:430] = cm
        over(img, band * 0.55, '#27325f')
        add(img, self.glow, '#f5dc9a')
        over(img, self.crescent, '#fbe7ae')
        # lake
        lake = np.repeat(self.lake_base[:, None, :], w, axis=1)
        rows = np.arange(h - self.yh)
        shift = (3 * np.sin(0.16 * rows + 1.6 * t)).astype(np.int32)
        idx = (np.arange(w)[None, :] + shift[:, None]) % w
        src = img[self.yh - 1 - np.minimum(rows, self.yh - 1)]
        refl = src[rows[:, None], idx]
        lake += refl * 0.28
        y = self.ly
        cx = self.moon[0] + 4 * np.sin(0.07 * y + 1.2 * t)
        wid = 5 + (y - self.yh) * 0.11
        bri = (0.3 + 0.7 * (0.5 + 0.5 * np.sin(0.42 * y - 2.4 * t)) ** 3) * np.exp(-(y - self.yh) / 260) * 0.85
        streak = np.exp(-((XX[self.yh:] - cx[:, None]) / wid[:, None]) ** 2) * bri[:, None]
        lake += streak[..., None] * hexc('#f7d98a')
        ripple = 0.92 + 0.08 * np.sin(0.9 * y[:, None] - 1.7 * t + 0.03 * XX[self.yh:])
        lake *= ripple[..., None]
        img[self.yh:] = lake
        # silhouette and lanterns
        over(img, self.sil, '#04070f')
        for i, (lx, ly) in enumerate(self.lights):
            fl = 0.75 + 0.25 * math.sin(t * 5.3 + i * 1.7) * math.sin(t * 2.1 + i)
            add(img, radial(lx, ly, 6) * fl, '#ffcf6a', 1.2)
            add(img, radial(lx, ly, 22) * fl * 0.35, '#ffb347')
            ry = 2 * self.yh - ly
            add(img, np.exp(-((XX - lx) / 3.5) ** 2 - ((YY - ry) / 26) ** 2) * fl * 0.35, '#ffb347')
        return img


class DawnMountains:
    """فجر فوق الجبال وضباب يتحرك بين القمم."""
    def __init__(self, dur):
        self.dur = dur
        self.g0 = vgrad([(0, '#0b1538'), (0.35, '#2e3170'), (0.6, '#a2708e'), (0.68, '#f0b07e'), (1, '#f0b07e')], h)
        self.g1 = vgrad([(0, '#1a2c66'), (0.33, '#5a5aa0'), (0.58, '#f0a382'), (0.68, '#ffe0a8'), (1, '#ffe0a8')], h)
        self.layers = []
        specs = [(640, 150, '#8a6f9e', 1), (730, 130, '#4a3a74', 2), (840, 110, '#1a1434', 3)]
        for base, amp, col, sd in specs:
            ridge = base - amp * noise1d(w + 200, 6, 2, seed=sd)
            self.layers.append((ridge, col))
        self.mist = [noise2d(160, 1800, 6, 4, seed=21), noise2d(160, 1800, 6, 4, seed=22)]
        r = np.random.default_rng(4)
        self.sx = r.integers(0, w, 70); self.sy = r.integers(0, 330, 70); self.sb = r.uniform(0.3, 0.9, 70)

    def frame(self, t):
        p = min(1, t / self.dur)
        g = self.g0 * (1 - p) + self.g1 * p
        img = np.repeat(g[:, None, :], w, axis=1).copy()
        img[self.sy, self.sx] += (self.sb * (1 - p) * 0.9)[:, None] * hexc('#fff6dd')
        sy = 600 - 90 * p
        add(img, radial(300, sy, 250) * (0.35 + 0.35 * p), '#ffd8a0')
        add(img, radial(300, sy, 70) * (0.35 + 0.4 * p), '#fff0cc')
        over(img, smooth(42, 39, np.hypot(XX - 300, YY - sy)) * (0.6 + 0.4 * p), '#fff1cf')
        for k, (ridge, col) in enumerate(self.layers):
            sh = int(t * (1 + k) * 0.8)
            rr = ridge[sh:sh + w]
            m = smooth(-1.0, 1.0, YY - rr[None, :])
            over(img, m, col)
            if k < 2:
                mist = self.mist[k]
                off = int(30 + t * (8 + 6 * k))
                mm = np.clip((mist[:, off:off + w] - 0.45) * 2.2, 0, 1)
                y0 = int(np.median(rr)) - 20
                y0 = min(y0, h - 160)
                band = np.zeros((h, w), np.float32)
                band[y0:y0 + 160] = mm * np.hanning(160)[:, None] * (0.6 + 0.2 * p)
                over(img, band, '#fbe3e6')
        return img


class SeaSunrise:
    """شروق الشمس فوق البحر مع موج ولمعان على الماء."""
    def __init__(self, dur):
        self.dur = dur
        self.yh = 620
        self.sky = vgrad([(0, '#1d2b63'), (0.45, '#6b4f8f'), (0.8, '#e98a62'), (1, '#ffd39a')], self.yh)
        self.sea = vgrad([(0, '#5b4f86'), (0.25, '#2c3a73'), (1, '#0a1433')], h - self.yh)
        self.cloud = [noise2d(300, 1600, 6, 3, seed=31), noise2d(300, 1600, 6, 3, seed=32)]
        self.glit = np.random.default_rng(9).random((h - self.yh + 800, w)).astype(np.float32)
        self.glit = np.asarray(Image.fromarray((self.glit * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7)), np.float32) / 255

    def frame(self, t):
        p = min(1, t / self.dur)
        img = np.zeros((h, w, 3), np.float32)
        img[:self.yh] = self.sky[:, None, :]
        sun_y = self.yh + 8 - 70 * p
        add(img, radial(270, sun_y, 260) * 0.45, '#ffcf8f')
        add(img, radial(270, sun_y, 90) * 0.8, '#fff0c8')
        add(img, radial(270, sun_y, 40) * 0.6, '#ffffff')
        disk = smooth(47, 44, np.hypot(XX - 270, YY - sun_y)) * (YY < self.yh)
        over(img, disk, '#fff6dc')
        for k, cl in enumerate(self.cloud):
            off = int(40 + t * (10 + 8 * k))
            cm = np.clip((cl[:, off:off + w] - 0.5) * 2.4, 0, 1)
            band = np.zeros((h, w), np.float32)
            y0 = 140 + 170 * k
            band[y0:y0 + 300] = cm * np.hanning(300)[:, None] * 0.7
            over(img, band, '#f0a27e' if k == 0 else '#8a5a86')
        sea = np.repeat(self.sea[:, None, :], w, axis=1).copy()
        y = np.arange(h - self.yh, dtype=np.float32)
        d = y / (h - self.yh)
        phase = 16 / (d + 0.06) - 1.8 * t
        band = 0.5 + 0.5 * np.sin(phase[:, None] + 0.02 * XX[self.yh:] * (0.4 + d[:, None]))
        sea *= (0.82 + 0.28 * band)[..., None]
        off = int(t * 28) % 800
        g = self.glit[off:off + h - self.yh]
        spark = np.clip((g - 0.66) * 7, 0, 1) * band
        col = np.exp(-((XX[self.yh:] - 270) / (18 + 190 * d[:, None])) ** 2)
        sea += (spark * col * 1.1)[..., None] * hexc('#fff0c0')
        sea += (col * 0.22 * (1 - d[:, None] * 0.6))[..., None] * hexc('#ffc98a')
        img[self.yh:] = sea
        return img


class DesertSunset:
    """غروب في الصحراء مع نخيل يتمايل وطيور."""
    def __init__(self, dur):
        self.dur = dur
        self.sky = vgrad([(0, '#2b2456'), (0.45, '#8a4a6a'), (0.78, '#e0784e'), (1, '#f7bf6a')], 720)
        xs = np.arange(w, dtype=np.float32)
        self.dunes = [
            (690 - 22 * np.sin(xs / 90 + 1) - 14 * np.sin(xs / 37), '#7a3e46'),
            (760 - 34 * np.sin(xs / 120 + 2.2) - 10 * np.sin(xs / 45 + 1), '#4a2434'),
            (850 - 40 * np.sin(xs / 150 + 0.4) - 12 * np.sin(xs / 60 + 2), '#22112a'),
        ]
        self.haze = noise2d(120, 1600, 5, 4, seed=41)
        self.palms = [(35, 905, 330, 0.05), (515, 910, 300, -0.08), (478, 935, 175, 0.06)]
        self.birds = [(-40, 300, 22, 0.0), (-90, 330, 20, 0.6), (-70, 270, 18, 1.2), (-130, 310, 16, 1.9)]

    def palm(self, d, x0, y0, height, lean, t, i):
        sway = 3 * math.sin(t * 0.9 + i)
        pts = [(x0 + lean * height * s * s + sway * s * s, y0 - height * s) for s in np.linspace(0, 1, 24)]
        for j, (a, b) in enumerate(zip(pts[:-1], pts[1:])):
            wd = 11 - 6 * j / len(pts)
            d.line([a, b], fill=255, width=int(wd))
            if j % 2 == 0:
                d.line([(a[0] - wd / 2 - 1, a[1]), (a[0] + wd / 2 + 1, a[1] - 2)], fill=255, width=2)
        cx, cy = pts[-1]
        d.ellipse([cx - 9, cy - 7, cx + 9, cy + 7], fill=255)
        for k in range(11):
            base_ang = math.radians(-175 + k * 35 if k < 6 else -160 + (k - 6) * 28)
            ang = base_ang + 0.07 * math.sin(t * 1.3 + k * 0.9 + i)
            L = 80 + 22 * math.sin(k * 2.3 + i)
            frond = []
            for s in np.linspace(0, 1, 14):
                x = cx + math.cos(ang) * L * s
                y = cy + math.sin(ang) * L * s * 0.6 + 60 * s ** 2.2 * (abs(math.cos(ang)) + 0.25)
                frond.append((x, y))
            for j, (p0, p1) in enumerate(zip(frond[:-1], frond[1:])):
                d.line([p0, p1], fill=255, width=max(2, int(5 - j * 0.3)))
                dx, dy = p1[0] - p0[0], p1[1] - p0[1]
                nl = math.hypot(dx, dy) + 1e-6
                nx, ny = -dy / nl, dx / nl
                leaf = 16 * math.sin(math.pi * (j + 1) / len(frond)) + 4
                for sgn in (1, -1):
                    ex = p1[0] + nx * leaf * sgn + dx / nl * 3
                    ey = p1[1] + ny * leaf * sgn + abs(leaf) * 0.7
                    d.line([p1, (ex, ey)], fill=255, width=2)

    def frame(self, t):
        p = min(1, t / self.dur)
        img = np.zeros((h, w, 3), np.float32)
        img[:720] = self.sky[:, None, :]
        img[720:] = hexc('#22112a')
        sy = 610 + 40 * p
        add(img, radial(330, sy, 280) * 0.45, '#ffb070')
        add(img, radial(330, sy, 90) * 0.5, '#ffe0a0')
        over(img, smooth(57, 54, np.hypot(XX - 330, YY - sy)), '#ffe6aa')
        off = int(30 + t * 14)
        hz = np.clip((self.haze[:, off:off + w] - 0.45) * 2, 0, 1)
        band = np.zeros((h, w), np.float32); band[600:720] = hz * np.hanning(120)[:, None] * 0.35
        over(img, band, '#f2a37a')
        for ridge, col in self.dunes:
            over(img, smooth(-1, 1, YY - ridge[None, :]), col)
        sil = Image.new('L', (w, h), 0)
        d = ImageDraw.Draw(sil)
        for i, (x0, y0, ht, lean) in enumerate(self.palms):
            self.palm(d, x0, y0, ht, lean, t, i)
        for bx, by, sz, ph in self.birds:
            x = bx + t * 38
            yb = by + 6 * math.sin(t * 0.8 + ph)
            fl = math.sin(t * 7 + ph * 3) * 0.6
            d.line([(x - sz, yb - sz * 0.4 * (1 + fl)), (x, yb), (x + sz, yb - sz * 0.4 * (1 + fl))], fill=255, width=3)
        over(img, np.asarray(sil, np.float32) / 255, '#140a1c')
        return img


# ---------------------------------------------------------------- overlays
def shadowed(layer, blur=7, alpha=0.65, dy=4):
    a = layer.split()[3]
    sh = Image.new('RGBA', layer.size, (0, 0, 0, 0))
    m = a.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * alpha))
    sh.putalpha(m)
    out = Image.new('RGBA', layer.size, (0, 0, 0, 0))
    out.alpha_composite(sh, (0, dy))
    out.alpha_composite(layer)
    return out


def text_line(draw, cx, cy, s, font, fill):
    draw.text((cx, cy), s, font=font, fill=fill, anchor='mm', direction='rtl', language='ar')


def line_width(draw, s, font):
    return draw.textlength(s, font=font, direction='rtl', language='ar')


def wrap(draw, s, font, maxw):
    words = s.split()
    lines, cur = [], []
    for wd in words:
        trial = ' '.join(cur + [wd])
        if cur and line_width(draw, trial, font) > maxw:
            lines.append(' '.join(cur)); cur = [wd]
        else:
            cur.append(wd)
    if cur:
        lines.append(' '.join(cur))
    # balance: move last words so lines are close in length
    return lines


def gold_pill(draw, img, cx, cy, s, font, padx=34, hgt=70):
    tw = line_width(draw, s, font)
    x0, x1 = cx - tw / 2 - padx, cx + tw / 2 + padx
    y0, y1 = cy - hgt / 2, cy + hgt / 2
    grad = Image.new('RGBA', (int(x1 - x0), int(hgt)))
    g = vgrad([(0, '#fff0b3'), (0.55, '#f9d35e'), (1, '#eab33a')], int(hgt))
    arr = np.concatenate([np.repeat(g[:, None, :], grad.size[0], 1) * 255,
                          np.full((int(hgt), grad.size[0], 1), 255, np.float32)], 2).astype(np.uint8)
    grad = Image.fromarray(arr, 'RGBA')
    mask = Image.new('L', grad.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, grad.size[0] - 1, grad.size[1] - 1], radius=int(hgt / 2), fill=255)
    img.paste(grad, (int(x0), int(y0)), mask)
    text_line(draw, cx, cy + 1, s, font, '#1d1406')


def make_static_ui():
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    glow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([755 - 60, 271 - 60, 755 + 60, 271 + 60], fill=(247, 204, 88, 170))
    lay.alpha_composite(glow.filter(ImageFilter.GaussianBlur(14)))
    logo = Image.open(ASSETS + 'logo.png').convert('RGBA').resize((106, 106), Image.LANCZOS)
    m = Image.new('L', (106, 106), 0); ImageDraw.Draw(m).ellipse([0, 0, 105, 105], fill=255)
    logo.putalpha(Image.fromarray(np.minimum(np.asarray(logo.split()[3]), np.asarray(m))))
    lay.alpha_composite(logo, (755 - 53, 271 - 53))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle([115, 232, 680, 308], radius=38, fill=(10, 18, 48, 235), outline='#e2b448', width=3)
    text_line(d, (115 + 680) / 2, 270, SERIES_PILL, F('Bold', 34), '#f6e2a6')
    return lay


def make_hook():
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    text_line(d, 540, 860, 'دقيقة خشوع..', F('Bold', 96), '#f7cc58')
    text_line(d, 540, 990, 'ردّد مع الشيخ ياسر الدوسري', F('Bold', 52), '#f6f1e6')
    return shadowed(lay)


def make_title_and_reciter():
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    gold_pill(d, lay, 540, 420, TITLE_PILL, F('Bold', 40))
    text_line(d, 540, 1440, RECITER, F('Medium', 36), '#f6e2a6')
    return shadowed(lay, blur=6, alpha=0.6, dy=3)


def make_verse(v):
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    size = 66
    while True:
        f = F('Bold', size)
        lines = wrap(d, v['text'], f, 850)
        if len(lines) <= 4 or size <= 52:
            break
        size -= 4
    lh = int(size * 1.95)
    src_f = F('SemiBold', 40)
    content = len(lines) * lh + 30 + 50 + 34 + 10
    top = 905 - content / 2 - 40
    bottom = top + content + 80
    panel = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(panel).rounded_rectangle([60, top, 1020, bottom], radius=36, fill=(8, 16, 40, 150),
                                            outline=(226, 180, 72, 90), width=2)
    y = top + 40 + lh / 2
    tl = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(tl)
    for ln in lines:
        text_line(td, 540, y, ln, f, '#f6f1e6')
        y += lh
    y += 30 - lh / 2 + 25
    text_line(td, 540, y, v['source'], src_f, '#f7cc58')
    bar_y = int(y + 25 + 22)
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    out.alpha_composite(panel)
    out.alpha_composite(shadowed(tl, blur=5, alpha=0.55, dy=3))
    if bottom > 1390:
        print('WARNING panel bottom', bottom, file=sys.stderr)
    return out, bar_y


def make_end_text():
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    parts = []
    l1 = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d1 = ImageDraw.Draw(l1)
    text_line(d1, 540, 880, 'نافذة المعرفة', F('Bold', 88), '#f7cc58')
    l2 = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d2 = ImageDraw.Draw(l2)
    sf = F('Medium', 44)
    text_line(d2, 540, 985, 'معرفة .. ووعي .. لحياة أفضل', sf, '#f6f1e6')
    sw = line_width(d2, 'معرفة .. ووعي .. لحياة أفضل', sf)
    d2.rounded_rectangle([540 - sw / 2, 1030, 540 + sw / 2, 1034], radius=2, fill='#e2b448')
    l3 = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d3 = ImageDraw.Draw(l3)
    text_line(d3, 540, 1120, 'الحلقة القادمة:', F('Medium', 40), '#f6f1e6')
    text_line(d3, 540, 1195, NEXT_TITLE, F('Bold', 60), '#f7cc58')
    return [shadowed(x, 6, 0.5, 3) for x in (l1, l2, l3)]


def ease_out(x):
    x = min(max(x, 0), 1)
    return 1 - (1 - x) ** 3


LOGO_BIG = Image.open(ASSETS + 'logo.png').convert('RGBA')


def end_logo(tl):
    a = ease_out(tl / 0.9)
    size = int(440 * (0.55 + 0.45 * a))
    lg = LOGO_BIG.resize((size, size), Image.LANCZOS).rotate(-140 * (1 - a), resample=Image.BICUBIC)
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    glow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    r = size / 2 + 18
    ImageDraw.Draw(glow).ellipse([540 - r, 560 - r, 540 + r, 560 + r], fill=(247, 204, 88, int(150 * a)))
    lay.alpha_composite(glow.filter(ImageFilter.GaussianBlur(28)))
    lg.putalpha(lg.split()[3].point(lambda v: int(v * min(1, a * 1.4))))
    lay.alpha_composite(lg, (540 - size // 2, 560 - size // 2))
    return lay


# ---------------------------------------------------------------- timeline
v1, v2, v3, v4 = VERSES
SCENES = [
    (0.0, v2['start'] - 0.35, NightLake()),
    (v2['start'] - 0.35, v3['start'] - 0.35, DawnMountains(v3['start'] - v2['start'] + 1)),
    (v3['start'] - 0.35, v4['start'] - 0.35, SeaSunrise(v4['start'] - v3['start'] + 1)),
    (v4['start'] - 0.35, TOTAL, DesertSunset(TOTAL - v4['start'] + 1)),
]
XF = 1.0
END_BG = None


def background(t):
    for i, (a, b, sc) in enumerate(SCENES):
        if a <= t < b or i == len(SCENES) - 1:
            img = sc.frame(t - a + (1 if i else 0))
            if i + 1 < len(SCENES) and t > b - XF / 2:
                nxt_a, _, nsc = SCENES[i + 1]
                k = smooth(b - XF / 2, b + XF / 2, np.float32(t))
                img = img * (1 - k) + nsc.frame(t - nxt_a + 1) * k
            if i > 0 and t < a + XF / 2:
                pa, _, psc = SCENES[i - 1]
                k = smooth(a - XF / 2, a + XF / 2, np.float32(t))
                img = psc.frame(t - pa + (1 if i - 1 else 0)) * (1 - k) + img * k
            return img
    raise RuntimeError


def end_bg():
    g = vgrad([(0, '#0a1230'), (0.5, '#081028'), (1, '#050a1c')], h)
    img = np.repeat(g[:, None, :], w, 1).copy()
    add(img, radial(270, 280, 260) * 0.18, '#e2b448')
    return img


END_BG_IMG = end_bg()

print('building overlays', file=sys.stderr)
UI = make_static_ui()
HOOK = make_hook()
TR = make_title_and_reciter()
VLAY = [make_verse(v) for v in VERSES]
ENDTXT = make_end_text()


def fade(t, a, b, fin=0.35, fout=0.3):
    if t < a or t > b:
        return 0.0
    return float(min(1, (t - a) / fin if fin else 1, (b - t) / fout if fout else 1))


def with_alpha(layer, k):
    if k >= 0.999:
        return layer
    l2 = layer.copy()
    l2.putalpha(layer.split()[3].point(lambda v: int(v * k)))
    return l2


def render(t):
    bg = background(t)
    if t >= END_START:
        k = smooth(END_START, END_START + 0.6, np.float32(t))
        bg = bg * (1 - k) + END_BG_IMG * k
    bg = bg * VIGN
    frame = Image.fromarray((np.clip(bg, 0, 1) * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR).convert('RGBA')
    ui_k = fade(t, -1, END_START + 0.3, 0.01, 0.3)
    if ui_k > 0:
        frame.alpha_composite(with_alpha(UI, ui_k))
    hk = fade(t, -1, 1.6, 0.01, 0.3)
    if hk > 0:
        frame.alpha_composite(with_alpha(HOOK, hk))
    trk = fade(t, 1.6, END_START + 0.3, 0.35, 0.3)
    if trk > 0:
        frame.alpha_composite(with_alpha(TR, trk))
    for v, (lay, bar_y) in zip(VERSES, VLAY):
        k = fade(t, v['show_from'], v['show_to'], 0.35, 0.3)
        if k > 0:
            frame.alpha_composite(with_alpha(lay, k))
            prog = min(1, max(0, (t - v['start']) / v['dur']))
            d = ImageDraw.Draw(frame)
            a = int(255 * k)
            d.rounded_rectangle([300, bar_y - 4, 780, bar_y + 4], radius=4, fill=(255, 255, 255, int(45 * k)))
            if prog > 0:
                x1 = 780 - 480 * prog  # fills right-to-left
                d.rounded_rectangle([x1, bar_y - 4, 780, bar_y + 4], radius=4, fill=(247, 204, 88, a))
    if t >= END_START:
        tl = t - END_START - 0.35
        if tl >= 0:
            frame.alpha_composite(end_logo(tl))
        for i, lay in enumerate(ENDTXT):
            k = fade(tl, 0.45 + 0.3 * i, 99, 0.45, 0.01)
            if k > 0:
                frame.alpha_composite(with_alpha(lay, k))
    out = frame.convert('RGB')
    blk = fade(t, TOTAL - 1.0, TOTAL + 1, 0.001, 0.001)
    if t > TOTAL - 1.0:
        k = (t - (TOTAL - 1.0)) / 1.0
        out = Image.blend(out, Image.new('RGB', (W, H), 'black'), min(1, k))
    return out


if PREVIEW:
    for tt in PREVIEW:
        render(tt).save(f'preview_{tt:05.1f}.jpg', quality=88)
        print('preview', tt, file=sys.stderr)
    sys.exit(0)

n = int(round(TOTAL * FPS))
proc = subprocess.Popen(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                         '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast',
                         '-crf', '20', '-pix_fmt', 'yuv420p', OUT_VIDEO], stdin=subprocess.PIPE)
for i in range(n):
    proc.stdin.write(render(i / FPS).tobytes())
    if i % 150 == 0:
        print('frame', i, '/', n, file=sys.stderr, flush=True)
proc.stdin.close()
proc.wait()
print('done', OUT_VIDEO, file=sys.stderr)
