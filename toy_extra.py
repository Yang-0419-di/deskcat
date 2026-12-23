"""
toy_extra.py — 第二批新玩具（每種 3 款）：泡泡機、魚缸、窗台觀景台、滑板／小車車、鞦韆

和 toy_styles.py 一樣：同一種玩具的三款，貓咪會用到的位置（泡泡出口、魚缸玻璃、躺的地方、
坐的地方、鞦韆座位）都一樣，只有長相不同。toy_styles.py 最後會 import 這個檔案。
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainterPath, QColor, QLinearGradient, QRadialGradient

from toy_render import TOYS, DRAW, _pen, _fill, _rrect, _ellipse, _poly, _shadow, _clip_lines, _tc
from toy_styles import _style, _puff, _tube, _hline, _cloud, _heart, _star, _suction, _dots


def _line(x0, y0, x1, y1):
    path = QPainterPath()
    path.moveTo(x0, y0)
    path.lineTo(x1, y1)
    return path


def _eye(p, x, y, r=1.6):
    _fill(p, _ellipse(x, y, r, r * 1.15), "#2a2230", "#2a2230", 0.3)
    _fill(p, _ellipse(x - r * 0.35, y - r * 0.4, r * 0.38, r * 0.38), "#ffffff", "#ffffff", 0.1)


def _blush(p, x, y, r=2.4):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 120, 150, 110))
    p.drawEllipse(QPointF(x, y), r, r * 0.6)


# ======================================================================== 泡泡機
# 泡泡從出口 BB_OUT 一顆一顆冒出來往上飄；貓咪站起來拍，拍到的泡泡「啵」一聲破掉
BB_W, BB_H, BB_G = 76, 176, 172
BB_OUT = (38, 120)      # 泡泡出口（畫布座標）
BB_N = 9                # 同時飄著的泡泡數


def bubble_pts(t, flip=False):
    """現在每顆泡泡的位置和大小：[(編號, 第幾輪, x, y, r, 透明度 0~1)]（玩具畫布座標）"""
    out = []
    for k in range(BB_N):
        ph = t * 0.22 + k / BB_N
        cyc, u = int(ph), ph % 1.0
        side = math.sin(k * 2.3 + cyc * 1.7)
        x = BB_OUT[0] + side * 6 + math.sin(t * 0.9 + k * 1.9) * 12 * u + side * 10 * u
        y = BB_OUT[1] - 4 - u * 112
        r = (3.2 + (k % 3) * 1.6) * (0.55 + 0.45 * min(1.0, u * 4))
        a = min(1.0, u * 8) * (1.0 if u < 0.8 else (1 - u) / 0.2)
        out.append((k, cyc, x, y, r, a))
    return out


def _bubbles(p, st, t):
    popped = st.get("popped", {})
    for k, cyc, x, y, r, a in bubble_pts(t):
        when = popped.get((k, cyc))
        if when is not None:                       # 剛被拍破：一圈小星星
            age = t - when
            if 0 <= age < 0.35:
                p.setPen(_pen(QColor(255, 255, 255, int(230 * (1 - age / 0.35))), 1.1))
                for j in range(6):
                    ang = j * math.pi / 3
                    d = r + age * 22
                    p.drawLine(QPointF(x + math.cos(ang) * d * 0.6, y + math.sin(ang) * d * 0.6),
                               QPointF(x + math.cos(ang) * d, y + math.sin(ang) * d))
            continue
        if a <= 0.02:
            continue
        g = QRadialGradient(QPointF(x - r * 0.3, y - r * 0.35), r * 1.2)
        g.setColorAt(0, QColor(255, 255, 255, int(40 * a)))
        g.setColorAt(0.7, QColor(190, 225, 255, int(50 * a)))
        g.setColorAt(1, QColor(255, 170, 230, int(120 * a)))
        p.setBrush(g)
        p.setPen(_pen(QColor(150, 170, 220, int(170 * a)), 0.8))
        p.drawEllipse(QPointF(x, y), r, r)
        p.setPen(_pen(QColor(255, 255, 255, int(230 * a)), 0.9))
        p.drawArc(QRectF(x - r * 0.65, y - r * 0.65, r * 1.3, r * 1.3), 100 * 16, 60 * 16)


def draw_bubble_frog(p, st, t, layer):
    """青蛙泡泡機：綠色青蛙坐在荷葉上，泡泡從嘴巴吹出來"""
    G = BB_G
    _shadow(p, 38, G, 30)
    _bubbles(p, st, t)
    pad = _ellipse(38, G - 5, 32, 6)
    _puff(p, pad, "#7cc35a", "#2f6a22", 1.4)
    p.setPen(_pen("#2f6a22", 1.0))
    p.drawLine(QPointF(38, G - 5), QPointF(60, G - 9))
    body = _ellipse(38, 148, 22, 18)
    _puff(p, body, "#8fd46a", "#2f6a22", 1.6)
    _fill(p, _ellipse(38, 154, 13, 10), "#e9f7c9", "#2f6a22", 1.1)
    for dx in (-1, 1):                                # 前腳
        _puff(p, _ellipse(38 + dx * 13, 163, 6.5, 4), "#8fd46a", "#2f6a22", 1.2)
    head = _ellipse(38, 128, 21, 14)
    for dx in (-1, 1):
        head = head.united(_ellipse(38 + dx * 11, 116, 7.5, 7.5))
    _puff(p, head, "#8fd46a", "#2f6a22", 1.6)
    for dx in (-1, 1):
        _fill(p, _ellipse(38 + dx * 11, 116, 5, 5), "#ffffff", "#2f6a22", 1.0)
        _eye(p, 38 + dx * 11, 116.5, 2.2)
        _blush(p, 38 + dx * 15, 131)
    puff = 0.6 + 0.4 * math.sin(t * 6)              # 嘟嘴吹泡泡
    _fill(p, _ellipse(BB_OUT[0], 131, 4.2 * puff + 1.5, 3.2 * puff + 1.2), "#e2557a", "#8a2440", 1.0)
    p.setPen(_pen("#b9d98f", 1.2))
    p.drawLine(QPointF(BB_OUT[0], 127), QPointF(BB_OUT[0], BB_OUT[1] + 1))
    _fill(p, _ellipse(BB_OUT[0], BB_OUT[1], 4.5, 2.2), QColor(255, 255, 255, 120), "#7fa8d8", 1.0)


def draw_bubble_duck(p, st, t, layer):
    """小鴨泡泡機：黃色小鴨，頭上的泡泡圈一直轉"""
    G = BB_G
    _shadow(p, 38, G, 30)
    _bubbles(p, st, t)
    base = _rrect(10, G - 14, 56, 14, 6)
    _puff(p, base, "#7fc6ee", "#2f6f9a", 1.4)
    p.setPen(_pen(QColor(255, 255, 255, 160), 1.6))
    for k in range(5):
        x = 16 + k * 11
        p.drawArc(QRectF(x, G - 10, 8, 5), 0, 180 * 16)
    body = _ellipse(36, 146, 24, 15).united(_poly([(54, 140), (66, 130), (60, 148)]))
    _puff(p, body, "#ffd84f", "#a8790c", 1.6)
    p.setPen(_pen("#e0b020", 1.2))
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(26, 138, 22, 14), 200 * 16, 120 * 16)
    head = _ellipse(32, 122, 13, 12)
    _puff(p, head, "#ffd84f", "#a8790c", 1.6)
    _fill(p, _poly([(20, 123), (10, 126), (20, 128)]).united(_ellipse(17, 125.5, 4.5, 2.6)), "#ff9a3c", "#a04a10", 1.1)
    _eye(p, 26, 119, 1.9)
    _blush(p, 30, 127)
    ring = st.get("spin", 0.0) + t * 90                  # 頭上的泡泡圈
    p.save()
    p.translate(BB_OUT[0], BB_OUT[1] - 1)
    p.rotate(math.sin(math.radians(ring)) * 12)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#ff7fa8", 2.4))
    p.drawEllipse(QPointF(0, 0), 5.5, 3)
    p.restore()
    p.setPen(_pen("#ff7fa8", 1.6))
    p.drawLine(QPointF(BB_OUT[0], BB_OUT[1] + 2), QPointF(36, 110 + 0))
    p.drawLine(QPointF(BB_OUT[0], BB_OUT[1] + 2), QPointF(BB_OUT[0], 111.5))


def draw_bubble_cat(p, st, t, layer):
    """貓咪泡泡槍：粉紅色的貓頭機器，從頭頂的花朵噴出泡泡，耳朵會動"""
    G = BB_G
    _shadow(p, 38, G, 30)
    _bubbles(p, st, t)
    body = _rrect(12, 134, 52, G - 134, 12)
    _puff(p, body, "#ffb3cb", "#9a3f63", 1.6)
    _fill(p, _rrect(18, 156, 40, 8, 4), "#ffffff", "#9a3f63", 1.0)
    for k in range(3):
        _fill(p, _ellipse(26 + k * 12, 160, 2.6, 2.6), ("#ff6f9a", "#ffd84f", "#7fd3c7")[k], "#9a3f63", 0.8)
    wig = 3 * math.sin(t * 3)
    for dx, s in ((-1, 1), (1, -1)):
        ear = _poly([(38 + dx * 22, 138), (38 + dx * 24 + s * 0 + wig * dx * 0.3, 122), (38 + dx * 10, 134)])
        _puff(p, ear, "#ffb3cb", "#9a3f63", 1.4)
        _fill(p, _poly([(38 + dx * 20, 135), (38 + dx * 21.5, 127), (38 + dx * 13, 134)]), "#ff8fb1", "#ff8fb1", 0.2)
    for dx in (-1, 1):
        _eye(p, 38 + dx * 9, 145, 2.0)
        _blush(p, 38 + dx * 15, 150)
    p.setPen(_pen("#9a3f63", 1.0))
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(34, 146, 4, 3), 180 * 16, 180 * 16)
    p.drawArc(QRectF(38, 146, 4, 3), 180 * 16, 180 * 16)
    _puff(p, _rrect(34, 124, 8, 12, 3), "#ffffff", "#9a3f63", 1.2)     # 頭頂的噴嘴
    for j in range(5):                                                  # 花朵
        a = math.radians(j * 72 + t * 40)
        _fill(p, _ellipse(BB_OUT[0] + math.cos(a) * 3.4, BB_OUT[1] + 1 + math.sin(a) * 2.2, 2.4, 2.0),
              "#fff3a8", "#b08a14", 0.7)
    _fill(p, _ellipse(BB_OUT[0], BB_OUT[1] + 1, 1.8, 1.6), "#ff8fb1", "#9a3f63", 0.6)


TOYS["bubble"] = dict(tint="#8fd46a", name="泡泡機", emoji="🫧", w=BB_W, h=BB_H, ground=BB_G, style="青蛙款",
                      desc="會一直吹泡泡的泡泡機：貓咪會坐在旁邊抬頭看，再站起來用前爪拍泡泡，拍到就「啵」一聲破掉。",
                      acts=["bubble"], cap=2, weight=1.2)
DRAW["bubble"] = draw_bubble_frog
_style("bubble", "bubble_duck", "小鴨款", "#ffd84f", draw_bubble_duck, emoji="🐤",
       desc="黃色小鴨泡泡機，頭上的泡泡圈一直轉：貓咪會站起來拍飄上去的泡泡。")
_style("bubble", "bubble_cat", "貓咪款", "#ffb3cb", draw_bubble_cat, emoji="🌸",
       desc="粉紅貓頭泡泡機，頭頂的小花噴出泡泡：貓咪會站起來拍泡泡，拍破了還會很得意。")


# ======================================================================== 魚缸
# 魚在缸子裡游來游去；貓咪坐在旁邊盯著看（頭跟著魚轉），偶爾伸手撥玻璃，魚就嚇得游走
AQ_W, AQ_H, AQ_G = 112, 100, 96
AQ_C = (56, 56)          # 游泳範圍中心
AQ_RX, AQ_RY = 34, 22    # 游泳範圍


def fish_pts(t, scare=0.0, n=3):
    """每隻魚的位置、方向：[(x, y, 往右嗎, 大小)]（玩具畫布座標）"""
    out = []
    sp = 0.35 + 0.9 * scare
    for k in range(n):
        ph = t * sp * (0.8 + 0.25 * k) + k * 2.1
        x = AQ_C[0] + math.sin(ph) * AQ_RX * (0.75 + 0.2 * (k % 2))
        y = AQ_C[1] + math.sin(ph * 0.7 + k * 1.3) * AQ_RY * 0.6 + (k - 1) * 6
        right = math.cos(ph) > 0
        out.append((x, y, right, 1.0 - 0.18 * k))
    return out


def _fish(p, x, y, right, s, body, fin, line="#8a3a10"):
    d = 1 if right else -1
    f = _ellipse(x, y, 7 * s, 4.6 * s).united(
        _poly([(x - d * 5.5 * s, y), (x - d * 11 * s, y - 4.5 * s), (x - d * 11 * s, y + 4.5 * s)]))
    _fill(p, f, body, line, 0.9)
    _fill(p, _poly([(x - d * 1 * s, y - 4 * s), (x + d * 2 * s, y - 7.5 * s), (x + d * 4 * s, y - 3.6 * s)]),
          fin, line, 0.7)
    _fill(p, _ellipse(x + d * 3.6 * s, y - 1 * s, 1.1 * s, 1.1 * s), "#1e1e28", "#1e1e28", 0.2)


def _swimmers(p, st, t, cols, n=3):
    for i, (x, y, right, s) in enumerate(fish_pts(t, st.get("scare", 0.0), n)):
        body, fin = cols[i % len(cols)]
        _fish(p, x, y, right, s, body, fin)


def _water_fx(p, clip, t, top):
    p.save()
    p.setClipPath(clip, Qt.IntersectClip)
    for k in range(3):                                # 小氣泡
        u = (t * 0.35 + k * 0.33) % 1.0
        p.setBrush(Qt.NoBrush)
        p.setPen(_pen(QColor(255, 255, 255, int(200 * (1 - u))), 0.8))
        p.drawEllipse(QPointF(84 + 3 * math.sin(t * 2 + k), 82 - u * (82 - top)), 1.4, 1.4)
    p.setPen(_pen(QColor(255, 255, 255, 70), 3))      # 玻璃反光
    p.drawLine(QPointF(22, top + 8), QPointF(26, top + 30))
    p.restore()


def _weed(p, x, base, h, t, col="#3fae5a"):
    w = QPainterPath()
    w.moveTo(x, base)
    sw = 3 * math.sin(t * 1.4 + x)
    w.cubicTo(x - 4 + sw, base - h * 0.4, x + 4 + sw, base - h * 0.7, x + sw * 1.5, base - h)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#1f6a30", 3.4))
    p.drawPath(w)
    p.setPen(_pen(col, 2.2))
    p.drawPath(w)


def draw_aquarium_bowl(p, st, t, layer):
    """圓形金魚缸：圓圓的玻璃缸、彩色小石頭、兩隻金魚"""
    G = AQ_G
    _shadow(p, 56, G, 42)
    bowl = QPainterPath()
    bowl.addEllipse(QPointF(56, 54), 44, 38)
    cut = QPainterPath()
    cut.addRect(QRectF(0, 0, 112, 20))
    bowl = bowl.subtracted(cut)
    p.setBrush(QColor(200, 235, 255, 70))
    p.setPen(_pen("#5f8fae", 1.6))
    p.drawPath(bowl)
    water = QPainterPath()
    water.addEllipse(QPointF(56, 54), 42, 36)
    top = 26 + math.sin(t * 1.5) * 0.6
    cut2 = QPainterPath()
    cut2.addRect(QRectF(0, 0, 112, top))
    water = water.subtracted(cut2)
    g = QLinearGradient(0, top, 0, 92)
    g.setColorAt(0, _tc(QColor(150, 215, 255, 150)))
    g.setColorAt(1, _tc(QColor(80, 160, 230, 170)))
    p.setBrush(g)
    p.setPen(Qt.NoPen)
    p.drawPath(water)
    p.save()
    p.setClipPath(water, Qt.IntersectClip)
    for k in range(14):
        _fill(p, _ellipse(18 + k * 5.6, 86 - (k % 3) * 1.5, 3.4, 2.6),
              ("#ff9fc4", "#ffd84f", "#8fe3c8", "#9fb7ff")[k % 4], "#6a6a80", 0.6)
    _weed(p, 34, 88, 24, t)
    _weed(p, 80, 88, 18, t, "#5cc66e")
    p.restore()
    _swimmers(p, st, t, [("#ff8a3c", "#ffb36b"), ("#ffd84f", "#ff9a3c")], 2)
    _water_fx(p, water, t, top)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#5f8fae", 1.6))
    p.drawPath(bowl)
    rim = _ellipse(56, 20, 30, 4)
    _fill(p, rim, QColor(220, 240, 255, 120), "#5f8fae", 1.4)


def draw_aquarium_tank(p, st, t, layer):
    """長方形水草缸：木頭底座、綠色水草、三隻小燈魚，上面有燈"""
    G = AQ_G
    _shadow(p, 56, G, 50)
    _fill(p, _rrect(6, 84, 100, G - 84, 3), "#c99d62", "#7a5530", 1.5)
    _clip_lines(p, _rrect(6, 84, 100, G - 84, 3), QColor("#e3c08f"), 1.6, [((6, 86), (106, 86))])
    glass = _rrect(10, 22, 92, 62, 3)
    top = 28 + math.sin(t * 1.5) * 0.5
    water = glass.intersected(_rrect(10, top, 92, 84 - top, 2))
    g = QLinearGradient(0, top, 0, 84)
    g.setColorAt(0, _tc(QColor(150, 230, 220, 150)))
    g.setColorAt(1, _tc(QColor(60, 150, 160, 180)))
    p.setBrush(g)
    p.setPen(Qt.NoPen)
    p.drawPath(water)
    p.save()
    p.setClipPath(water, Qt.IntersectClip)
    _fill(p, _poly([(10, 84), (10, 76), (40, 72), (70, 76), (102, 70), (102, 84)]), "#d9c08a", "#8a6a30", 0.8)
    for x, h in ((18, 40), (24, 30), (88, 44), (94, 32), (60, 20)):
        _weed(p, x, 82, h, t)
    _fill(p, _ellipse(74, 76, 8, 5), "#9aa0a8", "#5a6068", 0.9)
    p.restore()
    _swimmers(p, st, t, [("#4fc3f7", "#ff5a6e"), ("#ff8fb1", "#ffd84f"), ("#4fc3f7", "#ff5a6e")], 3)
    _water_fx(p, water, t, top)
    p.setBrush(QColor(210, 240, 255, 40))
    p.setPen(_pen("#4a6a80", 1.6))
    p.drawPath(glass)
    _fill(p, _rrect(8, 16, 96, 7, 3), "#55566a", "#2a2b38", 1.3)          # 燈
    _fill(p, _rrect(14, 22, 84, 1.8, 0.9), QColor(255, 250, 200, 200), QColor(0, 0, 0, 0), 0.1)


def draw_aquarium_cat(p, st, t, layer):
    """貓頭魚缸：缸子做成貓咪的頭，上面有兩個耳朵，裡面游著小金魚"""
    G = AQ_G
    _shadow(p, 56, G, 44)
    _fill(p, _rrect(20, 86, 72, G - 86, 5), "#ffd6e6", "#9a3f63", 1.4)
    head = _ellipse(56, 56, 44, 32)
    for dx in (-1, 1):
        head = head.united(_poly([(56 + dx * 40, 40), (56 + dx * 38, 10), (56 + dx * 16, 28)]))
    p.setBrush(QColor(255, 230, 240, 60))
    p.setPen(_pen("#c46a8f", 1.6))
    p.drawPath(head)
    top = 30 + math.sin(t * 1.5) * 0.5
    water = _ellipse(56, 56, 42, 30).intersected(_rrect(0, top, 112, 100, 0))
    g = QLinearGradient(0, top, 0, 86)
    g.setColorAt(0, _tc(QColor(170, 215, 255, 150)))
    g.setColorAt(1, _tc(QColor(110, 170, 240, 170)))
    p.setBrush(g)
    p.setPen(Qt.NoPen)
    p.drawPath(water)
    p.save()
    p.setClipPath(water, Qt.IntersectClip)
    for k in range(12):
        _fill(p, _ellipse(24 + k * 5.6, 84 - (k % 2) * 1.5, 3.2, 2.4),
              ("#ffffff", "#ffd6e6", "#fff3a8")[k % 3], "#9a7f90", 0.5)
    _weed(p, 30, 86, 20, t, "#7fd38a")
    p.restore()
    _swimmers(p, st, t, [("#ff7f5a", "#ffd84f"), ("#ffffff", "#ff8fb1")], 2)
    _water_fx(p, water, t, top)
    for dx in (-1, 1):                                       # 耳朵內側、鬍鬚
        _fill(p, _poly([(56 + dx * 35, 36), (56 + dx * 34, 17), (56 + dx * 20, 30)]),
              QColor(255, 160, 190, 90), QColor(0, 0, 0, 0), 0.1)
        p.setPen(_pen(QColor("#c46a8f"), 1.0))
        for j in (-1, 1):
            p.drawLine(QPointF(56 + dx * 40, 66 + j * 2), QPointF(56 + dx * 52, 64 + j * 5))
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#c46a8f", 1.6))
    p.drawPath(head)


TOYS["aquarium"] = dict(tint="#5f8fae", name="魚缸", emoji="🐟", w=AQ_W, h=AQ_H, ground=AQ_G, style="圓形金魚缸",
                        desc="小魚游來游去的魚缸：貓咪會坐在旁邊盯著看，頭跟著魚轉來轉去，"
                             "偶爾伸手撥一下玻璃，魚就嚇得游走。",
                        acts=["watch"], cap=2, weight=1.1)
DRAW["aquarium"] = draw_aquarium_bowl
_style("aquarium", "aquarium_tank", "長方形水草缸", "#3fae5a", draw_aquarium_tank, emoji="🌿",
       desc="有水草和小燈魚的長方形水族箱：貓咪會坐在旁邊看魚看到入迷。")
_style("aquarium", "aquarium_cat", "貓頭魚缸", "#c46a8f", draw_aquarium_cat, emoji="😺",
       desc="做成貓咪頭的魚缸，上面有兩個耳朵：貓咪會盯著裡面的小金魚，伸手撥玻璃。")


# ======================================================================== 窗台觀景台（懸空擺放）
# 貓咪跳進去趴著看外面；偶爾有小鳥飛過去，貓咪會「咔咔咔」
WP_W, WP_H, WP_G = 128, 84, 80
WP_PLAT_Y = 64          # 貓咪的腳（躺的地方）
WP_LIP = 58             # 前緣


def _bird(p, st, t):
    """偶爾飛過的小鳥：st["bird"] = 開始飛的時間（玩具的 t）"""
    b = st.get("bird")
    if b is None:
        return
    u = (t - b) / 3.2
    if not 0 <= u <= 1:
        return
    d = st.get("bird_dir", 1)
    x = -12 + u * 152 if d > 0 else 140 - u * 152
    y = 16 + 6 * math.sin(u * 9)
    flap = math.sin(t * 22)
    p.save()
    p.translate(x, y)
    if d < 0:
        p.scale(-1, 1)
    _fill(p, _ellipse(0, 0, 5.5, 4), "#6fa8dc", "#2f5d8a", 0.9)
    _fill(p, _ellipse(4.5, -2.5, 3.2, 3), "#6fa8dc", "#2f5d8a", 0.9)
    _fill(p, _poly([(7.4, -2.6), (10, -1.8), (7.4, -1.2)]), "#ffb347", "#a0661a", 0.6)
    _fill(p, _ellipse(5.5, -3.2, 0.7, 0.7), "#1a1a22", "#1a1a22", 0.2)
    _fill(p, _ellipse(0, 1, 3.5, 2), "#e8f4ff", QColor(0, 0, 0, 0), 0.1)
    wing = _poly([(-2, -1), (2, -1), (-1, -1 - 7 * flap)])
    _fill(p, wing, "#4f86c6", "#2f5d8a", 0.8)
    _fill(p, _poly([(-5, 0), (-10, -2), (-9.5, 2)]), "#4f86c6", "#2f5d8a", 0.7)
    p.restore()


def _wp_cushion(p, color, line, x0=16, x1=112):
    cush = QPainterPath()
    cush.moveTo(x0, WP_PLAT_Y + 2)
    cush.cubicTo(x0 + 10, WP_PLAT_Y - 5, x1 - 10, WP_PLAT_Y - 5, x1, WP_PLAT_Y + 2)
    cush.lineTo(x1, WP_PLAT_Y + 4)
    cush.lineTo(x0, WP_PLAT_Y + 4)
    cush.closeSubpath()
    _puff(p, cush, color, line, 1.2)


def draw_perch_bubble(p, st, t, layer):
    """透明泡泡窩：吸在窗邊的透明半圓罩子，裡面鋪著軟墊"""
    if layer == "all":
        _bird(p, st, t)
        dome = QPainterPath()
        dome.moveTo(10, WP_PLAT_Y + 4)
        dome.arcTo(QRectF(10, 8, 108, 2 * (WP_PLAT_Y + 4 - 8)), 180, -180)
        dome.closeSubpath()
        p.setBrush(QColor(210, 240, 255, 55))
        p.setPen(_pen(QColor(120, 170, 210, 200), 1.6))
        p.drawPath(dome)
        p.setPen(_pen(QColor(255, 255, 255, 150), 3))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(20, 16, 88, 96), 110 * 16, 40 * 16)
        for x in (24, 104):
            _suction(p, x, 12, 5.5)
        _wp_cushion(p, "#cfe8ff", "#4f86c6")
    base = _rrect(6, WP_LIP, 116, WP_G - WP_LIP, 8)          # 前面的白色底座（擋住貓咪下半身）
    _puff(p, base, "#ffffff", "#7f98b0", 1.5)
    _fill(p, _rrect(14, WP_LIP + 9, 100, 3, 1.5), "#cfe8ff", QColor(0, 0, 0, 0), 0.1)
    for x in (30, 64, 98):
        _fill(p, _ellipse(x, WP_LIP + 15, 2, 2), "#9fc4e8", "#7f98b0", 0.6)


def draw_perch_wood(p, st, t, layer):
    """木頭窗台板：小小的窗框和窗簾，下面是木頭平台和格子坐墊"""
    if layer == "all":
        frame = _rrect(18, 2, 92, 58, 3)
        _fill(p, frame, "#e8cf9f", "#7a5a32", 1.6)
        sky = _rrect(24, 8, 80, 50, 2)
        g = QLinearGradient(0, 8, 0, 58)
        g.setColorAt(0, QColor("#bfe6ff"))
        g.setColorAt(1, QColor("#eef8ff"))
        p.setBrush(g)
        p.setPen(_pen("#7a5a32", 1.2))
        p.drawPath(sky)
        p.save()
        p.setClipPath(sky, Qt.IntersectClip)
        _cloud(p, 44 + (t * 2) % 90 - 20, 22, 0.8)
        _fill(p, _ellipse(64, 70, 60, 16), "#9fd98a", "#4f8a3a", 1.0)
        _bird(p, st, t)
        p.restore()
        p.setPen(_pen("#7a5a32", 1.4))
        p.drawLine(QPointF(64, 8), QPointF(64, 58))
        p.drawLine(QPointF(24, 33), QPointF(104, 33))
        for x0, d in ((24, 1), (104, -1)):                   # 窗簾
            cur = QPainterPath()
            cur.moveTo(x0, 6)
            cur.lineTo(x0 + d * 14, 6)
            cur.cubicTo(x0 + d * 8, 24, x0 + d * 12, 40, x0 + d * 4, 56)
            cur.lineTo(x0, 56)
            cur.closeSubpath()
            _puff(p, cur, "#f4a3b8", "#9a4f63", 1.1)
        _wp_cushion(p, "#f6d77a", "#8a6420", 14, 114)
    board = _rrect(4, WP_LIP, 120, 13, 3)
    _fill(p, board, "#d9a86b", "#7a5530", 1.5)
    _clip_lines(p, board, QColor("#f0c88e"), 1.4, [((4, WP_LIP + 1.5), (124, WP_LIP + 1.5))])
    _clip_lines(p, board, QColor("#c99d62"), 0.8, [((10, WP_LIP + 9), (60, WP_LIP + 9.5)), ((70, WP_LIP + 10), (118, WP_LIP + 9.5))])
    for x in (16, 112):                                      # 斜撐
        _fill(p, _poly([(x - 4, WP_LIP + 13), (x + 4, WP_LIP + 13), (x, WP_G)]), "#c99d62", "#7a5530", 1.2)
    p.setPen(_pen("#ef6f86", 1.6))
    for k in range(10):
        x = 10 + k * 12
        p.drawLine(QPointF(x, WP_LIP + 4), QPointF(x + 6, WP_LIP + 4))


def draw_perch_cloud(p, st, t, layer):
    """雲朵吸盤窩：白白胖胖的雲朵形狀，下面掛著小星星和月亮"""
    if layer == "all":
        _bird(p, st, t)
        for x in (26, 102):
            p.setPen(_pen("#b9c6d6", 1.4))
            p.drawLine(QPointF(x, 12), QPointF(x, WP_LIP - 2))
            _suction(p, x, 10, 5.5)
        back = _ellipse(64, WP_PLAT_Y - 4, 56, 14)
        _puff(p, back, "#e6eefb", "#7f98b0", 1.2)
        _wp_cushion(p, "#fff3a8", "#a08a30", 18, 110)
    cloud = _rrect(10, WP_LIP, 108, 14, 7)
    for k in range(7):
        cloud = cloud.united(_ellipse(16 + k * 16, WP_LIP + 4 - (k % 2) * 2, 9, 8))
    _puff(p, cloud, "#ffffff", "#7f98b0", 1.5)
    for x, kind in ((34, "s"), (64, "m"), (94, "s")):        # 吊著的星星、月亮
        sw = 4 * math.sin(t * 1.6 + x)
        p.setPen(_pen("#b9c6d6", 0.8))
        p.drawLine(QPointF(x, WP_LIP + 12), QPointF(x + sw * 0.3, WP_G - 6))
        if kind == "s":
            _fill(p, _star(x + sw * 0.3, WP_G - 4, 3.6, 5, 0.5), "#ffd84f", "#a8790c", 0.8)
        else:
            moon = _ellipse(x + sw * 0.3, WP_G - 4, 4, 4).subtracted(_ellipse(x + sw * 0.3 + 2, WP_G - 5.5, 3.4, 3.4))
            _fill(p, moon, "#ffd84f", "#a8790c", 0.8)


TOYS["perch"] = dict(tint="#4f86c6", name="窗台觀景台", emoji="🪟", w=WP_W, h=WP_H, ground=WP_G, float=True,
                     front=True, style="透明泡泡窩",
                     desc="吸在窗邊的觀景台，可以放在任何高度：貓咪會跳進去趴著看外面，"
                          "偶爾有小鳥飛過去，貓咪會盯著發出「咔咔咔」的聲音，尾巴一甩一甩。",
                     plats=[(26, 102, WP_PLAT_Y, "nest")], rim=WP_LIP - 4, acts=["nest"], cap=1, weight=1.1,
                     default_size=1.4)
DRAW["perch"] = draw_perch_bubble
_style("perch", "perch_wood", "木頭窗台板", "#d9a86b", draw_perch_wood, emoji="🪵",
       desc="有小窗框和粉紅窗簾的木頭窗台：貓咪會趴在格子坐墊上看窗外的雲和小鳥。")
_style("perch", "perch_cloud", "雲朵吸盤窩", "#e6eefb", draw_perch_cloud, emoji="☁️",
       desc="白白胖胖的雲朵窩，下面掛著星星和月亮：貓咪會趴在上面看風景、看小鳥。")


# ======================================================================== 滑板／小車車
# 貓咪跳上去坐好，被推一下（或自己用腳划）就滑一段
SK_W, SK_H, SK_G = 112, 44, 40
SK_SEAT = 26            # 貓咪的腳（坐的地方）
SK_WHEELS = (24, 88)    # 輪子的 x
SK_R = 6.5              # 輪子半徑


def _wheel(p, x, y, r, ang, tire="#3a3a48", hub="#f6d77a"):
    _fill(p, _ellipse(x, y, r, r), tire, "#1e1e28", 1.2)
    _fill(p, _ellipse(x, y, r * 0.5, r * 0.5), hub, "#5a4a20", 0.9)
    p.setPen(_pen("#5a4a20", 0.9))
    a = math.radians(ang)
    for k in range(3):
        b = a + k * math.pi * 2 / 3
        p.drawLine(QPointF(x, y), QPointF(x + math.cos(b) * r * 0.5, y + math.sin(b) * r * 0.5))


def draw_skate_board(p, st, t, layer):
    """木頭滑板：楓木板面、黑色止滑面，四顆彩色輪子"""
    G = SK_G
    ang = st.get("angle", 0.0)
    _shadow(p, 56, G, 46)
    for x in SK_WHEELS:
        _fill(p, _rrect(x - 7, SK_SEAT + 4, 14, 4, 1.5), "#b0b6c0", "#4a4f58", 1.0)
    for x, c in zip(SK_WHEELS, ("#7fd3c7", "#ff8fb1")):
        _wheel(p, x, G - SK_R, SK_R, ang, tire=c, hub="#ffffff")
    deck = QPainterPath()
    deck.moveTo(6, SK_SEAT - 3)
    deck.quadTo(10, SK_SEAT + 2, 18, SK_SEAT + 2)
    deck.lineTo(94, SK_SEAT + 2)
    deck.quadTo(102, SK_SEAT + 2, 106, SK_SEAT - 3)
    deck.quadTo(104, SK_SEAT + 6, 94, SK_SEAT + 6)
    deck.lineTo(18, SK_SEAT + 6)
    deck.quadTo(8, SK_SEAT + 6, 6, SK_SEAT - 3)
    deck.closeSubpath()
    _fill(p, deck, "#e8b878", "#7a5530", 1.5)
    _clip_lines(p, deck, QColor("#3a3a48"), 2.4, [((6, SK_SEAT + 2.4), (106, SK_SEAT + 2.4))])
    _clip_lines(p, deck, QColor("#ff8fb1"), 1.4, [((30 + k * 14, SK_SEAT + 4.5), (36 + k * 14, SK_SEAT + 4.5)) for k in range(4)])


def draw_skate_car(p, st, t, layer):
    """紅色小汽車：貓咪坐在敞篷座位裡，車門擋住下半身，跑起來排氣管會冒煙"""
    G = SK_G
    ang = st.get("angle", 0.0)
    if layer == "all":
        _shadow(p, 56, G, 48)
        seat = _rrect(36, SK_SEAT - 14, 10, 18, 4)                     # 椅背
        _puff(p, seat, "#55566a", "#2a2b38", 1.2)
        _fill(p, _rrect(84, 8, 3, 12, 1.5), "#9aa0a8", "#4a4f58", 0.9)  # 方向盤
        _fill(p, _ellipse(85.5, 9, 5, 2.4), "#3a3a48", "#1e1e28", 1.0)
        v = abs(st.get("speed", 0.0))
        for k in range(3):                                             # 排氣管的煙
            u = (t * 1.6 + k / 3) % 1.0
            a = int(150 * (1 - u) * min(1.0, v))
            if a > 5:
                _fill(p, _ellipse(4 - u * 14, G - 12 - u * 6, 2.5 + u * 3, 2 + u * 2.4),
                      QColor(220, 220, 230, a), QColor(160, 160, 170, a), 0.6)
    body = QPainterPath()
    body.moveTo(8, G - 8)
    body.lineTo(8, SK_SEAT - 4)
    body.quadTo(10, SK_SEAT - 10, 22, SK_SEAT - 10)
    body.lineTo(34, SK_SEAT - 10)
    body.lineTo(34, SK_SEAT - 2)
    body.lineTo(80, SK_SEAT - 2)
    body.quadTo(84, SK_SEAT - 9, 94, SK_SEAT - 8)
    body.quadTo(106, SK_SEAT - 6, 106, G - 12)
    body.lineTo(106, G - 8)
    body.closeSubpath()
    _puff(p, body, "#ef5a5a", "#8a1f28", 1.6)
    _fill(p, _ellipse(102, SK_SEAT - 2, 3, 2.2), "#fff3a8", "#a08a30", 0.8)     # 車燈
    _fill(p, _rrect(4, G - 13, 6, 4, 1.5), "#9aa0a8", "#4a4f58", 0.8)          # 排氣管
    p.setPen(_pen(QColor(255, 255, 255, 140), 1.6))
    p.drawLine(QPointF(14, SK_SEAT - 4), QPointF(28, SK_SEAT - 4))
    _fill(p, _star(62, SK_SEAT + 5, 3.4, 5, 0.5), "#ffd84f", "#a8790c", 0.8)
    for x in SK_WHEELS:
        _wheel(p, x, G - SK_R, SK_R, ang)


def draw_skate_train(p, st, t, layer):
    """小火車頭：藍色的蒸汽小火車，煙囪一直冒煙，貓咪坐在駕駛座"""
    G = SK_G
    ang = st.get("angle", 0.0)
    if layer == "all":
        _shadow(p, 56, G, 48)
        roof = _rrect(14, SK_SEAT - 24, 34, 5, 2)
        _puff(p, roof, "#ef5a5a", "#8a1f28", 1.2)
        for x in (17, 44):
            _fill(p, _rrect(x - 1.5, SK_SEAT - 20, 3, 18, 1), "#3f5fa8", "#1f2f60", 0.8)
        v = 0.3 + abs(st.get("speed", 0.0))
        for k in range(4):                                             # 煙囪的煙
            u = (t * 0.9 * v + k / 4) % 1.0
            _fill(p, _ellipse(88 - u * 18, SK_SEAT - 22 - u * 18, 3 + u * 4, 2.6 + u * 3.2),
                  QColor(255, 255, 255, int(200 * (1 - u))), QColor(170, 180, 200, int(200 * (1 - u))), 0.6)
    boiler = _rrect(48, SK_SEAT - 10, 56, 18, 8)
    _puff(p, boiler, "#4f86d9", "#1f3f80", 1.5)
    _fill(p, _rrect(84, SK_SEAT - 20, 8, 12, 2), "#3a3a48", "#1e1e28", 1.0)   # 煙囪
    _fill(p, _rrect(82, SK_SEAT - 22, 12, 3, 1.5), "#3a3a48", "#1e1e28", 1.0)
    _fill(p, _ellipse(104, SK_SEAT, 3, 5), "#fff3a8", "#a08a30", 0.8)
    cab = _rrect(8, SK_SEAT - 2, 44, G - SK_SEAT - 6, 3)
    _puff(p, cab, "#4f86d9", "#1f3f80", 1.5)
    _fill(p, _rrect(4, G - 12, 104, 5, 2), "#ffd84f", "#a8790c", 1.1)
    _fill(p, _poly([(104, G - 12), (110, G - 4), (104, G - 4)]), "#ef5a5a", "#8a1f28", 1.0)
    for x in (16, 30, 44):
        _fill(p, _ellipse(x, SK_SEAT + 4, 2, 2), "#ffd84f", "#a8790c", 0.6)
    for x in SK_WHEELS:
        _wheel(p, x, G - SK_R, SK_R, ang, tire="#ef5a5a", hub="#ffd84f")
    _wheel(p, 56, G - SK_R + 1, SK_R - 1, ang, tire="#ef5a5a", hub="#ffd84f")


TOYS["skate"] = dict(tint="#e8b878", name="滑板", emoji="🛹", w=SK_W, h=SK_H, ground=SK_G, front=True,
                     style="木頭滑板",
                     desc="會跑的滑板：貓咪跳上去坐好，用後腳蹬一蹬就滑出去一段，到牆邊會撞一下彈回來。"
                          "點一下滑板也可以推牠一把。",
                     plats=[(28, 84, SK_SEAT, "ride")], acts=["ride"], cap=1, weight=1.0)
DRAW["skate"] = draw_skate_board
_style("skate", "skate_car", "紅色小汽車", "#ef5a5a", draw_skate_car, emoji="🚗",
       desc="紅色敞篷小汽車：貓咪坐進駕駛座，開出去兜一圈，排氣管還會冒煙。")
_style("skate", "skate_train", "小火車頭", "#4f86d9", draw_skate_train, emoji="🚂",
       desc="藍色蒸汽小火車：貓咪坐在駕駛座，火車一跑煙囪就噗噗冒煙。")


# ======================================================================== 鞦韆
# 貓咪跳上座位，鞦韆就前後盪；座位的位置跟著盪的角度走
SW_W, SW_H, SW_G = 136, 156, 152
SW_PIVOT = (68, 16)     # 繩子吊的地方
SW_L = 96               # 繩子長度（到座位）
SW_SEAT_HW = 24         # 座位半寬


def swing_seat(angle):
    """盪到 angle 度時，座位中間的位置（玩具畫布座標）"""
    a = math.radians(angle)
    return SW_PIVOT[0] + SW_L * math.sin(a), SW_PIVOT[1] + SW_L * math.cos(a)


def _swing_seat(p, st, seat_draw, rope="#c9a66b", rope_line="#7a5a32"):
    ang = st.get("swing", 0.0)
    sx, sy = swing_seat(ang)
    a = math.radians(ang)
    ca, sa = math.cos(a), math.sin(a)
    for dx in (-18, 18):                                    # 兩條繩子（跟座位一起傾斜）
        ex, ey = sx + dx * ca, sy - dx * sa
        tx = SW_PIVOT[0] + dx * 0.55
        p.setPen(_pen(rope_line, 2.6))
        p.drawLine(QPointF(tx, SW_PIVOT[1]), QPointF(ex, ey - 2))
        p.setPen(_pen(rope, 1.4))
        p.drawLine(QPointF(tx, SW_PIVOT[1]), QPointF(ex, ey - 2))
    p.save()
    p.translate(sx, sy)
    p.rotate(-ang)
    seat_draw(p)
    p.restore()


def draw_swing_wood(p, st, t, layer):
    """木頭鞦韆架：A 字形木頭架子、麻繩、木板座位"""
    G = SW_G
    if layer == "all":
        _shadow(p, 68, G, 62)
        for x0, x1 in ((10, 28), (126, 108)):
            _fill(p, _poly([(x0 - 4, G), (x0 + 4, G), (x1 + 3, 10), (x1 - 3, 10)]), "#c99d62", "#7a5530", 1.4)
        beam = _rrect(14, 8, 108, 10, 4)
        _fill(p, beam, "#e3c08f", "#7a5530", 1.5)
        _clip_lines(p, beam, QColor("#f6e3bd"), 1.4, [((14, 10), (122, 10))])
        for x in (58, 78):
            _fill(p, _ellipse(x, 17, 2.4, 2.4), "#9aa0a8", "#4a4f58", 0.8)

    def seat(q):
        board = _rrect(-SW_SEAT_HW, 0, SW_SEAT_HW * 2, 6, 2.5)
        _fill(q, board, "#e8b878", "#7a5530", 1.4)
        _clip_lines(q, board, QColor("#c99d62"), 0.8, [((-SW_SEAT_HW, 3.5), (SW_SEAT_HW, 3.5))])
    if layer == "all":
        _swing_seat(p, st, seat)
    else:                                                   # 前面那一層：座位的前緣（擋住一點點貓咪屁股）
        _swing_seat(p, st, lambda q: _fill(q, _rrect(-SW_SEAT_HW, 2.5, SW_SEAT_HW * 2, 3.5, 1.8),
                                           "#e8b878", "#7a5530", 1.2), rope=QColor(0, 0, 0, 0),
                    rope_line=QColor(0, 0, 0, 0))


def draw_swing_rainbow(p, st, t, layer):
    """彩虹鞦韆：彩虹拱門的架子，掛著粉紅色軟墊座位，兩邊有雲朵"""
    G = SW_G
    if layer == "all":
        _shadow(p, 68, G, 62)
        for k, c in enumerate(("#ff8fb1", "#ffd36b", "#8fe3c8", "#9fb7ff")):
            arch = QPainterPath()
            r = 58 - k * 6
            arch.moveTo(68 - r, G)
            arch.lineTo(68 - r, 66)
            arch.arcTo(QRectF(68 - r, 66 - r, 2 * r, 2 * r), 180, -180)
            arch.lineTo(68 + r, G)
            p.setBrush(Qt.NoBrush)
            p.setPen(_pen("#6d5aa8", 7.2))
            p.drawPath(arch)
            p.setPen(_pen(c, 5.2))
            p.drawPath(arch)
        _cloud(p, 14, G - 8, 1.1)
        _cloud(p, 122, G - 8, 1.1)
        _fill(p, _rrect(54, 6, 28, 12, 5), "#ffffff", "#6d5aa8", 1.2)

    def seat(q):
        cush = _rrect(-SW_SEAT_HW, -1, SW_SEAT_HW * 2, 8, 4)
        _puff(q, cush, "#ff9fc4", "#9a3f63", 1.4)
        _fill(q, _heart(0, 3.5, 2.6), "#ffffff", "#9a3f63", 0.6)
    if layer == "all":
        _swing_seat(p, st, seat, rope="#ffffff", rope_line="#9a3f63")
    else:
        _swing_seat(p, st, lambda q: _puff(q, _rrect(-SW_SEAT_HW, 3, SW_SEAT_HW * 2, 4, 2), "#ff9fc4", "#9a3f63", 1.2),
                    rope=QColor(0, 0, 0, 0), rope_line=QColor(0, 0, 0, 0))


def draw_swing_tree(p, st, t, layer):
    """大樹鞦韆：粗粗的樹幹往旁邊長出一根樹枝，吊著一個輪胎座位，樹上有葉子和小果子"""
    G = SW_G
    if layer == "all":
        _shadow(p, 68, G, 64)
        trunk = QPainterPath()
        trunk.moveTo(2, G)
        trunk.cubicTo(10, 110, 6, 60, 12, 20)
        trunk.lineTo(26, 20)
        trunk.cubicTo(24, 60, 28, 110, 34, G)
        trunk.closeSubpath()
        _fill(p, trunk, "#a7795a", "#5a3a20", 1.5)
        _clip_lines(p, trunk, QColor("#8a6040"), 1.0, [((14, 40), (16, 90)), ((22, 70), (24, 130))])
        branch = QPainterPath()
        branch.moveTo(16, 22)
        branch.cubicTo(50, 8, 100, 10, 128, 18)
        branch.lineTo(126, 24)
        branch.cubicTo(100, 18, 50, 18, 20, 32)
        branch.closeSubpath()
        _fill(p, branch, "#a7795a", "#5a3a20", 1.4)
        for x, y, r in ((10, 14, 16), (34, 6, 14), (110, 8, 14), (128, 14, 10), (20, 30, 10)):
            _puff(p, _ellipse(x, y, r, r * 0.7), "#7cc35a", "#2f6a22", 1.2)
        for x, y in ((30, 8), (112, 6), (8, 18)):
            _fill(p, _ellipse(x, y, 2.2, 2.2), "#ef5a5a", "#8a1f28", 0.7)

    def seat(q):
        tire = _rrect(-SW_SEAT_HW, -2, SW_SEAT_HW * 2, 10, 5)
        _fill(q, tire, "#3a3a48", "#1e1e28", 1.4)
        _fill(q, _rrect(-SW_SEAT_HW + 5, 1, SW_SEAT_HW * 2 - 10, 3, 1.5), "#55566a", QColor(0, 0, 0, 0), 0.1)
    if layer == "all":
        _swing_seat(p, st, seat, rope="#e3c591", rope_line="#7a5a32")
    else:
        _swing_seat(p, st, lambda q: _fill(q, _rrect(-SW_SEAT_HW, 3, SW_SEAT_HW * 2, 5, 2.5), "#3a3a48", "#1e1e28", 1.2),
                    rope=QColor(0, 0, 0, 0), rope_line=QColor(0, 0, 0, 0))


TOYS["swing"] = dict(tint="#e3c08f", name="鞦韆", emoji="🎠", w=SW_W, h=SW_H, ground=SW_G, front=True,
                     style="木頭鞦韆架", swing=True,
                     desc="會盪來盪去的鞦韆：貓咪跳上座位，鞦韆就前後盪起來，盪夠了再跳下來；"
                          "點一下座位也能幫牠推一把。",
                     plats=[(68 - SW_SEAT_HW, 68 + SW_SEAT_HW, SW_PIVOT[1] + SW_L, "seat")],
                     acts=["seat"], cap=1, weight=1.1)
DRAW["swing"] = draw_swing_wood
_style("swing", "swing_rainbow", "彩虹鞦韆", "#ff9fc4", draw_swing_rainbow, emoji="🌈",
       desc="彩虹拱門的鞦韆，掛著粉紅色軟墊：貓咪坐上去盪呀盪。")
_style("swing", "swing_tree", "大樹鞦韆", "#a7795a", draw_swing_tree, emoji="🌳",
       desc="大樹的樹枝上吊著一個輪胎鞦韆：貓咪跳上輪胎，盪來盪去。")


import toy_fun  # noqa: E402,F401  氣球、大砲
import toy_robot  # noqa: E402,F401  掃地機器人
import toy_plush  # noqa: E402,F401  魚魚娃娃
import toy_costume  # noqa: E402,F401  造型衣
import toy_scoop  # noqa: E402,F401  貓砂鏟
import toy_wheel  # noqa: E402,F401  貓跑步機（三款重畫）
