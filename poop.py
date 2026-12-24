"""
poop.py — 貓咪的便便和鏟屎

便便：一個小小的透明視窗，畫成有表情的霜淇淋造型（可愛、不噁心）。
鏟屎模式：在每個螢幕蓋一層幾乎透明的視窗，滑鼠游標變成貓砂鏟；
點到便便就鏟起來，右鍵或 Esc 取消。
"""
import math
import random
import time

from PySide6.QtCore import Qt, QPointF, QRectF, QPoint, QTimer
from PySide6.QtGui import (QPainter, QPainterPath, QColor, QPen, QPixmap, QCursor, QGuiApplication,
                           QLinearGradient, QFont)
from PySide6.QtWidgets import QWidget

POOP_W, POOP_H, POOP_GROUND = 40, 38, 35       # 畫布單位
POOP_SCALE = 0.9
MAX_POOPS = 8


def _pen(color, w):
    pen = QPen(QColor(color), w)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def _tier(cx, y_bot, w, h):
    """霜淇淋的一層：圓滾滾的扁橢圓"""
    path = QPainterPath()
    path.addRoundedRect(QRectF(cx - w / 2, y_bot - h, w, h), h / 2, h / 2)
    return path


def paint_poop(p: QPainter, scale, t=0.0, blink=False, squish=0.0, happy=False, shine=0.0):
    """畫一坨可愛的便便，(0,0) 是畫布左上角，地面在 POOP_GROUND"""
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.scale(scale, scale)
    G = POOP_GROUND
    cx = POOP_W / 2
    # 影子
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 0, 0, 34))
    p.drawEllipse(QPointF(cx, G + 1.2), 15, 2.6)
    # 會一點點彈跳（squish = 壓扁程度）
    p.translate(cx, G)
    p.scale(1 + 0.08 * squish, 1 - 0.08 * squish)
    p.translate(-cx, -G)
    line = QColor("#6e4630")
    tiers = [(G, 30, 11), (G - 8.5, 23, 10), (G - 16, 15, 8.5)]
    for k, (yb, w, h) in enumerate(tiers):
        path = _tier(cx + (0.8 if k == 1 else 0), yb, w, h)
        g = QLinearGradient(0, yb - h, 0, yb)
        g.setColorAt(0, QColor("#d39a6a"))
        g.setColorAt(1, QColor("#a8714a"))
        p.setBrush(g)
        p.setPen(_pen(line, 1.5))
        p.drawPath(path)
        # 亮亮的反光
        p.setPen(_pen(QColor(255, 236, 214, 170), 1.4))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(cx - w / 2 + 3, yb - h + 1.6, w * 0.45, h * 0.7), 100 * 16, 70 * 16)
    # 頂端捲起來的小尖尖
    tip = QPainterPath()
    tip.moveTo(cx - 4.5, G - 23.5)
    tip.cubicTo(cx - 3, G - 30, cx + 3.5, G - 31.5, cx + 2.5, G - 27.5)
    tip.cubicTo(cx + 1.6, G - 25.5, cx + 4.5, G - 24.5, cx + 4.2, G - 23.6)
    tip.closeSubpath()
    p.setBrush(QColor("#d39a6a"))
    p.setPen(_pen(line, 1.4))
    p.drawPath(tip)
    # 臉（畫在最下面那層）
    fy = G - 6.2
    p.setPen(_pen(QColor("#3a2418"), 1.3))
    p.setBrush(QColor("#3a2418"))
    if blink or happy:
        for dx in (-5.2, 5.2):
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(cx + dx - 2, fy - 2.2, 4, 3.2), 0, 180 * 16)
    else:
        for dx in (-5.2, 5.2):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#3a2418"))
            p.drawEllipse(QPointF(cx + dx, fy - 0.6), 1.6, 1.9)
            p.setBrush(QColor(255, 255, 255, 230))
            p.drawEllipse(QPointF(cx + dx + 0.5, fy - 1.3), 0.6, 0.6)
    # 腮紅
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 140, 160, 150))
    p.drawEllipse(QPointF(cx - 8.8, fy + 1.6), 2.4, 1.4)
    p.drawEllipse(QPointF(cx + 8.8, fy + 1.6), 2.4, 1.4)
    # ω 嘴巴
    p.setPen(_pen(QColor("#3a2418"), 1.0))
    p.setBrush(Qt.NoBrush)
    m = QPainterPath()
    m.moveTo(cx - 2.4, fy + 1.2)
    m.quadTo(cx - 1.2, fy + 2.8, cx, fy + 1.4)
    m.quadTo(cx + 1.2, fy + 2.8, cx + 2.4, fy + 1.2)
    p.drawPath(m)
    # 小閃光
    if shine > 0:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 250, 200, int(230 * shine)))
        for sx, sy, r in ((cx + 13, G - 26, 2.6), (cx - 14, G - 18, 1.8)):
            star = QPainterPath()
            star.moveTo(sx, sy - r * 1.8)
            star.quadTo(sx, sy, sx + r * 1.8, sy)
            star.quadTo(sx, sy, sx, sy + r * 1.8)
            star.quadTo(sx, sy, sx - r * 1.8, sy)
            star.quadTo(sx, sy, sx, sy - r * 1.8)
            p.drawPath(star)
    p.restore()


def scoop_pixmap(size=44, with_poop=False):
    """貓砂鏟：粉紅色、鏟面有一排小洞，握把上有一顆貓掌"""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 44, size / 44)
    line = QColor("#8c3d55")
    # 握把（往右上）
    p.setPen(_pen(line, 7))
    p.drawLine(QPointF(19, 22), QPointF(38, 5))
    p.setPen(_pen(QColor("#ffb3c6"), 4.4))
    p.drawLine(QPointF(19, 22), QPointF(38, 5))
    # 握把上的貓掌
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#ffffff"))
    p.drawEllipse(QPointF(33.5, 9.8), 1.5, 1.3)
    # 鏟面（左下）
    head = QPainterPath()
    head.moveTo(3, 24)
    head.lineTo(20, 19)
    head.quadTo(25, 29, 20, 38)
    head.lineTo(6, 41)
    head.quadTo(0, 33, 3, 24)
    head.closeSubpath()
    p.setBrush(QColor("#ff8fab"))
    p.setPen(_pen(line, 1.8))
    p.drawPath(head)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 120))
    p.drawEllipse(QPointF(8, 27), 2.2, 1.3)
    p.setBrush(QColor("#c9546f"))
    for k in range(3):                       # 篩沙的小洞
        for j in range(2):
            p.drawRoundedRect(QRectF(7 + k * 4.4, 30 + j * 4, 2.2, 2.6), 1, 1)
    if with_poop:
        p.save()
        p.translate(4, 15)
        paint_poop(p, 0.35, happy=True)
        p.restore()
    p.end()
    return pm


def scoop_cursor():
    return QCursor(scoop_pixmap(44), 9, 32)       # 熱點在鏟面中間


class PoopWindow(QWidget):
    def __init__(self, app, x, size=1.0):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.NoDropShadowWindowHint)
        self.app = app
        self.room = getattr(app, "_cur_room", None)     # None＝桌面；錄影室＝在錄影室裡
        self.depth = getattr(app, "_cur_depth", 0.0) if self.room is not None else 0.0   # 錄影室裡放在地板的哪一排
        self.size = max(0.5, min(2.2, float(size or 1.0)))
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(int(POOP_W * self.sc) + 2, int(POOP_H * self.sc) + 2)
        self.fx = float(x) - self.width() / 2
        self.fy = 0.0
        self.t0 = time.monotonic()
        self.born = self.t0
        self.blink_at = self.t0 + random.uniform(1, 4)
        self.wobble = 0.0
        self.scooped_at = None
        self.fy = self.ground_y()
        self.move(int(self.fx), int(self.fy))

    @property
    def sc(self):
        return POOP_SCALE * 0.95 * self.size

    def center(self):
        return QPoint(int(self.fx + self.width() / 2), int(self.fy + self.height() * 0.55))

    def screen_geo(self):
        if getattr(self, "room", None) is not None:
            return self.room.stage_geo(self.depth)
        c = QPoint(int(self.fx + self.width() / 2), int(self.fy + POOP_GROUND * self.sc) - 5)
        scr = QGuiApplication.screenAt(c) or QGuiApplication.primaryScreen()
        return scr.availableGeometry()

    def ground_y(self):
        return self.screen_geo().bottom() + 1 - POOP_GROUND * self.sc

    def hit(self, g, margin=12):
        r = self.geometry().adjusted(-margin, -margin, margin, margin)
        return r.contains(g)

    def to_dict(self):
        return {"x": int(self.fx + self.width() / 2), "size": self.size}

    def scoop(self):
        """被鏟起來：往上飛、變小、閃一下，然後消失"""
        self.scooped_at = time.monotonic()

    def tick(self, dt):
        now = time.monotonic()
        if self.scooped_at is None:
            g = self.ground_y()
            if abs(g - self.fy) > 0.5:
                self.fy = g
                self.move(int(self.fx), int(self.fy))
        if now > self.blink_at + 0.15:
            self.blink_at = now + random.uniform(2.5, 6)
        self.wobble = max(0.0, self.wobble - dt * 2)
        self.update()
        return self.scooped_at is not None and now - self.scooped_at > 0.55   # True = 可以收掉了

    def paintEvent(self, _):
        p = QPainter(self)
        now = time.monotonic()
        t = now - self.t0
        pop = min(1.0, (now - self.born) / 0.35)          # 剛出現時 噗 地彈出來
        squish = 0.5 * math.sin(t * 2.2) * 0.3 + self.wobble * math.sin(t * 30)
        if pop < 1:
            squish = math.sin(pop * math.pi) * -1.5
        if self.scooped_at is not None:
            u = min(1.0, (now - self.scooped_at) / 0.55)
            p.setOpacity(1 - u)
            p.translate(self.width() / 2, self.height())
            k = 1 - 0.5 * u
            p.scale(k, k)
            p.translate(-self.width() / 2, -self.height() - 30 * u / max(k, 0.1))
        blink = self.blink_at <= now <= self.blink_at + 0.15
        paint_poop(p, self.sc, t, blink=blink, squish=squish, happy=self.scooped_at is not None,
                   shine=0.5 + 0.5 * math.sin(t * 2.5) if self.scooped_at is None else 1.0)
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.wobble = 1.0                              # 戳一下會 Q 彈
        elif e.button() == Qt.RightButton:
            self.app.show_poop_menu(e.globalPosition().toPoint())


class ScoopOverlay(QWidget):
    """鏟屎模式：蓋住一個螢幕、幾乎透明的視窗，游標是貓砂鏟"""

    def __init__(self, app, screen, cursor=None, held=False):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.NoDropShadowWindowHint)
        self.app = app
        self.held = held                                   # True：拿著貓砂鏟道具（點空的地方＝放下）
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setGeometry(screen.geometry())
        self.setCursor(cursor or scoop_cursor())
        self.setFocusPolicy(Qt.StrongFocus)
        self.miss = None                                   # (位置, 時間)：沒鏟到的提示

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(255, 255, 255, 1))   # alpha 1：看不到，但點得到
        # 上方的提示泡泡
        f = QFont()
        f.setFamilies(["Microsoft JhengHei UI", "Microsoft JhengHei", "Noto Sans CJK TC", "PingFang TC"])
        f.setPixelSize(15)
        f.setBold(True)
        p.setFont(f)
        text = f"🧹 鏟屎時間！點一下便便把它鏟起來～（還有 {self.app.total_poops()} 坨・右鍵或 Esc 取消）"
        if self.held:
            n = self.app.total_poops()
            text = (f"🧹 拿著貓砂鏟：點便便或貓砂盆鏟起來（還有 {n} 坨）・點別的地方就放下" if n
                    else "🧹 拿著貓砂鏟：現在很乾淨 ✨・點一下任何地方就放下")
        w = p.fontMetrics().horizontalAdvance(text) + 36
        r = QRectF((self.width() - w) / 2, 18, w, 36)
        p.setPen(QPen(QColor("#f3a6b8"), 2))
        p.setBrush(QColor(255, 248, 240, 235))
        p.drawRoundedRect(r, 18, 18)
        p.setPen(QColor("#7a3a4a"))
        p.drawText(r, Qt.AlignCenter, text)
        if self.miss and time.monotonic() - self.miss[1] < 0.9:
            pt = self.mapFromGlobal(self.miss[0])
            p.setPen(QColor("#c9546f"))
            p.drawText(QPointF(pt.x() + 14, pt.y() - 18), "沒鏟到～")
        p.end()

    def mousePressEvent(self, e):
        g = e.globalPosition().toPoint()
        if e.button() == Qt.LeftButton:
            if self.held:                                  # 拿著貓砂鏟：鏟到就繼續拿著；點到沒有便便的地方就放下
                if not self.app.try_scoop(g, keep=True):
                    self.app.drop_scoop(g)
                return
            if not self.app.try_scoop(g):
                self.miss = (g, time.monotonic())
                self.update()
                QTimer.singleShot(950, self.update)
        else:
            self.app.end_scoop()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.app.end_scoop()


def poop_pixmap(size=36):
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    sc = size / POOP_W
    p.translate(0, (size - POOP_H * sc) / 2)
    paint_poop(p, sc, shine=1.0)
    p.end()
    return pm
