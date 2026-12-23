"""
food.py — 放在桌面上的食物，和「喵喵食堂」菜單

食物視窗沿用玩具視窗（可以拖、滾輪縮放、右鍵選單），差別是會被吃掉：
每吃一口剩下的份量就變少，吃完會淡出消失。自動餵食機不會被吃完，
貓咪走過去就會掉一份飼料到盤子裡（最多 3 份）。
"""
import math
import time

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF, QSize
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QLinearGradient, QPainterPath, QIcon
from PySide6.QtWidgets import (QDialog, QWidget, QLabel, QPushButton, QComboBox, QGridLayout, QHBoxLayout,
                               QVBoxLayout, QScrollArea, QFrame, QSizePolicy)

from food_render import FOODS, FOOD_ORDER, paint_food, food_pixmap, menu_kinds
from toys import ToyWindow

FONTS = ["Microsoft JhengHei UI", "Microsoft JhengHei", "Noto Sans CJK TC", "PingFang TC"]


def cute_font(px, bold=True):
    f = QFont()
    f.setFamilies(FONTS)
    f.setPixelSize(px)
    f.setBold(bold)
    return f


class FoodWindow(ToyWindow):
    CATALOG = FOODS
    is_food = True

    def __init__(self, app, kind, x=None, size=1.0, flip=False, left=1.0, tray=0):
        super().__init__(app, kind, x, size, flip)
        bites = self.sp["bites"]
        self.bites_left = max(0, min(bites, round(bites * float(left if left is not None else 1.0))))
        self.st["left"] = self.bites_left / bites
        self.st["tray"] = int(tray or 0)
        self.st["drop"] = 0.0
        self.permanent = bool(self.sp.get("permanent"))
        self.cooldown = 0.0
        self.fading = None
        self.dropping = False
        self.call_when_landed = None      # 放下去之後要叫來吃的貓（("call", 貓或 None)）

    @property
    def name(self):
        return self.sp["name"]

    def paint_layer(self, p, layer):
        paint_food(p, self.model, self.sc, self.flip, self.st, time.monotonic() - self.t0, layer)

    def show_menu(self, pos):
        self.app.show_food_menu(self, pos)

    def to_dict(self):
        d = super().to_dict()
        d["left"] = round(self.bites_left / self.sp["bites"], 3)
        d["tray"] = self.st.get("tray", 0)
        return d

    def eat_x(self):
        return self.gx(self.sp["eat_u"])

    def landed(self):
        if self.rest:                     # 放在平台上：貓咪搆不到，不叫牠們來吃
            self.call_when_landed = None
            return
        if self.call_when_landed:
            cat = self.call_when_landed[1]
            self.call_when_landed = None
            self.app.food_placed(self, cat)

    def available(self):
        """還有得吃嗎？（餵食機：盤子裡有飼料，或還可以再掉一份）"""
        if self.fading or self.airborne:
            return False
        if self.permanent:
            return True
        return self.bites_left > 0

    def has_food_now(self):
        return self.st.get("tray", 0) > 0 if self.permanent else self.bites_left > 0

    def dispense(self):
        """餵食機：叮！掉一份飼料"""
        now = time.monotonic()
        if not self.permanent or self.dropping or self.st.get("tray", 0) >= 3 or now < self.cooldown:
            return False
        self.dropping = True
        self.st["drop"] = 1.0
        self.cooldown = now + 12
        return True

    def take_bite(self):
        """被吃一口，回傳補了多少飽足度"""
        sp = self.sp
        per = sp["value"] / sp["bites"]
        if self.permanent:
            if self.st.get("tray", 0) <= 0:
                return 0.0
            self.st["tray"] -= 1
            self.app.save_soon()
            return float(sp["value"])
        if self.bites_left <= 0:
            return 0.0
        self.bites_left -= 1
        self.st["left"] = self.bites_left / sp["bites"]
        if self.bites_left <= 0:
            self.fading = time.monotonic() + 0.8          # 吃完了，等一下淡出
        self.app.save_soon()
        return per

    def on_click(self, g):
        if self.permanent:
            self.cooldown = 0
            self.dispense()
        else:
            self.hit(1, 0.5)

    def tick(self, dt):
        super().tick(dt)
        now = time.monotonic()
        if self.permanent:
            # 有貓走過去（在地上、靠近出口）就掉飼料
            if not self.airborne and not self.rest:
                for c in self.app.cats:
                    if (not c.surface and abs(c.center_x() - self.eat_x()) < 55 * c.s
                            and c.state in ("walk", "run", "sit", "toy")):
                        self.dispense()
                        break
            if self.dropping:
                self.st["drop"] = max(0.0, self.st["drop"] - dt / 0.8)
                if self.st["drop"] <= 0:
                    self.dropping = False
                    self.st["tray"] = min(3, self.st.get("tray", 0) + 1)
                    self.app.save_soon()
        if self.fading and now > self.fading:
            k = (now - self.fading) / 0.6
            self.setWindowOpacity(max(0.0, 1 - k))
            if self.front:
                self.front.setWindowOpacity(max(0.0, 1 - k))
            if k >= 1:
                self.app.remove_food(self)
                return
        self.update()


# ---------------------------------------------------------------- 喵喵食堂（菜單視窗）
CREAM = QColor("#fff7ea")
INK = QColor("#5b4140")
PINK = QColor("#f6a5bb")


class FoodCard(QFrame):
    """菜單上的一格：食物圖 + 名字 + 飽足度 + 小標籤"""

    def __init__(self, kind, on_pick, on_forget=None):
        super().__init__()
        self.kind = kind
        self.on_pick = on_pick
        self.on_forget = on_forget
        self.hover = False
        self.t0 = time.monotonic()
        self.setFixedSize(176, 196)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(FOODS[kind]["desc"])
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(60)

    def enterEvent(self, _):
        self.hover = True
        self.update()

    def leaveEvent(self, _):
        self.hover = False
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.on_pick(self.kind)

    def contextMenuEvent(self, e):
        if FOODS[self.kind].get("custom") and self.on_forget:
            from PySide6.QtWidgets import QMenu
            m = QMenu(self)
            m.addAction("🗑️ 從菜單拿掉", lambda: self.on_forget(self.kind))
            m.exec(e.globalPos())

    def paintEvent(self, _):
        sp = FOODS[self.kind]
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(4, 4, self.width() - 8, self.height() - 8)
        if self.hover:
            r.translate(0, -2)
        # 卡片
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 22))
        p.drawRoundedRect(r.translated(0, 3), 16, 16)
        p.setBrush(QColor("#ffffff") if not self.hover else QColor("#fff0f4"))
        p.setPen(QPen(PINK if self.hover else QColor("#f3d3c2"), 2, Qt.SolidLine if self.hover else Qt.DashLine))
        p.drawRoundedRect(r, 16, 16)
        # 小標籤（右上角）
        p.setFont(cute_font(11))
        tw = p.fontMetrics().horizontalAdvance(sp["tag"]) + 14
        tag = QRectF(r.right() - tw - 6, r.top() + 8, tw, 20)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ffe08a"))
        p.drawRoundedRect(tag, 10, 10)
        p.setPen(QColor("#8a6420"))
        p.drawText(tag, Qt.AlignCenter, sp["tag"])
        # 食物
        area = QRectF(r.left() + 10, r.top() + 30, r.width() - 20, 86)
        k = min(area.width() / sp["w"], area.height() / sp["h"], 2.6)
        p.save()
        p.translate(area.center().x() - sp["w"] * k / 2, area.bottom() - sp["h"] * k)
        paint_food(p, self.kind, k, False, {"tray": 2}, time.monotonic() - self.t0)
        p.restore()
        # 名字
        p.setFont(cute_font(16))
        p.setPen(INK)
        p.drawText(QRectF(r.left(), r.top() + 122, r.width(), 24), Qt.AlignCenter, sp["name"])
        # 飽足度：小魚骨頭 x 幾根
        p.setFont(cute_font(12))
        fill = "自動補飼料" if sp.get("permanent") else f"飽足 +{sp['value']}"
        if sp.get("moist", 0) >= 30:
            fill = f"水分 +{sp['moist']}"
        elif sp.get("moist", 0) < 0:
            fill += "・會口渴"
        p.setPen(QColor("#c9546f"))
        p.drawText(QRectF(r.left(), r.top() + 146, r.width(), 18), Qt.AlignCenter, fill)
        bar = QRectF(r.left() + 26, r.top() + 168, r.width() - 52, 7)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#f6e3dc"))
        p.drawRoundedRect(bar, 3.5, 3.5)
        v = 1.0 if sp.get("permanent") else min(1.0, sp["value"] / 50)
        p.setBrush(QColor("#ff9eb5"))
        p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * v, bar.height()), 3.5, 3.5)
        p.end()


class AddCard(QFrame):
    """菜單最後一格：自己做料理"""

    def __init__(self, on_click):
        super().__init__()
        self.on_click = on_click
        self.hover = False
        self.setFixedSize(176, 196)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("上傳一張圖片，自動變成可愛畫風的料理")

    def enterEvent(self, _):
        self.hover = True
        self.update()

    def leaveEvent(self, _):
        self.hover = False
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.on_click()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(4, 4, self.width() - 8, self.height() - 8)
        p.setBrush(QColor("#fff0f4") if self.hover else QColor(255, 255, 255, 120))
        p.setPen(QPen(PINK, 2.5, Qt.DashLine))
        p.drawRoundedRect(r, 16, 16)
        p.setPen(QPen(PINK, 4))
        c = r.center() - QPointF(0, 18)
        p.drawLine(c - QPointF(16, 0), c + QPointF(16, 0))
        p.drawLine(c - QPointF(0, 16), c + QPointF(0, 16))
        p.setFont(cute_font(15))
        p.setPen(QColor("#c9546f"))
        p.drawText(QRectF(r.left(), r.top() + 118, r.width(), 24), Qt.AlignCenter, "自己做料理")
        p.setFont(cute_font(11, False))
        p.setPen(INK)
        p.drawText(QRectF(r.left(), r.top() + 142, r.width(), 36), Qt.AlignCenter, "上傳圖片\n自動變成可愛畫風")
        p.end()


class BadgeScroll(QScrollArea):
    """放每隻貓狀態卡的橫條：貓多的時候左右滑動；滑鼠滾輪也會左右捲"""

    def wheelEvent(self, e):
        bar = self.horizontalScrollBar()
        if bar.maximum() > 0:
            d = e.angleDelta().y() or e.angleDelta().x()
            bar.setValue(bar.value() - d)
            e.accept()
        else:
            super().wheelEvent(e)


class HungerBadge(QWidget):
    """菜單上方：每隻貓的飽足度"""
    H = 62

    def __init__(self, app, cat):
        super().__init__()
        self.app = app
        self.cat = cat
        self.setFixedSize(206, self.H)
        self.face = app.cat_face(cat.look, 36)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#f3d3c2"), 1.5))
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(QRectF(1, 1, self.width() - 2, self.height() - 2), 14, 14)
        p.drawPixmap(6, 5, self.face)
        p.setFont(cute_font(13))
        p.setPen(INK)
        p.drawText(QRectF(46, 3, 156, 18), Qt.AlignLeft | Qt.AlignVCenter,
                   f"{self.cat.look.name}・{self.cat.balance_label()}")
        p.setFont(cute_font(10, False))
        for k, (icon, v, (label, col)) in enumerate((("🍗", self.cat.hunger, self.cat.hunger_label()),
                                                     ("💧", self.cat.thirst, self.cat.thirst_label()))):
            y = 24 + k * 17
            p.setPen(INK)
            p.drawText(QRectF(44, y - 3, 16, 15), Qt.AlignCenter, icon)
            bar = QRectF(62, y + 1, 72, 8)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#f1e6e0"))
            p.drawRoundedRect(bar, 4, 4)
            p.setBrush(QColor(col))
            p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * max(0.05, v / 100), bar.height()), 4, 4)
            p.setPen(INK)
            p.drawText(QRectF(138, y - 3, 66, 15), Qt.AlignLeft | Qt.AlignVCenter, label)
        p.end()


class FoodMenuDialog(QDialog):
    def __init__(self, app, target=None):
        super().__init__()
        self.app = app
        self.setWindowTitle("🐾 喵喵食堂")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.resize(820, 680)
        self.setStyleSheet("""
            QDialog { background: #fff7ea; }
            QLabel { color: #5b4140; }
            QComboBox { background: #ffffff; border: 2px solid #f6c3cf; border-radius: 10px; padding: 3px 10px;
                        color: #5b4140; min-width: 120px; }
            QPushButton { background: #ffdbe5; border: 2px solid #f3a6b8; border-radius: 12px; padding: 5px 16px;
                          color: #8c3d55; font-weight: bold; }
            QPushButton:hover { background: #ffc7d6; }
            QScrollArea { border: none; background: transparent; }
        """)
        self.picked = None                      # 最後點的菜
        self.on_pick = None                     # 點了菜要做什麼（app 設定：開始放東西，視窗不關）
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        title = QLabel("🐾 喵喵食堂 MENU 🐾")
        title.setFont(cute_font(26))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("color: #c9546f;")
        root.addWidget(title)
        sub = QLabel("～ 今天想吃什麼喵？點一下食物，滑鼠就會變成那道菜，再點桌面上想放的地方；可以一直放 ～")
        sub.setFont(cute_font(13, False))
        sub.setAlignment(Qt.AlignCenter)
        root.addWidget(sub)

        # 每隻貓的飽足度、水分：貓多的時候可以左右滑動（滾輪也可以）看全部的貓
        strip = QWidget()
        strip.setStyleSheet("background: transparent;")
        badges = QHBoxLayout(strip)
        badges.setContentsMargins(2, 2, 2, 2)
        badges.setSpacing(8)
        badges.addStretch(1)
        self.badges = []
        for c in app.cats:
            b = HungerBadge(app, c)
            self.badges.append(b)
            badges.addWidget(b)
        badges.addStretch(1)
        self.badge_scroll = BadgeScroll()
        self.badge_scroll.setWidget(strip)
        self.badge_scroll.setWidgetResizable(True)
        self.badge_scroll.setFixedHeight(HungerBadge.H + 22)
        self.badge_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.badge_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        root.addWidget(self.badge_scroll)

        row = QHBoxLayout()
        row.addWidget(QLabel("放好後叫誰來吃："))
        self.who = QComboBox()
        self.who.addItem("🐾 誰餓誰來吃", None)
        for c in app.cats:
            self.who.addItem(QIcon(app.cat_face(c.look, 24)), c.look.name, c)
        if target in app.cats:
            self.who.setCurrentIndex(app.cats.index(target) + 1)
        row.addWidget(self.who)
        row.addStretch(1)
        self.status = QLabel("")
        self.status.setFont(cute_font(13))
        self.status.setStyleSheet("color: #c9546f;")
        row.addWidget(self.status)
        root.addLayout(row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        grid_host = QWidget()
        grid_host.setStyleSheet("background: transparent;")
        self.grid = QGridLayout(grid_host)
        self.grid.setSpacing(10)
        scroll.setWidget(grid_host)
        root.addWidget(scroll, 1)
        self.fill_grid()

        bottom = QHBoxLayout()
        self.extra = bottom                     # 自訂食物的按鈕會加在這裡
        bottom.addStretch(1)
        close = QPushButton("關閉")
        close.clicked.connect(self.accept)
        bottom.addWidget(close)
        root.addLayout(bottom)

        self.timer = QTimer(self)
        self.timer.timeout.connect(lambda: [b.update() for b in self.badges])
        self.timer.start(500)

    def kinds(self):
        return menu_kinds()

    def fill_grid(self):
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w:
                w.deleteLater()
        for i, k in enumerate(self.kinds()):
            self.grid.addWidget(FoodCard(k, self.pick, self.forget), i // 4, i % 4)
        n = len(self.kinds())
        add = AddCard(self.make_own)
        self.grid.addWidget(add, n // 4, n % 4)

    def make_own(self):
        from custom_food import CustomFoodDialog
        dlg = CustomFoodDialog(self.app)
        if dlg.exec():
            self.fill_grid()
            self.status.setText("新料理加進菜單了！")

    def forget(self, kind):
        from PySide6.QtWidgets import QMessageBox
        if QMessageBox.question(self, "喵喵食堂", f"要把「{FOODS[kind]['name']}」從菜單拿掉嗎？") == QMessageBox.Yes:
            self.app.delete_custom_food(kind)
            self.fill_grid()

    def pick(self, kind):
        self.picked = kind
        if self.on_pick:                        # 不關視窗：放好一個還可以再點
            self.on_pick(kind)
        else:
            self.accept()
