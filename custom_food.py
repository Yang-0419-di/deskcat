"""
custom_food.py — 自己做料理：上傳一張圖片，自動轉成跟程式一樣的貼紙畫風

轉換步驟（全部在電腦上做，不用連網）：
  1. 縮小到 160 像素以內
  2. 去背：有透明背景就直接用；沒有的話，從圖片四周找背景色，把相連的相近顏色去掉
  3. 只留下最大的一塊、把中間的小洞補起來、邊緣修圓滑
  4. 顏色簡化成幾種平塗色（k-means），稍微調亮、調粉嫩一點
  5. 加上跟貓咪一樣的深色描邊、左上角的亮面
轉好的圖存在設定資料夾的 custom_foods 裡，菜單和桌面上都會用它。
"""
import math
import os
import random
import time
from collections import deque

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF
from PySide6.QtGui import (QImage, QPainter, QColor, QPixmap, QRadialGradient, QFont, QPainterPath)
from PySide6.QtWidgets import (QDialog, QLabel, QLineEdit, QSlider, QComboBox, QPushButton, QFileDialog,
                               QHBoxLayout, QVBoxLayout, QFormLayout, QWidget, QMessageBox)

import food_render
from food_render import FOODS
from toy_render import _shadow, _pen, _fill
from food_render import _plate

WORK = 150          # 處理時的最大邊長（像素）
OUT_PAD = 10


# ---------------------------------------------------------------- 圖片處理
def _rgb(img, x, y):
    c = img.pixel(x, y)
    return (c >> 16) & 255, (c >> 8) & 255, c & 255, (c >> 24) & 255


def _dist(a, b):
    return math.sqrt((a[0] - b[0]) ** 2 * 0.3 + (a[1] - b[1]) ** 2 * 0.59 + (a[2] - b[2]) ** 2 * 0.11) * 1.7


def make_mask(img, tolerance=40):
    """回傳 w*h 的 0/1 清單：1 = 食物本體"""
    w, h = img.width(), img.height()
    px = [_rgb(img, x, y) for y in range(h) for x in range(w)]
    transparent = sum(1 for c in px if c[3] < 128)
    if transparent > w * h * 0.03:                       # 已經去背的 PNG
        return [1 if c[3] >= 128 else 0 for c in px], px
    # 背景色：圖片四周的像素
    border = [i for i in range(w)] + [(h - 1) * w + i for i in range(w)] + \
             [y * w for y in range(h)] + [y * w + w - 1 for y in range(h)]
    seeds = [px[i] for i in border]
    # 找四周最常見的幾種顏色當背景
    buckets = {}
    for c in seeds:
        k = (c[0] // 24, c[1] // 24, c[2] // 24)
        buckets.setdefault(k, []).append(c)
    bgs = []
    for k, cs in sorted(buckets.items(), key=lambda kv: -len(kv[1]))[:3]:
        if len(cs) > len(seeds) * 0.08:
            n = len(cs)
            bgs.append((sum(c[0] for c in cs) / n, sum(c[1] for c in cs) / n, sum(c[2] for c in cs) / n))
    bg = [0] * (w * h)
    q = deque()
    if not bgs:
        return [1] * (w * h), px
    for i in border:
        if any(_dist(px[i], b) < tolerance for b in bgs):
            bg[i] = 1
            q.append(i)
    while q:                                             # 從四周往內擴散
        i = q.popleft()
        x, y = i % w, i // w
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h:
                j = ny * w + nx
                if bg[j]:
                    continue
                d_bg = min(_dist(px[j], b) for b in bgs)
                # 很像背景色就算背景；稍微像（例如影子）的話，要跟旁邊的背景很接近才算
                if d_bg < tolerance or (d_bg < tolerance * 1.8 and _dist(px[j], px[i]) < tolerance * 0.4):
                    bg[j] = 1
                    q.append(j)
    # 食物中間的洞（例如甜甜圈）：被包住、但顏色跟背景很像的大塊區域也算背景
    seen = bg[:]
    for s in range(w * h):
        if seen[s] or min(_dist(px[s], b) for b in bgs) >= tolerance * 0.8:
            continue
        comp, q = [], deque([s])
        seen[s] = 1
        while q:
            i = q.popleft()
            comp.append(i)
            x, y = i % w, i // w
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < w and 0 <= ny < h:
                    j = ny * w + nx
                    if not seen[j] and min(_dist(px[j], b) for b in bgs) < tolerance * 0.8:
                        seen[j] = 1
                        q.append(j)
        if len(comp) > w * h * 0.006:
            for i in comp:
                bg[i] = 1
    return [0 if b else 1 for b in bg], px


def clean_mask(mask, w, h):
    """只留最大的一塊、補洞、修圓滑"""
    seen = [0] * (w * h)
    best = []
    for s in range(w * h):
        if mask[s] and not seen[s]:
            comp = []
            q = deque([s])
            seen[s] = 1
            while q:
                i = q.popleft()
                comp.append(i)
                x, y = i % w, i // w
                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if 0 <= nx < w and 0 <= ny < h:
                        j = ny * w + nx
                        if mask[j] and not seen[j]:
                            seen[j] = 1
                            q.append(j)
            if len(comp) > len(best):
                best = comp
    m = [0] * (w * h)
    for i in best:
        m[i] = 1
    # 補洞：從外面碰不到的空白都算本體
    out = [0] * (w * h)
    q = deque()
    for i in list(range(w)) + [(h - 1) * w + i for i in range(w)] + [y * w for y in range(h)] + \
            [y * w + w - 1 for y in range(h)]:
        if not m[i] and not out[i]:
            out[i] = 1
            q.append(i)
    while q:
        i = q.popleft()
        x, y = i % w, i // w
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h:
                j = ny * w + nx
                if not m[j] and not out[j]:
                    out[j] = 1
                    q.append(j)
    # 只補小洞（雜點）；大的洞（甜甜圈中間）留著
    area = sum(m)
    holes = [0] * (w * h)
    for s in range(w * h):
        if m[s] or out[s] or holes[s]:
            continue
        comp, q = [], deque([s])
        holes[s] = 1
        while q:
            i = q.popleft()
            comp.append(i)
            x, y = i % w, i // w
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < w and 0 <= ny < h:
                    j = ny * w + nx
                    if not m[j] and not out[j] and not holes[j]:
                        holes[j] = 1
                        q.append(j)
        if len(comp) > max(30, area * 0.015):
            for i in comp:
                out[i] = 1
    m = [0 if out[i] else 1 for i in range(w * h)]
    # 修圓滑：3x3 多數決兩次
    for _ in range(2):
        n = m[:]
        for y in range(1, h - 1):
            for x in range(1, w - 1):
                s = sum(m[(y + dy) * w + x + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1))
                n[y * w + x] = 1 if s >= 5 else 0
        m = n
    return m


def kmeans(colors, k, iters=7):
    if not colors:
        return [(200, 150, 100)]
    cs = sorted(colors, key=lambda c: 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2])
    centers = [cs[int((i + 0.5) * len(cs) / k)] for i in range(k)]
    sample = colors if len(colors) < 4000 else random.Random(1).sample(colors, 4000)
    for _ in range(iters):
        sums = [[0, 0, 0, 0] for _ in centers]
        for c in sample:
            j = min(range(len(centers)), key=lambda i: (c[0] - centers[i][0]) ** 2 + (c[1] - centers[i][1]) ** 2
                    + (c[2] - centers[i][2]) ** 2)
            s = sums[j]
            s[0] += c[0]
            s[1] += c[1]
            s[2] += c[2]
            s[3] += 1
        centers = [(s[0] / s[3], s[1] / s[3], s[2] / s[3]) if s[3] else centers[i] for i, s in enumerate(sums)]
    return centers


def _cute(c):
    """顏色調得粉嫩一點：飽和度稍微拉高、亮一點"""
    q = QColor(int(c[0]), int(c[1]), int(c[2]))
    h, s, l, _ = q.getHslF()
    if h < 0:
        h = 0
    s = min(1.0, s * 1.15 + 0.03)
    l = min(0.92, l * 0.88 + 0.12)
    return QColor.fromHslF(h, s, l)


def make_sticker(src: QImage, tolerance=40, ncolors=6):
    """把任何圖片轉成貼紙畫風，回傳有透明背景的 QImage（失敗回傳 None）"""
    if src is None or src.isNull():
        return None
    img = src.convertToFormat(QImage.Format_ARGB32)
    if max(img.width(), img.height()) > WORK:
        img = img.scaled(WORK, WORK, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    w, h = img.width(), img.height()
    mask, px = make_mask(img, tolerance)
    mask = clean_mask(mask, w, h)
    idx = [i for i in range(w * h) if mask[i]]
    if len(idx) < 40:
        return None
    xs, ys = [i % w for i in idx], [i // w for i in idx]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    centers = kmeans([px[i][:3] for i in idx], max(2, min(12, ncolors)))
    pal = [_cute(c) for c in centers]
    labels = {}
    for i in idx:
        c = px[i]
        labels[i] = min(range(len(centers)), key=lambda j: (c[0] - centers[j][0]) ** 2
                        + (c[1] - centers[j][1]) ** 2 + (c[2] - centers[j][2]) ** 2)
    # 去掉零星的小點：3x3 裡最多的那個顏色
    smooth = {}
    for i in idx:
        x, y = i % w, i // w
        cnt = {}
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                j = (y + dy) * w + x + dx
                if j in labels:
                    cnt[labels[j]] = cnt.get(labels[j], 0) + 1
        smooth[i] = max(cnt, key=cnt.get)
    cw, ch = x1 - x0 + 1, y1 - y0 + 1
    flat = QImage(cw, ch, QImage.Format_ARGB32)
    flat.fill(0)
    for i, lab in smooth.items():
        flat.setPixelColor(i % w - x0, i // w - y0, pal[lab])
    # 平均色決定描邊色
    n = len(idx)
    avg = QColor(int(sum(px[i][0] for i in idx) / n), int(sum(px[i][1] for i in idx) / n),
                 int(sum(px[i][2] for i in idx) / n))
    hh, ss, ll, _ = avg.getHslF()
    line = QColor.fromHslF(max(0.0, hh), min(1.0, ss * 0.7), max(0.07, ll * 0.32))
    # 輪廓：把剪影往八個方向偏移畫成深色 = 粗描邊
    sil = QImage(cw, ch, QImage.Format_ARGB32)
    sil.fill(0)
    for i in idx:
        sil.setPixelColor(i % w - x0, i // w - y0, line)
    # 放大兩倍再描邊，邊緣比較圓滑
    flat = flat.scaled(cw * 2, ch * 2, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    sil = sil.scaled(cw * 2, ch * 2, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    cw, ch = cw * 2, ch * 2
    ow = 2.4 * max(cw, ch) / 110
    out = QImage(cw + OUT_PAD * 2, ch + OUT_PAD * 2, QImage.Format_ARGB32)
    out.fill(0)
    p = QPainter(out)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    for k in range(16):
        a = 2 * math.pi * k / 16
        p.drawImage(QPointF(OUT_PAD + ow * math.cos(a), OUT_PAD + ow * math.sin(a)), sil)
    p.drawImage(QPointF(OUT_PAD, OUT_PAD), flat)
    # 亮面（左上）和陰影（右下），只畫在食物上面
    p.setCompositionMode(QPainter.CompositionMode_SourceAtop)
    g = QRadialGradient(QPointF(OUT_PAD + cw * 0.3, OUT_PAD + ch * 0.25), max(cw, ch) * 0.45)
    g.setColorAt(0, QColor(255, 255, 255, 70))
    g.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillRect(out.rect(), g)
    g2 = QRadialGradient(QPointF(OUT_PAD + cw * 0.85, OUT_PAD + ch * 1.05), max(cw, ch) * 0.6)
    g2.setColorAt(0, QColor(60, 30, 20, 45))
    g2.setColorAt(1, QColor(60, 30, 20, 0))
    p.fillRect(out.rect(), g2)
    p.end()
    return out


# ---------------------------------------------------------------- 註冊成食物
_IMAGES = {}


def custom_folder(config_path):
    return os.path.join(os.path.dirname(config_path), "custom_foods")


def register(entry, folder):
    """把設定檔裡的一筆自訂料理加進 FOODS"""
    path = os.path.join(folder, entry["file"])
    img = QImage(path)
    if img.isNull():
        return None
    kind = "custom_" + entry["id"]
    _IMAGES[kind] = img
    aspect = img.width() / max(1, img.height())
    ih = 26 if aspect < 1.6 else 26 / (aspect / 1.6)       # 食物本身大概 26 單位高
    iw = ih * aspect
    if iw > 44:
        iw, ih = 44, 44 / aspect
    plate = entry.get("plate", "plate")
    w = max(iw, 30 if plate == "none" else 40) + 8
    h = ih + (8 if plate == "plate" else 12 if plate == "bowl" else 4) + 4
    FOODS[kind] = dict(name=entry["name"], emoji="✨", w=w, h=h, ground=h - 3, value=int(entry.get("value", 20)),
                       bites=3, bite_secs=1.5, act=entry.get("act", "eat"), eat_u=w / 2, tag="自己做的",
                       desc="你自己做的料理！", say=["喀滋喀滋", "（吃吃吃）", "嗯嗯嗯♥"],
                       done=["好好吃～", "謝謝你做的料理♥", "還要！"], custom=True, plate=plate,
                       iw=iw, ih=ih, entry=entry, _kind=kind)
    return kind


def unregister(kind):
    FOODS.pop(kind, None)
    _IMAGES.pop(kind, None)


def draw_custom(p, sp, st, t):
    img = _IMAGES.get(sp.get("_kind"))
    G = sp["ground"]
    cx = sp["w"] / 2
    left = st.get("left", 1.0)
    plate = sp.get("plate", "plate")
    k = math.sqrt(max(0.0, left))                          # 吃掉越多，剩下的越小
    iw, ih = sp["iw"] * k, sp["ih"] * k
    if plate == "plate":
        _plate(p, cx, G, sp["w"] - 6)
        base = G - 3
    elif plate == "bowl":
        _shadow(p, cx, G, (sp["w"] - 6) / 2)
        base = G - 6
    else:
        _shadow(p, cx, G, iw / 2 + 2)
        base = G + 0.5
    if img is not None and left > 0.02:
        p.drawImage(QRectF(cx - iw / 2, base - ih, iw, ih), img)
    if plate == "bowl":                                    # 碗的前面那片蓋住食物下半部
        bw = sp["w"] - 6
        x0 = cx - bw / 2
        body = QPainterPath()
        body.moveTo(x0, G - 10)
        body.lineTo(x0 + bw, G - 10)
        body.quadTo(x0 + bw - 2, G - 3, x0 + bw - 6, G)
        body.lineTo(x0 + 6, G)
        body.quadTo(x0 + 2, G - 3, x0, G - 10)
        body.closeSubpath()
        _fill(p, body, "#ffe08a", "#a87a1a")
        p.setPen(_pen(QColor(255, 255, 255, 140), 2))
        p.drawLine(QPointF(x0 + 5, G - 7), QPointF(x0 + 11, G - 7))


# ---------------------------------------------------------------- 自己做料理的視窗
class StickerPreview(QWidget):
    def __init__(self, title):
        super().__init__()
        self.title = title
        self.img = None
        self.kind = None
        self.setMinimumSize(250, 230)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(QRectF(1, 1, self.width() - 2, self.height() - 2), 16, 16)
        f = QFont()
        f.setFamilies(["Microsoft JhengHei UI", "Microsoft JhengHei", "Noto Sans CJK TC"])
        f.setPixelSize(13)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#c9546f"))
        p.drawText(QRectF(0, 8, self.width(), 20), Qt.AlignCenter, self.title)
        area = QRectF(16, 34, self.width() - 32, self.height() - 50)
        if self.kind and self.kind in FOODS:
            sp = FOODS[self.kind]
            k = min(area.width() / sp["w"], area.height() / sp["h"])
            p.save()
            p.translate(area.center().x() - sp["w"] * k / 2, area.bottom() - sp["h"] * k)
            food_render.paint_food(p, self.kind, k, False, {}, 0.0)
            p.restore()
        elif self.img is not None and not self.img.isNull():
            k = min(area.width() / self.img.width(), area.height() / self.img.height())
            r = QRectF(0, 0, self.img.width() * k, self.img.height() * k)
            r.moveCenter(area.center())
            p.drawImage(r, self.img)
        else:
            p.setPen(QColor("#b9a39b"))
            p.drawText(area, Qt.AlignCenter, "還沒選圖片")
        p.end()


class CustomFoodDialog(QDialog):
    PREVIEW_KIND = "custom__preview"

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.src = None
        self.sticker = None
        self.setWindowTitle("✨ 自己做料理")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.resize(640, 560)
        self.setStyleSheet("""
            QDialog { background: #fff7ea; }
            QLabel { color: #5b4140; }
            QLineEdit, QComboBox { background: #ffffff; border: 2px solid #f6c3cf; border-radius: 10px;
                                   padding: 3px 10px; color: #5b4140; }
            QPushButton { background: #ffdbe5; border: 2px solid #f3a6b8; border-radius: 12px; padding: 5px 16px;
                          color: #8c3d55; font-weight: bold; }
            QPushButton:hover { background: #ffc7d6; }
            QPushButton:disabled { background: #f3ece8; border-color: #e3d6d0; color: #b9a39b; }
        """)
        root = QVBoxLayout(self)
        tip = QLabel("選一張食物的圖片，程式會自動去背、簡化顏色、加上描邊，變成跟貓咪一樣的畫風。\n"
                     "💡 純色背景或已經去背的 PNG 效果最好；背景比較亂的話，試著調整「去背強度」。")
        tip.setWordWrap(True)
        root.addWidget(tip)
        pick = QPushButton("📷 選擇圖片…")
        pick.clicked.connect(self.choose)
        root.addWidget(pick)
        row = QHBoxLayout()
        self.before = StickerPreview("原本的圖")
        self.after = StickerPreview("變成貼紙風 ✨")
        row.addWidget(self.before)
        row.addWidget(QLabel("➜"))
        row.addWidget(self.after)
        root.addLayout(row, 1)

        form = QFormLayout()
        self.name = QLineEdit()
        self.name.setPlaceholderText("例如：媽媽做的雞肉丸")
        self.name.setMaxLength(10)
        form.addRow("料理名字", self.name)
        self.value = QSlider(Qt.Horizontal)
        self.value.setRange(5, 50)
        self.value.setValue(20)
        self.value_lbl = QLabel("+20")
        self.value.valueChanged.connect(lambda v: self.value_lbl.setText(f"+{v}"))
        vr = QHBoxLayout()
        vr.addWidget(self.value, 1)
        vr.addWidget(self.value_lbl)
        form.addRow("飽足度", vr)
        self.act = QComboBox()
        for label, a in (("🍽️ 低頭吃", "eat"), ("💧 低頭喝", "drink"), ("👅 坐著舔", "lick")):
            self.act.addItem(label, a)
        form.addRow("吃的方式", self.act)
        self.plate = QComboBox()
        for label, a in (("🍽️ 放在小盤子上", "plate"), ("🥣 裝在碗裡", "bowl"), ("✨ 直接放", "none")):
            self.plate.addItem(label, a)
        self.plate.currentIndexChanged.connect(self.refresh_after)
        form.addRow("盛裝", self.plate)
        self.tol = QSlider(Qt.Horizontal)
        self.tol.setRange(10, 110)
        self.tol.setValue(40)
        form.addRow("去背強度", self.tol)
        self.ncol = QSlider(Qt.Horizontal)
        self.ncol.setRange(3, 10)
        self.ncol.setValue(6)
        form.addRow("顏色數量", self.ncol)
        root.addLayout(form)
        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.timeout.connect(self.process)
        self.tol.valueChanged.connect(lambda _: self.debounce.start(250))
        self.ncol.valueChanged.connect(lambda _: self.debounce.start(250))

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        self.ok = QPushButton("加入菜單 ♥")
        self.ok.setEnabled(False)
        self.ok.clicked.connect(self.save)
        btns.addWidget(cancel)
        btns.addWidget(self.ok)
        root.addLayout(btns)

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(self, "選擇食物圖片", os.path.expanduser("~"),
                                              "圖片 (*.png *.jpg *.jpeg *.bmp *.gif *.webp)")
        if path:
            self.load(path)

    def load(self, path):
        img = QImage(path)
        if img.isNull():
            QMessageBox.warning(self, "自己做料理", "這張圖片打不開耶，換一張試試看？")
            return
        self.src = img
        self.before.img = img
        self.before.update()
        if not self.name.text():
            self.name.setText(os.path.splitext(os.path.basename(path))[0][:10])
        self.process()

    def process(self):
        if self.src is None:
            return
        self.sticker = make_sticker(self.src, self.tol.value(), self.ncol.value())
        self.ok.setEnabled(self.sticker is not None)
        self.refresh_after()

    def entry(self, fid="preview", fname=""):
        return {"id": fid, "name": self.name.text().strip() or "我的料理", "value": self.value.value(),
                "act": self.act.currentData(), "plate": self.plate.currentData(), "file": fname}

    def refresh_after(self):
        unregister(self.PREVIEW_KIND)
        if self.sticker is not None:
            # 先存成暫存檔，借用 register 算尺寸
            tmp = os.path.join(self.app.custom_dir(), "_preview.png")
            os.makedirs(os.path.dirname(tmp), exist_ok=True)
            self.sticker.save(tmp)
            e = self.entry("_preview", "_preview.png")
            kind = register(e, self.app.custom_dir())
            if kind:
                FOODS[kind]["hidden"] = True
                self.after.kind = kind
        else:
            self.after.kind = None
        self.after.update()

    def save(self):
        if self.sticker is None:
            return
        fid = f"{int(time.time())}{random.randint(10, 99)}"
        fname = f"{fid}.png"
        folder = self.app.custom_dir()
        os.makedirs(folder, exist_ok=True)
        if not self.sticker.save(os.path.join(folder, fname)):
            QMessageBox.warning(self, "自己做料理", "存檔失敗了，可能是資料夾不能寫入。")
            return
        self.app.add_custom_food(self.entry(fid, fname))
        self.accept()

    def done(self, r):
        unregister("custom__preview")
        try:
            os.remove(os.path.join(self.app.custom_dir(), "_preview.png"))
        except Exception:
            pass
        super().done(r)
