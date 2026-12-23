"""
toy_robot.py — 掃地機器人（3 款），從正側面看過去（看不到上蓋）

在地上自己到處跑；地上有便便（而且沒有貓砂盆）就改變路線先去吸掉；
貓咪偶爾會跳上去，坐在上面跟著到處兜風。toy_extra.py 最後會 import 這個檔案。
三款都面向右畫（往左走時整張翻過來），都有流水燈。
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainterPath, QColor, QLinearGradient, QRadialGradient

from toy_render import TOYS, DRAW, _pen, _fill, _ellipse, _tc
from toy_styles import _style

RB_W, RB_H, RB_G = 108, 66, 62     # 畫布、地面
RB_X1, RB_X2 = 15, 93              # 機身左右（掃地機器人從側面看：差不多 4:1 的扁長方形）
RB_TOP = 40                        # 機身頂（貓咪坐的地方）
RB_BOT = 59                        # 機身底（離地一點點，底下藏著小輪子）


def _tcol(c):
    return _tc(QColor(c))


def _grad_v(y0, y1, stops):
    g = QLinearGradient(0, y0, 0, y1)
    for k, c in stops:
        g.setColorAt(k, _tcol(c))
    return g


def _shadow(p, x1, x2, G, a=55):
    g = QRadialGradient(QPointF(0, 0), 1.0)
    g.setColorAt(0, QColor(0, 0, 0, a))
    g.setColorAt(0.7, QColor(0, 0, 0, int(a * 0.45)))
    g.setColorAt(1, QColor(0, 0, 0, 0))
    p.save()
    p.translate((x1 + x2) / 2, G + 0.2)
    p.scale((x2 - x1) / 2 + 4, 2.6)
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(0, 0), 1.0, 1.0)
    p.restore()


def _wheel(p, x, y, r, t, moving, tire="#2c2f36", hub="#b9bec7", line="#16181c"):
    """側面看到的輪子：黑色輪胎、亮亮的輪轂、會轉的輻條"""
    _fill(p, _ellipse(x, y, r, r), tire, line, 1.0)
    _fill(p, _ellipse(x, y, r * 0.55, r * 0.55), hub, line, 0.8)
    a = (t * 540 if moving else 0) % 360
    p.setPen(_pen(QColor(line), 0.8))
    for k in range(3):
        b = math.radians(a + k * 120)
        p.drawLine(QPointF(x, y), QPointF(x + math.cos(b) * r * 0.5, y + math.sin(b) * r * 0.5))


def _brush(p, x, y, t, moving, col="#9aa1ab", hub="#5b6069", hub_line="#2a2d33"):
    """前面的邊刷（側面看是一小撮刷毛在轉）"""
    a = math.radians(t * (720 if moving else 40))
    p.setPen(_pen(QColor(col), 1.0))
    for k in range(4):
        b = a + k * math.pi / 2
        p.drawLine(QPointF(x, y), QPointF(x + math.cos(b) * 5.5, y + abs(math.sin(b)) * 1.6))
    _fill(p, _ellipse(x, y, 1.6, 1.2), hub, hub_line, 0.6)


def _strip(x1, x2, y, h):
    path = QPainterPath()
    path.addRoundedRect(QRectF(x1, y - h / 2, x2 - x1, h), h / 2, h / 2)
    return path


def _flow(p, x1, x2, y, h, t, cols, speed=1.0, rainbow=False, dim=None, seg=2.6):
    """流水燈：一顆一顆的燈，亮點一直往前（右邊）流"""
    path = _strip(x1, x2, y, h)
    if dim:
        p.setPen(Qt.NoPen)
        p.setBrush(_tcol(dim) if not rainbow else QColor(dim))
        p.drawPath(path)
    p.save()
    p.setClipPath(path)
    n = max(4, int((x2 - x1) / seg))
    for i in range(n):
        u = i / n
        ph = (u - t * 0.9 * speed) % 1.0
        k = 0.22 + 0.78 * max(0.0, math.cos(ph * 2 * math.pi)) ** 3
        c = QColor.fromHsvF((u * 0.85 + t * 0.15) % 1.0, 0.55, 1.0) if rainbow else QColor(cols[int(u * len(cols)) % len(cols)])
        x = x1 + (x2 - x1) * u
        glow = QColor(c)
        glow.setAlphaF(0.35 * k)
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawRoundedRect(QRectF(x - 0.6, y - h / 2 - 1, (x2 - x1) / n + 1.2, h + 2), 1, 1)
        c.setAlphaF(min(1.0, 0.25 + 0.75 * k))
        p.setBrush(c)
        p.drawRoundedRect(QRectF(x + 0.25, y - h / 2 + 0.35, (x2 - x1) / n - 0.5, h - 0.7), 0.8, 0.8)
    p.setPen(_pen(QColor(255, 255, 255, 150), 0.6))
    p.drawLine(QPointF(x1 + h / 2, y - h * 0.22), QPointF(x2 - h / 2, y - h * 0.22))
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(QColor(0, 0, 0, 70), 0.7))
    p.drawPath(path)


def _speed_lines(p, st, y, col):
    if not st.get("moving"):
        return
    p.setPen(_pen(QColor(col), 1.1))
    for k, dy in enumerate((-4, 0, 4)):
        x = RB_X1 - 3 - (k % 2) * 2
        p.drawLine(QPointF(x, y + dy), QPointF(x - 6 + (k % 2) * 2, y + dy))


def _alert(p, st, t, bx, by):
    """發現便便：頭上冒一個「！」的對話框（畫成圖形，翻轉也不會變反字）"""
    a = st.get("alert_t")
    if a is None or not 0 <= t - a < 1.3:
        return
    k = min(1.0, (t - a) / 0.12)
    by -= 3 * k
    p.save()
    p.setOpacity(min(1.0, (1.3 - (t - a)) / 0.3))
    bub = QPainterPath()
    bub.addRoundedRect(QRectF(bx - 6.5, by - 7.5, 13, 13), 4.5, 4.5)
    tail = QPainterPath()
    tail.moveTo(bx - 2.5, by + 5)
    tail.lineTo(bx - 3.5, by + 9)
    tail.lineTo(bx + 1.5, by + 5)
    tail.closeSubpath()
    p.setBrush(QColor(255, 255, 255, 245))
    p.setPen(_pen(QColor("#5b4a44"), 1.0))
    p.drawPath(bub.united(tail))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#e8404f"))
    p.drawRoundedRect(QRectF(bx - 1.3, by - 5, 2.6, 6.2), 1.2, 1.2)
    p.drawEllipse(QPointF(bx, by + 3), 1.4, 1.4)
    p.restore()


def _suck_fx(p, st, t):
    """吸便便：機器人前下方一圈一圈往內縮的吸力線"""
    k = st.get("suck")
    if not k:
        return
    x0, y0 = RB_X2 + 4, RB_G - 2
    for j in range(3):
        ph = (t * 2.2 + j / 3) % 1.0
        r = 12 * (1 - ph) + 2.5
        p.setPen(_pen(QColor(140, 195, 255, int(220 * ph * k)), 1.3))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(x0, y0), r * 0.55, r)


def _roller(p, x1, x2, y0, y1, t, moving, cols, glow=None):
    """底部的滾刷（側面看）：一排刷毛像波浪一樣一直往後掃，看起來在轉；前面的邊刷也一起轉，後面揚起一點灰塵"""
    sp = 3.2 if moving else 1.4
    if glow:
        g = QLinearGradient(0, y0, 0, y1)
        g.setColorAt(0, QColor(glow[0], glow[1], glow[2], 0))
        g.setColorAt(1, QColor(glow[0], glow[1], glow[2], 90))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRect(QRectF(x1, y0, x2 - x1, y1 - y0))
    n = int((x2 - x1) / 1.5)
    for i in range(n + 1):
        x = x1 + (x2 - x1) * i / n
        ph = math.sin(x * 0.55 + t * sp * 6.0)
        lean = ph * 1.6
        c = QColor(cols[i % len(cols)])
        c.setAlphaF(0.65 + 0.35 * (ph + 1) / 2)
        p.setPen(_pen(c, 0.75))
        p.drawLine(QPointF(x, y0), QPointF(x + lean, y1))
    p.setPen(_pen(QColor(0, 0, 0, 60), 0.8))                          # 滾刷的軸
    p.drawLine(QPointF(x1, y0 + 0.4), QPointF(x2, y0 + 0.4))
    if moving:                                                        # 後面揚起的小灰塵
        for j in range(4):
            ph = (t * 1.6 + j / 4) % 1.0
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(170, 160, 150, int(150 * (1 - ph))))
            p.drawEllipse(QPointF(x1 - 2 - ph * 10 - (j % 2) * 2, y1 - 1 - ph * 4 - (j % 3)), 0.9 + ph * 1.2, 0.9 + ph * 1.2)


def _bob(st, t):
    return math.sin(t * 22) * 0.3 if (st.get("moving") or st.get("suck")) else 0.0


# ======================================================================== 普通機款
def _cyl_shade(p, x1, x2, y1, y2, amt=1.0):
    """圓柱從側面看：左右兩端暗一點、偏左的地方最亮（看起來是圓的，不是方塊）"""
    g = QLinearGradient(x1, 0, x2, 0)
    g.setColorAt(0.0, QColor(0, 0, 0, int(55 * amt)))
    g.setColorAt(0.08, QColor(0, 0, 0, int(14 * amt)))
    g.setColorAt(0.3, QColor(255, 255, 255, int(70 * amt)))
    g.setColorAt(0.55, QColor(255, 255, 255, 0))
    g.setColorAt(0.9, QColor(0, 0, 0, int(18 * amt)))
    g.setColorAt(1.0, QColor(0, 0, 0, int(60 * amt)))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawRect(QRectF(x1, y1, x2 - x1, y2 - y1))


def draw_robot_white(p, st, t, layer):
    """普通機款（正側面）：白色亮面圓柱機身、上蓋一圈接縫、頂上一個矮矮的雷射雷達、
    前面一圈深灰色保險桿（有黑色感應窗）、中間一條藍色流水燈、底下淺灰色裙邊、藏在底下的小輪子和邊刷"""
    G = RB_G
    moving = bool(st.get("moving") or st.get("suck"))
    line = "#4a4f59"
    x1, x2, top, bot = RB_X1, RB_X2, RB_TOP, RB_BOT
    _shadow(p, x1, x2, G)
    _speed_lines(p, st, top + 9, "#9cc9f0")
    _roller(p, x1 + 4, x2 - 4, bot - 0.5, G - 0.2, t, moving, ["#8f96a1", "#5f6672", "#b5bbc4"])
    _wheel(p, x1 + 18, G - 2.6, 2.6, t, moving)
    _wheel(p, x2 - 18, G - 2.6, 2.6, t, moving)
    _brush(p, x2 - 5, G - 1.0, t, True)
    p.save()
    p.translate(0, _bob(st, t))
    # 雷達（矮矮的圓柱）
    lid = QPainterPath()
    lid.addRoundedRect(QRectF(46, top - 4.2, 15, 5.4), 2.0, 2.0)
    p.setBrush(_grad_v(top - 4.2, top, [(0, "#ffffff"), (1, "#dfe3e9")]))
    p.setPen(_pen(line, 1.1))
    p.drawPath(lid)
    p.save()
    p.setClipPath(lid)
    _cyl_shade(p, 46, 61, top - 5, top + 2, 0.8)
    p.restore()
    p.setPen(_pen(QColor("#b9bfc9"), 0.8))
    p.drawLine(QPointF(47, top - 1.8), QPointF(60, top - 1.8))
    # 機身（圓柱的側面：長方形、四個角圓圓的）
    shell = QPainterPath()
    shell.addRoundedRect(QRectF(x1, top, x2 - x1, bot - top), 4.2, 4.2)
    p.setBrush(_grad_v(top, bot, [(0, "#ffffff"), (0.55, "#f2f4f7"), (1, "#dde1e7")]))
    p.setPen(_pen(line, 1.3))
    p.drawPath(shell)
    p.save()
    p.setClipPath(shell)
    p.setPen(Qt.NoPen)
    p.setBrush(_grad_v(bot - 5, bot, [(0, "#d3d8e0"), (1, "#b8bec8")]))   # 下緣的裙邊
    p.drawRect(QRectF(x1, bot - 4.6, x2 - x1, 5))
    p.setBrush(_grad_v(top, bot, [(0, "#6b717c"), (1, "#3f444d")]))     # 前面的保險桿（深灰色）
    p.drawRect(QRectF(x2 - 9, top + 4.2, 10, bot - top - 8.8))
    _cyl_shade(p, x1, x2, top, bot)
    p.setPen(_pen(QColor(255, 255, 255, 230), 1.2))                   # 上緣的亮光
    p.drawLine(QPointF(x1 + 5, top + 1.3), QPointF(x2 - 12, top + 1.3))
    p.setPen(_pen(QColor("#b4bac4"), 0.9))                            # 上蓋接縫、裙邊的線
    p.drawLine(QPointF(x1, top + 4.2), QPointF(x2, top + 4.2))
    p.drawLine(QPointF(x1, bot - 4.6), QPointF(x2, bot - 4.6))
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(line, 1.3))
    p.drawPath(shell)
    # 保險桿上的黑色感應窗
    win = _strip(x2 - 7.6, x2 - 1.4, top + 9.6, 3.6)
    p.setBrush(QColor("#15171c"))
    p.setPen(Qt.NoPen)
    p.drawPath(win)
    p.setPen(_pen(QColor(255, 255, 255, 70), 0.6))
    p.drawLine(QPointF(x2 - 6.6, top + 8.6), QPointF(x2 - 2.4, top + 8.6))
    # 藍色流水燈
    _flow(p, x1 + 5, x2 - 14, top + 9.6, 3.0, t, ["#4fb1ff"], speed=1.6 if moving else 1.0, dim="#d6e9f8")
    br = 0.55 + 0.45 * math.sin(t * 2.4)                              # 電源指示燈
    _fill(p, _ellipse(x2 - 15.5, top + 2.2, 1.3, 0.8), QColor(110, 185, 255, int(150 + 105 * br)).name(), "#3a86d0", 0.6)
    p.restore()
    _alert(p, st, t, 54, RB_TOP - 13)
    _suck_fx(p, st, t)


# ======================================================================== 科幻機款
def draw_robot_tech(p, st, t, layer):
    """科幻機款：前低後高的楔形裝甲（像跑車／太空船），尾巴上一片小尾翼；
    沒有輪子，底下噴藍色推進光浮在地上；車頭一條護目鏡，紅色掃描光左右來回；
    機身沿著輪廓一條青色霓虹邊線、中間青色 >>> 流水燈、尾巴的橘色散熱口"""
    G = RB_G
    moving = bool(st.get("moving") or st.get("suck"))
    line = "#0b0d14"
    hover = 3.2 + math.sin(t * 3.0) * 1.0
    # 地上的藍光
    g = QRadialGradient(QPointF(0, 0), 1.0)
    g.setColorAt(0, QColor(90, 210, 255, 140))
    g.setColorAt(1, QColor(90, 210, 255, 0))
    p.save()
    p.translate(54, G)
    p.scale(46, 3.2)
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(0, 0), 1.0, 1.0)
    p.restore()
    if st.get("moving"):
        _speed_lines(p, st, RB_TOP + 8 - hover, "#5fe6ff")
    _roller(p, RB_X1 + 8, RB_X2 - 8, RB_BOT - hover + 1.5, G - 0.2, t, moving, ["#5fe6ff", "#9ff3ff", "#3aa9d6"],
            glow=(90, 220, 255))
    p.save()
    p.translate(0, -hover)
    x1, x2, top, bot = RB_X1, RB_X2, RB_TOP, RB_BOT
    # 推進器噴出的光
    for jx in (RB_X1 + 18, RB_X2 - 20):
        a = 0.7 + 0.3 * math.sin(t * 24 + jx)
        cone = QPainterPath()
        cone.moveTo(jx - 5, bot)
        cone.lineTo(jx - 2.2, G + hover - 1)
        cone.lineTo(jx + 2.2, G + hover - 1)
        cone.lineTo(jx + 5, bot)
        cone.closeSubpath()
        gg = QLinearGradient(0, bot, 0, G + hover)
        gg.setColorAt(0, QColor(170, 240, 255, int(240 * a)))
        gg.setColorAt(1, QColor(90, 200, 255, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(gg)
        p.drawPath(cone)
        _fill(p, QPainterPath(_strip(jx - 6, jx + 6, bot + 0.5, 2.4)), "#1c212c", line, 0.8)
    # 尾翼
    fin = QPainterPath()
    fin.moveTo(x1 + 8, top + 1)
    fin.lineTo(x1 + 4, top - 9)
    fin.lineTo(x1 + 11, top - 9)
    fin.lineTo(x1 + 22, top - 0.5)
    fin.closeSubpath()
    p.setBrush(_grad_v(top - 9, top, [(0, "#4f5a70"), (1, "#2b3242")]))
    p.setPen(_pen(line, 1.1))
    p.drawPath(fin)
    p.setPen(_pen(QColor(95, 230, 255, 220), 0.9))
    p.drawLine(QPointF(x1 + 5, top - 8), QPointF(x1 + 11, top - 8))
    # 楔形機身：後面高、前面斜斜往下
    body = QPainterPath()
    body.moveTo(x1 + 3, top)
    body.lineTo(x2 - 26, top)
    body.lineTo(x2 - 4, top + 8)
    body.quadTo(x2 + 0.5, top + 9.5, x2, top + 13)
    body.lineTo(x2 - 2, bot - 2)
    body.quadTo(x2 - 3, bot, x2 - 6, bot)
    body.lineTo(x1 + 5, bot)
    body.quadTo(x1 + 1, bot, x1 + 1, bot - 4)
    body.lineTo(x1, top + 3)
    body.quadTo(x1, top, x1 + 3, top)
    body.closeSubpath()
    p.setBrush(_grad_v(top, bot, [(0, "#556078"), (0.5, "#3a4357"), (1, "#232938")]))
    p.setPen(_pen(line, 1.3))
    p.drawPath(body)
    p.save()
    p.setClipPath(body)
    p.setPen(_pen(QColor("#2a3141"), 1.0))                            # 裝甲板的縫
    for x in (x1 + 24, x1 + 50):
        p.drawLine(QPointF(x, top), QPointF(x - 3, bot))
    p.drawLine(QPointF(x1, top + 11.5), QPointF(x2, top + 11.5))
    p.setPen(_pen(QColor(255, 255, 255, 50), 1.2))                    # 上緣的金屬反光
    p.drawLine(QPointF(x1 + 4, top + 1.2), QPointF(x2 - 27, top + 1.2))
    p.setBrush(QColor(0, 0, 0, 60))
    p.setPen(Qt.NoPen)
    p.drawRect(QRectF(x1, bot - 3.5, x2 - x1, 4))
    p.restore()
    p.setBrush(Qt.NoBrush)                                            # 沿著輪廓的青色霓虹邊線（會呼吸）
    k = 0.55 + 0.45 * math.sin(t * 3.4)
    edge = QPainterPath()
    edge.moveTo(x1 + 4, top + 2.2)
    edge.lineTo(x2 - 26.5, top + 2.2)
    edge.lineTo(x2 - 5.5, top + 9.8)
    p.setPen(_pen(QColor(95, 230, 255, int(60 * k)), 3.2))
    p.drawPath(edge)
    p.setPen(_pen(QColor(150, 245, 255, int(140 + 115 * k)), 1.0))
    p.drawPath(edge)
    # 車頭的護目鏡＋紅色掃描光
    visor = QPainterPath()
    visor.moveTo(x2 - 23, top + 4.6)
    visor.lineTo(x2 - 7, top + 10.2)
    visor.quadTo(x2 - 4.5, top + 11.2, x2 - 6, top + 12.6)
    visor.lineTo(x2 - 24, top + 9.6)
    visor.closeSubpath()
    p.setBrush(QColor("#0e1016"))
    p.setPen(_pen(line, 0.9))
    p.drawPath(visor)
    p.save()
    p.setClipPath(visor)
    ph = (math.sin(t * (3.0 if moving else 1.6)) + 1) / 2
    sx = x2 - 22 + 15 * ph
    for j in range(7):
        al = int(255 * max(0.0, 1 - abs(j - 3) / 3.6) ** 1.6)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 60, 70, al))
        p.drawEllipse(QPointF(sx + (j - 3) * 1.6, top + 7.6 + (sx - (x2 - 22)) * 0.34), 1.8, 1.6)
    p.restore()
    # 中間的 >>> 流水燈（青色）
    _flow(p, x1 + 10, x2 - 30, top + 15.5, 3.0, t, ["#5fe6ff", "#8ff0ff"], speed=1.8 if moving else 1.0,
          dim="#14202c", seg=2.2)
    for j in range(3):                                                # 箭頭一個一個往前閃
        phj = (t * 2.4 - j * 0.22) % 1.0
        al = int(255 * (0.25 + 0.75 * max(0.0, math.sin(phj * math.pi))))
        x = x2 - 26 + j * 4.2
        p.setPen(_pen(QColor(120, 240, 255, al), 1.3))
        p.drawLine(QPointF(x, top + 13.3), QPointF(x + 2.2, top + 15.5))
        p.drawLine(QPointF(x + 2.2, top + 15.5), QPointF(x, top + 17.7))
    # 尾巴的橘色散熱口
    for j in range(3):
        a = 0.5 + 0.5 * math.sin(t * 5 + j)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 150, 60, int(120 + 135 * a)))
        p.drawRoundedRect(QRectF(x1 + 3, top + 5 + j * 2.6, 6, 1.4), 0.7, 0.7)
    p.restore()
    _alert(p, st, t, 55, RB_TOP - 16 - hover)
    _suck_fx(p, st, t)


# ======================================================================== 可愛風機款
def draw_robot_cat(p, st, t, layer):
    """可愛風機款：圓滾滾的粉紅麻糬機身、頭上一對貓耳朵、車頭一張會眨眼的貓臉（鼻子、腮紅、鬍鬚）、
    屁股一條捲捲的貓尾巴、身上的小掌印，輪子是肉球"""
    G = RB_G
    moving = bool(st.get("moving") or st.get("suck"))
    line = "#9a6478"
    _shadow(p, RB_X1, RB_X2, G)
    if st.get("moving"):                                              # 後面的「((」
        p.setBrush(Qt.NoBrush)
        p.setPen(_pen(QColor("#e6a9bb"), 1.1))
        for k in range(2):
            r = 4 + k * 3
            p.drawArc(QRectF(RB_X1 - 4 - r - k * 2, RB_TOP + 8 - r, r * 2, r * 2), 140 * 16, 80 * 16)
    _roller(p, RB_X1 + 6, RB_X2 - 6, RB_BOT - 0.5, G - 0.2, t, moving, ["#f29bb3", "#d9708f", "#ffc4d4"])
    _brush(p, RB_X2 - 4, G - 1.0, t, True, col="#e88aa5", hub="#ffb3c7", hub_line="#9a6478")
    for wx in (RB_X1 + 17, RB_X2 - 17):                               # 肉球輪子
        _fill(p, _ellipse(wx, G - 3.2, 3.4, 3.2), "#ffd9e2", line, 1.0)
        _fill(p, _ellipse(wx, G - 2.6, 1.5, 1.2), "#ff9db6", "#ff9db6", 0.2)
        rot = (t * 540 if moving else 0) % 360
        for k in range(3):
            b = math.radians(rot + k * 120 - 90)
            _fill(p, _ellipse(wx + math.cos(b) * 2.1, G - 3.2 + math.sin(b) * 1.9, 0.6, 0.6), "#ff9db6", "#ff9db6", 0.1)
    p.save()
    p.translate(0, _bob(st, t))
    x1, x2, top, bot = RB_X1, RB_X2, RB_TOP, RB_BOT
    # 捲捲的貓尾巴（在屁股後面）
    tail = QPainterPath()
    sw = math.sin(t * (6 if moving else 2)) * 1.5
    tail.moveTo(x1 + 2, top + 10)
    tail.cubicTo(x1 - 6, top + 9, x1 - 9, top + 1 + sw, x1 - 5, top - 3 + sw)
    tail.cubicTo(x1 - 2, top - 6 + sw, x1 + 2, top - 3 + sw, x1, top - 1 + sw)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(QColor(line), 4.6))
    p.drawPath(tail)
    p.setPen(_pen(_tcol("#f7b8c9"), 3.0))
    p.drawPath(tail)
    # 貓耳朵（頭頂靠前面那一邊）
    for ex, h in ((RB_X2 - 22, 0), (RB_X2 - 11, 1.2)):
        ear = QPainterPath()
        ear.moveTo(ex - 5.5, top + 0.5)
        ear.quadTo(ex - 2, top - 11 + h, ex + 2.5, top - 9.5 + h)
        ear.quadTo(ex + 5, top - 4, ex + 5.5, top + 1)
        ear.closeSubpath()
        p.setBrush(_grad_v(top - 11, top, [(0, "#ffd6e1"), (1, "#f7b8c9")]))
        p.setPen(_pen(line, 1.1))
        p.drawPath(ear)
        inner = QPainterPath()
        inner.moveTo(ex - 2.8, top)
        inner.quadTo(ex - 0.8, top - 7.5 + h, ex + 1.8, top - 6.5 + h)
        inner.quadTo(ex + 3.2, top - 3, ex + 3.2, top + 0.5)
        inner.closeSubpath()
        _fill(p, inner, "#fff1f5", "#fff1f5", 0.2)
    # 圓滾滾的麻糬機身
    body = QPainterPath()
    body.moveTo(x1 + 12, top)
    body.cubicTo(x1 + 36, top - 3.2, x2 - 30, top - 3.2, x2 - 12, top)
    body.cubicTo(x2 - 2, top + 1.5, x2 + 0.8, top + 8, x2 - 1, bot - 4)
    body.cubicTo(x2 - 2.5, bot - 0.5, x2 - 7, bot, x2 - 12, bot)
    body.lineTo(x1 + 12, bot)
    body.cubicTo(x1 + 6, bot, x1 + 1.5, bot - 0.5, x1, bot - 4)
    body.cubicTo(x1 - 1, top + 8, x1 + 2, top + 1.5, x1 + 12, top)
    body.closeSubpath()
    p.setBrush(_grad_v(top - 3, bot, [(0, "#ffe7ee"), (0.5, "#fbcbd8"), (1, "#f0a9bd")]))
    p.setPen(_pen(line, 1.3))
    p.drawPath(body)
    p.save()
    p.setClipPath(body)
    p.setPen(_pen(QColor(255, 255, 255, 200), 1.6))                   # 上緣的亮光
    hl = QPainterPath()
    hl.moveTo(x1 + 14, top + 1.6)
    hl.cubicTo(x1 + 36, top - 0.4, x2 - 40, top - 0.4, x2 - 26, top + 1.2)
    p.drawPath(hl)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 120))
    p.drawEllipse(QPointF(x1 + 14, top + 4.5), 3.2, 1.6)
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(line, 1.3))
    p.drawPath(body)
    # 身上的小掌印
    px_, py_ = x1 + 16, top + 5
    _fill(p, _ellipse(px_, py_ + 0.6, 1.9, 1.4), "#ff9db6", "#ff9db6", 0.1)
    for dx, dy in ((-2.2, -1.4), (-0.75, -2.3), (0.75, -2.3), (2.2, -1.4)):
        _fill(p, _ellipse(px_ + dx, py_ + dy, 0.6, 0.65), "#ff9db6", "#ff9db6", 0.1)
    # 車頭的貓臉（側臉：一隻眼睛、腮紅、小鼻子、嘴巴、鬍鬚）
    fx = x2 - 12
    blink = (t % 3.4) < 0.16
    happy = st.get("suck") or st.get("rider")
    ey = top + 5.8
    if blink:
        p.setPen(_pen(QColor("#3b2a31"), 1.1))
        p.drawLine(QPointF(fx - 1.6, ey), QPointF(fx + 1.6, ey))
    elif happy:
        p.setPen(_pen(QColor("#3b2a31"), 1.1))
        p.setBrush(Qt.NoBrush)
        q = QPainterPath()
        q.moveTo(fx - 1.8, ey + 0.9)
        q.quadTo(fx, ey - 1.6, fx + 1.8, ey + 0.9)
        p.drawPath(q)
    else:
        _fill(p, _ellipse(fx, ey, 1.6, 2.0), "#3b2a31", "#3b2a31", 0.2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 230))
        p.drawEllipse(QPointF(fx + 0.5, ey - 0.8), 0.6, 0.6)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 130, 160, 150))
    p.drawEllipse(QPointF(fx - 2.5, ey + 4.2), 2.4, 1.3)
    _fill(p, _ellipse(x2 - 2.2, top + 8.6, 1.1, 0.9), "#ff7fa0", "#c75478", 0.5)   # 小鼻子
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(QColor("#9a6478"), 0.9))
    m = QPainterPath()
    m.moveTo(x2 - 2.6, top + 9.8)
    m.quadTo(x2 - 3.2, top + 11.2, x2 - 4.6, top + 10.6)
    p.drawPath(m)
    p.setPen(_pen(QColor(154, 100, 120, 170), 0.7))                   # 鬍鬚（伸出車頭外面）
    for dy in (-1.0, 0.6):
        p.drawLine(QPointF(x2 - 4, top + 9.4 + dy), QPointF(x2 + 5, top + 8.6 + dy * 2.2))
    p.restore()
    # 小星星
    k = 0.5 + 0.5 * math.sin(t * 4)
    from toy_styles import _star
    _fill(p, _star(x2 + 2, RB_TOP - 8, 1.6 + 1.2 * k, 4, 0.35, 0), "#ffe27a", "#e0b030", 0.5)
    _alert(p, st, t, 55, RB_TOP - 16)
    _suck_fx(p, st, t)


TOYS["robot"] = dict(tint="#f3f5f8", name="掃地機器人", emoji="🤖", w=RB_W, h=RB_H, ground=RB_G, style="普通機款",
                     desc="會自己到處跑的掃地機器人：地上有便便（沒有貓砂盆的時候）就改變路線先去吸乾淨；"
                          "貓咪偶爾會跳上去，坐在上面跟著兜風。",
                     plats=[(RB_W / 2 - 14, RB_W / 2 + 14, RB_TOP - 1, "ride")], acts=["robot"], cap=1, weight=1.0, robot=True)
DRAW["robot"] = draw_robot_white
_style("robot", "robot_tech", "科幻機款", "#3a4357", draw_robot_tech, emoji="🛰️",
       desc="前低後高的楔形裝甲、浮在空中的科幻掃地機器人：底下噴藍光、車頭紅色掃描光、青色霓虹和 >>> 流水燈。"
            "會去吸便便，也會載著貓咪到處跑。",
       plats=[(RB_W / 2 - 14, RB_W / 2 + 14, RB_TOP - 4, "ride")])
_style("robot", "robot_cat", "可愛風機款", "#fbcbd8", draw_robot_cat, emoji="😺",
       desc="圓滾滾的粉紅麻糬機身，有貓耳朵、貓臉、捲捲尾巴和肉球輪子。"
            "會去吸便便，也會載著貓咪到處跑。",
       plats=[(RB_W / 2 - 14, RB_W / 2 + 14, RB_TOP - 2, "ride")])
