"""
toybox.py — 玩具箱：跟喵喵食堂一樣一格一格的卡片，寫著貓咪會怎麼玩

點一張卡片，滑鼠指標變成那個玩具，再點桌面上想放的地方就放下去。
玩具箱不會自己關起來，可以一直挑、一直放，放完按「關閉」。
同一種玩具有好幾種款式的話，卡片左右會有箭頭可以切換；卡片下面的小圓點可以換顏色（都會記住上次選的）。
"""
import time

from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor, QPen
from PySide6.QtWidgets import (QDialog, QWidget, QLabel, QPushButton, QComboBox, QGridLayout, QHBoxLayout,
                               QVBoxLayout, QScrollArea, QFrame)

from toy_render import TOYS, TOY_ORDER, TOY_COLORS, paint_toy, family, styles
import food_render  # noqa: F401  自動餵食機（食物）也放在玩具箱裡
from food import cute_font, INK, PINK

# 卡片上的小標籤和「貓咪會怎麼玩」（完整說明放在滑鼠提示裡）
PLAY = {
    "cat_tree": ("爬高高", "跳上平台坐高高、鑽進貓屋探頭，還會磨爪"),
    "shelf": ("跳高高", "放在任何高度，跳上去坐著打盹；上面也能擺其他玩具、食物"),
    "hammock": ("吊床", "放在任何高度，跳上去踩踩布面，躺著晃呀晃睡午覺"),
    "feeder": ("自動出飯", "走過去就「叮！」掉一份飼料到盤子裡，放著不用管"),
    "castle": ("彈彈溜溜", "跳進彈跳區彈彈彈，爬上塔頂從溜滑梯咻～地溜下來"),
    "perch": ("看風景", "放在任何高度，趴在裡面看外面；小鳥飛過會咔咔咔"),
    "swing": ("盪鞦韆", "跳上座位前後盪呀盪；點一下座位幫牠推一把"),
    "robot": ("兜風、吸便便", "自己到處跑；沒有貓砂盆時會先去把地上的便便吸掉；貓咪會跳上去坐著兜風"),
    "plush": ("抱著睡、叼著跑、搶娃娃", "想睡覺時有機會抱著娃娃睡、頭靠在娃娃上睡；平常叼著跑、拖著走；兩隻貓會一左一右搶"),
    "costume": ("穿造型衣", "鑽進去穿上，站起來搖搖擺擺地走；至少穿 2 分鐘，脫下來留給下一隻貓"),
    "cannon": ("發射！", "跳進砲口被射出去，畫弧線飛過天空；拖砲管調角度、滾滾輪調力度"),
    "balloon": ("撞氣球", "放在任何高度飄著；被大砲射出來的貓咪撞到就砰地破掉"),
    "skate": ("兜風", "坐上去用後腳蹬，咻～地滑出去；點一下也能推牠"),
    "bubble": ("拍泡泡", "抬頭看泡泡，站起來揮爪拍，拍破會啵一聲"),
    "aquarium": ("看魚", "坐在旁邊盯著魚看，偶爾伸手撥玻璃嚇魚"),
    "bed": ("睡覺", "跳進去踩踩，然後縮成一團呼呼大睡"),
    "fountain": ("喝水", "口渴就來低頭喝水；吃了乾乾會比較渴，要吃喝均衡"),
    "box": ("躲躲", "跳進去蓋子就關上，不時頂開蓋子探頭出來"),
    "blanket": ("踏奶", "在上面踩踩踏奶，踩夠了就躺下來睡"),
    "cushion": ("發呆", "跳上去踩一踩，坐著發呆或打個盹"),
    "scratcher": ("磨爪", "站起來用前爪抓抓抓，頂上的小球會晃"),
    "yarn": ("追追", "壓低身體撲過去一拍，滾走了再追上去"),
    "mouse": ("狩獵", "埋伏、偷襲，然後一路追著小老鼠拍"),
    "wand": ("逗逗", "用後腳站起來，對著晃來晃去的羽毛揮爪"),
    "grass": ("嗨嗨", "聞一聞咬兩口，開心到冒愛心或翻跟斗"),
    "tunnel": ("穿梭", "從一頭衝進去、另一頭跑出來，有時躲著不出來"),
    "wheel": ("跑跑", "跳進輪子裡狂奔，輪子跟著轉，跑累了再出來"),
    "sunbeam": ("曬太陽", "伸個懶腰，躺在暖暖的陽光裡睡午覺"),
    "litter": ("上廁所", "想便便就會跑進來，不會亂大；記得常鏟屎"),
    "scoop": ("鏟屎用", "點一下拿起來（指標變成貓砂鏟），點便便或貓砂盆就鏟；點別的地方就放在那裡"),
}

SIZES = (("標準大小", 1.0), ("小一點 75%", 0.75), ("大一點 125%", 1.25), ("超大 150%", 1.5))


class ToyCard(QFrame):
    """玩具箱的一格：玩具圖 + 名字 + 小標籤 + 貓咪會怎麼玩；有好幾種款式的話左右可以切換"""

    ARROW = 22

    SWATCH = 12

    def __init__(self, kind, on_pick, placed=0, on_style=None, color=None, on_color=None):
        super().__init__()
        self.color = color
        self.on_color = on_color
        self.fam = family(kind)
        self.styles = styles(self.fam)
        self.kind = kind if kind in self.styles else self.styles[0]
        self.on_pick = on_pick
        self.on_style = on_style
        self.placed = placed
        self.hover = False
        self.t0 = time.monotonic()
        self.setFixedSize(176, (250 if len(self.styles) > 1 else 232) + 22)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self.setToolTip(TOYS[self.kind]["desc"])

    def arrow_rects(self):
        """左右切換款式的箭頭（只有一種款式的話沒有）"""
        if len(self.styles) < 2:
            return None, None
        a = self.ARROW
        y = 4 + 32 + 92 / 2 - a / 2
        return QRectF(8, y, a, a), QRectF(self.width() - 8 - a, y, a, a)

    def swatch_rects(self):
        """換顏色的小圓點（在玩具圖下面一排）"""
        if TOYS[self.kind].get("no_color"):            # 自動餵食機：不能換顏色
            return []
        n = len(TOY_COLORS)
        gap = 2.5
        w = n * self.SWATCH + (n - 1) * gap
        x0 = (self.width() - w) / 2
        y = 4 + 32 + 92 + 6
        return [QRectF(x0 + i * (self.SWATCH + gap), y, self.SWATCH, self.SWATCH) for i in range(n)]

    def switch(self, step):
        i = (self.styles.index(self.kind) + step) % len(self.styles)
        self.kind = self.styles[i]
        self.setToolTip(TOYS[self.kind]["desc"])
        if self.on_style:
            self.on_style(self.fam, self.kind)
        self.update()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(60)

    def mouseMoveEvent(self, e):
        for rr, (label, col) in zip(self.swatch_rects(), TOY_COLORS):
            if rr.adjusted(-1.5, -4, 1.5, 4).contains(e.position()):
                self.setToolTip(f"換顏色：{label}")
                return
        self.setToolTip(TOYS[self.kind]["desc"])

    def enterEvent(self, _):
        self.hover = True
        self.update()

    def leaveEvent(self, _):
        self.hover = False
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or not self.rect().contains(e.position().toPoint()):
            return
        left, right = self.arrow_rects()
        pos = e.position()
        for rr, (label, col) in zip(self.swatch_rects(), TOY_COLORS):
            if rr.adjusted(-1.5, -4, 1.5, 4).contains(pos):
                self.color = col
                if self.on_color:
                    self.on_color(self.fam, col)
                self.update()
                return
        if left is not None and left.adjusted(-6, -10, 6, 10).contains(pos):
            self.switch(-1)
        elif right is not None and right.adjusted(-6, -10, 6, 10).contains(pos):
            self.switch(1)
        else:
            self.on_pick(self.kind)

    def paintEvent(self, _):
        sp = TOYS[self.kind]
        tag, play = PLAY.get(self.fam, ("玩具", sp["desc"]))
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(4, 4, self.width() - 8, self.height() - 8)
        if self.hover:
            r.translate(0, -2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 22))
        p.drawRoundedRect(r.translated(0, 3), 16, 16)
        p.setBrush(QColor("#ffffff") if not self.hover else QColor("#fff0f4"))
        p.setPen(QPen(PINK if self.hover else QColor("#f3d3c2"), 2, Qt.SolidLine if self.hover else Qt.DashLine))
        p.drawRoundedRect(r, 16, 16)
        # 小標籤（右上角）
        p.setFont(cute_font(11))
        tw = p.fontMetrics().horizontalAdvance(tag) + 14
        tr = QRectF(r.right() - tw - 6, r.top() + 8, tw, 20)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#cdeccf"))
        p.drawRoundedRect(tr, 10, 10)
        p.setPen(QColor("#3f7a4a"))
        p.drawText(tr, Qt.AlignCenter, tag)
        # 桌面上已經放了幾個（左上角）
        if self.placed:
            txt = f"已放 {self.placed}"
            tw = p.fontMetrics().horizontalAdvance(txt) + 14
            pr = QRectF(r.left() + 6, r.top() + 8, tw, 20)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#ffe08a"))
            p.drawRoundedRect(pr, 10, 10)
            p.setPen(QColor("#8a6420"))
            p.drawText(pr, Qt.AlignCenter, txt)
        # 玩具
        area = QRectF(r.left() + 12, r.top() + 32, r.width() - 24, 92)
        k = min(area.width() / sp["w"], area.height() / sp["h"], 2.4)
        st = {"poops": 0} if self.kind == "litter" else {}
        p.save()
        p.translate(area.center().x() - sp["w"] * k / 2, area.bottom() - sp["h"] * k)
        paint_toy(p, self.kind, k, False, st, time.monotonic() - self.t0, color=self.color)
        p.restore()
        # 換顏色的小圓點（原色那顆畫成彩虹）
        for rr, (label, col) in zip(self.swatch_rects(), TOY_COLORS):
            if col is None:
                from PySide6.QtGui import QConicalGradient
                g = QConicalGradient(rr.center(), 90)
                for i, c in enumerate(("#f4a3b8", "#f6d77a", "#9fd9bf", "#9cc8ea", "#b6a6de", "#f4a3b8")):
                    g.setColorAt(i / 5, QColor(c))
                p.setBrush(g)
            else:
                p.setBrush(QColor(col))
            chosen = (self.color or None) == col
            p.setPen(QPen(QColor("#c9546f") if chosen else QColor(0, 0, 0, 50), 2.2 if chosen else 1))
            p.drawEllipse(rr.adjusted(-1, -1, 1, 1) if chosen else rr)
        r.translate(0, 22)
        extra = 0
        left, right = self.arrow_rects()
        if left is not None:
            # 左右箭頭 + 「款式 1/2・經典三層」
            for rr, ch in ((left, "◀"), (right, "▶")):
                p.setPen(QPen(PINK, 1.5))
                p.setBrush(QColor(255, 255, 255, 235))
                p.drawEllipse(rr)
                p.setPen(QColor("#c9546f"))
                p.setFont(cute_font(10))
                p.drawText(rr.adjusted(0, -1, 0, -1), Qt.AlignCenter, ch)
            i = self.styles.index(self.kind)
            p.setFont(cute_font(11))
            p.setPen(QColor("#8c6fc0"))
            p.drawText(QRectF(r.left(), r.top() + 126, r.width(), 18), Qt.AlignCenter,
                       f"款式 {i + 1}/{len(self.styles)}・{sp.get('style', '')}")
            extra = 18
        # 名字
        p.setFont(cute_font(16))
        p.setPen(INK)
        p.drawText(QRectF(r.left(), r.top() + 128 + extra, r.width(), 24), Qt.AlignCenter,
                   f"{sp['emoji']} {sp['name']}")
        # 貓咪會怎麼玩
        p.setFont(cute_font(11, False))
        p.setPen(QColor("#c9546f"))
        p.drawText(QRectF(r.left(), r.top() + 154 + extra, r.width(), 16), Qt.AlignCenter, "貓咪會…")
        p.setPen(INK)
        p.drawText(QRectF(r.left() + 12, r.top() + 170 + extra, r.width() - 24, 48),
                   Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, play)
        p.end()


class ToyBoxDialog(QDialog):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.picked = None                      # 最後點的玩具
        self.picked_color = None                # 選的顏色（None = 原色）
        self.on_pick = None                     # 點了玩具要做什麼（app 設定：開始放東西，視窗不關）
        self.setWindowTitle("🧸 玩具箱")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.resize(820, 700)
        self.setStyleSheet("""
            QDialog { background: #f3fbef; }
            QLabel { color: #5b4140; }
            QComboBox { background: #ffffff; border: 2px solid #b9e0bd; border-radius: 10px; padding: 3px 10px;
                        color: #5b4140; min-width: 120px; }
            QPushButton { background: #ffdbe5; border: 2px solid #f3a6b8; border-radius: 12px; padding: 5px 16px;
                          color: #8c3d55; font-weight: bold; }
            QPushButton:hover { background: #ffc7d6; }
            QPushButton:disabled { background: #eeeeee; border-color: #dddddd; color: #aaaaaa; }
            QScrollArea { border: none; background: transparent; }
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        title = QLabel("🧸 喵喵玩具箱 🧶")
        title.setFont(cute_font(26))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("color: #4f9a5c;")
        root.addWidget(title)
        sub = QLabel("～ 選好款式（◀ ▶）和顏色（小圓點），點玩具，再點桌面上想放的地方；可以一直放，放完按關閉 ～")
        sub.setFont(cute_font(13, False))
        sub.setAlignment(Qt.AlignCenter)
        root.addWidget(sub)

        row = QHBoxLayout()
        row.addWidget(QLabel("放下去的大小："))
        self.size_box = QComboBox()
        for label, v in SIZES:
            self.size_box.addItem(label, v)
        row.addWidget(self.size_box)
        tip = QLabel("（放好後也能滾滾輪或拉右上角的把手調整）")
        tip.setFont(cute_font(11, False))
        row.addWidget(tip)
        row.addStretch(1)
        root.addLayout(row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        host = QWidget()
        host.setStyleSheet("background: transparent;")
        grid = self.grid = QGridLayout(host)
        grid.setSpacing(10)
        counts = self.placed_counts()
        chosen = app.cfg.get("toy_styles", {})
        colors = app.cfg.get("toy_colors", {})
        valid = {c for _, c in TOY_COLORS}
        for i, k in enumerate(TOY_ORDER):
            kind = chosen.get(k, k) if chosen.get(k, k) in TOYS else k        # 上次選的款式
            col = colors.get(k) if colors.get(k) in valid else None          # 上次選的顏色
            grid.addWidget(ToyCard(kind, self.pick, counts.get(k, 0), self.remember_style, col, self.remember_color),
                           i // 4, i % 4, Qt.AlignTop)
        scroll.setWidget(host)
        root.addWidget(scroll, 1)

        bottom = QHBoxLayout()
        self.info = QLabel()
        self.info.setFont(cute_font(13))
        bottom.addWidget(self.info)
        bottom.addStretch(1)
        self.clear_btn = QPushButton("🧺 全部收起來")
        self.clear_btn.clicked.connect(self.remove_all)
        bottom.addWidget(self.clear_btn)
        close = QPushButton("關閉")
        close.clicked.connect(self.reject)
        bottom.addWidget(close)
        root.addLayout(bottom)
        self.refresh()

    def refresh(self):
        n = len(self.app.toys)
        self.info.setText(f"桌面上有 {n} 個玩具" if n else "桌面上還沒有玩具喔")
        self.clear_btn.setEnabled(bool(n))

    def remember_color(self, fam, color):
        self.app.cfg.setdefault("toy_colors", {})[fam] = color
        self.app.save_soon()

    def remember_style(self, fam, kind):
        self.app.cfg.setdefault("toy_styles", {})[fam] = kind
        self.app.save_soon()

    def size_for(self, kind):
        return TOYS[kind].get("default_size", 1.0) * (self.size_box.currentData() or 1.0)

    def pick(self, kind):
        self.picked = kind
        card = next((c for c in self.findChildren(ToyCard) if c.kind == kind), None)
        self.picked_color = card.color if card else None
        if self.on_pick:                        # 不關視窗：放好一個還可以再挑
            self.on_pick(kind, self.picked_color)
        else:
            self.accept()

    def placed_counts(self):
        counts = {}
        for t in self.app.toys:
            counts[t.family] = counts.get(t.family, 0) + 1
        for f in self.app.foods:                          # 自動餵食機（是食物，但放在玩具箱）
            if f.permanent:
                counts["feeder"] = counts.get("feeder", 0) + 1
        return counts

    def placed_changed(self):
        """桌面上的玩具變了：更新卡片上的「已放 n」"""
        counts = self.placed_counts()
        for c in self.findChildren(ToyCard):
            c.placed = counts.get(c.fam, 0)
            c.update()
        self.refresh()

    def remove_all(self):
        for t in list(self.app.toys):
            self.app.remove_toy(t)
        self.placed_changed()
