"""
sprite_color.py — 參考圖畫的品種（布偶貓、緬因貓）換顏色

原圖的毛色用「漸層對應」換掉：最亮的底毛 → 底色，深的花紋 → 花紋色，中間的深淺照比例混合
（原圖的陰影、層次都保留）。黑色線條、粉紅色（鼻子、耳朵內側、肉球）、白色高光不動；
眼睛用色相找出來，換成眼睛顏色（亮度保留）。
緬因貓的白色圍兜、白腳掌：亮度超過 keep_light 的保留原色。
加菲貓（橘色虎斑）：毛色本身很鮮豔、眼睛也是橘色系，所以毛用色相範圍 fur_hue 找（不看彩度），
眼睛用位置找（eyes：每個零件上虹膜的橢圓）。
"""
import numpy as np
from PySide6.QtGui import QImage, QColor


def _hex(c):
    c = QColor(c)
    return np.array([c.red(), c.green(), c.blue()], float)


def _lum(rgb):
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


def _hsv(rgb):
    r, g, b = rgb[..., 0] / 255.0, rgb[..., 1] / 255.0, rgb[..., 2] / 255.0
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    d = mx - mn
    h = np.zeros_like(mx)
    m = d > 1e-6
    rm = m & (mx == r)
    gm = m & (mx == g) & ~rm
    bm = m & ~rm & ~gm
    h[rm] = ((g - b)[rm] / d[rm]) % 6
    h[gm] = (b - r)[gm] / d[gm] + 2
    h[bm] = (r - g)[bm] / d[bm] + 4
    h /= 6
    s = np.where(mx > 0, d / np.maximum(mx, 1e-6), 0)
    return h, s, mx


def _rgb(h, s, v):
    i = np.floor(h * 6).astype(int) % 6
    f = h * 6 - np.floor(h * 6)
    p, q, t = v * (1 - s), v * (1 - f * s), v * (1 - (1 - f) * s)
    out = np.zeros(h.shape + (3,))
    for k, (a, b, c) in enumerate(((v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q))):
        sel = i == k
        out[sel] = np.stack([a[sel], b[sel], c[sel]], -1)
    return out * 255


def targets(cfg, main, pat):
    """使用者選的顏色 → 漸層兩端實際用的顏色（選品種預設色時剛好等於原圖的顏色）"""
    dm, dp, _ = cfg["default"]
    C = np.clip(_hex(cfg["src_main"]) * _hex(main) / np.maximum(_hex(dm), 1), 0, 255)
    P = np.clip(_hex(cfg["src_pat"]) * _hex(pat) / np.maximum(_hex(dp), 1), 0, 255)
    return C, P


def recolor_rgba(a, cfg, main, pat, eye, protect=(), eyes=()):
    """a：H x W x 4 uint8（RGBA，不預乘）。回傳換好顏色的新陣列
    eyes：這塊圖上虹膜的橢圓 (cx, cy, rx, ry)（cfg 有 fur_hue 的品種用位置找眼睛）"""
    dm, dp, de = cfg["default"]
    do_fur = QColor(main) != QColor(dm) or QColor(pat) != QColor(dp)
    do_eye = QColor(eye) != QColor(de)
    out = a.astype(float)
    rgb = out[..., :3]
    vis = a[..., 3] > 0
    L = _lum(rgb)
    h, s, v = _hsv(rgb)
    keep = np.zeros(L.shape, bool)
    for x0, y0, x1, y1 in protect:
        keep[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] = True
    fur_hue = cfg.get("fur_hue")
    if fur_hue:                                          # 眼睛用位置找（虹膜的橢圓裡面）
        yy, xx = np.mgrid[0:L.shape[0], 0:L.shape[1]]
        eye_m = np.zeros(L.shape, bool)
        for cx, cy, rx, ry in eyes:
            eye_m |= ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1.0
        eye_m &= vis & (s > 0.2) & ~keep
    else:
        lo_h, hi_h = cfg["eye_hue"]
        eye_m = vis & (s > 0.3) & (h >= lo_h) & (h <= hi_h) & ~keep
    if do_fur:
        C, P = targets(cfg, main, pat)
        Lp, Lc = float(_lum(_hex(cfg["src_pat"]))), float(_lum(_hex(cfg["src_main"])))
        ink_l = cfg.get("ink_l", 45.0)
        t = np.clip((L - Lp) / (Lc - Lp), -10, 10)[..., None]
        new = P * (1 - t) + C * t
        k = np.clip((Lp - L) / max(1.0, Lp - ink_l), 0, 1)[..., None]
        new = np.where((L < Lp)[..., None], P * (1 - k) + rgb * k, new)
        kl = cfg.get("keep_light")
        if kl is None:
            k2 = np.clip((L - Lc) / max(1.0, 255 - Lc), 0, 1)[..., None]
            new = np.where((L > Lc)[..., None], C + (255 - C) * k2, new)
        else:
            k2 = np.clip((L - Lc) / max(1.0, kl - Lc), 0, 1)[..., None]
            new = np.where((L > Lc)[..., None], C * (1 - k2) + rgb * k2, new)
        new = np.where((L < ink_l)[..., None], rgb, new)
        if fur_hue:                                      # 鮮豔的毛色：看色相（粉紅鼻子、耳朵內側、白鬍鬚不在範圍內）
            fur = vis & (h >= fur_hue[0]) & (h <= fur_hue[1]) & (s > cfg.get("fur_sat_min", 0.12)) & ~eye_m & ~keep
        else:
            fur = vis & (s < cfg["sat_max"]) & ~eye_m & ~keep
        rgb[fur] = np.clip(new[fur], 0, 255)
    em = eye_m & (L > 50)
    if do_eye and em.any():
        th, ts, tv = _hsv(_hex(eye)[None, None, :])
        sh, sv = max(0.05, float(np.median(s[em]))), max(0.05, float(np.median(v[em])))
        e = _rgb(np.full(h.shape, th[0, 0]), np.clip(s * ts[0, 0] / sh, 0, 1), np.clip(v * tv[0, 0] / sv, 0, 1))
        rgb[em] = e[em]
    out[..., :3] = rgb
    return out.round().astype(np.uint8)


def recolor_qimage(img, cfg, main, pat, eye, protect=(), eyes=()):
    src = img.convertToFormat(QImage.Format_RGBA8888)
    w, h, bpl = src.width(), src.height(), src.bytesPerLine()
    arr = np.frombuffer(src.constBits(), np.uint8, count=bpl * h).reshape(h, bpl // 4, 4)[:, :w].copy()
    out = np.ascontiguousarray(recolor_rgba(arr, cfg, main, pat, eye, protect, eyes))
    q = QImage(out.data, w, h, w * 4, QImage.Format_RGBA8888)
    return q.copy()


def recolor_color(qc, cfg, main, pat, eye):
    """單一個顏色（例如閉眼時蓋眼睛的臉罩色）用同樣的規則換"""
    c = QColor(qc)
    a = np.array([[[c.red(), c.green(), c.blue(), 255]]], np.uint8)
    o = recolor_rgba(a, cfg, main, pat, eye)[0, 0]
    return QColor(int(o[0]), int(o[1]), int(o[2]))
