"""錄影室的布景（全部用程式畫，跟貓咪一樣的平塗＋深色粗描邊畫風）。
每個布景畫在 1280×720 的畫布上（畫之前會自動縮放到錄影室視窗的大小）。
FLOOR：地板的高度（0～1，貓咪、玩具踩在這條線上）。"""
import math
import random
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QLinearGradient, QRadialGradient

W, H = 1280.0, 720.0
INK = QColor("#3a2e2b")
LW = 4.0


def _pen(w=LW, c=INK):
    pen = QPen(QColor(c), w)
    pen.setJoinStyle(Qt.RoundJoin)
    pen.setCapStyle(Qt.RoundCap)
    return pen


def _rect(p, x, y, w, h, fill, r=0.0, lw=LW, line=INK):
    p.setPen(_pen(lw, line) if lw else Qt.NoPen)
    p.setBrush(QColor(fill))
    if r:
        p.drawRoundedRect(QRectF(x, y, w, h), r, r)
    else:
        p.drawRect(QRectF(x, y, w, h))


def _ell(p, x, y, rx, ry, fill, lw=LW, line=INK):
    p.setPen(_pen(lw, line) if lw else Qt.NoPen)
    p.setBrush(QColor(fill))
    p.drawEllipse(QPointF(x, y), rx, ry)


def _poly(p, pts, fill, lw=LW, line=INK, closed=True):
    q = QPainterPath()
    q.moveTo(*pts[0])
    for pt in pts[1:]:
        q.lineTo(*pt)
    if closed:
        q.closeSubpath()
    p.setPen(_pen(lw, line) if lw else Qt.NoPen)
    p.setBrush(QColor(fill) if fill else Qt.NoBrush)
    p.drawPath(q)


def _line(p, x1, y1, x2, y2, lw=LW, c=INK):
    p.setPen(_pen(lw, c))
    p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def _wall(p, color, stripe=None, floor_y=560):
    _rect(p, -10, -10, W + 20, floor_y + 10, color, lw=0)
    if stripe:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(stripe))
        for x in range(0, int(W) + 80, 80):
            p.drawRect(QRectF(x, 0, 34, floor_y))


def _wood_floor(p, y, c1="#d9a46b", c2="#c98f55"):
    _rect(p, -10, y, W + 20, H - y + 10, c1, lw=0)
    for i, yy in enumerate(range(int(y) + 40, int(H) + 40, 40)):
        _line(p, -10, yy, W + 10, yy, 2.5, QColor(c2).darker(115))
        off = (i * 170) % 340
        for x in range(off, int(W), 340):
            _line(p, x, yy - 40, x, yy, 2.5, QColor(c2).darker(115))
    _line(p, -10, y, W + 10, y, LW)


def _baseboard(p, y, c="#f4ece0"):
    _rect(p, -10, y - 22, W + 20, 22, c, lw=3)


def _window(p, x, y, w, h, sky_top, sky_bot, frame="#fbf6ee", curtain=None, scene=None):
    g = QLinearGradient(0, y, 0, y + h)
    g.setColorAt(0, QColor(sky_top))
    g.setColorAt(1, QColor(sky_bot))
    p.setPen(_pen())
    p.setBrush(g)
    p.drawRect(QRectF(x, y, w, h))
    if scene:
        p.save()
        p.setClipRect(QRectF(x, y, w, h))
        scene(p, x, y, w, h)
        p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(14, frame))
    p.drawRect(QRectF(x, y, w, h))
    _line(p, x + w / 2, y, x + w / 2, y + h, 10, frame)
    _line(p, x, y + h / 2, x + w, y + h / 2, 10, frame)
    p.setPen(_pen())
    p.drawRect(QRectF(x - 7, y - 7, w + 14, h + 14))
    _rect(p, x - 24, y + h + 4, w + 48, 18, frame, r=4, lw=3)
    if curtain:
        for cx, d in ((x - 30, 1), (x + w + 30, -1)):
            pts = [(cx - 40 * d, y - 40), (cx + 50 * d, y - 40), (cx + 30 * d, y + h * 0.5),
                   (cx + 55 * d, y + h + 30), (cx - 40 * d, y + h + 30)]
            _poly(p, pts, curtain)
            for k in (0.3, 0.6):
                _line(p, cx - 40 * d + 90 * d * k, y - 30, cx - 40 * d + 80 * d * k, y + h + 20, 2.5, QColor(curtain).darker(125))
        _rect(p, x - 90, y - 52, w + 180, 14, "#a9734a", r=7, lw=3)


def _plant(p, x, y, s=1.0, pot="#e58f6b"):
    for ang, ln in ((-40, 70), (-15, 90), (10, 85), (35, 70), (-60, 50), (55, 55)):
        a = math.radians(ang - 90)
        tx, ty = x + math.cos(a) * ln * s, y - 40 * s + math.sin(a) * ln * s
        q = QPainterPath()
        q.moveTo(x, y - 40 * s)
        q.quadTo(x + math.cos(a + 0.5) * ln * 0.6 * s, y - 40 * s + math.sin(a + 0.5) * ln * 0.6 * s, tx, ty)
        q.quadTo(x + math.cos(a - 0.5) * ln * 0.6 * s, y - 40 * s + math.sin(a - 0.5) * ln * 0.6 * s, x, y - 40 * s)
        p.setPen(_pen(3))
        p.setBrush(QColor("#7fb069"))
        p.drawPath(q)
    _poly(p, [(x - 34 * s, y - 46 * s), (x + 34 * s, y - 46 * s), (x + 26 * s, y), (x - 26 * s, y)], pot)
    _rect(p, x - 38 * s, y - 56 * s, 76 * s, 14 * s, QColor(pot).darker(108), r=4, lw=3)


def _frame(p, x, y, w, h, inner, art=None):
    _rect(p, x, y, w, h, "#c98f55", r=3)
    _rect(p, x + 10, y + 10, w - 20, h - 20, inner, lw=3)
    if art:
        p.save()
        p.setClipRect(QRectF(x + 10, y + 10, w - 20, h - 20))
        art(p, x + 10, y + 10, w - 20, h - 20)
        p.restore()


def _shelf(p, x, y, w, items):
    _rect(p, x, y, w, 14, "#b67b4b", r=3, lw=3)
    cx = x + 14
    for kind, ww, hh, col in items:
        if kind == "book":
            _rect(p, cx, y - hh, ww, hh, col, r=2, lw=3)
        elif kind == "pot":
            _plant(p, cx + ww / 2, y, ww / 70)
        elif kind == "jar":
            _rect(p, cx, y - hh, ww, hh, col, r=8, lw=3)
            _rect(p, cx + 4, y - hh - 8, ww - 8, 10, "#e0c9a6", r=3, lw=3)
        cx += ww + 4


def _rug(p, x, y, rx, ry, c1, c2):
    _ell(p, x, y, rx, ry, c1)
    _ell(p, x, y, rx * 0.72, ry * 0.68, c2, lw=3)
    _ell(p, x, y, rx * 0.42, ry * 0.38, c1, lw=3)


def _sun(p, x, y, r, c="#ffd66b"):
    _ell(p, x, y, r, r, c)


def _cloud(p, x, y, s=1.0, c="#ffffff"):
    path = QPainterPath()
    for dx, dy, r in ((0, 0, 30), (34, -12, 36), (70, 0, 28), (36, 10, 30)):
        e = QPainterPath()
        e.addEllipse(QPointF(x + dx * s, y + dy * s), r * s, r * s * 0.8)
        path = path.united(e)
    p.setPen(_pen(3))
    p.setBrush(QColor(c))
    p.drawPath(path)


def _star(p, x, y, r, c="#ffe58a", lw=2.5):
    pts = []
    for i in range(10):
        a = math.radians(-90 + i * 36)
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((x + math.cos(a) * rr, y + math.sin(a) * rr))
    _poly(p, pts, c, lw=lw)


# ---------------------------------------------------------------- 1. 客廳
def living(p):
    fy = 560
    _wall(p, "#f6e6cf", "#f1dcc0", fy)
    _window(p, 470, 120, 340, 250, "#9fd3f2", "#dff2fb", curtain="#e8a0a0",
            scene=lambda p, x, y, w, h: (_cloud(p, x + 60, y + 70, 0.9), _cloud(p, x + 210, y + 140, 0.7)))
    _frame(p, 140, 150, 170, 130, "#bfe0d6",
           art=lambda p, x, y, w, h: (_poly(p, [(x, y + h), (x + 50, y + 40), (x + 90, y + h)], "#7fb069", 3),
                                      _poly(p, [(x + 60, y + h), (x + 110, y + 30), (x + w, y + h)], "#5e9c57", 3),
                                      _sun(p, x + w - 30, y + 30, 16)))
    _frame(p, 960, 170, 130, 160, "#f7d6e0",
           art=lambda p, x, y, w, h: (_ell(p, x + w / 2, y + h * 0.62, 34, 30, "#f0a86b", 3),
                                      _poly(p, [(x + w / 2 - 30, y + h * 0.45), (x + w / 2 - 20, y + h * 0.22), (x + w / 2 - 5, y + h * 0.4)], "#f0a86b", 3),
                                      _poly(p, [(x + w / 2 + 30, y + h * 0.45), (x + w / 2 + 20, y + h * 0.22), (x + w / 2 + 5, y + h * 0.4)], "#f0a86b", 3)))
    _baseboard(p, fy)
    _wood_floor(p, fy)
    # 沙發
    _rect(p, 860, 400, 360, 110, "#8fb6c9", r=26)
    _rect(p, 830, 450, 70, 110, "#7aa3b8", r=22)
    _rect(p, 1180, 450, 70, 110, "#7aa3b8", r=22)
    _rect(p, 890, 470, 300, 70, "#a6c8d8", r=16)
    _line(p, 1040, 472, 1040, 538, 3)
    _rect(p, 905, 410, 80, 60, "#f2c26b", r=18, lw=3)
    _rect(p, 870, 552, 18, 14, "#6e4a33", lw=3)
    _rect(p, 1192, 552, 18, 14, "#6e4a33", lw=3)
    _plant(p, 90, fy + 4, 1.2)
    _rug(p, 560, 640, 330, 50, "#e7b6a1", "#f4d9c7")
    # 立燈
    _line(p, 380, 250, 380, fy, 6)
    _rect(p, 350, fy - 8, 60, 12, "#6e4a33", r=5, lw=3)
    _poly(p, [(340, 250), (420, 250), (400, 190), (360, 190)], "#ffe1a1")


# ---------------------------------------------------------------- 2. 臥室
def bedroom(p):
    fy = 560
    _wall(p, "#e6dcf4", None, fy)
    for i in range(0, 1280, 64):                 # 小點點壁紙
        for j in range(30, fy - 30, 64):
            _ell(p, i + (32 if (j // 64) % 2 else 0), j, 5, 5, "#d4c4ec", lw=0)
    _window(p, 120, 110, 260, 230, "#2c3e70", "#5a6fa8", curtain="#b9a6e0",
            scene=lambda p, x, y, w, h: (_ell(p, x + w - 70, y + 60, 30, 30, "#fff2b3", 3),
                                         _star(p, x + 50, y + 50, 10), _star(p, x + 110, y + 150, 8), _star(p, x + 180, y + 80, 7)))
    _baseboard(p, fy, "#f6f1fb")
    _wood_floor(p, fy, "#cfa37f", "#b98a65")
    # 床
    _rect(p, 640, 300, 30, 270, "#a9734a", r=8)
    _rect(p, 1190, 400, 30, 170, "#a9734a", r=8)
    _rect(p, 660, 430, 545, 90, "#fbf6ee", r=14)
    _rect(p, 700, 420, 505, 110, "#f4b7c9", r=18)
    for k in range(4):
        _line(p, 760 + k * 120, 424, 740 + k * 120, 526, 3, QColor("#e199b0"))
    _rect(p, 680, 380, 130, 56, "#ffffff", r=24)
    _rect(p, 650, 540, 560, 14, "#8f5d3c", r=6, lw=3)
    # 床頭櫃＋檯燈
    _rect(p, 470, 440, 130, 120, "#c98f55", r=8)
    _line(p, 470, 498, 600, 498, 3)
    _ell(p, 535, 470, 7, 7, "#f2c26b", 2.5)
    _ell(p, 535, 528, 7, 7, "#f2c26b", 2.5)
    _rect(p, 515, 420, 40, 20, "#8fb6c9", r=6, lw=3)
    _poly(p, [(495, 420), (575, 420), (560, 360), (510, 360)], "#ffe1a1")
    _rug(p, 380, 640, 260, 46, "#c9b6e6", "#e6dcf4")
    _shelf(p, 860, 220, 260, [("book", 24, 70, "#e8a0a0"), ("book", 20, 60, "#8fb6c9"), ("book", 26, 76, "#f2c26b"),
                               ("jar", 46, 54, "#f4d9c7"), ("pot", 70, 0, None)])


# ---------------------------------------------------------------- 3. 廚房
def kitchen(p):
    fy = 580
    _wall(p, "#fdf3e3", None, fy)
    for x in range(0, 1290, 60):                 # 磁磚
        for y in range(300, 430, 60):
            _rect(p, x, y, 60, 60, "#d9eef0", lw=2, line=QColor("#b7d6da"))
    _window(p, 520, 70, 240, 180, "#bfe6ff", "#eaf8ff", curtain="#ffd08a",
            scene=lambda p, x, y, w, h: _sun(p, x + 170, y + 50, 26))
    # 上櫃
    for x in (100, 260, 860, 1020):
        _rect(p, x, 70, 150, 180, "#9fd1b8", r=8)
        _ell(p, x + 130, 160, 6, 6, "#f2c26b", 2.5)
    # 流理台
    _rect(p, -10, 430, 1300, 34, "#e9e2d6", r=6)
    for x in range(30, 1280, 210):
        _rect(p, x, 464, 190, 110, "#7fc0a3", r=8)
        _line(p, x + 70, 500, x + 120, 500, 6)
    # 爐子、鍋子
    _rect(p, 860, 404, 180, 26, "#555", r=6, lw=3)
    _rect(p, 890, 350, 110, 56, "#e86b5a", r=14)
    _line(p, 1000, 368, 1050, 360, 7)
    _rect(p, 930, 340, 30, 12, "#c94d3f", r=5, lw=3)
    # 砧板、水果
    _rect(p, 240, 410, 170, 22, "#d9a46b", r=8, lw=3)
    _ell(p, 280, 398, 18, 16, "#f2c26b", 3)
    _ell(p, 320, 400, 16, 14, "#e86b5a", 3)
    _shelf(p, 560, 300, 200, [("jar", 44, 56, "#f4d9c7"), ("jar", 44, 46, "#d6efe1"), ("jar", 44, 60, "#fff0b8")])
    # 地板：格子
    _rect(p, -10, fy, 1300, 150, "#f2e6d4", lw=0)
    for x in range(0, 1290, 80):
        for y in range(fy, 730, 80):
            if (x // 80 + (y - fy) // 80) % 2 == 0:
                _rect(p, x, y, 80, 80, "#e3d2ba", lw=0)
    _line(p, -10, fy, 1290, fy, LW)


# ---------------------------------------------------------------- 4. 陽台花園
def garden(p):
    fy = 570
    g = QLinearGradient(0, 0, 0, fy)
    g.setColorAt(0, QColor("#8fd0f5"))
    g.setColorAt(1, QColor("#e7f7ff"))
    p.fillRect(QRectF(0, 0, W, fy), g)
    _sun(p, 1110, 110, 52)
    _cloud(p, 200, 110, 1.2)
    _cloud(p, 650, 70, 0.9)
    _poly(p, [(-10, 430), (200, 340), (430, 420), (650, 330), (900, 410), (1120, 340), (1290, 400), (1290, fy), (-10, fy)], "#a8d49a", 3)
    for x in (90, 380, 1010, 1220):              # 樹
        _rect(p, x - 10, 380, 20, 90, "#9b6b45", lw=3)
        _ell(p, x, 360, 52, 46, "#6fae5d", 3)
    # 欄杆
    _rect(p, -10, 450, 1300, 16, "#fbf6ee", r=4, lw=3)
    for x in range(10, 1290, 46):
        _rect(p, x, 466, 12, 100, "#fbf6ee", lw=3)
    # 地板：磚
    _rect(p, -10, fy, 1300, 160, "#d98e6a", lw=0)
    for i, y in enumerate(range(fy, 740, 36)):
        _line(p, -10, y, 1290, y, 2.5, QColor("#b8704f"))
        for x in range((i % 2) * 60, 1290, 120):
            _line(p, x, y, x, y + 36, 2.5, QColor("#b8704f"))
    _line(p, -10, fy, 1290, fy, LW)
    for x, c in ((150, "#e58f6b"), (300, "#8fb6c9"), (1150, "#f2c26b")):
        _plant(p, x, fy + 8, 1.0, c)
    for x in (480, 520, 560):                    # 花
        _line(p, x, fy - 40, x, fy, 4, QColor("#4f8a45"))
        for k in range(5):
            a = k * 1.2566
            _ell(p, x + math.cos(a) * 10, fy - 46 + math.sin(a) * 10, 8, 8, "#f4a6c0", 2.5)
        _ell(p, x, fy - 46, 6, 6, "#ffd66b", 2.5)


# ---------------------------------------------------------------- 5. 海邊
def beach(p):
    fy = 580
    g = QLinearGradient(0, 0, 0, 380)
    g.setColorAt(0, QColor("#7cc8f0"))
    g.setColorAt(1, QColor("#d9f2fc"))
    p.fillRect(QRectF(0, 0, W, 380), g)
    _sun(p, 220, 120, 60, "#ffd66b")
    _cloud(p, 760, 90, 1.1)
    _cloud(p, 1040, 150, 0.8)
    _rect(p, -10, 370, 1300, 140, "#4fb3d9", lw=0)
    for y, c in ((400, "#7cc8e8"), (440, "#8fd3ec"), (480, "#a6def0")):
        q = QPainterPath()
        q.moveTo(-10, y)
        for x in range(0, 1300, 80):
            q.quadTo(x + 20, y - 10, x + 40, y)
            q.quadTo(x + 60, y + 10, x + 80, y)
        p.setPen(_pen(3, "#ffffff"))
        p.setBrush(Qt.NoBrush)
        p.drawPath(q)
    _line(p, -10, 370, 1290, 370, 3)
    q = QPainterPath()                            # 沙灘（有浪花的邊）
    q.moveTo(-10, 520)
    for x in range(0, 1300, 100):
        q.quadTo(x + 50, 495, x + 100, 520)
    q.lineTo(1290, 730)
    q.lineTo(-10, 730)
    q.closeSubpath()
    p.setPen(_pen())
    p.setBrush(QColor("#f6deaa"))
    p.drawPath(q)
    for x, y in ((120, 640), (400, 690), (760, 650), (1100, 700), (980, 620)):
        _ell(p, x, y, 4, 3, "#e3c487", lw=0)
    # 洋傘
    _line(p, 1000, 330, 960, fy + 10, 7)
    _poly(p, [(860, 360), (1140, 300), (1010, 260)], "#e86b5a")
    _poly(p, [(940, 343), (1060, 317), (1010, 262)], "#fbf6ee", 3)
    # 海星、貝殼、水桶
    _star(p, 200, 640, 22, "#f29b7a", 3)
    _ell(p, 640, 670, 20, 14, "#f8c9d4", 3)
    _poly(p, [(330, fy - 30), (380, fy - 30), (372, fy + 10), (338, fy + 10)], "#6fb2e0", 3)
    _line(p, 330, fy - 30, 355, fy - 60, 3)
    _line(p, 380, fy - 30, 355, fy - 60, 3)


# ---------------------------------------------------------------- 6. 雪地
def snow(p):
    fy = 590
    g = QLinearGradient(0, 0, 0, fy)
    g.setColorAt(0, QColor("#b4c8ea"))
    g.setColorAt(1, QColor("#eef3fb"))
    p.fillRect(QRectF(0, 0, W, fy), g)
    _poly(p, [(-10, 460), (180, 300), (360, 450), (560, 260), (800, 450), (1000, 300), (1290, 470), (1290, fy), (-10, fy)], "#d6e2f3", 3)
    for (x, y, h) in ((180, 300, 0), (560, 260, 0), (1000, 300, 0)):
        _poly(p, [(x - 50, y + 42), (x, y), (x + 50, y + 42), (x + 25, y + 32), (x, y + 46), (x - 25, y + 32)], "#ffffff", 3)
    for x, s in ((120, 1.0), (300, 0.8), (1100, 1.1), (1220, 0.75)):   # 松樹
        for k in range(3):
            yy = 470 - k * 50 * s
            _poly(p, [(x - (70 - k * 16) * s, yy + 20), (x, yy - 60 * s), (x + (70 - k * 16) * s, yy + 20)], "#4f8a6e", 3)
            _poly(p, [(x - (40 - k * 10) * s, yy - 20 * s), (x, yy - 60 * s), (x + (40 - k * 10) * s, yy - 20 * s)], "#ffffff", 2.5)
        _rect(p, x - 10 * s, 490, 20 * s, 40, "#8a6044", lw=3)
    q = QPainterPath()
    q.moveTo(-10, fy - 10)
    for x in range(0, 1300, 160):
        q.quadTo(x + 80, fy - 30, x + 160, fy - 10)
    q.lineTo(1290, 730)
    q.lineTo(-10, 730)
    q.closeSubpath()
    p.setPen(_pen())
    p.setBrush(QColor("#ffffff"))
    p.drawPath(q)
    # 雪人
    _ell(p, 860, fy - 40, 56, 50, "#ffffff")
    _ell(p, 860, fy - 120, 40, 38, "#ffffff")
    _ell(p, 848, fy - 128, 4, 4, INK, 0)
    _ell(p, 872, fy - 128, 4, 4, INK, 0)
    _poly(p, [(860, fy - 118), (890, fy - 112), (860, fy - 108)], "#f29b4a", 2.5)
    _rect(p, 820, fy - 96, 80, 14, "#e86b5a", r=6, lw=3)
    _rect(p, 836, fy - 186, 48, 36, "#3a2e2b", lw=0)
    _rect(p, 822, fy - 156, 76, 10, "#3a2e2b", lw=0)
    rnd = random.Random(4)
    for _ in range(70):
        _ell(p, rnd.uniform(0, W), rnd.uniform(0, fy - 40), rnd.uniform(3, 6), rnd.uniform(3, 6), "#ffffff", 0)


# ---------------------------------------------------------------- 7. 夜晚城市（窗景）
def city(p):
    fy = 560
    _wall(p, "#3e4466", None, fy)
    def view(p, x, y, w, h):
        rnd = random.Random(7)
        bx = x - 20
        while bx < x + w:
            bw, bh = rnd.uniform(60, 120), rnd.uniform(120, h * 0.85)
            _rect(p, bx, y + h - bh, bw, bh + 10, rnd.choice(["#2b3150", "#343b60", "#262b45"]), lw=3)
            for wx in range(int(bx + 12), int(bx + bw - 12), 22):
                for wy in range(int(y + h - bh + 16), int(y + h - 10), 26):
                    if rnd.random() < 0.55:
                        _rect(p, wx, wy, 10, 12, "#ffd98a", lw=0)
            bx += bw + 6
        _ell(p, x + w - 90, y + 70, 34, 34, "#fff2b3", 3)
        for sx, sy in ((x + 60, y + 50), (x + 200, y + 90), (x + 380, y + 40), (x + 520, y + 110)):
            _star(p, sx, sy, 7)
    _window(p, 210, 70, 860, 400, "#141a36", "#3a3f7a", frame="#5a5f86", scene=view)
    _baseboard(p, fy, "#2f3452")
    _wood_floor(p, fy, "#6b5a7a", "#57486a")
    _rug(p, 640, 650, 360, 50, "#7f6aa8", "#a796c9")
    # 小檯燈＋邊桌
    _rect(p, 1110, 470, 120, 16, "#a9734a", r=5, lw=3)
    _line(p, 1130, 486, 1130, fy, 5)
    _line(p, 1210, 486, 1210, fy, 5)
    _rect(p, 1155, 450, 30, 20, "#8fb6c9", r=6, lw=3)
    _poly(p, [(1135, 450), (1205, 450), (1192, 395), (1148, 395)], "#ffe1a1")
    p.setPen(Qt.NoPen)
    gl = QRadialGradient(QPointF(1170, 430), 160)
    gl.setColorAt(0, QColor(255, 225, 160, 90))
    gl.setColorAt(1, QColor(255, 225, 160, 0))
    p.setBrush(gl)
    p.drawEllipse(QPointF(1170, 430), 160, 160)


# ---------------------------------------------------------------- 8. 咖啡廳
def cafe(p):
    fy = 570
    _wall(p, "#e9d3b5", None, fy)
    _rect(p, -10, 330, 1300, fy - 330, "#a97850", lw=0)          # 木頭腰牆
    for x in range(0, 1290, 50):
        _line(p, x, 330, x, fy, 2.5, QColor("#8f6240"))
    _line(p, -10, 330, 1290, 330, LW)
    # 黑板菜單
    _rect(p, 120, 80, 330, 210, "#3c4a42", r=6)
    _rect(p, 108, 68, 354, 234, None or "#3c4a42", r=8, lw=0)
    _rect(p, 120, 80, 330, 210, "#3c4a42", r=6)
    p.setPen(_pen(14, "#a97850"))
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(QRectF(120, 80, 330, 210), 6, 6)
    for k, wdt in enumerate((200, 150, 180, 120)):
        _line(p, 160, 130 + k * 40, 160 + wdt, 130 + k * 40, 5, QColor("#f2efe6"))
        _ell(p, 410, 130 + k * 40, 6, 6, "#f2c26b", 0)
    # 吊燈
    for x in (640, 860, 1080):
        _line(p, x, -10, x, 90, 3)
        _poly(p, [(x - 40, 130), (x + 40, 130), (x + 18, 90), (x - 18, 90)], "#2f6b5e")
        _ell(p, x, 134, 12, 8, "#ffe1a1", 2.5)
    # 吧台
    _rect(p, 560, 370, 680, 40, "#7a5238", r=6)
    _rect(p, 580, 410, 640, 160, "#9a6a47", r=4)
    for x in range(600, 1220, 90):
        _rect(p, x, 430, 70, 120, "#8a5d3e", r=6, lw=3)
    # 咖啡機、杯子、蛋糕
    _rect(p, 640, 280, 110, 92, "#c9ced6", r=10)
    _rect(p, 668, 330, 54, 36, "#7a8591", r=4, lw=3)
    for x in (820, 870):
        _rect(p, x, 340, 34, 32, "#fbf6ee", r=6, lw=3)
        _ell(p, x + 40, 356, 9, 9, "#fbf6ee", 3)
    _ell(p, 1030, 362, 60, 12, "#fbf6ee", 3)
    _poly(p, [(990, 360), (1070, 360), (1060, 320), (1000, 320)], "#f4b7c9", 3)
    _rect(p, 1000, 316, 60, 10, "#fff3e6", r=4, lw=2.5)
    _ell(p, 1030, 306, 9, 9, "#e86b5a", 2.5)
    _plant(p, 80, fy + 6, 1.15, "#2f6b5e")
    # 地板：深木
    _wood_floor(p, fy, "#7a5238", "#6a4630")


# ---------------------------------------------------------------- 9. 書房
def study(p):
    fy = 570
    _wall(p, "#dfe9df", "#d4e2d4", fy)
    for bx in (60, 1000):                         # 書櫃
        _rect(p, bx, 70, 230, fy - 70, "#9a6a47", r=6)
        for k in range(4):
            sy = 90 + k * 115
            _rect(p, bx + 14, sy, 202, 100, "#7a5238", lw=3)
            rnd = random.Random(bx + k)
            cx = bx + 20
            while cx < bx + 196:
                w_, h_ = rnd.uniform(14, 26), rnd.uniform(62, 92)
                if cx + w_ > bx + 210:
                    break
                _rect(p, cx, sy + 100 - h_, w_, h_, rnd.choice(["#e8a0a0", "#8fb6c9", "#f2c26b", "#9fd1b8", "#c9b6e6", "#e9e2d6"]), r=2, lw=2.5)
                cx += w_ + 2
    _window(p, 470, 100, 340, 240, "#ffd3a6", "#ffeeda", curtain="#9fc49a",
            scene=lambda p, x, y, w, h: (_sun(p, x + w / 2, y + h - 20, 44, "#ffb36b"), _cloud(p, x + 30, y + 60, 0.7)))
    _baseboard(p, fy, "#f4f7f1")
    _wood_floor(p, fy, "#c9a27a", "#b08860")
    # 書桌
    _rect(p, 440, 420, 400, 26, "#a9734a", r=6)
    _rect(p, 460, 446, 22, 124, "#8f5d3c", lw=3)
    _rect(p, 798, 446, 22, 124, "#8f5d3c", lw=3)
    _rect(p, 650, 446, 150, 70, "#9a6a47", r=4, lw=3)
    _rect(p, 690, 340, 120, 80, "#555b66", r=8)          # 筆電
    _rect(p, 700, 350, 100, 60, "#9fd3f2", r=4, lw=2.5)
    _rect(p, 500, 392, 90, 28, "#f2c26b", r=3, lw=3)      # 書堆
    _rect(p, 508, 370, 76, 22, "#e8a0a0", r=3, lw=3)
    _rect(p, 620, 396, 30, 24, "#fbf6ee", r=5, lw=3)      # 杯子
    _rug(p, 640, 650, 300, 46, "#a8c79c", "#cfe0c6")


# ---------------------------------------------------------------- 10. 聖誕節
def xmas(p):
    fy = 560
    _wall(p, "#f3dcc9", None, fy)
    for x in range(-40, 1300, 120):               # 菱格壁紙
        for y in range(-40, fy, 120):
            _poly(p, [(x + 60, y), (x + 120, y + 60), (x + 60, y + 120), (x, y + 60)], None, 2, QColor("#e9c9b0"))
    _window(p, 520, 90, 260, 220, "#2c3e70", "#5a6fa8", frame="#fbf6ee",
            scene=lambda p, x, y, w, h: [_ell(p, x + 20 + (i * 47) % w, y + 20 + (i * 71) % h, 5, 5, "#ffffff", 0) for i in range(24)])
    # 彩帶燈
    q = QPainterPath()
    q.moveTo(-10, 40)
    for x in range(0, 1300, 160):
        q.quadTo(x + 80, 90, x + 160, 40)
    p.setPen(_pen(3))
    p.setBrush(Qt.NoBrush)
    p.drawPath(q)
    cols = ["#e86b5a", "#f2c26b", "#7fb069", "#6fb2e0"]
    for i, x in enumerate(range(40, 1280, 80)):
        k = (x % 160) / 160
        y = 40 + 50 * 4 * k * (1 - k) * 0.5 + 8
        _ell(p, x, y + 10, 8, 11, cols[i % 4], 2.5)
    _baseboard(p, fy, "#fbf6ee")
    _wood_floor(p, fy, "#c98f55", "#b47b45")
    # 壁爐
    _rect(p, 110, 300, 300, 260, "#c9604a", r=6)
    for y in range(320, 560, 32):
        _line(p, 110, y, 410, y, 2, QColor("#a84c3a"))
    _rect(p, 90, 280, 340, 30, "#fbf6ee", r=6)
    _rect(p, 170, 380, 180, 180, "#3a2e2b", r=60)
    _poly(p, [(220, 560), (240, 470), (260, 520), (280, 450), (300, 520), (320, 480), (330, 560)], "#f29b4a", 3)
    _poly(p, [(245, 560), (262, 510), (280, 490), (298, 520), (310, 560)], "#ffd66b", 2.5)
    for x, c in ((140, "#e86b5a"), (230, "#7fb069"), (320, "#6fb2e0")):   # 襪子
        _line(p, x + 15, 310, x + 15, 330, 2.5)
        _poly(p, [(x, 330), (x + 30, 330), (x + 30, 380), (x + 50, 392), (x + 44, 410), (x + 6, 404), (x, 380)], c, 3)
        _rect(p, x - 2, 326, 34, 14, "#ffffff", r=4, lw=2.5)
    # 聖誕樹
    tx = 1020
    for k in range(4):
        yy = 520 - k * 85
        wdt = 190 - k * 38
        _poly(p, [(tx - wdt, yy), (tx, yy - 140), (tx + wdt, yy)], "#3f8a5a")
    _rect(p, tx - 24, 520, 48, 40, "#8a6044", lw=3)
    rnd = random.Random(3)
    for _ in range(18):
        yy = rnd.uniform(220, 510)
        half = (yy - 170) * 0.55
        _ell(p, tx + rnd.uniform(-half, half) * 0.8, yy, 9, 9, rnd.choice(cols), 2.5)
    _star(p, tx, 176, 30, "#ffd66b", 3)
    for x, c, w_, h_ in ((900, "#e86b5a", 70, 54), (980, "#6fb2e0", 60, 44), (1110, "#f2c26b", 76, 60)):   # 禮物
        _rect(p, x, fy - h_, w_, h_, c, r=4)
        _line(p, x + w_ / 2, fy - h_, x + w_ / 2, fy, 6, QColor("#ffffff"))
        _line(p, x + w_ / 2, fy - h_, x + w_ / 2, fy, 2, INK)
        _ell(p, x + w_ / 2 - 10, fy - h_ - 6, 10, 7, "#ffffff", 2.5)
        _ell(p, x + w_ / 2 + 10, fy - h_ - 6, 10, 7, "#ffffff", 2.5)
    _rug(p, 640, 650, 280, 44, "#c9604a", "#e9a08e")


SCENES = [
    ("living", "🛋️ 客廳", living, 560),
    ("bedroom", "🛏️ 臥室", bedroom, 560),
    ("kitchen", "🍳 廚房", kitchen, 580),
    ("garden", "🌷 陽台花園", garden, 570),
    ("beach", "🏖️ 海邊", beach, 580),
    ("snow", "⛄ 雪地", snow, 590),
    ("city", "🌃 夜晚城市", city, 560),
    ("cafe", "☕ 咖啡廳", cafe, 570),
    ("study", "📚 書房", study, 570),
    ("xmas", "🎄 聖誕節", xmas, 560),
]


# 布景裡貓咪跳得上去的地方（1280×720 布景的座標）：(左, 右, 上緣的高度, 名字)。都在最後面那一排（靠牆）
PLATS = {
    "living": [(446, 834, 374, "窗台"), (880, 1200, 400, "沙發椅背"), (895, 1185, 470, "沙發座墊"),
               (834, 896, 450, "沙發扶手"), (1184, 1246, 450, "沙發扶手")],
    "bedroom": [(96, 404, 344, "窗台"), (705, 1200, 420, "床"), (472, 598, 440, "床頭櫃"), (860, 1120, 220, "牆上的層架")],
    "kitchen": [(-10, 1290, 430, "流理台"), (496, 784, 254, "窗台"), (560, 760, 300, "層架"),
                (100, 250, 70, "吊櫃"), (260, 410, 70, "吊櫃"), (860, 1010, 70, "吊櫃"), (1020, 1170, 70, "吊櫃")],
    "garden": [(-10, 1290, 450, "欄杆")],
    "beach": [],
    "snow": [],
    "city": [(186, 1094, 474, "窗台"), (1110, 1230, 470, "邊桌")],
    "cafe": [(560, 1240, 370, "吧台")],
    "study": [(440, 840, 420, "書桌"), (446, 834, 344, "窗台"), (60, 290, 70, "書櫃頂"), (1000, 1230, 70, "書櫃頂"),
              (74, 276, 420, "書櫃"), (1014, 1216, 420, "書櫃"), (74, 276, 305, "書櫃"), (1014, 1216, 305, "書櫃")],
    "xmas": [(90, 430, 280, "壁爐檯"), (496, 804, 314, "窗台")],
}


def floor_of(key):
    for k, _n, _f, fy in SCENES:
        if k == key:
            return fy / H
    return 560 / H


def scene_map(w, h):
    """布景座標 → 舞台座標：(縮放, 左邊位移, 上面位移)（跟 paint_scene 一樣的放法）"""
    s = max(w / W, h / H)
    return s, (w - W * s) / 2, h - H * s


def paint_scene(p: QPainter, key, w, h):
    """把布景畫滿 w×h（等比例放大，多出來的地方從上面、左右裁掉，地板對齊）"""
    fn = next((f for k, _n, f, _fy in SCENES if k == key), living)
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    s = max(w / W, h / H)
    p.translate((w - W * s) / 2, h - H * s)
    p.scale(s, s)
    fn(p)
    p.restore()
