"""
notice_board.py — 更新公告布告欄

更新完第一次開啟新版時跳出來：木框軟木塞板上用圖釘釘著一張便條紙，列出這次更新了什麼，
你的貓咪坐在布告欄上面。按「知道了♪」、右上角 ×、Esc 關掉；按住可以拖著走。
右鍵貓咪 →「🔄 檢查更新」→「📋 這一版更新了什麼」也可以再打開。

sections = [(版本標籤, [項目, ...]), ...]（新的在前面；跳過好幾版時會有好幾段）
布告欄固定大小：最新那一版展開，之前的版本只列版本號（點一下展開／收起）；內容超過便條紙就用滾輪捲動
（右邊有捲軸，也可以拖）。
"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen,
                           QRadialGradient, QGuiApplication)
from PySide6.QtWidgets import QWidget

W = 440                 # 布告欄寬
TOP = 96                # 上面留給貓咪坐的空間
FRAME = 16              # 木框寬
PAD = 22                # 便條紙裡的留白
VIEW_H = 300            # 便條紙上放項目的那一塊高度（固定；超過就捲動）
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
        self.opened = {0}                                       # 展開的版本（一開始只有最新那一版）
        self.scroll = 0.0
        self.sb_drag = None                                     # 正在拖捲軸：(按下時的 y, 按下時的 scroll)
        self.setMouseTracking(True)
        self._layout()
        scr = QGuiApplication.primaryScreen().availableGeometry()
        self.move(scr.center().x() - self.width() // 2, max(scr.top() + 10, scr.center().y() - self.height() // 2))

    # ---------------------------------------------------------------- 排版
    def _layout(self):
        tw = W - 2 * FRAME - 2 * 14 - 2 * PAD - 26 - 10     # 項目文字可以用的寬度（扣掉肉球、捲軸）
        self.f_item = _font(15)
        self.f_ver = _font(15, True)
        self.text_w = tw
        paper_h = 92 + VIEW_H + 70
        self.paper = QRectF(FRAME + 14, TOP + FRAME + 14, W - 2 * FRAME - 28, paper_h)
        H = TOP + FRAME * 2 + 28 + paper_h + 12
        self.board = QRectF(4, TOP, W - 8, H - TOP - 8)
        self.view = QRectF(self.paper.left() + PAD - 6, self.paper.top() + 88, self.paper.width() - 2 * PAD + 12, VIEW_H)
        self.btn = QRectF(self.paper.center().x() - 64, self.paper.bottom() - 52, 128, 36)
        self.close_r = QRectF(self.board.right() - 34, self.board.top() + 6, 24, 24)
        self.setFixedSize(W, int(H))
        self._rows()

    def _rows(self):
        """依展開的版本重排項目（y 從 0 開始，畫的時候減掉捲動量）"""
        fm = QFontMetrics(self.f_item)
        y = 4
        self.rows = []                                         # (種類, 文字, y, 高, 第幾版)
        many = len(self.sections) > 1
        for i, (tag, items) in enumerate(self.sections):
            if many:
                self.rows.append(("ver", tag, y, 26, i))
                y += 30
                if i not in self.opened:
                    continue
            for it in items:
                h = fm.boundingRect(0, 0, self.text_w, 2000, Qt.TextWordWrap, it).height()
                self.rows.append(("item", it, y, h, i))
                y += h + 10
            if many:
                y += 6
        self.body_h = y
        self._clamp()

    def _max_scroll(self):
        return max(0.0, self.body_h - VIEW_H)

    def _clamp(self):
        self.scroll = max(0.0, min(self._max_scroll(), self.scroll))

    def _thumb(self):
        """捲軸（軌道, 滑塊）；不用捲動時回傳 None"""
        if self._max_scroll() <= 0:
            return None
        track = QRectF(self.view.right() - 6, self.view.top() + 2, 6, VIEW_H - 4)
        h = max(28.0, track.height() * VIEW_H / self.body_h)
        y = track.top() + (track.height() - h) * self.scroll / self._max_scroll()
        return track, QRectF(track.left(), y, track.width(), h)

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
        # 項目（只畫在固定的那一塊裡面，超過的捲動）
        x0 = pr.left() + PAD
        p.save()
        p.setClipRect(self.view)
        for kind, text, y, h, i in self.rows:
            yy = self.view.top() + y - self.scroll
            if yy + h < self.view.top() - 4 or yy > self.view.bottom() + 4:
                continue
            if kind == "ver":
                op = i in self.opened
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 222, 232, 170 if op else 110))
                p.drawRoundedRect(QRectF(x0 - 4, yy, self.text_w + 34, h), 8, 8)
                p.setFont(self.f_ver)
                p.setPen(QColor("#d0587e"))
                p.drawText(QRectF(x0 + 4, yy, self.text_w + 26, h), Qt.AlignVCenter,
                           ("▾ " if op else "▸ ") + text)
                if not op:
                    p.setFont(_font(12))
                    p.setPen(QColor("#b48a96"))
                    p.drawText(QRectF(x0, yy, self.text_w + 24, h), Qt.AlignVCenter | Qt.AlignRight, "點一下展開")
                continue
            self._paw(p, x0 + 8, yy + 10)
            p.setFont(self.f_item)
            p.setPen(QColor("#4a3a33"))
            p.drawText(QRectF(x0 + 26, yy, self.text_w, h + 4), Qt.TextWordWrap, text)
        p.restore()
        if self.scroll > 0.5:                                  # 上下還有內容：淡淡的漸層提示
            g2 = QLinearGradient(0, self.view.top(), 0, self.view.top() + 16)
            g2.setColorAt(0, QColor(255, 250, 240, 230))
            g2.setColorAt(1, QColor(255, 250, 240, 0))
            p.fillRect(QRectF(self.view.left(), self.view.top(), self.view.width() - 8, 16), g2)
        if self.scroll < self._max_scroll() - 0.5:
            g2 = QLinearGradient(0, self.view.bottom() - 18, 0, self.view.bottom())
            g2.setColorAt(0, QColor(255, 250, 240, 0))
            g2.setColorAt(1, QColor(255, 250, 240, 235))
            p.fillRect(QRectF(self.view.left(), self.view.bottom() - 18, self.view.width() - 8, 18), g2)
        th = self._thumb()
        if th:
            track, thumb = th
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(201, 177, 138, 70))
            p.drawRoundedRect(track, 3, 3)
            p.setBrush(QColor("#e89ab3") if self.sb_drag else QColor("#f2b3c7"))
            p.drawRoundedRect(thumb, 3, 3)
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

    def _ver_at(self, pos):
        """點到哪一版的版本號那一列（沒點到回傳 None）"""
        if not self.view.contains(pos):
            return None
        for kind, _t, y, h, i in self.rows:
            yy = self.view.top() + y - self.scroll
            if kind == "ver" and yy - 2 <= pos.y() <= yy + h + 2:
                return i
        return None

    def mousePressEvent(self, e):
        pos = e.position()
        if e.button() == Qt.LeftButton:
            if self._hit_btn(pos) or self.close_r.adjusted(-3, -3, 3, 3).contains(pos):
                self.close()
                return
            th = self._thumb()
            if th and th[0].adjusted(-6, 0, 6, 0).contains(pos):      # 捲軸：點滑塊拖著走，點軌道跳過去
                track, thumb = th
                if not thumb.contains(pos):
                    k = (pos.y() - track.top() - thumb.height() / 2) / max(1.0, track.height() - thumb.height())
                    self.scroll = k * self._max_scroll()
                    self._clamp()
                self.sb_drag = (pos.y(), self.scroll)
                self.update()
                return
            i = self._ver_at(pos)
            if i is not None:                                 # 點版本號：展開／收起
                self.opened ^= {i}
                self._rows()
                self.update()
                return
            self.drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self.sb_drag is not None and e.buttons() & Qt.LeftButton:
            th = self._thumb()
            if th:
                track, thumb = th
                y0, s0 = self.sb_drag
                self.scroll = s0 + (e.position().y() - y0) * self._max_scroll() / max(1.0, track.height() - thumb.height())
                self._clamp()
                self.update()
            return
        if self.drag is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self.drag)
        hb = self._hit_btn(e.position())
        hv = self._ver_at(e.position()) is not None
        if hb != self.hover_btn:
            self.hover_btn = hb
            self.update()
        self.setCursor(Qt.PointingHandCursor if (hb or hv) else Qt.ArrowCursor)

    def mouseReleaseEvent(self, e):
        self.drag = None
        if self.sb_drag is not None:
            self.sb_drag = None
            self.update()

    def wheelEvent(self, e):
        d = e.pixelDelta().y() or e.angleDelta().y() / 120 * 48
        self.scroll -= d
        self._clamp()
        self.update()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.close()
        elif e.key() in (Qt.Key_Down, Qt.Key_Up, Qt.Key_PageDown, Qt.Key_PageUp):
            step = {Qt.Key_Down: 40, Qt.Key_Up: -40, Qt.Key_PageDown: VIEW_H - 30, Qt.Key_PageUp: -(VIEW_H - 30)}[e.key()]
            self.scroll += step
            self._clamp()
            self.update()

