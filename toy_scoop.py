"""
toy_scoop.py — 貓砂鏟（3 款）：握把是一條往上翹的貓尾巴

是一個可以放在螢幕任何地方的道具（不會掉到地上），大小跟貓咪差不多。
點一下就拿起來：滑鼠指標變成這支貓砂鏟，點地上的便便、或貓砂盆就能鏟；
點到沒有便便的地方，就把貓砂鏟放在那裡（右鍵、Esc 也是放在指標的位置）。
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen, QPixmap, QLinearGradient, QCursor

from toy_render import TOYS, DRAW
from toy_styles import _style

SC_W, SC_H, SC_G = 64, 126, 122

# 每一款：鏟子的顏色、亮面、描邊、尾巴上的花紋（種類, 顏色...）
PALETTES = {
    "scoop": dict(body="#f4ab45", light="#ffd48a", line="#8a4b14", deep="#d98a2b",
                  marks=("stripes", "#d9662a")),                        # 橘虎斑尾巴
    "scoop_calico": dict(body="#fbf7f0", light="#ffffff", line="#6e5e56", deep="#e3dcd2",
                         marks=("patches", "#f2a14a", "#4d4545")),      # 三花尾巴
    "scoop_cocoa": dict(body="#eedcc0", light="#fbf1df", line="#7a5a3c", deep="#d9c3a2",
                        marks=("tip", "#7a4a34")),                      # 奶茶色、咖啡色尾巴尖
}


def _pen(c, w):
    pe = QPen(QColor(c), w)
    pe.setCapStyle(Qt.RoundCap)
    pe.setJoinStyle(Qt.RoundJoin)
    return pe


def _tail_center(t=0.0):
    """握把（尾巴）的中心線：從鏟子上緣往上，尾巴尖往右彎"""
    sway = math.sin(t * 1.4) * 0.8
    path = QPainterPath()
    path.moveTo(32, 66)
    path.cubicTo(31, 48, 26, 32, 27, 20)
    path.cubicTo(28, 9, 38, 4, 45 + sway, 9)
    return path


def _tail_shape(t=0.0):
    """尾巴的輪廓：根部粗、往上慢慢變細，尾巴尖圓圓的"""
    c = _tail_center(t)
    n = 24
    left, right = [], []
    for i in range(n + 1):
        u = i / n
        pt = c.pointAtPercent(u)
        a = math.radians(c.angleAtPercent(u))
        nx, ny = math.sin(a), math.cos(a)
        w = 5.6 - 1.6 * u
        left.append(QPointF(pt.x() + nx * w, pt.y() + ny * w))
        right.append(QPointF(pt.x() - nx * w, pt.y() - ny * w))
    path = QPainterPath()
    path.moveTo(left[0])
    for q in left[1:]:
        path.lineTo(q)
    tip = c.pointAtPercent(1.0)
    path.arcTo(QRectF(tip.x() - 4.0, tip.y() - 4.0, 8.0, 8.0), c.angleAtPercent(1.0) + 90, -180)
    for q in reversed(right):
        path.lineTo(q)
    path.closeSubpath()
    return path.simplified()


def _head_shape():
    """鏟面：上面窄、下面寬，四個角圓圓的"""
    path = QPainterPath()
    path.moveTo(15, 66)
    path.quadTo(32, 60, 49, 66)
    path.lineTo(58, 110)
    path.quadTo(59, 120, 49, 121)
    path.lineTo(15, 121)
    path.quadTo(5, 120, 6, 110)
    path.closeSubpath()
    return path


def paint_scoop(p, kind, t=0.0):
    """畫一支直立的貓砂鏟（畫布 SC_W x SC_H，鏟面在下、尾巴握把在上）"""
    P = PALETTES.get(kind, PALETTES["scoop"])
    body, light, line, deep = QColor(P["body"]), QColor(P["light"]), QColor(P["line"]), QColor(P["deep"])
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    # 尾巴握把
    tail = _tail_shape(t)
    g = QLinearGradient(20, 0, 44, 0)
    g.setColorAt(0, light)
    g.setColorAt(0.5, body)
    g.setColorAt(1, deep)
    p.setPen(_pen(line, 1.6))
    p.setBrush(g)
    p.drawPath(tail)
    p.save()
    p.setClipPath(tail)
    m = P["marks"]
    c = _tail_center(t)
    p.setPen(Qt.NoPen)
    if m[0] == "stripes":                                 # 虎斑：一段一段斜斜的條紋
        p.setPen(_pen(QColor(m[1]), 2.6))
        for u in (0.42, 0.56, 0.7, 0.84):
            pt = c.pointAtPercent(u)
            a = math.radians(c.angleAtPercent(u))
            nx, ny = math.sin(a), math.cos(a)
            p.drawLine(QPointF(pt.x() + nx * 7 - 1.5, pt.y() + ny * 7 + 1),
                       QPointF(pt.x() - nx * 2, pt.y() - ny * 2 - 1))
    elif m[0] == "patches":                               # 三花：幾塊橘色、黑色的斑
        for u, col, r in ((0.2, m[1], 6.5), (0.48, m[2], 7.0), (0.78, m[1], 6.0), (0.98, m[2], 5.5)):
            pt = c.pointAtPercent(min(1.0, u))
            p.setBrush(QColor(col))
            p.drawEllipse(QPointF(pt.x() + 1.5, pt.y()), r, r * 0.85)
    else:                                                 # 奶茶色：咖啡色的尾巴尖和兩條小紋
        tip = c.pointAtPercent(1.0)
        p.setBrush(QColor(m[1]))
        p.drawEllipse(QPointF(tip.x(), tip.y()), 7.5, 7.0)
        p.setPen(_pen(QColor(m[1]), 2.2))
        for u in (0.55, 0.7):
            pt = c.pointAtPercent(u)
            a = math.radians(c.angleAtPercent(u))
            nx, ny = math.sin(a), math.cos(a)
            p.drawLine(QPointF(pt.x() + nx * 4, pt.y() + ny * 4), QPointF(pt.x() - nx * 1, pt.y() - ny * 1))
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(line, 1.6))
    p.drawPath(tail)
    p.setPen(_pen(QColor(255, 255, 255, 150), 1.4))       # 握把上的亮光
    hl = QPainterPath()
    hl.moveTo(28.5, 56)
    hl.cubicTo(27.5, 44, 24.5, 32, 25.5, 22)
    p.drawPath(hl)
    # 鏟面
    head = _head_shape()
    g = QLinearGradient(0, 62, 0, 122)
    g.setColorAt(0, light)
    g.setColorAt(0.35, body)
    g.setColorAt(1, deep)
    p.setPen(_pen(line, 1.7))
    p.setBrush(g)
    p.drawPath(head)
    p.save()
    p.setClipPath(head)
    p.setPen(Qt.NoPen)
    slot = QColor(line)
    slot.setAlpha(150)
    p.setBrush(slot)
    for row, (y0, y1) in enumerate(((74, 95), (99, 117))):   # 兩排長長的篩沙縫
        n = 7
        for k in range(n):
            u = (k + 0.5) / n
            top_l, top_r = 15 + (y0 - 66) * 0.2, 49 - (y0 - 66) * 0.2
            x = 10 + (54 - 10) * u
            x = max(top_l + 2, min(top_r + (y0 - 66) * 0.4 - 2, x)) if row == 0 else x
            p.drawRoundedRect(QRectF(x - 1.5, y0, 3.0, y1 - y0), 1.5, 1.5)
    p.setBrush(QColor(255, 255, 255, 90))                 # 鏟面上方的亮光
    p.drawEllipse(QPointF(24, 69), 7, 2)
    p.restore()
    p.setPen(Qt.NoPen)                                    # 鏟子脖子上的小貓掌印
    p.setBrush(QColor(line.red(), line.green(), line.blue(), 150))
    p.drawEllipse(QPointF(32, 70.5), 1.9, 1.5)
    for dx, dy in ((-2.3, -1.6), (0, -2.5), (2.3, -1.6)):
        p.drawEllipse(QPointF(32 + dx, 70.5 + dy), 0.75, 0.75)
    p.restore()


def _draw(kind):
    def draw(p, st, t, layer="all"):
        if layer == "front" or st.get("held"):
            return
        paint_scoop(p, kind, t)
    return draw


TOYS["scoop"] = dict(tint=None, no_color=True, name="貓砂鏟", emoji="🧹", w=SC_W, h=SC_H, ground=SC_G, float=True,
                     style="橘貓尾巴",
                     desc="握把是一條貓尾巴的貓砂鏟，可以放在螢幕任何地方。點一下就拿起來（指標變成貓砂鏟），"
                          "點地上的便便或貓砂盆就鏟起來；點到別的地方就把貓砂鏟放在那裡。",
                     acts=[], cap=0, weight=0)
DRAW["scoop"] = _draw("scoop")
_style("scoop", "scoop_calico", "三花尾巴", None, _draw("scoop_calico"), emoji="🧹")
_style("scoop", "scoop_cocoa", "奶茶尾巴", None, _draw("scoop_cocoa"), emoji="🧹")


def held_pixmap(kind, height_px, with_poop=False):
    """拿在手上的樣子（滑鼠指標）：斜斜地拿著，鏟面在左下。回傳 (圖, 熱點)：熱點在鏟面中間"""
    from PySide6.QtGui import QTransform
    k = height_px / SC_H
    ang = 28
    tr = QTransform()
    tr.rotate(ang)
    box = tr.mapRect(QRectF(0, 0, SC_W, SC_H))           # 轉過以後的範圍：整張圖剛好裝得下
    pm = QPixmap(int(box.width() * k) + 4, int(box.height() * k) + 4)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(2, 2)
    p.scale(k, k)
    p.translate(-box.left(), -box.top())
    p.rotate(ang)
    paint_scoop(p, kind)
    if with_poop:
        from poop import paint_poop
        p.save()
        p.translate(20, 82)
        paint_poop(p, 0.55, happy=True)
        p.restore()
    hot = p.transform().map(QPointF(32.0, 100.0))       # 鏟面中間（鏟子自己的座標）
    p.end()
    return pm, (int(hot.x()), int(hot.y()))


def held_cursor(kind, height_px):
    pm, (hx, hy) = held_pixmap(kind, height_px)
    return QCursor(pm, hx, hy)
