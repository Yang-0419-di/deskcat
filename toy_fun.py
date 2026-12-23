"""
toy_fun.py — 氣球（3 款）和大砲（3 款）

氣球：可以放在任何高度（懸空），會輕輕上下飄；被大砲射出來的貓咪撞到就「砰」一聲破掉。
大砲：放在地上，砲管角度可以調（10°～80°）。貓咪跳進砲口，點火後被射出去，
      用「兩手舉高」的站姿、順著飛的方向轉，撞到氣球就把氣球撞破，一直飛到螢幕邊緣才停下來爬下來。
toy_extra.py 最後會 import 這個檔案。
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainterPath, QColor, QRadialGradient, QLinearGradient, QTransform

from toy_render import TOYS, DRAW, _pen, _fill, _rrect, _ellipse, _poly, _shadow, _tc
from toy_styles import _style, _puff, _heart, _star


def _eye(p, x, y, r=1.6):
    _fill(p, _ellipse(x, y, r, r * 1.15), "#2a2230", "#2a2230", 0.3)
    _fill(p, _ellipse(x - r * 0.35, y - r * 0.4, r * 0.38, r * 0.38), "#ffffff", "#ffffff", 0.1)


def _blush(p, x, y, r=2.4):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 120, 150, 110))
    p.drawEllipse(QPointF(x, y), r, r * 0.6)


# ======================================================================== 氣球
BL_W, BL_H, BL_G = 56, 122, 120
BL_C = (28, 38)          # 氣球中心（碰撞用）
BL_R = 21                # 碰撞半徑


def balloon_bob(t):
    """氣球輕輕上下飄、左右晃"""
    return math.sin(t * 1.3) * 2.2, math.sin(t * 0.8) * 3.0


def _string(p, x0, y0, t, col="#8a7a90"):
    path = QPainterPath()
    path.moveTo(x0, y0)
    n = 6
    for k in range(1, n + 1):
        u = k / n
        x = x0 + math.sin(t * 1.6 + u * 5) * 3.0 * u
        path.lineTo(x, y0 + (BL_G - 2 - y0) * u)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(col, 1.1))
    p.drawPath(path)


def _shine(p, x, y, rx, ry):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 170))
    p.drawEllipse(QPointF(x, y), rx, ry)
    p.setBrush(QColor(255, 255, 255, 120))
    p.drawEllipse(QPointF(x + rx * 0.9, y + ry * 1.9), rx * 0.35, ry * 0.35)


def _pop_fx(p, st, t, color):
    """破掉的瞬間：碎片往外飛、一圈星星、「砰」"""
    age = t - st["pop"]
    if age < 0 or age > 0.7:
        return
    k = age / 0.7
    cx, cy = BL_C
    p.save()
    for j in range(9):
        a = math.radians(j * 40 + 15)
        d = 6 + age * 70
        x, y = cx + math.cos(a) * d, cy + math.sin(a) * d + age * age * 60
        tr = QTransform()
        tr.translate(x, y)
        tr.rotate(j * 50 + age * 500)
        shard = tr.map(_poly([(-3.5, -1.5), (3.5, -2.5), (2, 2.2), (-2.5, 1.8)]))
        c = QColor(_tc(QColor(color)))
        c.setAlphaF(1 - k)
        p.setBrush(c)
        p.setPen(Qt.NoPen)
        p.drawPath(shard)
    p.setPen(_pen(QColor(255, 220, 90, int(255 * (1 - k))), 1.6))
    for j in range(8):
        a = math.radians(j * 45)
        d0, d1 = 10 + age * 30, 16 + age * 44
        p.drawLine(QPointF(cx + math.cos(a) * d0, cy + math.sin(a) * d0),
                   QPointF(cx + math.cos(a) * d1, cy + math.sin(a) * d1))
    p.restore()


def _balloon_common(p, st, t, body_fn, color):
    if st.get("pop") is not None:
        _pop_fx(p, st, t, color)
        return
    dx, dy = balloon_bob(t)
    p.save()
    p.translate(dx, dy)
    knot = body_fn(p)
    p.restore()
    _string(p, knot[0] + dx, knot[1] + dy, t)


def draw_balloon_red(p, st, t, layer):
    """經典紅氣球：圓圓亮亮的，下面一個小結"""
    def body(p):
        cx, cy = BL_C
        path = QPainterPath()
        path.moveTo(cx, cy + 26)
        path.cubicTo(cx - 30, cy + 14, cx - 24, cy - 26, cx, cy - 25)
        path.cubicTo(cx + 24, cy - 26, cx + 30, cy + 14, cx, cy + 26)
        g = QRadialGradient(QPointF(cx - 7, cy - 9), 30)
        g.setColorAt(0, _tc(QColor("#ff8a8a")))
        g.setColorAt(0.55, _tc(QColor("#ef3d4a")))
        g.setColorAt(1, _tc(QColor("#b51f33")))
        p.setBrush(g)
        p.setPen(_pen("#7a1022", 1.5))
        p.drawPath(path)
        _shine(p, cx - 9, cy - 11, 4.5, 7)
        _fill(p, _poly([(cx - 3.5, cy + 30), (cx + 3.5, cy + 30), (cx, cy + 25.5)]), "#ef3d4a", "#7a1022", 1.2)
        return cx, cy + 30
    _balloon_common(p, st, t, body, "#ef3d4a")


def draw_balloon_heart(p, st, t, layer):
    """愛心鋁箔氣球：粉紅愛心、亮晶晶，旁邊閃小星星"""
    def body(p):
        cx, cy = BL_C
        hp = _heart(cx, cy - 2, 17)
        g = QLinearGradient(cx - 20, cy - 24, cx + 20, cy + 22)
        g.setColorAt(0, _tc(QColor("#ffd1e3")))
        g.setColorAt(0.45, _tc(QColor("#ff7fb0")))
        g.setColorAt(1, _tc(QColor("#d94a87")))
        p.setBrush(g)
        p.setPen(_pen("#8f2457", 1.5))
        p.drawPath(hp)
        p.setPen(_pen(QColor(255, 255, 255, 140), 1.0))         # 鋁箔的壓邊
        p.setBrush(Qt.NoBrush)
        p.drawPath(_heart(cx, cy - 2, 13.5))
        _shine(p, cx - 9, cy - 12, 3.5, 5.5)
        for j, (sx, sy) in enumerate(((cx + 19, cy - 20), (cx - 21, cy + 4), (cx + 16, cy + 12))):
            k = 0.5 + 0.5 * math.sin(t * 3 + j * 2)
            _fill(p, _star(sx, sy, 2.2 + 1.4 * k, 4, 0.35, 0), "#fff6b0", "#d9a520", 0.6)
        _fill(p, _poly([(cx - 2.5, cy + 19), (cx + 2.5, cy + 19), (cx, cy + 14.5)]), "#ff7fb0", "#8f2457", 1.0)
        return cx, cy + 19
    _balloon_common(p, st, t, body, "#ff7fb0")


def draw_balloon_cat(p, st, t, layer):
    """貓頭氣球：圓圓的貓臉、尖耳朵、眼睛瞇瞇笑"""
    def body(p):
        cx, cy = BL_C
        head = _ellipse(cx, cy + 2, 23, 20)
        for s in (-1, 1):
            head = head.united(_poly([(cx + s * 21, cy - 4), (cx + s * 17, cy - 27), (cx + s * 4, cy - 15)]))
        g = QRadialGradient(QPointF(cx - 7, cy - 8), 30)
        g.setColorAt(0, _tc(QColor("#fff1d6")))
        g.setColorAt(0.6, _tc(QColor("#ffc36b")))
        g.setColorAt(1, _tc(QColor("#e8913a")))
        p.setBrush(g)
        p.setPen(_pen("#8a4a14", 1.5))
        p.drawPath(head.simplified())
        for s in (-1, 1):
            _fill(p, _poly([(cx + s * 17.5, cy - 7), (cx + s * 15.5, cy - 21), (cx + s * 8, cy - 14)]),
                  "#ff9fb4", "#ff9fb4", 0.3)
        p.setBrush(Qt.NoBrush)
        p.setPen(_pen("#4a2a14", 1.4))
        for s in (-1, 1):                                  # ^ ^ 眼睛
            q = QPainterPath()
            q.moveTo(cx + s * 9 - 4, cy + 1)
            q.quadTo(cx + s * 9, cy - 5, cx + s * 9 + 4, cy + 1)
            p.drawPath(q)
            _blush(p, cx + s * 14, cy + 7, 3)
        _fill(p, _poly([(cx - 2, cy + 5), (cx + 2, cy + 5), (cx, cy + 7.5)]), "#e8799a", "#e8799a", 0.3)
        p.setPen(_pen("#4a2a14", 1.1))
        for s in (-1, 1):
            q = QPainterPath()
            q.moveTo(cx, cy + 7.5)
            q.quadTo(cx + s * 1.5, cy + 11, cx + s * 4, cy + 9.5)
            p.drawPath(q)
        p.setPen(_pen(QColor(120, 80, 40, 150), 0.8))      # 鬍鬚
        for s in (-1, 1):
            for k in (-1, 1):
                p.drawLine(QPointF(cx + s * 10, cy + 8 + k), QPointF(cx + s * 21, cy + 6 + k * 3))
        _shine(p, cx - 11, cy - 6, 3.2, 5)
        _fill(p, _poly([(cx - 3, cy + 26), (cx + 3, cy + 26), (cx, cy + 21.5)]), "#ffc36b", "#8a4a14", 1.1)
        return cx, cy + 26
    _balloon_common(p, st, t, body, "#ffc36b")


TOYS["balloon"] = dict(tint="#ef3d4a", name="氣球", emoji="🎈", w=BL_W, h=BL_H, ground=BL_G, float=True,
                       style="經典紅氣球",
                       desc="可以放在任何高度的氣球，會輕輕飄來飄去：被大砲射出來的貓咪撞到就會「砰」一聲破掉。",
                       acts=[], cap=0, weight=0.0)
DRAW["balloon"] = draw_balloon_red
_style("balloon", "balloon_heart", "愛心鋁箔氣球", "#ff7fb0", draw_balloon_heart, emoji="💗",
       desc="亮晶晶的愛心氣球，可以放在任何高度：被大砲射出來的貓咪撞到就會破掉。")
_style("balloon", "balloon_cat", "貓頭氣球", "#ffc36b", draw_balloon_cat, emoji="😺",
       desc="笑瞇瞇的貓頭氣球，可以放在任何高度：被大砲射出來的貓咪撞到就會破掉。")


# ======================================================================== 大砲
CN_W, CN_H, CN_G = 132, 108, 104
CN_PIV = (50, 74)         # 砲管轉軸（畫布座標）
CN_LEN = 58               # 轉軸到砲口
CN_BACK = 16              # 轉軸往後的砲尾
CN_R0, CN_R1 = 13.5, 11.5  # 砲管尾巴、砲口的半徑
CN_MIN, CN_MAX = 10, 80   # 角度範圍（從水平往上）


def cannon_angle(st):
    return max(CN_MIN, min(CN_MAX, st.get("ang", 45)))


def cannon_mouth(ang):
    """砲口中心（畫布座標）、砲管方向的單位向量（往右上）"""
    a = math.radians(ang)
    ux, uy = math.cos(a), -math.sin(a)
    return (CN_PIV[0] + ux * CN_LEN, CN_PIV[1] + uy * CN_LEN), (ux, uy)


def _barrel(p, st, t, col, line, ring, deco=None):
    ang = cannon_angle(st)
    recoil = st.get("recoil", 0.0)
    if st.get("shot_t") is not None:                          # 剛發射：砲管往後頓一下
        recoil = max(0.0, 1 - (t - st["shot_t"]) * 4)
    p.save()
    p.translate(*CN_PIV)
    p.rotate(-ang)
    p.translate(-recoil * 8, 0)
    body = QPainterPath()
    body.moveTo(-CN_BACK, -CN_R0)
    body.lineTo(CN_LEN - 6, -CN_R1)
    body.lineTo(CN_LEN - 6, CN_R1)
    body.lineTo(-CN_BACK, CN_R0)
    body.closeSubpath()
    body = body.united(_ellipse(-CN_BACK, 0, 7, CN_R0))
    g = QLinearGradient(0, -CN_R0, 0, CN_R0)
    c = _tc(QColor(col))
    g.setColorAt(0, c.lighter(150))
    g.setColorAt(0.35, c)
    g.setColorAt(1, c.darker(140))
    p.setBrush(g)
    p.setPen(_pen(line, 1.6))
    p.drawPath(body.simplified())
    if deco:
        deco(p)
    _fill(p, _rrect(CN_LEN - 9, -CN_R1 - 3, 10, (CN_R1 + 3) * 2, 3), ring, line, 1.4)   # 砲口那圈
    _fill(p, _ellipse(CN_LEN + 0.5, 0, 3.2, CN_R1 + 1.5), "#2a2026", line, 1.2)          # 黑黑的砲口
    _fill(p, _ellipse(-CN_BACK - 6, 0, 3.5, 3.5), ring, line, 1.0)                          # 砲尾的小圓球
    fuse = QPainterPath()                                                                  # 引信
    fuse.moveTo(-CN_BACK + 4, -CN_R0 + 1)
    fuse.quadTo(-CN_BACK + 1, -CN_R0 - 8, -CN_BACK - 5, -CN_R0 - 9)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#6b4a2a", 1.4))
    p.drawPath(fuse)
    if st.get("lit"):                                                                      # 點火中：小火花
        k = 0.6 + 0.4 * math.sin(t * 40)
        _fill(p, _star(-CN_BACK - 5, -CN_R0 - 9, 4.5 * k + 2, 6, 0.4, t * 300), "#ffd84f", "#e8792a", 0.8)
    p.restore()


def _wheel(p, x, y, r, rim, spoke, hub, line, n=8, rot=0.0):
    _fill(p, _ellipse(x, y, r, r), rim, line, 1.6)
    _fill(p, _ellipse(x, y, r - 4, r - 4), spoke, line, 1.0)
    p.setPen(_pen(line, 1.6))
    for k in range(n):
        a = math.radians(rot + k * 360 / n)
        p.drawLine(QPointF(x + math.cos(a) * 3, y + math.sin(a) * 3), QPointF(x + math.cos(a) * (r - 4), y + math.sin(a) * (r - 4)))
    _fill(p, _ellipse(x, y, 4, 4), hub, line, 1.2)


def _smoke(p, st, t):
    """剛發射：砲口冒煙"""
    age = st.get("shot_age")
    if st.get("shot_t") is not None:
        age = t - st["shot_t"]
    if age is None or age < 0 or age > 1.4:
        return
    (mx, my), (ux, uy) = cannon_mouth(cannon_angle(st))
    for j in range(5):
        d = 6 + age * (20 + j * 9)
        r = (5 + j * 1.6) * (0.6 + age)
        a = max(0, 1 - age / 1.4)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(235, 232, 228, int(200 * a)))
        p.drawEllipse(QPointF(mx + ux * d + math.sin(j * 2.1) * 5, my + uy * d - age * 10 - j * 2), r, r)


def draw_cannon_pirate(p, st, t, layer):
    """經典海盜砲：黑鐵砲管、木頭砲架、木頭輪子"""
    G = CN_G
    _shadow(p, 52, G, 44)
    _barrel(p, st, t, "#4a4650", "#1c1a20", "#b88a3a")
    car = _poly([(22, G - 8), (84, G - 8), (74, 66), (40, 58)])
    _fill(p, car, "#a8713c", "#5a3416", 1.6)
    p.setPen(_pen("#7a4c22", 1.0))
    for y in (G - 18, G - 28):
        p.drawLine(QPointF(30, y), QPointF(80, y))
    _fill(p, _ellipse(CN_PIV[0], CN_PIV[1], 5, 5), "#b88a3a", "#5a3416", 1.2)
    _wheel(p, 34, G - 15, 15, "#8a5a2c", "#c99a62", "#b88a3a", "#4a2a10")
    _wheel(p, 76, G - 13, 13, "#8a5a2c", "#c99a62", "#b88a3a", "#4a2a10")
    _smoke(p, st, t)


def draw_cannon_circus(p, st, t, layer):
    """馬戲團大砲：紅色砲管上有黃色星星、藍色砲架、金色輪子"""
    G = CN_G

    def deco(p):
        p.setPen(_pen("#ffd84f", 3.0))
        for x in (6, 22, 38):
            p.drawLine(QPointF(x, -CN_R0 + 1.5), QPointF(x, CN_R0 - 1.5))
        for x in (14, 30):
            _fill(p, _star(x, 0, 5, 5, 0.45, -90), "#fff3a0", "#b08a14", 0.8)
    _shadow(p, 52, G, 44)
    _barrel(p, st, t, "#e8404f", "#7a1424", "#ffd84f", deco)
    car = _rrect(24, 62, 58, G - 6 - 62, 8)
    _fill(p, car, "#4f86d9", "#1f3f7a", 1.6)
    for k in range(3):
        _fill(p, _star(38 + k * 15, 80, 4.2, 5, 0.45, -90), "#ffffff", "#1f3f7a", 0.7)
    _fill(p, _ellipse(CN_PIV[0], CN_PIV[1], 5, 5), "#ffd84f", "#1f3f7a", 1.2)
    _wheel(p, 34, G - 15, 15, "#ffcf3a", "#fff0a8", "#e8404f", "#8a6410", 6, t * 0)
    _wheel(p, 76, G - 13, 13, "#ffcf3a", "#fff0a8", "#e8404f", "#8a6410", 6, 30)
    _smoke(p, st, t)


def draw_cannon_space(p, st, t, layer):
    """太空砲：淡紫色火箭砲管、圓圓的舷窗、薄荷綠的發射台"""
    G = CN_G

    def deco(p):
        for x in (8, 28):
            _fill(p, _ellipse(x, 0, 5.2, 5.2), "#bfe6ff", "#5a4a8a", 1.2)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 190))
            p.drawEllipse(QPointF(x - 1.6, -1.8), 1.6, 1.6)
        for s in (-1, 1):                                       # 尾巴的小翅膀
            _fill(p, _poly([(-CN_BACK + 2, s * CN_R0 * 0.7), (-CN_BACK - 8, s * (CN_R0 + 8)), (-CN_BACK + 10, s * CN_R0)]),
                  "#ff8fb1", "#5a4a8a", 1.2)
    _shadow(p, 52, G, 44)
    _barrel(p, st, t, "#c9b8f2", "#5a4a8a", "#ffd0e0", deco)
    base = _rrect(20, 70, 66, G - 4 - 70, 12)
    _fill(p, base, "#8fe0c8", "#2f7a66", 1.6)
    for k in range(4):                                          # 一閃一閃的小燈
        on = (int(t * 3) + k) % 2 == 0
        _fill(p, _ellipse(32 + k * 14, 88, 3, 3), "#fff36b" if on else "#d7f3ea", "#2f7a66", 0.8)
    stand = _poly([(40, 72), (60, 72), (CN_PIV[0] + 4, CN_PIV[1]), (CN_PIV[0] - 4, CN_PIV[1])])
    _fill(p, stand, "#b0eedc", "#2f7a66", 1.2)
    _fill(p, _ellipse(CN_PIV[0], CN_PIV[1], 5, 5), "#ffd0e0", "#5a4a8a", 1.2)
    _smoke(p, st, t)


TOYS["cannon"] = dict(tint="#4a4650", name="大砲", emoji="💣", w=CN_W, h=CN_H, ground=CN_G, style="海盜大砲",
                      desc="角度可以調的大砲：貓咪跳進砲口，「砰！」被射出去，兩手舉高順著砲管的方向飛，"
                           "撞到氣球就把氣球撞破，一直飛到螢幕邊緣才停下來爬下來。",
                      acts=["cannon"], cap=1, weight=1.0)
DRAW["cannon"] = draw_cannon_pirate
_style("cannon", "cannon_circus", "馬戲團大砲", "#e8404f", draw_cannon_circus, emoji="🎪",
       desc="紅黃條紋的馬戲團大砲：貓咪跳進去被射出去，撞破氣球，飛到螢幕邊緣。")
_style("cannon", "cannon_space", "太空火箭砲", "#c9b8f2", draw_cannon_space, emoji="🚀",
       desc="淡紫色的火箭砲：貓咪坐進去發射升空，撞破氣球，飛到螢幕邊緣。")
