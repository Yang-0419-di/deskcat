"""設定視窗：選品種、花紋、顏色，旁邊有即時預覽。"""
import copy
import random
import time

from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtGui import QPainter, QColor, QLinearGradient
from PySide6.QtWidgets import (QDialog, QWidget, QLabel, QLineEdit, QComboBox, QPushButton, QToolButton,
                               QSlider, QSpinBox, QHBoxLayout, QVBoxLayout, QFormLayout, QColorDialog,
                               QButtonGroup, QDialogButtonBox)

from cat_render import (CatLook, BREEDS, PATTERNS, COAT_COLORS, EYE_COLORS, build_rig, paint_cat,
                        CANVAS_W, CANVAS_H, random_look)


class Preview(QWidget):
    """會輪流走路、坐著、睡覺的預覽"""
    POSES = [("walk", 3.2), ("sit", 3.0), ("run", 1.6), ("sit", 1.5), ("sleep", 3.0)]

    def __init__(self, look):
        super().__init__()
        self.look = look
        self.t0 = time.monotonic()
        self.setMinimumSize(300, 250)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(33)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0, QColor("#e9f1f8"))
        g.setColorAt(1, QColor("#cfdbe7"))
        p.fillRect(self.rect(), g)
        t = time.monotonic() - self.t0
        total = sum(d for _, d in self.POSES)
        k = t % total
        pose = "sit"
        for name, d in self.POSES:
            if k < d:
                pose = name
                break
            k -= d
        eyes = "happy" if pose == "sit" and int(t) % 9 == 4 else None
        rig = build_rig(self.look, pose, t, phase=t * (6 if pose == "run" else 3.5), eyes=eyes,
                        look_vec=(0.6, 0.2))
        sc = min(self.width() / CANVAS_W, self.height() / CANVAS_H) * 0.95
        p.translate((self.width() - CANVAS_W * sc) / 2, (self.height() - CANVAS_H * sc) / 2)
        paint_cat(p, self.look, rig, sc, False)
        p.end()


class Swatches(QWidget):
    """一排色票 + 自訂按鈕"""

    def __init__(self, colors, on_pick, allow_auto=False):
        super().__init__()
        self.on_pick = on_pick
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(3)
        self.group = QButtonGroup(self)
        self.buttons = {}
        if allow_auto:
            b = QToolButton()
            b.setText("自動")
            b.setCheckable(True)
            b.setToolTip("依主色自動搭配")
            b.clicked.connect(lambda: self.on_pick(""))
            self.group.addButton(b)
            self.buttons[""] = b
            lay.addWidget(b)
        for name, hexc in colors:
            b = QToolButton()
            b.setCheckable(True)
            b.setToolTip(name)
            b.setFixedSize(QSize(24, 24))
            b.setStyleSheet(
                f"QToolButton{{background:{hexc};border:1px solid #8a7f78;border-radius:12px;}}"
                f"QToolButton:checked{{border:3px solid #2f6fd6;}}")
            b.clicked.connect(lambda _=False, c=hexc: self.on_pick(c))
            self.group.addButton(b)
            self.buttons[hexc.lower()] = b
            lay.addWidget(b)
        self.custom = QToolButton()
        self.custom.setText("自訂…")
        self.custom.setCheckable(True)
        self.custom.clicked.connect(self.pick_custom)
        self.group.addButton(self.custom)
        lay.addWidget(self.custom)
        lay.addStretch()
        self.current = ""

    def pick_custom(self):
        c = QColorDialog.getColor(QColor(self.current or "#f0a04b"), self, "選擇顏色")
        if c.isValid():
            self.on_pick(c.name())
        else:
            self.select(self.current)

    def select(self, hexc):
        self.current = hexc
        b = self.buttons.get((hexc or "").lower())
        if b is None:
            b = self.custom
            self.custom.setStyleSheet(f"QToolButton{{background:{hexc};}}" if hexc else "")
        else:
            self.custom.setStyleSheet("")
        b.setChecked(True)


class CatSettingsDialog(QDialog):
    def __init__(self, look: CatLook, cfg):
        super().__init__()
        self.setWindowTitle("貓咪設定")
        self.setWindowFlag(Qt.WindowStaysOnTopHint)
        self.look = copy.deepcopy(look)
        self.cfg = cfg

        self.preview = Preview(self.look)

        self.name = QLineEdit(self.look.name)
        self.name.textChanged.connect(lambda s: setattr(self.look, "name", s.strip() or "咪咪"))

        self.breed = QComboBox()
        for key, b in BREEDS.items():
            self.breed.addItem(b["name"], key)
        self.breed.setCurrentIndex(list(BREEDS).index(self.look.breed))
        self.breed.currentIndexChanged.connect(self.on_breed)

        self.pattern = QComboBox()
        for key, name in PATTERNS.items():
            self.pattern.addItem(name, key)
        self.pattern.setCurrentIndex(list(PATTERNS).index(self.look.pattern))
        self.pattern.currentIndexChanged.connect(self.on_pattern)

        self.main_sw = Swatches(COAT_COLORS, self.set_main)
        self.pat_sw = Swatches(COAT_COLORS, self.set_pat, allow_auto=True)
        self.eye_sw = Swatches(EYE_COLORS, self.set_eye)
        self.main_label = QLabel()
        self.pat_label = QLabel()
        # 緬因貓才有的兩排：鬃毛（脖子那圈、胸前、肚子、腳）和雜色（條紋中間的淡色塊、胸前的 V）
        light = [("奶油白", "#f6e6c4"), ("米白", "#f4f3ef"), ("淡杏", "#f4dcc2"), ("淡金", "#efbd78")]
        self.mane_sw = Swatches(light + COAT_COLORS, self.set_mane, allow_auto=True)
        self.acc_sw = Swatches(light + COAT_COLORS, self.set_acc, allow_auto=True)
        for sw in (self.mane_sw, self.acc_sw):
            sw.buttons[""].setToolTip("用品種預設的顏色")
        self.mane_label = QLabel("鬃毛顏色")
        self.acc_label = QLabel("雜色")

        self.size = QSlider(Qt.Horizontal)
        self.size.setRange(50, 220)
        self.size.setValue(int(self.look.size * 100))
        self.size_label = QLabel()
        self.size.valueChanged.connect(self.on_size)
        size_row = QHBoxLayout()
        size_row.addWidget(self.size)
        size_row.addWidget(self.size_label)

        self.sleep = QSpinBox()
        self.sleep.setRange(10, 3600)
        self.sleep.setSuffix(" 秒")
        self.sleep.setValue(int(cfg.get("sleep_after", 90)))

        dice = QPushButton("🎲 隨機一隻")
        dice.clicked.connect(self.randomize)
        reseed = QPushButton("換一種斑紋分布")
        reseed.clicked.connect(self.reseed)
        extra = QHBoxLayout()
        extra.addWidget(dice)
        extra.addWidget(reseed)
        extra.addStretch()

        form = QFormLayout()
        form.addRow("名字", self.name)
        form.addRow("品種", self.breed)
        form.addRow("花紋", self.pattern)
        form.addRow(self.main_label, self.main_sw)
        form.addRow(self.pat_label, self.pat_sw)
        form.addRow(self.mane_label, self.mane_sw)
        form.addRow(self.acc_label, self.acc_sw)
        form.addRow("眼睛顏色", self.eye_sw)
        form.addRow("大小", size_row)
        form.addRow("沒碰電腦多久後睡覺", self.sleep)
        form.addRow(extra)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("確定")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        right = QVBoxLayout()
        right.addLayout(form)
        right.addStretch()
        right.addWidget(buttons)
        root = QHBoxLayout(self)
        root.addWidget(self.preview, 1)
        root.addLayout(right, 1)
        self.resize(1000, 420)
        self.refresh()

    # ---- 事件
    def on_breed(self):
        self.look.breed = self.breed.currentData()
        if self.look.breed == "siamese":       # 暹羅貓自動套用經典配色
            self.look.pattern, self.look.main_color = "point", "#f3e3c8"
            self.look.pattern_color, self.look.eye_color = "#4a3428", "#6fb3e8"
        for k, v in BREEDS[self.look.breed].get("preset", {}).items():   # 新品種也自動套用代表配色（之後還能改）
            setattr(self.look, k, v)
        self.look.mane_color = self.look.accent_color = ""             # 鬃毛色、雜色回到品種預設
        self.refresh()

    def on_pattern(self):
        self.look.pattern = self.pattern.currentData()
        if self.look.pattern == "calico" and self.look.main_color.lower() in ("#f7f4ee", "#2f2b2d"):
            self.look.main_color = "#f0a04b"
        self.refresh()

    def set_main(self, c):
        self.look.main_color = c
        self.refresh()

    def set_pat(self, c):
        self.look.pattern_color = c
        self.refresh()

    def set_mane(self, c):
        self.look.mane_color = c
        self.refresh()

    def set_acc(self, c):
        self.look.accent_color = c
        self.refresh()

    def set_eye(self, c):
        self.look.eye_color = c
        self.refresh()

    def on_size(self, v):
        self.look.size = v / 100
        self.size_label.setText(f"{v}%")

    def randomize(self):
        new = random_look()
        new.name = self.look.name
        new.size = self.look.size
        self.look.__dict__.update(new.__dict__)
        self.refresh()

    def reseed(self):
        self.look.seed = random.randint(1, 10_000_000)
        self.refresh()

    def refresh(self):
        for w, val in ((self.breed, list(BREEDS).index(self.look.breed)),
                       (self.pattern, list(PATTERNS).index(self.look.pattern))):
            w.blockSignals(True)
            w.setCurrentIndex(val)
            w.blockSignals(False)
        pat = self.look.pattern
        self.main_label.setText({"calico": "斑塊顏色 1", "point": "身體顏色"}.get(pat, "毛色"))
        self.pat_label.setText({"tabby": "條紋顏色", "calico": "斑塊顏色 2", "point": "重點色（臉耳腳尾）"}
                               .get(pat, "花紋顏色"))
        self.pat_sw.setEnabled(pat in ("tabby", "calico", "point"))
        panda = bool(BREEDS[self.look.breed].get("redpanda"))           # 小貓熊：毛色＋深色（腳、肚子）
        self.pattern.setEnabled(not panda)
        if panda:
            self.main_label.setText("毛色（背、尾巴）")
            self.pat_label.setText("深色（腳、肚子）")
            self.pat_sw.setEnabled(True)
        sprite = BREEDS[self.look.breed].get("sprite")                  # 照參考圖畫的品種（布偶貓、緬因貓）：花紋固定，換毛色、花紋色、眼睛
        coon = BREEDS[self.look.breed].get("coon_style") == "ref" and not sprite   # 舊的向量緬因貓：四種顏色分開設定
        for w in (self.mane_label, self.mane_sw, self.acc_label, self.acc_sw):
            w.setVisible(coon)
        if sprite:
            self.pattern.setEnabled(False)
            self.pat_sw.setEnabled(True)
            if sprite in ("ragdoll", "milkrag"):
                self.main_label.setText("底色（身體）")
                self.pat_label.setText("重點色（臉、耳朵、尾巴）")
            elif sprite == "fox":
                self.main_label.setText("毛色（橘毛）")
                self.pat_label.setText("深色（毛的陰影）")
            else:
                self.main_label.setText("毛色（底毛）")
                self.pat_label.setText("條紋顏色")
        if coon:
            self.main_label.setText("身體＋臉")
            self.pat_label.setText("條紋顏色")
            self.pat_sw.setEnabled(True)
            self.mane_sw.select(self.look.mane_color)
            self.acc_sw.select(self.look.accent_color)
        self.main_sw.select(self.look.main_color)
        self.pat_sw.select(self.look.pattern_color)
        self.eye_sw.select(self.look.eye_color)
        self.size_label.setText(f"{int(self.look.size * 100)}%")
        self.preview.look = self.look
        self.preview.update()

    # ---- 結果
    def result_look(self):
        return self.look

    def sleep_after(self):
        return self.sleep.value()
