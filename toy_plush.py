"""
toy_plush.py — 玩偶娃娃（3 款）：鯊魚、小丑魚、鯨魚，大約跟貓咪一樣大

從側面看、面向右畫。絨毛布料：柔和的明暗、一圈一圈的捲毛紋路、圓滾滾的輪廓。
貓咪想睡覺時有機會去抱著娃娃睡；平常會叼著娃娃跑、拖著娃娃走；
兩隻貓都在附近時會一左一右搶娃娃。
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainterPath, QColor, QLinearGradient, QRadialGradient, QImage, QPainter, QPen

import toy_render
from toy_render import TOYS, DRAW, _pen, _tc
from toy_styles import _style

PL_W, PL_H, PL_G = 100, 46, 44          # 娃娃本身的畫布（面向右）
PX, PY = 10, 18                         # 娃娃放在玩具畫布的哪裡（四周留空間，叼著、拖著時才不會被切掉）
TW, TH, TG = 120, 66, 62                # 玩具畫布寬、高、地面
HELD = ("carry", "drag", "tug")         # 被貓咪咬在嘴裡（畫在前景那一層，蓋在貓咪上面）


def _c(col):
    return _tc(QColor(col))


def _shade(c, k):
    c = QColor(c)
    return c.lighter(int(100 + k * 100)) if k > 0 else c.darker(int(100 - k * 100))


def _plush_fill(p, path, base, y0, y1, line, seed=1, curl=None, w=1.3):
    """絨毛布料：上亮下暗的漸層 + 一圈一圈的捲毛紋路 + 深色描邊"""
    b = _c(base)
    g = QLinearGradient(0, y0, 0, y1)
    g.setColorAt(0, _shade(b, 0.14))
    g.setColorAt(0.55, b)
    g.setColorAt(1, _shade(b, -0.12))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawPath(path)
    p.save()
    p.setClipPath(path, Qt.IntersectClip)
    r = path.boundingRect()
    rnd = random.Random(seed)
    cc = QColor(curl) if curl else _shade(b, -0.16)
    cc.setAlpha(120)
    hl = _shade(b, 0.22)
    hl.setAlpha(110)
    step = 4.2
    y = r.top() + 2
    row = 0
    while y < r.bottom():
        x = r.left() + (row % 2) * step / 2
        while x < r.right():
            jx, jy = rnd.uniform(-0.8, 0.8), rnd.uniform(-0.6, 0.6)
            a0 = rnd.uniform(0, 360)
            p.setBrush(Qt.NoBrush)
            p.setPen(_pen(cc, 0.6))
            p.drawArc(QRectF(x + jx - 1.5, y + jy - 1.2, 3.0, 2.4), int(a0 * 16), int(230 * 16))
            p.setPen(_pen(hl, 0.5))
            p.drawArc(QRectF(x + jx - 1.0, y + jy - 1.3, 2.0, 1.6), int((a0 + 200) * 16), int(120 * 16))
            x += step
        y += step * 0.8
        row += 1
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(_c(line), w))
    p.drawPath(path)


def _eye(p, x, y, r=1.5):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#1d1b20"))
    p.drawEllipse(QPointF(x, y), r, r * 1.1)
    p.setBrush(QColor(255, 255, 255, 230))
    p.drawEllipse(QPointF(x + r * 0.35, y - r * 0.4), r * 0.38, r * 0.38)


def _shadow(p, x1, x2, G):
    g = QRadialGradient(QPointF(0, 0), 1.0)
    g.setColorAt(0, QColor(0, 0, 0, 50))
    g.setColorAt(1, QColor(0, 0, 0, 0))
    p.save()
    p.translate((x1 + x2) / 2, G)
    p.scale((x2 - x1) / 2, 2.4)
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(0, 0), 1, 1)
    p.restore()


def _squish(p, st, cx, G):
    """被叼著、被拉的時候：布料被拉長一點（st["stretch"] 0~1）"""
    k = (st or {}).get("stretch", 0.0)
    if k:
        p.translate(cx, G)
        p.scale(1 + 0.12 * k, 1 - 0.08 * k)
        p.translate(-cx, -G)


# ======================================================================== 鯊魚
def draw_plush_shark(p, st, t, layer="all"):
    G = PL_G
    line = "#4b5a7c"
    if not (st or {}).get("held"):
        _shadow(p, 10, 88, G)
    p.save()
    _squish(p, st, 50, G)
    # 尾巴（直立的月牙）
    tail = QPainterPath()
    tail.moveTo(23, 29)
    tail.cubicTo(17, 25, 11, 16, 7, 11)
    tail.cubicTo(4, 8, 8, 7, 11, 9)
    tail.cubicTo(16, 13, 19, 18, 21, 23)
    tail.cubicTo(18, 30, 13, 36, 9, 39)
    tail.cubicTo(6, 41.5, 9, 43, 12, 41.5)
    tail.cubicTo(18, 39, 22, 36, 26, 34)
    tail.closeSubpath()
    _plush_fill(p, tail, "#8193bd", 9, 41, line, 3)
    # 背鰭
    fin = QPainterPath()
    fin.moveTo(45, 15.5)
    fin.cubicTo(47, 9, 51, 4, 55, 2.5)
    fin.cubicTo(58, 1.5, 58.5, 4, 58, 7)
    fin.cubicTo(57.5, 10, 59, 13, 62, 15.5)
    fin.closeSubpath()
    _plush_fill(p, fin, "#8193bd", 1, 16, line, 4)
    # 身體（胖胖的，往尾巴收）
    body = QPainterPath()
    body.moveTo(20, 29)
    body.cubicTo(30, 17, 50, 12, 70, 14)
    body.cubicTo(86, 15, 96, 24, 95, 32)
    body.cubicTo(94, 39, 86, 43, 70, 43)
    body.cubicTo(52, 43.5, 34, 41, 20, 34)
    body.closeSubpath()
    _plush_fill(p, body, "#8597c1", 12, 44, line, 1)
    # 白肚子
    p.save()
    p.setClipPath(body)
    belly = QPainterPath()
    belly.moveTo(30, 40)
    belly.cubicTo(48, 34, 74, 33, 98, 31)
    belly.lineTo(98, 50)
    belly.lineTo(30, 50)
    belly.closeSubpath()
    _plush_fill(p, belly, "#f4f3f0", 31, 45, "#f4f3f0", 2, curl="#d9d6d0", w=0.1)
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(_c(line), 1.3))
    p.drawPath(body)
    # 胸鰭
    pf = QPainterPath()
    pf.moveTo(58, 37)
    pf.cubicTo(56, 42, 52, 46, 47, 46)
    pf.cubicTo(50, 42, 51, 39, 52, 36)
    pf.closeSubpath()
    _plush_fill(p, pf, "#7a8cb6", 36, 46, line, 5)
    _eye(p, 84, 27, 1.5)
    p.setPen(_pen(QColor("#4b5a7c"), 0.9))                     # 小小的嘴
    m = QPainterPath()
    m.moveTo(88, 33.5)
    m.quadTo(90.5, 34.8, 92.5, 33.2)
    p.drawPath(m)
    p.restore()


# ======================================================================== 小丑魚
def draw_plush_clown(p, st, t, layer="all"):
    G = PL_G
    line = "#a24f22"
    if not (st or {}).get("held"):
        _shadow(p, 14, 86, G)
    p.save()
    _squish(p, st, 50, G)
    tail = QPainterPath()                                       # 尾巴（圓圓的扇形）
    tail.moveTo(26, 27)
    tail.cubicTo(18, 20, 10, 15, 7, 17)
    tail.cubicTo(5, 24, 5, 32, 7, 39)
    tail.cubicTo(11, 41, 19, 36, 26, 32)
    tail.closeSubpath()
    _plush_fill(p, tail, "#f38a4a", 15, 41, line, 3)
    dor = QPainterPath()                                        # 背鰭（圓圓的一坨）
    dor.moveTo(46, 10)
    dor.cubicTo(46, 3, 54, 1, 59, 4)
    dor.cubicTo(62, 6, 62, 9, 61, 11)
    dor.closeSubpath()
    _plush_fill(p, dor, "#f38a4a", 1, 12, line, 4)
    body = QPainterPath()                                       # 圓滾滾的身體
    body.moveTo(24, 29)
    body.cubicTo(28, 15, 48, 8, 66, 9.5)
    body.cubicTo(84, 11, 93, 21, 92, 30)
    body.cubicTo(91, 39, 80, 44, 62, 44)
    body.cubicTo(44, 44, 28, 40, 24, 32)
    body.closeSubpath()
    _plush_fill(p, body, "#f58c4c", 9, 44, line, 1)
    p.save()                                                    # 三條白色的帶子（白色絨毛、細細的深色邊）
    p.setClipPath(body)
    for (xa, xb, bend) in ((33, 40, 2), (51, 60, 3), (72, 78, 2)):
        band = QPainterPath()
        band.moveTo(xa, 0)
        band.cubicTo(xa - bend, 18, xa - bend, 32, xa + 1, 48)
        band.lineTo(xb + 1, 48)
        band.cubicTo(xb + bend, 32, xb + bend, 18, xb, 0)
        band.closeSubpath()
        _plush_fill(p, band, "#fbf7f2", 6, 44, "#e9c9b0", 2, curl="#e2d9cf", w=0.6)
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(_c(line), 1.3))
    p.drawPath(body)
    pf = QPainterPath()                                         # 胸鰭
    pf.moveTo(66, 34)
    pf.cubicTo(64, 40, 60, 44, 55, 44.5)
    pf.cubicTo(57, 40, 59, 36, 61, 33)
    pf.closeSubpath()
    _plush_fill(p, pf, "#f08445", 33, 45, line, 5)
    _eye(p, 86, 24, 1.6)
    p.restore()


# ======================================================================== 鯨魚
def draw_plush_whale(p, st, t, layer="all"):
    G = PL_G
    line = "#3c5566"
    if not (st or {}).get("held"):
        _shadow(p, 6, 96, G)
    p.save()
    _squish(p, st, 50, G)
    tail = QPainterPath()                                       # 平平的尾鰭（往上翹）
    tail.moveTo(18, 34)
    tail.cubicTo(12, 32, 6, 30, 2, 24)
    tail.cubicTo(6, 23, 10, 25, 12, 27)
    tail.cubicTo(10, 22, 9, 17, 11, 14)
    tail.cubicTo(16, 18, 19, 25, 22, 31)
    tail.closeSubpath()
    _plush_fill(p, tail, "#5f8296", 14, 35, line, 3)
    body = QPainterPath()                                       # 又長又大的身體，頭圓圓的
    body.moveTo(16, 33)
    body.cubicTo(30, 27, 48, 16, 70, 15)
    body.cubicTo(88, 14.5, 98, 22, 98, 31)
    body.cubicTo(98, 39, 90, 43.5, 72, 43.5)
    body.cubicTo(50, 43.5, 30, 40, 16, 36)
    body.closeSubpath()
    _plush_fill(p, body, "#5d8195", 14, 44, line, 1)
    p.save()
    p.setClipPath(body)
    belly = QPainterPath()                                      # 奶油色的肚子
    belly.moveTo(14, 37)
    belly.cubicTo(40, 35, 70, 33, 100, 32)
    belly.lineTo(100, 50)
    belly.lineTo(14, 50)
    belly.closeSubpath()
    _plush_fill(p, belly, "#efe6d3", 32, 45, "#efe6d3", 2, curl="#d8ccb4", w=0.1)
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(_c(line), 1.3))
    p.drawPath(body)
    pf = QPainterPath()                                         # 胸鰭
    pf.moveTo(66, 36)
    pf.cubicTo(63, 41, 58, 45, 53, 45.5)
    pf.cubicTo(56, 41, 58, 37, 60, 35)
    pf.closeSubpath()
    _plush_fill(p, pf, "#56798c", 35, 46, line, 5)
    _eye(p, 84, 29, 1.4)
    p.setPen(Qt.NoPen)                                          # 粉紅腮紅
    p.setBrush(QColor(255, 140, 160, 140))
    p.drawEllipse(QPointF(85.5, 33.2), 2.3, 1.2)
    p.restore()


PLUSHES = [("plush", "鯊魚娃娃", "#8597c1", draw_plush_shark),
           ("plush_clown", "小丑魚娃娃", "#f58c4c", draw_plush_clown),
           ("plush_whale", "鯨魚娃娃", "#5d8195", draw_plush_whale)]
LOCAL = {k: fn for k, _, _, fn in PLUSHES}
# 叼的地方（娃娃自己的座標）：top = 背上（叼著跑）、tail = 尾巴（拖著走）；back = 背中間的高度（頭靠上去的地方）
GRIPS = {"plush": dict(top=(53, 5), tail=(13, 27), back=14.0),
         "plush_clown": dict(top=(54, 5), tail=(10, 28), back=10.0),
         "plush_whale": dict(top=(62, 16.5), tail=(10, 26), back=15.5)}


def _wrap(fn):
    def draw(p, st, t, layer):
        mode = st.get("mode")
        if mode == "sleep":                      # 貓咪抱著睡：由貓咪那邊畫
            return
        if mode in HELD:                         # 咬在嘴裡：只畫在前景那一層
            h = st.get("hold")
            if layer != "front" or not h:
                return
            k = h["k"]
            sx = h.get("sx", 1)
            stt = h.get("stretch", 0.0)
            p.save()
            p.translate(h["ax"], h["ay"])
            p.rotate(h.get("rot", 0.0))
            p.scale(k * sx * (1 + 0.12 * stt), k * (1 - 0.08 * stt))
            p.translate(-h["px"], -h["py"])
            fn(p, {"held": True}, t)
            p.restore()
            return
        if layer == "front":
            return
        p.save()
        p.translate(PX, PY)
        fn(p, st, t)
        p.restore()
    return draw


def paint_local(p, model, color, t=0.0):
    """直接畫娃娃本身（娃娃的座標、套用換色），貓咪抱著睡時用"""
    sp = TOYS[model]
    old = toy_render._TINT
    toy_render._TINT = toy_render._make_tint(sp["tint"], color) if color else None
    try:
        LOCAL[model](p, {"held": True}, t)
    finally:
        toy_render._TINT = old


_DENT = {}
DENT_DEPTH, DENT_HALF = 10.0, 24.0


def dented(model, color, sc, flip, dent_x):
    """頭靠在娃娃上：把頭底下那一段壓扁（兩旁鼓起來一點）。回傳 (圖, 圖的縮放倍數)，圖的 (0,0) 是玩具畫布左上角"""
    key = (model, color, round(sc, 3), bool(flip), int(round(dent_x)))
    if key in _DENT:
        return _DENT[key]
    SS = sc * 2
    src = QImage(int(TW * SS) + 2, int(TH * SS) + 2, QImage.Format_ARGB32_Premultiplied)
    src.fill(0)
    q = QPainter(src)
    toy_render.paint_toy(q, model, SS, flip, {}, 0.0, "all", color)
    q.end()
    out = QImage(src.size(), QImage.Format_ARGB32_Premultiplied)
    out.fill(0)
    q = QPainter(out)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    cx, half, depth = dent_x * SS, DENT_HALF * SS, DENT_DEPTH * SS
    H = src.height()
    for x in range(src.width()):
        u = (x - cx) / half
        d = depth * (0.5 + 0.5 * math.cos(math.pi * u)) ** 1.2 if abs(u) < 1 else 0.0
        if 0.75 < abs(u) < 1.55:                         # 被壓的旁邊：布料往上鼓起來一點
            d -= 2.2 * SS * math.sin(math.pi * (abs(u) - 0.75) / 0.8)
        if abs(d) < 0.3:
            q.drawImage(QRectF(x, 0, 1, H), src, QRectF(x, 0, 1, H))
        else:
            q.drawImage(QRectF(x, d, 1, H - d), src, QRectF(x, 0, 1, H))
    top = (PY + GRIPS[model]["back"]) * SS + depth           # 壓下去的地方：一點陰影和皺褶
    g = QRadialGradient(QPointF(cx, top), half * 0.9)
    g.setColorAt(0, QColor(0, 0, 0, 55))
    g.setColorAt(1, QColor(0, 0, 0, 0))
    q.setCompositionMode(QPainter.CompositionMode_SourceAtop)
    q.setPen(Qt.NoPen)
    q.setBrush(g)
    q.drawEllipse(QPointF(cx, top), half * 0.9, 6 * SS)
    q.setPen(QPen(QColor(0, 0, 0, 60), 0.8 * SS))
    q.setBrush(Qt.NoBrush)
    for sgn in (-1, 1):
        pth = QPainterPath()
        x0 = cx + sgn * half * 0.75
        pth.moveTo(x0, top - depth * 0.6)
        pth.quadTo(x0 + sgn * 2 * SS, top - depth * 0.6 + 4 * SS, x0 + sgn * SS, top - depth * 0.6 + 8 * SS)
        q.drawPath(pth)
    q.end()
    if len(_DENT) > 24:
        _DENT.clear()
    _DENT[key] = (out, SS)
    return _DENT[key]


TOYS["plush"] = dict(tint="#8597c1", name="魚魚娃娃", emoji="🦈", w=TW, h=TH, ground=TG, style="鯊魚娃娃",
                     desc="跟貓咪差不多大的絨毛娃娃：貓咪想睡覺時有機會抱著它睡（或把頭靠在它身上），"
                          "平常會叼著它跑、咬著尾巴倒退著拖走；兩隻貓都在旁邊時會一左一右搶娃娃。",
                     acts=["plush"], cap=1, weight=1.0, front=True, grips=GRIPS["plush"])
DRAW["plush"] = _wrap(draw_plush_shark)
_style("plush", "plush_clown", "小丑魚娃娃", "#f58c4c", _wrap(draw_plush_clown), emoji="🐠",
       grips=GRIPS["plush_clown"])
_style("plush", "plush_whale", "鯨魚娃娃", "#5d8195", _wrap(draw_plush_whale), emoji="🐋",
       grips=GRIPS["plush_whale"])
