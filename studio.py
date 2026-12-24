"""錄影室：一個有標題列的一般視窗，Windows 內建的錄影（Win+G）、剪取工具錄影都錄得到。

做法：放進錄影室的貓咪、玩具、食物、便便，本來的小視窗還在（位置就在錄影室裡面），只是變成完全透明；
錄影室每一格把它們照順序畫在布景上。牠們的「螢幕範圍」換成錄影室的舞台（地板＝布景的地板），
所以走路、跳、玩玩具、睡覺都照原本的邏輯，只是待在錄影室裡。滑鼠點、拖、右鍵、滾輪都轉給下面那個東西。
錄影室裡的貓只看得到錄影室裡的玩具、食物和別隻貓（桌面上的看不到），也不會去爬桌面上的視窗。"""
import random

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, QEvent
from PySide6.QtGui import QColor, QFont, QIcon, QImage, QMouseEvent, QPainter, QPixmap, QRegion, QWheelEvent, QPen
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMenu, QMessageBox, QSizePolicy, QToolButton, QVBoxLayout,
                               QWidget)

import studio_scenes as SS

FLOOR_IN = 14.0          # 最後面那一排：布景的牆角再往前一點（1280×720 布景的單位）；往前到畫面下緣都可以站


class Stage(QWidget):
    """舞台：布景＋放進來的東西"""

    def __init__(self, studio):
        super().__init__(studio)
        self.studio = studio
        self.setMouseTracking(True)
        self.setMinimumSize(480, 270)
        self.grabbed = None            # 按下滑鼠時在下面的那個東西（之後的移動、放開都給它）
        self.hovered = None
        self.setAttribute(Qt.WA_OpaquePaintEvent)

    # ---------------------------------------------------------------- 座標
    def origin(self):
        return self.mapToGlobal(QPoint(0, 0))

    def floor_px(self):
        """舞台裡的地板高度（從舞台上緣算，像素）"""
        w, h = max(1, self.width()), max(1, self.height())
        s = max(w / SS.W, h / SS.H)
        fy = h - (SS.H - SS.floor_of(self.studio.scene) * SS.H) * s + FLOOR_IN * s
        return int(max(h * 0.45, min(h - 6, fy)))

    def depth_max(self):
        """地板可以往前站到哪裡（從牆角那條線往下幾像素；最前面留一點空，腳不會跑出畫面）"""
        return max(0.0, self.height() - 10 - self.floor_px())

    def geo(self, depth=0.0):
        """給貓咪、玩具用的「螢幕範圍」（全螢幕座標）：下緣＝牠站的那一排地板（牆角那條線往前 depth 像素）"""
        o = self.origin()
        d = int(round(max(0.0, min(self.depth_max(), depth))))
        return QRect(o.x(), o.y(), self.width(), self.floor_px() + d)

    def scene_platforms(self):
        """布景裡跳得上去的地方（沙發、窗台、櫃子…），跟視窗上緣一樣的格式（全螢幕座標；沒有側邊，不能爬）"""
        o = self.origin()
        s, ox, oy = SS.scene_map(max(1, self.width()), max(1, self.height()))
        out = []
        for i, (x1, x2, y, name) in enumerate(SS.PLATS.get(self.studio.scene, [])):
            py = oy + y * s
            if py < 30:                          # 被裁到畫面上面去了
                continue
            a = o.x() + max(0.0, ox + x1 * s)
            b = o.x() + min(float(self.width()), ox + x2 * s)
            if b - a < 40:
                continue
            out.append({"hwnd": ("scene", self.studio.scene, i), "y": o.y() + py, "x1": a, "x2": b, "wl": a,
                        "scene": name})
        return out

    # ---------------------------------------------------------------- 畫
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        SS.paint_scene(p, self.studio.scene, self.width(), self.height())
        o = self.origin()
        dpr = self.devicePixelRatioF()
        for w in self.studio.app.studio_stack():
            if not w.isVisible():
                continue
            g = w.geometry()
            off = QPoint(g.x() - o.x(), g.y() - o.y())
            if not QRect(off, g.size()).intersects(self.rect()):
                continue
            hv = getattr(w, "hover", None)
            if hv is not None:                 # 玩具的選取框：只有滑鼠真的在錄影室裡指著它才畫
                w.hover = w is self.hovered
            # 先畫在一張自己的透明圖上，再貼到舞台：直接 render 到舞台的畫筆上時，Qt 會用整個視窗的座標，
            # 東西會往上偏一個工具列的高度（畫的位置跟實際的位置、滑鼠點的位置對不上）
            p.drawImage(QPointF(off), self._snapshot(w, dpr))
            if hv is not None:
                w.hover = hv
        if not self.studio.app.studio_members():
            p.setPen(QColor(60, 46, 43, 170))
            f = QFont(self.font())
            f.setPixelSize(max(16, int(self.height() / 28)))
            p.setFont(f)
            p.drawText(QRectF(0, self.height() * 0.18, self.width(), 60), Qt.AlignCenter,
                       "按上面的「🐱 放貓咪進來」，或直接把桌面上的貓咪拖進來")
        p.end()

    # ---------------------------------------------------------------- 滑鼠：轉給下面那個東西
    def item_at(self, g):
        for w in reversed(self.studio.app.studio_stack()):
            if not w.isVisible() or w.testAttribute(Qt.WA_TransparentForMouseEvents):
                continue
            if not w.geometry().contains(g):
                continue
            local = g - w.geometry().topLeft()
            if hasattr(w, "on_pet_body") and w.on_pet_body(g):     # 貓咪：身體的範圍（跟摸摸一樣），比只看畫到的像素好點
                return w
            if not self._opaque_at(w, local):
                continue
            return w
        return None

    def _snapshot(self, w, dpr=1.0):
        """把一個東西（貓咪、玩具…）的樣子畫成一張透明的圖（大小＝它的視窗）"""
        img = QImage(max(1, int(w.width() * dpr + 0.5)), max(1, int(w.height() * dpr + 0.5)),
                     QImage.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(0)
        q = QPainter(img)
        w.render(q, QPoint(), QRegion(), QWidget.RenderFlag.DrawChildren)
        q.end()
        return img

    def _opaque_at(self, w, local):
        """那個點在東西身上（不是透明的地方）。周圍放寬幾個像素，比較好點"""
        img = self._snapshot(w, 1.0)                      # 玩具的 size 是大小倍率，不能用 w.size()
        for dx, dy in ((0, 0), (4, 0), (-4, 0), (0, 4), (0, -4)):
            x, y = local.x() + dx, local.y() + dy
            if 0 <= x < img.width() and 0 <= y < img.height() and img.pixelColor(x, y).alpha() > 30:
                return True
        return False

    def _send(self, w, e, etype=None):
        g = e.globalPosition()
        local = g - QPointF(w.geometry().topLeft())
        ev = QMouseEvent(etype or e.type(), local, g, e.button(), e.buttons(), e.modifiers())
        if hasattr(w, {QEvent.MouseButtonPress: "mousePressEvent", QEvent.MouseMove: "mouseMoveEvent",
                       QEvent.MouseButtonRelease: "mouseReleaseEvent"}.get(ev.type(), "x")):
            {QEvent.MouseButtonPress: w.mousePressEvent, QEvent.MouseMove: w.mouseMoveEvent,
             QEvent.MouseButtonRelease: w.mouseReleaseEvent}[ev.type()](ev)

    def mousePressEvent(self, e):
        g = e.globalPosition().toPoint()
        w = self.item_at(g)
        self.grabbed = w
        if w is not None:
            self._send(w, e)
        elif e.button() == Qt.RightButton:
            self.studio.show_menu(g)

    def mouseMoveEvent(self, e):
        g = e.globalPosition().toPoint()
        if self.grabbed is not None and e.buttons():
            self._send(self.grabbed, e)
            return
        w = self.item_at(g)
        if w is not self.hovered:
            if self.hovered is not None and hasattr(self.hovered, "leaveEvent"):
                try:
                    self.hovered.leaveEvent(None)
                except Exception:          # noqa: BLE001
                    pass
            self.hovered = w
            if w is not None and hasattr(w, "enterEvent"):
                try:
                    w.enterEvent(None)
                except Exception:          # noqa: BLE001
                    pass
        if w is not None:
            self._send(w, e)
            self.setCursor(w.cursor())
        else:
            self.setCursor(Qt.ArrowCursor)

    def mouseReleaseEvent(self, e):
        w = self.grabbed
        self.grabbed = None
        if w is not None:
            self._send(w, e)

    def leaveEvent(self, _):
        if self.hovered is not None and hasattr(self.hovered, "leaveEvent"):
            try:
                self.hovered.leaveEvent(None)
            except Exception:              # noqa: BLE001
                pass
        self.hovered = None

    def wheelEvent(self, e):
        g = e.globalPosition().toPoint()
        w = self.item_at(g)
        if w is not None and hasattr(w, "wheelEvent"):
            local = QPointF(g - w.geometry().topLeft())
            w.wheelEvent(QWheelEvent(local, e.globalPosition(), e.pixelDelta(), e.angleDelta(), e.buttons(),
                                     e.modifiers(), e.phase(), e.inverted()))


class StudioWindow(QWidget):
    """錄影室視窗（一般視窗：有標題列，可以縮小、放大、拉大小）"""

    def __init__(self, app):
        super().__init__(None, Qt.Window)
        self.app = app
        self.setWindowTitle("DeskCat 錄影室")
        self.scene = app.cfg.get("studio_scene", "living")
        if self.scene not in [k for k, *_ in SS.SCENES]:
            self.scene = "living"
        try:
            self.setWindowIcon(app.make_icon())
        except Exception:                  # noqa: BLE001
            pass
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        bar = QWidget(self)
        bar.setObjectName("bar")
        bar.setStyleSheet("#bar{background:#fff6ec;border-bottom:1px solid #e6d6c4;}"
                          "QToolButton{background:#ffffff;border:1.5px solid #e6cfc0;border-radius:14px;"
                          "padding:5px 9px;color:#5a4038;font-size:13px;}"
                          "QToolButton:hover{background:#ffe9ef;border-color:#e2a3b4;}"
                          "QToolButton#scene{padding:2px;border-radius:6px;border:1.5px solid #d8c8b8;}"
                          "QToolButton#scene:checked{border:3px solid #e86b8a;}"
                          "QLabel{color:#8a6a5a;font-size:14px;}")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 8, 12, 8)
        bl.setSpacing(4)
        bl.addWidget(QLabel("布景"))
        self.scene_btns = {}
        for key, name, _fn, _fy in SS.SCENES:
            b = QToolButton(bar)
            b.setObjectName("scene")
            b.setCheckable(True)
            b.setToolTip(name)
            b.setIcon(QIcon(self._thumb(key)))
            b.setIconSize(QSize(44, 25))
            b.clicked.connect(lambda _=False, k=key: self.set_scene(k))
            bl.addWidget(b)
            self.scene_btns[key] = b
        bl.addSpacing(8)
        for text, fn in (("🐱 放貓咪進來", self.cat_menu), ("🧸 放玩具", self.app.open_toybox),
                         ("🍽️ 放食物", lambda: self.app.open_food_menu()), ("💡 錄影小提示", self.tips)):
            b = QToolButton(bar)
            b.setText(text)
            if text.startswith("🐱"):
                b.clicked.connect(lambda _=False, b=b: self.cat_menu(b))
            else:
                b.clicked.connect(lambda _=False, fn=fn: fn())
            bl.addWidget(b)
        bl.addStretch(1)
        lay.addWidget(bar)
        self.stage = Stage(self)
        self.stage.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        lay.addWidget(self.stage, 1)
        self._mark_scene()
        self.resize(1200, 740)
        scr = self.screen().availableGeometry() if self.screen() else None
        if scr is not None:
            self.resize(min(1200, scr.width() - 40), min(740, scr.height() - 40))
            self.move(scr.center() - self.rect().center())
        self._last_geo = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.frame)
        self.timer.start(33)

    def _thumb(self, key):
        pm = QPixmap(88, 50)
        p = QPainter(pm)
        SS.paint_scene(p, key, 88, 50)
        p.end()
        return pm

    def _mark_scene(self):
        for k, b in self.scene_btns.items():
            b.setChecked(k == self.scene)

    # ---------------------------------------------------------------- 外面要用的
    def stage_geo(self, depth=0.0):
        return self.stage.geo(depth)

    def depth_max(self):
        return self.stage.depth_max()

    def scene_platforms(self):
        return self.stage.scene_platforms()

    def contains(self, g):
        """全螢幕座標的點在舞台裡面嗎（錄影室開著、沒縮小）"""
        if not self.isVisible() or self.isMinimized():
            return False
        return QRect(self.stage.origin(), self.stage.size()).contains(g)

    # ---------------------------------------------------------------- 每一格
    def frame(self):
        geo = self.stage_geo() if self.isVisible() else None
        if geo is not None and self._last_geo is not None and geo != self._last_geo:
            self.app.studio_moved(self._last_geo, geo)
        self._last_geo = geo
        self.stage.update()

    def set_scene(self, key):
        old = self.stage_geo()
        self.scene = key
        self._mark_scene()
        self.app.cfg["studio_scene"] = key
        self.app.save_soon()
        self.app.studio_moved(old, self.stage_geo())
        self._last_geo = self.stage_geo()
        self.stage.update()

    def cat_menu(self, anchor=None):
        m = QMenu(self)
        outside = [c for c in self.app.cats if c.room is None]
        inside = [c for c in self.app.cats if c.room is self]
        for c in outside:
            m.addAction(QIcon(self.app.cat_face(c.look)), f"放 {c.look.name} 進來", lambda c=c: self.app.studio_put(c))
        if len(outside) > 1:
            m.addAction("🐾 全部放進來", lambda: [self.app.studio_put(c) for c in list(outside)])
        if not outside:
            a = m.addAction("（大家都在錄影室裡了）")
            a.setEnabled(False)
        if inside:
            m.addSeparator()
            for c in inside:
                m.addAction(f"🏠 讓 {c.look.name} 回到桌面", lambda c=c: self.app.studio_take(c))
        pos = anchor.mapToGlobal(QPoint(0, anchor.height())) if anchor is not None else self.cursor().pos()
        m.exec(pos)

    def show_menu(self, g):
        m = QMenu(self)
        m.addAction("🐱 放貓咪進來…", lambda: self.cat_menu(None))
        m.addAction("🧸 放玩具…", self.app.open_toybox)
        m.addAction("🍽️ 放食物…", lambda: self.app.open_food_menu())
        sm = m.addMenu("🖼️ 換布景")
        for key, name, _fn, _fy in SS.SCENES:
            a = sm.addAction(name, lambda k=key: self.set_scene(k))
            a.setCheckable(True)
            a.setChecked(key == self.scene)
        m.addSeparator()
        m.addAction("🏠 全部回到桌面", self.app.studio_clear)
        m.exec(g)

    def tips(self):
        QMessageBox.information(self, "錄影小提示",
                                "1. 先點一下錄影室，讓它變成目前使用中的視窗。\n"
                                "2. 按 Win+G 打開 Xbox Game Bar，在「擷取」按錄影（或直接按 Win+Alt+R 開始／停止）。\n"
                                "3. 錄好的影片在「影片\\擷取」資料夾。\n\n"
                                "・Game Bar 只會錄錄影室這個視窗：錄影室外面的貓咪錄不到。\n"
                                "・也可以用剪取工具的錄影（框選錄影室的範圍）。\n"
                                "・拉視窗的邊框可以改大小；把貓咪拖出錄影室，牠就回到桌面。")

    def closeEvent(self, e):
        self.app.studio_clear()
        self.timer.stop()
        self.app.studio_closed(self)
        super().closeEvent(e)
