"""
place.py — 「放東西」模式：滑鼠指標變成食物或玩具，點一下桌面上的位置就放在那裡

跟鏟屎模式一樣，是蓋住每個螢幕、幾乎透明的視窗（alpha 1：看不到，但點得到）。
左鍵放下、右鍵或 Esc 取消。
"""

from PySide6.QtCore import Qt, QRectF, QTimer
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QPixmap, QCursor
from PySide6.QtWidgets import QWidget

from toy_render import TOYS, TOY_SCALE, paint_toy
from food_render import FOODS, paint_food

CURSOR_MAX = 112          # 指標圖最大的邊長（太大的東西會縮小顯示）
CURSOR_MIN = 52           # 太小的東西至少放大到這麼大


def item_spec(what, kind):
    return (FOODS if what == "food" else TOYS)[kind]


def item_cursor(what, kind, size=1.0, color=None):
    """把食物或玩具畫成滑鼠指標；熱點在東西的底部正中間（就是放下去的位置）"""
    sp = item_spec(what, kind)
    sc = TOY_SCALE * size
    big = max(sp["w"] * sc, sp["h"] * sc)
    k = min(1.0, CURSOR_MAX / big)
    if big < CURSOR_MIN:                       # 太小的東西放大一點，比較看得清楚
        k = min(1.8, CURSOR_MIN / big)
    sc *= k
    w, h = sp["w"] * sc, sp["ground"] * sc
    pad = 8
    W, H = int(w + pad * 2 + 1), int(sp["h"] * sc + pad * 2 + 1)
    pm = QPixmap(W, H)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    # 地上的影子，讓人知道會放在哪裡
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(201, 84, 111, 70))
    p.drawEllipse(QRectF(pad + w * 0.08, pad + h - 4, w * 0.84, 8))
    p.setOpacity(0.92)
    p.translate(pad, pad)
    if what == "food":
        paint_food(p, kind, sc, False, {"tray": 2}, 0.0)
    else:
        paint_toy(p, kind, sc, False, {}, 0.0, color=color)
    p.end()
    return QCursor(pm, int(pad + w / 2), int(pad + h))


class PlaceOverlay(QWidget):
    """放東西模式：蓋住一個螢幕，游標是要放的東西"""

    def __init__(self, app, screen, what, kind, cursor):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.NoDropShadowWindowHint)
        self.app = app
        self.what = what
        self.kind = kind
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setGeometry(screen.geometry())
        self.setCursor(cursor)
        self.setFocusPolicy(Qt.StrongFocus)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(255, 255, 255, 1))   # alpha 1：看不到，但點得到
        f = QFont()
        f.setFamilies(["Microsoft JhengHei UI", "Microsoft JhengHei", "Noto Sans CJK TC", "PingFang TC"])
        f.setPixelSize(15)
        f.setBold(True)
        p.setFont(f)
        sp = item_spec(self.what, self.kind)
        icon = "🍽️" if self.what == "food" else "🧸"
        text = f"{icon} 要把「{sp['name']}」放在哪裡呢？點一下就放下去～也可以放在貓跳台、懸空平台上（右鍵或 Esc 取消）"
        w = p.fontMetrics().horizontalAdvance(text) + 36
        r = QRectF((self.width() - w) / 2, 18, w, 36)
        p.setPen(QPen(QColor("#f3a6b8"), 2))
        p.setBrush(QColor(255, 248, 240, 235))
        p.drawRoundedRect(r, 18, 18)
        p.setPen(QColor("#7a3a4a"))
        p.drawText(r, Qt.AlignCenter, text)
        p.end()

    def mousePressEvent(self, e):
        g = e.globalPosition().toPoint()
        if any(d.frameGeometry().contains(g) for d in self.app.pickers()):
            self.app.end_place()                 # 點到開著的玩具箱、食堂：不放了，讓你在視窗裡挑別的
            return
        if e.button() == Qt.LeftButton:
            # 先把蓋著的視窗收掉，再放東西（不然新的視窗會被蓋住）
            QTimer.singleShot(0, lambda: self.app.finish_place(g))
        else:
            self.app.end_place()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.app.end_place()
