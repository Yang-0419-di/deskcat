"""
notice_board.py — 更新公告布告欄

更新完第一次開啟新版時跳出來：木框軟木塞板上用圖釘釘著一張便條紙，列出這次更新了什麼，
你的貓咪坐在布告欄上面。按「知道了♪」、右上角 ×、Esc 關掉；按住可以拖著走。
右鍵貓咪 →「🔄 檢查更新」→「📋 這一版更新了什麼」也可以再打開。

sections = [(版本標籤, [項目, ...]), ...]（新的在前面；跳過好幾版時會有好幾段）
"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen,
                           QRadialGradient, QGuiApplication)
from PySide6.QtWidgets import QWidget

W = 440                 # 布告欄寬
TOP = 96                # 上面留給貓咪坐的空間
FRAME = 16              # 木框寬
PAD = 22                # 便條紙裡的留白
FONT_FAMILY = "Microsoft JhengHei UI"


def _font(px, bold=False):
    f = QFont(FONT_FAMILY)
    f.setPixelSize(px)
    f.setBold(bold)
    return f


def parse_notes(text):
    """RELEASE_NOTES 的文字 → 一行一個項目（去掉開頭的 - * •）"""
    items = []
    for line in (text or "").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        s = s.lstrip("-*•· ").strip()
        if s:
            items.append(s)
    return items


class NoticeBoard(QWidget):
    def __init__(self, sections, title_ver, look=None, from_ver=None):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle("桌面貓咪：更新公告")
        self.sections = [(tag, items or ["（這一版沒有寫更新內容）"]) for tag, items in sections] or \
            [(title_ver, ["（這一版沒有寫更新內容）"])]
        self.title_ver = title_ver
        self.from_ver = from_ver
        self.look = look
        self.drag = None
        self.hover_btn = False
        self.setMouseTracking(True)
        self._layout()
        scr = QGuiApplication.primaryScreen().availableGeometry()
        self.move(scr.center().x() - self.width() // 2, max(scr.top() + 10, scr.center().y() - self.height() // 2))

    # ---------------------------------------------------------------- 排版
    def _layout(self):
        tw = W - 2 * FRAME - 2 * 14 - 2 * PAD - 26          # 項目文字可以用的寬度（扣掉肉球）
        self.f_item = _font(15)
        self.f_ver = _font(15, True)
        fm = QFontMetrics(self.f_item)
        y = 0
        self.rows = []                                         # (種類, 文字, y, 高)
        for i, (tag, items) in enumerate(self.sections):
            if len(self.sections) > 1:
                self.rows.append(("ver", tag, y, 26))
                y += 28
            for it in items:
                h = fm.boundingRect(0, 0, tw, 2000, Qt.TextWordWrap, it).height()
                self.rows.append(("item", it, y, h))
                y += h + 10
            if i < len(self.sections) - 1:
                y += 8
        self.text_w = tw
        self.body_h = y
        paper_h = 92 + self.body_h + 70
        self.paper = QRectF(FRAME + 14, TOP + FRAME + 14, W - 2 * FRAME - 28, paper_h)
        H = TOP + FRAME * 2 + 28 + paper_h + 12
        self.board = QRectF(4, TOP, W - 8, H - TOP - 8)
        self.btn = QRectF(self.paper.center().x() - 64, self.paper.bottom() - 52, 128, 36)
        self.close_r = QRectF(self.board.right() - 34, self.board.top() + 6, 24, 24)
        self.setFixedSize(W, int(H))

    # ---------------------------------------------------------------- 畫
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        b = self.board
        # 影子
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 45))
        p.drawRoundedRect(b.translated(3, 5), 18, 18)
        # 木框
        g = QLinearGradient(b.topLeft(), b.bottomLeft())
        g.setColorAt(0, QColor("#c98f55"))
        g.setColorAt(1, QColor("#a8703c"))
        p.setBrush(g)
        p.setPen(QPen(QColor("#5e3a1b"), 2.2))
        p.drawRoundedRect(b, 18, 18)
        p.setPen(QPen(QColor(255, 230, 190, 90), 1.6))      # 木紋
        for k in range(5):
            y = b.top() + 5 + k * 2.4
            p.drawLine(QPointF(b.left() + 22, y), QPointF(b.right() - 40 - k * 18, y))
        # 軟木塞板
        cork = b.adjusted(FRAME, FRAME, -FRAME, -FRAME)
        p.setBrush(QColor("#d8ad74"))
        p.setPen(QPen(QColor("#7a4f27"), 1.6))
        p.drawRoundedRect(cork, 9, 9)
        p.save()
        path = QPainterPath()
        path.addRoundedRect(cork, 9, 9)
        p.setClipPath(path)
        p.setPen(Qt.NoPen)
        for k in range(260):                                  # 軟木塞的小顆粒
            x = cork.left() + (k * 97 % 1000) / 1000 * cork.width()
            y = cork.top() + (k * 61 % 997) / 997 * cork.height()
            p.setBrush(QColor(150, 98, 50, 70) if k % 3 else QColor(255, 235, 200, 80))
            p.drawEllipse(QPointF(x, y), 1.2 + (k % 4) * 0.35, 1.0 + (k % 3) * 0.3)
        p.restore()
        # 便條紙（稍微歪一點）
        pr = self.paper
        p.save()
        p.translate(pr.center())
        p.rotate(-1.2)
        p.translate(-pr.center())
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawRoundedRect(pr.translated(2, 3), 6, 6)
        p.setBrush(QColor("#fffaf0"))
        p.setPen(QPen(QColor("#c9b18a"), 1.2))
        p.drawRoundedRect(pr, 6, 6)
        pen = QPen(QColor(244, 170, 190, 150), 1.2)           # 標題下面的虛線
        pen.setDashPattern([3, 3])
        p.setPen(pen)
        p.drawLine(QPointF(pr.left() + 18, pr.top() + 80), QPointF(pr.right() - 18, pr.top() + 80))
        # 標題
        p.setPen(QColor("#5b3a29"))
        p.setFont(_font(24, True))
        p.drawText(QRectF(pr.left(), pr.top() + 16, pr.width(), 34), Qt.AlignHCenter, "📢 更新公告")
        p.setFont(_font(14))
        p.setPen(QColor("#a0705a"))
        sub = ("%s → %s" % (self.from_ver, self.title_ver)) if self.from_ver else self.title_ver
        p.drawText(QRectF(pr.left(), pr.top() + 52, pr.width(), 22), Qt.AlignHCenter, "桌面貓咪 " + sub)
        # 項目
        x0, y0 = pr.left() + PAD, pr.top() + 92
        for kind, text, y, h in self.rows:
            if kind == "ver":
                p.setFont(self.f_ver)
                p.setPen(QColor("#d0587e"))
                p.drawText(QRectF(x0, y0 + y, self.text_w + 26, h), Qt.AlignVCenter, "✦ " + text)
                continue
            self._paw(p, x0 + 8, y0 + y + 10)
            p.setFont(self.f_item)
            p.setPen(QColor("#4a3a33"))
            p.drawText(QRectF(x0 + 26, y0 + y, self.text_w, h + 4), Qt.TextWordWrap, text)
        # 按鈕
        p.setPen(QPen(QColor("#b4506f"), 1.6))
        p.setBrush(QColor("#ff9fbd") if self.hover_btn else QColor("#ffb7cc"))
        p.drawRoundedRect(self.btn, 18, 18)
        p.setPen(QColor("#ffffff"))
        p.setFont(_font(16, True))
        p.drawText(self.btn, Qt.AlignCenter, "知道了 ♪")
        p.restore()
        # 圖釘
        for x in (pr.left() + 26, pr.right() - 26):
            self._pin(p, x, pr.top() + 8)
        # × 關閉
        c = self.close_r
        p.setPen(QPen(QColor("#5e3a1b"), 1.4))
        p.setBrush(QColor("#f3dcc0"))
        p.drawEllipse(c)
        p.setPen(QPen(QColor("#5e3a1b"), 2))
        p.drawLine(c.center() + QPointF(-5, -5), c.center() + QPointF(5, 5))
        p.drawLine(c.center() + QPointF(5, -5), c.center() + QPointF(-5, 5))
        # 貓咪坐在布告欄上面
        self._cat(p)
        p.end()

    @staticmethod
    def _paw(p, x, y):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#f5a3bd"))
        p.drawEllipse(QPointF(x, y + 2), 4.4, 3.6)
        for dx, dy in ((-4.4, -3.2), (0, -5.2), (4.4, -3.2)):
            p.drawEllipse(QPointF(x + dx, y + dy), 1.9, 2.1)

    @staticmethod
    def _pin(p, x, y):
        p.setPen(QPen(QColor(0, 0, 0, 60), 2))
        p.drawLine(QPointF(x + 1, y + 3), QPointF(x + 3, y + 9))
        g = QRadialGradient(QPointF(x - 2, y - 2), 8)
        g.setColorAt(0, QColor("#ff8a8a"))
        g.setColorAt(1, QColor("#d93b4a"))
        p.setBrush(g)
        p.setPen(QPen(QColor("#8a1f2a"), 1.2))
        p.drawEllipse(QPointF(x, y), 6.5, 6.5)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 170))
        p.drawEllipse(QPointF(x - 2.2, y - 2.4), 1.8, 1.4)

    def _cat(self, p):
        if self.look is None:
            return
        try:
            from cat_render import build_rig, paint_cat, GROUND_Y
            rig = build_rig(self.look, "sit", 0.0, eyes="happy")
            sc = 1.05
            p.save()
            p.translate(self.board.right() - 200, self.board.top() + 6 - GROUND_Y * sc)
            paint_cat(p, self.look, rig, sc, True)
            p.restore()
        except Exception:      # noqa: BLE001  畫不出來就不畫貓
            pass

    # ---------------------------------------------------------------- 滑鼠
    def _hit_btn(self, pos):
        # 按鈕在稍微轉了 -1.2° 的紙上，誤差很小，直接用沒轉的範圍加一點寬容
        return self.btn.adjusted(-4, -4, 4, 4).contains(pos)

    def mousePressEvent(self, e):
        pos = e.position()
        if e.button() == Qt.LeftButton:
            if self._hit_btn(pos) or self.close_r.adjusted(-3, -3, 3, 3).contains(pos):
                self.close()
                return
            self.drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self.drag is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self.drag)
        hb = self._hit_btn(e.position())
        if hb != self.hover_btn:
            self.hover_btn = hb
            self.setCursor(Qt.PointingHandCursor if hb else Qt.ArrowCursor)
            self.update()

    def mouseReleaseEvent(self, e):
        self.drag = None

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.close()

