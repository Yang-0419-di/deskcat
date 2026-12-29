"""
cat_render.py — 用程式畫貓咪（不需要任何圖檔）

所有座標都在一個 140 x 120 的「畫布單位」裡，貓咪面向右邊；
需要面向左時整張翻轉。品種決定體型，花紋與顏色在畫好輪廓後再疊上去。
"""
import math
import random
from dataclasses import dataclass, field, asdict

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QTransform, QPainter, QPainterPath, QPainterPathStroker, QColor,
                           QPen, QBrush, QRadialGradient, QLinearGradient)

CANVAS_W = 140
CANVAS_H = 120
GROUND_Y = 112          # 貓咪腳踩的地面（畫布座標）
MIRROR_X = 70           # 翻轉時的中心線

# ---------------------------------------------------------------- 品種
BREEDS = {
    "shorthair": dict(name="米克斯短毛貓", body_rx=27, body_ry=15, head_r=15,
                      ear="point", leg_len=17, leg_w=7.5, tail_w=6.5, fluffy=False),
    "longhair":  dict(name="長毛貓", body_rx=29, body_ry=17, head_r=16,
                      ear="tuft", leg_len=15, leg_w=8.5, tail_w=11, fluffy=True),
    "fold":      dict(name="蘇格蘭折耳貓", body_rx=26, body_ry=16, head_r=17,
                      ear="fold", leg_len=15, leg_w=8, tail_w=7.5, fluffy=False),
    "siamese":   dict(name="暹羅貓", body_rx=28, body_ry=13, head_r=14,
                      ear="big", leg_len=21, leg_w=6.5, tail_w=5.5, fluffy=False),
    "munchkin":  dict(name="曼赤肯短腿貓", body_rx=26, body_ry=15, head_r=15.5,
                      ear="point", leg_len=8, leg_w=7.5, tail_w=6.5, fluffy=False),
    # ---- 毛茸茸的長毛品種（fluff=2：臉旁一圈蓬毛、胸前大圍脖、蓬鬆大尾巴、身上看得到一撮撮的毛）
    "persian":   dict(name="波斯貓", body_rx=28, body_ry=17, head_r=17, face="flat",
                      ear="small", leg_len=11, leg_w=9, tail_w=13, fluffy=True, fluff=2,
                      preset=dict(pattern="solid", main_color="#f7f4ee", pattern_color="", eye_color="#b8742f")),
    "british_lh": dict(name="英國長毛貓", body_rx=28, body_ry=17, head_r=17.5, face="round",
                       ear="small", leg_len=13, leg_w=9.5, tail_w=13, fluffy=True, fluff=2,
                       preset=dict(pattern="tabby", main_color="#ecd3b0", pattern_color="#d6ac7c",
                                   eye_color="#e08a2e")),
    # 布偶貓（照參考圖）：奶油白的長毛、灰褐色的倒 V 臉罩（額頭中間一道白）、背上淡淡的鞍形斑、
    # 灰褐色的蓬蓬大尾巴、白手套白襪子、又大又圓的藍眼睛、粗粗的深色輪廓
    "ragdoll":   dict(name="布偶貓", body_rx=30, body_ry=18, head_r=18.5,
                      ear="point", leg_len=14.5, leg_w=10.5, tail_w=16, fluffy=True, fluff=2, rag=True, sprite="ragdoll",
                      preset=dict(pattern="point", main_color="#f9f4ea", pattern_color="#8e7f74",
                                  eye_color="#4aa6ec")),
    # 狐狸：照使用者的參考圖（橘毛、白胸口、深咖啡色的襪子、尾巴尖白色）。新物種，作息跟貓咪一樣
    "fox":       dict(name="狐狸", body_rx=30, body_ry=16, head_r=16.5, ear="point", leg_len=17, leg_w=8,
                      tail_w=15, fluffy=False, sprite="fox", vector_as="shorthair",
                      preset=dict(pattern="solid", main_color="#e8984d", pattern_color="#c8723f",
                                  eye_color="#b5782e")),
    # 奶茶布偶貓：照使用者的參考圖（奶油色長毛、奶茶色的臉罩和背、奶茶色蓬蓬尾巴、藍眼睛）。腳跟布偶貓一樣是長腿
    "milkrag":   dict(name="奶茶布偶貓", body_rx=30, body_ry=18, head_r=18.5,
                      ear="point", leg_len=14.5, leg_w=10.5, tail_w=16, fluffy=True, fluff=2, rag=True, sprite="milkrag",
                      preset=dict(pattern="point", main_color="#f8f0e5", pattern_color="#cdae94",
                                  eye_color="#7ccaee")),
    "mainecoon": dict(name="緬因貓", body_rx=32, body_ry=17, head_r=17,
                      ear="lynx", leg_len=19, leg_w=9, tail_w=15, fluffy=True, fluff=2, mane=True,
                      face="coon", white_ruff=True, shaggy=True, soft_outline=True, coon_style="ref", sprite="mainecoon", vector_as="longhair",
                      ref_palette=dict(cream="#fbf9ef", accent="#d9d4cc", inner="#f2a9a6", tip=0.14, patch=2.4),
                      preset=dict(pattern="tabby", main_color="#b4aea7", pattern_color="#5e5955",
                                  eye_color="#d1a34a")),
    # 加菲貓（異國短毛貓）：照使用者的參考圖（橘色虎斑、扁臉大眼睛、圓滾滾的短腿）。站起來的向量身體用短毛貓的簡單畫法
    "exotic": dict(name="加菲貓（異國短毛）", body_rx=27, body_ry=22, head_r=16.5, face="flat",
                   ear="small", leg_len=12, leg_w=9.5, tail_w=8, fluffy=False, sprite="exotic", vector_as="shorthair",
                   preset=dict(pattern="tabby", main_color="#e9a962", pattern_color="#cc7c3e", eye_color="#b9802f")),
    # 塞爾凱克捲毛貓：全身一圈一圈的捲毛（邊緣波浪狀、身上有捲捲的漩渦），胸前一塊奶油色的捲毛圍兜
    "selkirk": dict(name="塞爾凱克捲毛貓", body_rx=28, body_ry=17, head_r=16, face="round",
                    ear="big", leg_len=15, leg_w=8.5, tail_w=12, fluffy=True, curly=True,
                    bib="#f3e6d4",
                    preset=dict(pattern="solid", main_color="#a5979b", pattern_color="", eye_color="#e8962e")),
    # 小貓熊（不是貓，但一樣會在桌面上玩）：紅棕色的背、深色的腳和肚子、白色的臉妝、大圓耳、紅白相間的蓬蓬長尾巴
    "redpanda": dict(name="小貓熊", body_rx=30, body_ry=16, head_r=16.5, face="panda", redpanda=True,
                     ear="panda", leg_len=15, leg_w=10, tail_w=13, fluffy=True,
                     preset=dict(pattern="solid", main_color="#a9582a", pattern_color="#1c1513",
                                 eye_color="#2a1810")),
    "leopardcat": dict(name="石虎", body_rx=25, body_ry=13, head_r=14.5,
                       ear="round", leg_len=20, leg_w=6.8, tail_w=7, fluffy=False, sit_short=13,
                       preset=dict(pattern="leopard", main_color="#c99a5b", pattern_color="#3a2a1c",
                                   eye_color="#c9a24a")),
}

# 照參考圖畫的品種：花紋固定（布偶貓重點色、緬因貓虎斑），毛色、花紋色、眼睛顏色可以換（sprite_color.py）
FIXED_LOOK = {"ragdoll": dict(pattern="point"), "milkrag": dict(pattern="point"), "fox": dict(pattern="solid"),
              "mainecoon": dict(pattern="tabby", mane_color="", accent_color=""),
              "exotic": dict(pattern="tabby", mane_color="", accent_color="")}

PATTERNS = {
    "solid":   "純色",
    "tabby":   "虎斑",
    "bicolor": "雙色（白肚白襪）",
    "calico":  "三花",
    "point":   "重點色（暹羅色）",
    "leopard": "豹紋斑點（石虎）",
}

COAT_COLORS = [
    ("橘色", "#f0a04b"), ("奶油", "#f3d6a8"), ("黑色", "#2f2b2d"), ("白色", "#f7f4ee"),
    ("灰色", "#8f959d"), ("藍灰", "#7f90a6"), ("銀色", "#c8ccd2"), ("棕色", "#8a5a3b"),
    ("巧克力", "#5b3b2a"), ("淺褐", "#c9a27a"), ("褐灰", "#7c6f5c"), ("深棕黑", "#2b2520"),
    ("金黃", "#d99c55"), ("深咖啡", "#6b3a1a"), ("灰紫褐", "#a5979b"),
]
EYE_COLORS = [
    ("綠色", "#7cc35a"), ("黃色", "#f2c94c"), ("藍色", "#6fb3e8"),
    ("琥珀", "#e08a2e"), ("古銅", "#b8742f"), ("金綠", "#c9b04a"),
    ("金黃", "#f2b51f"), ("淡綠", "#b8c46a"),
]

WHITE_FUR = QColor("#f8f6f1")

# 緬因貓的五官（幾種畫法，BREEDS["mainecoon"]["coon_face"] 選一種）
#   ex/ey 眼睛大小、eye_x 兩眼距離、eye_y 眼睛高低、slant 外眼角往上斜多少、hood 上眼皮壓多低（越大越有威嚴）
#   pupil 瞳孔（slit 細長 / oval 橢圓 / round 圓）、nose_y 鼻子高低（越大臉越長）、nose_w 鼻子大小
#   bridge 鼻樑那條淡色、tear 內眼角往下的深色淚痕線、frown 眼睛上方往內斜的深色眉線
COON_FACES = {
    "now": dict(ex=0.225, ey=0.175, eye_x=0.41, eye_y=0.02, slant=0.45, hood=0.0, pupil="slit", nose_y=0.31,
                nose_w=0.105, nose="#d99a96", bridge=False, tear=False, frown=False),
    "A": dict(ex=0.22, ey=0.15, eye_x=0.38, eye_y=0.05, slant=0.55, hood=0.75, pupil="oval", nose_y=0.42,
              nose_w=0.085, nose="#c99a9a", bridge=True, tear=True, frown=True),
    "B": dict(ex=0.235, ey=0.19, eye_x=0.40, eye_y=0.03, slant=0.3, hood=0.3, pupil="oval", nose_y=0.37,
              nose_w=0.09, nose="#d6a0a0", bridge=True, tear=False, frown=False),
    "C": dict(ex=0.2, ey=0.15, eye_x=0.35, eye_y=0.0, slant=0.45, hood=0.55, pupil="slit", nose_y=0.48,
              nose_w=0.075, nose="#bf9494", bridge=True, tear=True, frown=True),
    "D": dict(ex=0.26, ey=0.215, eye_x=0.42, eye_y=0.04, slant=0.35, hood=0.12, pupil="round", nose_y=0.36,
              nose_w=0.09, nose="#e0a4a4", bridge=False, tear=False, frown=False),
    "E": dict(ex=0.235, ey=0.17, eye_x=0.39, eye_y=0.06, slant=0.22, hood=0.95, pupil="oval", nose_y=0.45,
              nose_w=0.08, nose="#b98e8a", bridge=True, tear=True, frown=False, iris="#aaa94e"),
}


def coon_face(look):
    return COON_FACES.get(look.b().get("coon_face", "now"), COON_FACES["now"])


@dataclass
class CatLook:
    """一隻貓的外觀設定（會存進設定檔）"""
    name: str = "咪咪"
    breed: str = "shorthair"
    pattern: str = "tabby"
    main_color: str = "#f0a04b"      # 主色（三花：第一種斑塊色）
    pattern_color: str = ""          # 花紋色（空白 = 自動用主色加深）
    eye_color: str = "#7cc35a"
    mane_color: str = ""             # 脖子那圈鬃毛、胸前圍兜的顏色（緬因貓用；空白 = 品種預設）
    accent_color: str = ""           # 其他雜色：身上淡淡的色塊、胸前的 V（緬因貓用；空白 = 品種預設）
    size: float = 1.0
    seed: int = field(default_factory=lambda: random.randint(1, 10_000_000))

    def __setattr__(self, k, v):
        object.__setattr__(self, k, v)
        # 用使用者的參考圖畫的品種（breed_sprite.py）：花色、顏色固定成參考圖的樣子
        if k in ("breed", "pattern", "main_color", "pattern_color", "eye_color", "mane_color", "accent_color") and \
                getattr(self, "breed", None) in FIXED_LOOK:
            for kk, vv in FIXED_LOOK[self.breed].items():
                if getattr(self, kk, None) != vv:
                    object.__setattr__(self, kk, vv)

    # ---- 衍生值
    def b(self):
        return BREEDS.get(self.breed, BREEDS["shorthair"])

    def main(self):
        return QColor(self.main_color)

    def pat(self):
        if self.pattern_color:
            return QColor(self.pattern_color)
        c = self.main()
        if self.pattern == "calico":
            return QColor("#2f2b2d")
        if self.pattern == "point":
            return QColor("#4a3428")
        if lum(c) < 0.18:                 # 黑貓的虎斑：用稍微亮一點的顏色
            return c.lighter(170)
        return c.darker(150)

    def base(self):
        return QColor(WHITE_FUR) if self.pattern == "calico" else self.main()

    def to_dict(self):
        return asdict(self)

    @staticmethod
    def from_dict(d):
        look = CatLook()
        for k, v in d.items():
            if hasattr(look, k):
                setattr(look, k, v)
        return look


def lum(c: QColor):
    return 0.2126 * c.redF() + 0.7152 * c.greenF() + 0.0722 * c.blueF()


def outline_of(c: QColor):
    h, s, l, _ = c.getHslF()
    if h < 0:
        h = 0.07
    return QColor.fromHslF(h, min(1.0, s * 0.7), max(0.07, l * 0.32))


# ---------------------------------------------------------------- 形狀小工具
def ellipse(cx, cy, rx, ry):
    p = QPainterPath()
    p.addEllipse(QPointF(cx, cy), rx, ry)
    return p


def fluffy(cx, cy, rx, ry, bumps=14, amp=0.08, phase=0.0):
    """邊緣一圈小毛球的橢圓（長毛貓用）"""
    p = QPainterPath()
    pts = []
    for k in range(bumps):
        a = phase + 2 * math.pi * k / bumps
        pts.append(QPointF(cx + rx * math.cos(a), cy + ry * math.sin(a)))
    p.moveTo(pts[0])
    for k in range(bumps):
        a = phase + 2 * math.pi * (k + 0.5) / bumps
        ctrl = QPointF(cx + rx * (1 + amp * 2.2) * math.cos(a), cy + ry * (1 + amp * 2.2) * math.sin(a))
        p.quadTo(ctrl, pts[(k + 1) % bumps])
    p.closeSubpath()
    return p


def spiky(cx, cy, rx, ry, n=16, depth=0.2, phase=0.0, curl=0.25):
    """邊緣一撮一撮、尖尖往外翹的毛（像參考圖那樣），curl 讓毛尖稍微往同一邊彎"""
    path = QPainterPath()
    pts = []
    for k in range(n):
        a = phase + 2 * math.pi * k / n
        v = 1 + depth * (0.75 + 0.25 * math.sin(k * 2.3))              # 每撮長短不太一樣
        tip = (cx + rx * v * math.cos(a + curl * 2 * math.pi / n), cy + ry * v * math.sin(a + curl * 2 * math.pi / n))
        a2 = a + math.pi / n
        valley = (cx + rx * (1 - depth * 0.25) * math.cos(a2), cy + ry * (1 - depth * 0.25) * math.sin(a2))
        pts.append((tip, valley))
    a0 = phase - math.pi / n
    path.moveTo(cx + rx * (1 - depth * 0.25) * math.cos(a0), cy + ry * (1 - depth * 0.25) * math.sin(a0))
    for (tx, ty), (vx, vy) in pts:
        path.quadTo(QPointF((tx + cx) / 2 + (tx - cx) * 0.38, (ty + cy) / 2 + (ty - cy) * 0.38), QPointF(tx, ty))
        path.quadTo(QPointF((tx + vx) / 2, (ty + vy) / 2), QPointF(vx, vy))
    path.closeSubpath()
    return path


def toon_coon(b):
    """緬因貓用卡通畫法（粗輪廓、卡通五官）：toon = 尖尖的毛；ref = 照參考圖畫的"""
    return b.get("coon_style") in ("toon", "ref")


def rag_doll(b):
    """照參考圖畫的布偶貓"""
    return bool(b.get("rag"))


RAG_LINE = QColor("#2b2320")


def ref_coon(b):
    """照參考圖畫的緬因貓：往下垂的長毛、火焰形的條紋、奶油色圍兜、橘色胸毛和尾巴"""
    return b.get("coon_style") == "ref"


REF_CREAM = QColor("#e6d4ae")
REF_ORANGE = QColor("#e5782f")


def ref_pal(look):
    """參考圖畫風的配色：奶油色的長毛、點綴色（胸前 V 字、尾巴根）、耳朵裡面、耳尖塗深的比例
    BREEDS 裡可以用 ref_palette 換掉（例如金黃虎斑版：點綴是淡金色、耳朵裡粉紅色、耳尖只有一點點深）"""
    pal = look.b().get("ref_palette") or {}
    return (QColor(look.mane_color or pal.get("cream", REF_CREAM)), QColor(look.accent_color or pal.get("accent", REF_ORANGE)),
            QColor(pal.get("inner", pal.get("accent", REF_ORANGE))), pal.get("tip", 0.35))


def shag(cx, cy, rx, ry, a0, a1, n, depth, droop, seed=0, fork=False):
    """橢圓的一段邊上長出一撮一撮往外、往下垂的長毛（角度：0 = 右、90 = 下）。其他地方是平滑的"""
    path = QPainterPath()
    pt = lambda a: QPointF(cx + rx * math.cos(math.radians(a)), cy + ry * math.sin(math.radians(a)))
    path.moveTo(pt(a1))
    a = a1
    while a < a0 + 360 - 1:                      # 沒有長毛的那段：平滑的弧
        a = min(a + 12, a0 + 360)
        path.lineTo(pt(a))
    for k in range(n):
        b0 = a0 + (a1 - a0) * k / n
        b1 = a0 + (a1 - a0) * (k + 1) / n
        mid = math.radians((b0 + b1) / 2)
        var = (0.72 + 0.4 * abs(math.cos(mid))) * (1.0 if (k + seed) % 2 else 0.78)
        L = depth * max(rx, ry) * var
        dx, dy = math.cos(mid) * (1 - droop), math.sin(mid) * (1 - droop) + droop
        d = math.hypot(dx, dy) or 1.0
        dx, dy = dx / d, dy / d
        side = 1 if math.cos(mid) >= 0 else -1
        if abs(dy) < 0.8:                       # 往旁邊伸的毛：尖端往上翹
            cx_, cy_ = 0.0, -1.0
        else:                                   # 往下垂的毛：尖端往外撇
            cx_, cy_ = float(side), 0.0
        P0, P1 = pt(b0), pt(b1)
        mx_, my_ = (P0.x() + P1.x()) / 2, (P0.y() + P1.y()) / 2
        tip = QPointF(mx_ + dx * L + cx_ * L * 0.16, my_ + dy * L + cy_ * L * 0.16)
        # 兩條邊都往「翹的反方向」鼓一點：中段下垂（或往內），尖端再翹回來 → 彎刀形
        c_up = QPointF(P0.x() + dx * L * 0.55 - cx_ * L * 0.1, P0.y() + dy * L * 0.55 - cy_ * L * 0.1)
        c_lo = QPointF(P1.x() + dx * L * 0.5 - cx_ * L * 0.2, P1.y() + dy * L * 0.5 - cy_ * L * 0.2)
        if fork:                                # 分岔：一撮裡有兩三個細細的尖，長短不一
            m = 3 if (k + seed) % 3 == 0 else 2
            prev = P0
            for j in range(m):
                f0, f1 = j / m, (j + 1) / m
                fm = (f0 + f1) / 2
                bx = P0.x() + (P1.x() - P0.x()) * fm
                by = P0.y() + (P1.y() - P0.y()) * fm
                Lj = L * (1.0, 0.72, 0.86)[(j + k + seed) % 3]
                tj = QPointF(bx + dx * Lj + cx_ * Lj * 0.18, by + dy * Lj + cy_ * Lj * 0.18)
                cj = QPointF(bx + dx * Lj * 0.5 - cx_ * Lj * 0.08, by + dy * Lj * 0.5 - cy_ * Lj * 0.08)
                path.quadTo(QPointF((prev.x() + cj.x()) / 2, (prev.y() + cj.y()) / 2), tj)
                if j < m - 1:                   # 兩個尖中間的凹口（不要凹到底，毛才連在一起）
                    nx_ = P0.x() + (P1.x() - P0.x()) * f1 + dx * L * 0.5
                    ny_ = P0.y() + (P1.y() - P0.y()) * f1 + dy * L * 0.5
                    prev = QPointF(nx_, ny_)
                    path.quadTo(QPointF(bx + dx * Lj * 0.55, by + dy * Lj * 0.55), prev)
            path.quadTo(c_lo, P1)
        else:
            path.quadTo(c_up, tip)
            path.quadTo(c_lo, P1)
    path.closeSubpath()
    return path


def flame(x, y, length, width, ang):
    """火焰形、一頭尖的條紋（參考圖身上那種）：從 (x, y) 開始，往 ang 度的方向越來越細"""
    a = math.radians(ang)
    ux, uy = math.cos(a), math.sin(a)
    nx, ny = -uy, ux
    path = QPainterPath()
    path.moveTo(x + nx * width * 0.5, y + ny * width * 0.5)
    path.quadTo(x + ux * length * 0.5 + nx * width * 0.45, y + uy * length * 0.5 + ny * width * 0.45,
                x + ux * length + nx * width * 0.08, y + uy * length + ny * width * 0.08)
    path.quadTo(x + ux * length * 0.45 - nx * width * 0.2, y + uy * length * 0.45 - ny * width * 0.2,
                x - nx * width * 0.5, y - ny * width * 0.5)
    path.closeSubpath()
    return path


def curly_shape(cx, cy, rx, ry, size=6.5, amp=0.09):
    """捲毛：邊緣一圈圓圓的小波浪（波浪的數量跟周長成正比，大小看起來一樣）"""
    per = math.pi * (3 * (rx + ry) - math.sqrt((3 * rx + ry) * (rx + 3 * ry)))
    n = max(10, int(per / size))
    return fluffy(cx, cy, rx * 1.02, ry * 1.02, n, amp)


def curly_tail(c, w):
    """捲毛的尾巴：粗粗的，邊緣一顆一顆圓圓的捲"""
    path = stroke(c, w)
    n = 9
    for i in range(n + 1):
        u = 0.08 + 0.92 * i / n
        pt = c.pointAtPercent(min(1.0, u))
        a = math.radians(c.angleAtPercent(min(1.0, u)))
        nx, ny = math.sin(a), math.cos(a)
        for sd in (-1, 1):
            if (i + (sd > 0)) % 2:
                continue
            path = path.united(ellipse(pt.x() + nx * w * 0.42 * sd, pt.y() + ny * w * 0.42 * sd, w * 0.3, w * 0.3))
    return path


def fluff_of(b):
    """毛茸茸的程度：0 短毛、1 長毛、2 超蓬（波斯、布偶、緬因…）"""
    return b.get("fluff", 1 if b.get("fluffy") else 0)


def body_shape(b, cx, cy, rx, ry, bumps=18):
    """身體的形狀：短毛是平滑的橢圓，長毛邊緣一圈小毛球，超蓬的毛球更多更明顯"""
    f = fluff_of(b)
    if b.get("curly"):                        # 捲毛貓：邊緣一圈小波浪
        return curly_shape(cx, cy, rx, ry)
    if ref_coon(b):                           # 肚子下緣往下垂的長毛，背上平滑
        return shag(cx, cy, rx, ry, 30, 150, 8, 0.32, 0.9)
    if rag_doll(b):                           # 布偶貓：身體是乾淨的封閉路徑（毛的鋸齒只在胸前、耳側、尾巴尖）
        return ellipse(cx, cy, rx, ry)
    if toon_coon(b):
        return spiky(cx, cy, rx * 1.02, ry * 1.04, bumps + 2, 0.13, 0.4)
    if f >= 2:
        return fluffy(cx, cy, rx * 1.03, ry * 1.04, bumps + 10, 0.075)
    if f:
        return fluffy(cx, cy, rx, ry, bumps, 0.05)
    return ellipse(cx, cy, rx, ry)


def tail_shape(b, c, w):
    """尾巴：短毛是一條粗線；超蓬的是中間膨起來、邊緣一撮一撮的大掃把"""
    if b.get("curly"):
        return curly_tail(c, w)
    if b.get("redpanda"):                     # 小貓熊：粗粗蓬蓬、從頭到尾差不多粗的長尾巴
        n = 26
        left, right = [], []
        for i in range(n + 1):
            u = i / n
            pt = c.pointAtPercent(u)
            a = math.radians(c.angleAtPercent(u))
            nx, ny = math.sin(a), math.cos(a)
            half = w * 0.5 * (0.85 + 0.2 * math.sin(math.pi * min(1.0, u * 1.2)))
            bump = 1 + 0.07 * math.sin(i * 2.3)
            left.append(QPointF(pt.x() + nx * half * bump, pt.y() + ny * half * bump))
            right.append(QPointF(pt.x() - nx * half * (2 - bump), pt.y() - ny * half * (2 - bump)))
        path = QPainterPath()
        path.moveTo(left[0])
        for k in range(1, len(left), 2):
            path.quadTo(left[k], left[min(k + 1, len(left) - 1)])
        tip = c.pointAtPercent(1.0)
        a = math.radians(c.angleAtPercent(1.0))
        path.quadTo(QPointF(tip.x() + math.cos(a) * w * 0.55, tip.y() - math.sin(a) * w * 0.55), right[-1])
        for k in range(len(right) - 2, 0, -2):
            path.quadTo(right[k], right[k - 1])
        path.closeSubpath()
        return path.united(ellipse(c.pointAtPercent(0).x(), c.pointAtPercent(0).y(), w * 0.45, w * 0.45))
    if fluff_of(b) < 2:
        return stroke(c, w)
    if ref_coon(b):
        return ref_tail(c, w)
    if rag_doll(b):                           # 布偶貓：蓬蓬的大羽毛尾巴，毛一撮一撮往尾巴尖倒
        return _plume_tail(c, w)
    if toon_coon(b):
        return _spiky_tail(c, w)
    n = 34
    left, right = [], []
    for i in range(n + 1):
        u = i / n
        pt = c.pointAtPercent(u)
        a = math.radians(c.angleAtPercent(u))
        nx, ny = math.sin(a), math.cos(a)
        half = w * (0.36 + 0.36 * math.sin(math.pi * min(1.0, u * 1.08))) * (1.0 if u < 0.96 else 0.75)
        bump = 1 + 0.16 * math.sin(i * 2.4)
        left.append(QPointF(pt.x() + nx * half * bump, pt.y() + ny * half * bump))
        right.append(QPointF(pt.x() - nx * half * (2 - bump), pt.y() - ny * half * (2 - bump)))
    path = QPainterPath()
    path.moveTo(left[0])
    for k in range(1, len(left), 2):
        path.quadTo(left[k], left[min(k + 1, len(left) - 1)])
    tip = c.pointAtPercent(1.0)
    path.quadTo(QPointF(tip.x() + (left[-1].x() - right[-1].x()) * 0.1, tip.y() - w * 0.35), right[-1])
    for k in range(len(right) - 2, 0, -2):
        path.quadTo(right[k], right[k - 1])
    path.closeSubpath()
    return path.united(ellipse(c.pointAtPercent(0).x(), c.pointAtPercent(0).y(), w * 0.45, w * 0.45))


def _ref_tail_half(u, w):
    """參考圖尾巴的粗細：根部細、中段膨大、尾巴尖收尖"""
    return w * (0.32 + 0.74 * math.sin(math.pi * min(1.0, u ** 0.85 * 0.96 + 0.02)))


def ref_tail(c, w):
    """照參考圖畫的大尾巴：像一道往上捲的火焰。外側（彎出去的那邊）有幾大撮往上翹的毛，
    內側小撮一點，尾巴尖收成尖尖的一勾"""
    p0, p1 = c.pointAtPercent(0.0), c.pointAtPercent(1.0)
    mx, my = (p0.x() + p1.x()) / 2, (p0.y() + p1.y()) / 2          # 弦的中點：在尾巴彎進去的那一邊
    n = 24
    outer, inner = [], []
    for i in range(n + 1):
        u = i / n
        pt = c.pointAtPercent(u)
        a = math.radians(c.angleAtPercent(u))
        nx, ny = math.sin(a), math.cos(a)
        if (pt.x() + nx - mx) ** 2 + (pt.y() + ny - my) ** 2 < (pt.x() - nx - mx) ** 2 + (pt.y() - ny - my) ** 2:
            nx, ny = -nx, -ny                                    # 讓 (nx, ny) 指向外側
        half = _ref_tail_half(u, w)
        outer.append((pt, nx, ny, half, a))
        inner.append((pt, -nx, -ny, half * 0.8, a))
    body = QPainterPath()
    pt, nx, ny, half, a = outer[0]
    body.moveTo(pt.x() + nx * half, pt.y() + ny * half)
    for pt, nx, ny, half, a in outer[1:]:
        body.lineTo(pt.x() + nx * half, pt.y() + ny * half)
    tip = c.pointAtPercent(1.0)
    a = math.radians(c.angleAtPercent(1.0))
    tx, ty = math.cos(a), -math.sin(a)
    body.quadTo(QPointF(tip.x() + tx * w * 0.8, tip.y() + ty * w * 0.8),
                QPointF(tip.x() + tx * w * 1.3 + outer[-1][1] * w * 0.35, tip.y() + ty * w * 1.3 + outer[-1][2] * w * 0.35))
    for pt, nx, ny, half, a in reversed(inner):
        body.lineTo(pt.x() + nx * half, pt.y() + ny * half)
    body.closeSubpath()
    body = body.united(ellipse(p0.x(), p0.y(), w * 0.4, w * 0.4))
    # 外側幾大撮往上翹的毛（往尾巴尖的方向倒，尖端翹起來）
    # 一撮一撮像羽毛一樣順著尾巴疊上去，只有尖端稍微往外翹
    for u, ln, wd in ((0.2, 1.05, 0.62), (0.36, 1.2, 0.7), (0.52, 1.25, 0.72), (0.68, 1.15, 0.66),
                      (0.83, 0.95, 0.55)):
        pt, nx, ny, half, a = outer[int(u * n)]
        tx, ty = math.cos(a), -math.sin(a)
        base = QPointF(pt.x() + nx * half * 0.55, pt.y() + ny * half * 0.55)
        ang = math.degrees(math.atan2(ty * 0.9 + ny * 0.38, tx * 0.9 + nx * 0.38))
        body = body.united(flame(base.x(), base.y(), w * ln, w * wd, ang))
    # 內側小撮一點
    for u in (0.3, 0.5, 0.7):
        pt, nx, ny, half, a = inner[int(u * n)]
        tx, ty = math.cos(a), -math.sin(a)
        base = QPointF(pt.x() + nx * half * 0.55, pt.y() + ny * half * 0.55)
        ang = math.degrees(math.atan2(ty * 0.92 + ny * 0.3, tx * 0.92 + nx * 0.3))
        body = body.united(flame(base.x(), base.y(), w * 0.85, w * 0.5, ang))
    return body


def _rag_cheek(x, y, r, sd):
    """布偶貓耳側（臉頰兩邊）的一撮蓬毛：三個尖尖往外、往下翹的毛"""
    path = QPainterPath()
    path.moveTo(x - sd * r * 0.25, y - r * 0.5)
    pts = [(0.28, -0.3), (0.1, -0.12), (0.34, 0.05), (0.12, 0.2), (0.3, 0.38), (0.02, 0.5)]
    for k, (dx, dy) in enumerate(pts):
        path.lineTo(x + sd * r * dx, y + r * dy)
    path.lineTo(x - sd * r * 0.3, y + r * 0.45)
    path.closeSubpath()
    return path


def _plume_tail(c, w):
    """布偶貓的尾巴：粗粗蓬蓬、兩邊是乾淨的弧線，只有尾巴尖有幾撮毛"""
    n = 24
    left, right = [], []
    for i in range(n + 1):
        u = i / n
        pt = c.pointAtPercent(u)
        a = math.radians(c.angleAtPercent(u))
        nx, ny = math.sin(a), math.cos(a)
        half = w * (0.36 + 0.44 * math.sin(math.pi * min(1.0, 0.12 + u * 0.8)))
        left.append(QPointF(pt.x() + nx * half, pt.y() + ny * half))
        right.append(QPointF(pt.x() - nx * half, pt.y() - ny * half))
    tip = c.pointAtPercent(1.0)
    a = math.radians(c.angleAtPercent(1.0))
    tx, ty = math.cos(a), -math.sin(a)
    nx, ny = math.sin(a), math.cos(a)
    path = QPainterPath()
    path.moveTo(left[0])
    for q in left[1:]:
        path.lineTo(q)
    # 尾巴尖：三小撮圓圓的毛
    prev = left[-1]
    for v, ln in ((0.3, 0.32), (0.0, 0.48), (-0.3, 0.32)):
        tip_pt = QPointF(tip.x() + nx * w * v + tx * w * ln, tip.y() + ny * w * v + ty * w * ln)
        valley = QPointF(tip.x() + nx * w * (v - 0.16) + tx * w * 0.12, tip.y() + ny * w * (v - 0.16) + ty * w * 0.12)
        path.quadTo(QPointF((prev.x() + tip_pt.x()) / 2 + tx * w * 0.12, (prev.y() + tip_pt.y()) / 2 + ty * w * 0.12),
                    tip_pt)
        path.lineTo(valley)
        prev = valley
    path.quadTo(QPointF((prev.x() + right[-1].x()) / 2 + tx * w * 0.1, (prev.y() + right[-1].y()) / 2 + ty * w * 0.1),
                right[-1])
    for q in reversed(right[:-1]):
        path.lineTo(q)
    path.closeSubpath()
    p0 = c.pointAtPercent(0)
    return path.united(ellipse(p0.x(), p0.y(), w * 0.4, w * 0.4))


def _spiky_tail(c, w, ref=False):
    """卡通緬因貓的尾巴：中間膨起來，兩邊一撮一撮尖尖的毛往尾巴尖的方向翹"""
    n = 12
    left, right = [], []
    for i in range(n + 1):
        u = i / n
        pt = c.pointAtPercent(u)
        a = math.radians(c.angleAtPercent(u))
        nx, ny = math.sin(a), math.cos(a)
        tx, ty = math.cos(a), -math.sin(a)                     # 往尾巴尖的方向
        half = w * (0.36 + 0.36 * math.sin(math.pi * min(1.0, u * 1.05)))
        spike = 1.32 if i % 2 else 0.82
        lean = w * 0.55 if i % 2 else 0.0                        # 一大撮一大撮的毛，往尾巴尖的方向彎
        if ref:                                                  # 參考圖：蓬蓬的大尾巴，毛順順地往尾巴尖倒
            half = w * (0.42 + 0.42 * math.sin(math.pi * min(1.0, u * 1.02)))
            spike = 1.22 if i % 2 else 0.88
            lean = w * 0.75 if i % 2 else 0.0
        left.append(QPointF(pt.x() + nx * half * spike + tx * lean, pt.y() + ny * half * spike + ty * lean))
        right.append(QPointF(pt.x() - nx * half * spike + tx * lean, pt.y() - ny * half * spike + ty * lean))
    path = QPainterPath()
    path.moveTo(left[0])
    for q in left[1:]:
        path.lineTo(q)
    tip = c.pointAtPercent(1.0)
    a = math.radians(c.angleAtPercent(1.0))
    path.lineTo(QPointF(tip.x() + math.cos(a) * w * 0.6, tip.y() - math.sin(a) * w * 0.6))
    for q in reversed(right):
        path.lineTo(q)
    path.closeSubpath()
    p0 = c.pointAtPercent(0)
    return path.united(ellipse(p0.x(), p0.y(), w * 0.42, w * 0.42))


def blob(cx, cy, rx, ry, rnd, n=9):
    """不規則的斑塊"""
    p = QPainterPath()
    radii = [0.75 + 0.45 * rnd.random() for _ in range(n)]
    pts = [QPointF(cx + rx * radii[k] * math.cos(2 * math.pi * k / n),
                   cy + ry * radii[k] * math.sin(2 * math.pi * k / n)) for k in range(n)]
    mids = [QPointF((pts[k].x() + pts[(k + 1) % n].x()) / 2, (pts[k].y() + pts[(k + 1) % n].y()) / 2)
            for k in range(n)]
    p.moveTo(mids[-1])
    for k in range(n):
        p.quadTo(pts[k], mids[k])
    p.closeSubpath()
    return p


def poly(points):
    p = QPainterPath()
    p.moveTo(QPointF(*points[0]))
    for pt in points[1:]:
        p.lineTo(QPointF(*pt))
    p.closeSubpath()
    return p


def stroke(center: QPainterPath, width):
    s = QPainterPathStroker()
    s.setWidth(width)
    s.setCapStyle(Qt.RoundCap)
    s.setJoinStyle(Qt.RoundJoin)
    return s.createStroke(center)


def sub_path(path: QPainterPath, t0, t1, n=16):
    p = QPainterPath()
    p.moveTo(path.pointAtPercent(t0))
    for i in range(1, n + 1):
        p.lineTo(path.pointAtPercent(t0 + (t1 - t0) * i / n))
    return p


def rot(pt, pivot, deg):
    a = math.radians(deg)
    x, y = pt[0] - pivot[0], pt[1] - pivot[1]
    return (pivot[0] + x * math.cos(a) - y * math.sin(a), pivot[1] + x * math.sin(a) + y * math.cos(a))


def leg(hx, hy, length, w, deg):
    """從髖關節 (hx,hy) 往下長的腿，deg 為擺動角度；回傳 (路徑, 腳掌位置)"""
    p = QPainterPath()
    p.addRoundedRect(QRectF(hx - w / 2, hy - 6, w, length + 6 - w * 0.2), w / 2, w / 2)
    p = p.united(ellipse(hx + w * 0.12, hy + length - w * 0.32, w * 0.62, w * 0.42))
    if deg:
        from PySide6.QtGui import QTransform
        t = QTransform()
        t.translate(hx, hy)
        t.rotate(deg)
        t.translate(-hx, -hy)
        p = t.map(p)
    foot = rot((hx, hy + length - w * 0.3), (hx, hy), deg)
    return p.simplified(), QPointF(*foot)


def tail_path(start, c1, c2, end):
    p = QPainterPath()
    p.moveTo(QPointF(*start))
    p.cubicTo(QPointF(*c1), QPointF(*c2), QPointF(*end))
    return p


# ---------------------------------------------------------------- 骨架
class Rig:
    def __init__(self):
        self.far = []          # 遠側的腳（畫暗一點）
        self.near = []         # 主體
        self.overlay = []      # 折耳之類蓋在頭上的部件
        self.front = []        # 畫在臉前面的部件（理毛時舉起的腳）
        self.torsos = []       # (kind, cx, cy, rx, ry)
        self.head = None       # (hx, hy, r)
        self.ears = []         # 每隻耳朵的三個頂點
        self.legs = []         # (hip, foot, w, near)
        self.paws = []         # (cx, cy, rx, ry)
        self.tail = None       # (centerline, width)
        self.tufts = []
        self.eyes = "open"
        self.mouth = "normal"
        self.mouth_amt = 0.0   # 打哈欠張嘴的程度 0~1
        self.tongue = False
        self.keyboard = None   # 打字時的鍵盤 {'pressed': set()}
        self.no_flip = False
        self.look = (0.0, 0.0)
        self.rotate = None     # (px, py, deg)
        self.keep_shadow = False   # 有旋轉時仍畫地上的影子
        self.shadow = (66, 30)
        self.boxhead = False   # 躲在紙箱裡：只畫正面的頭（和伸出來的手）
        self.beans = None      # 伸出來的手掌上的肉球 (x, y, 角度, 腳寬)
        self.head_clip = None  # 只在這個形狀裡面畫頭和身體（貓屋的洞口）
        self.ruffs = []        # 蓬蓬的毛（臉旁、胸前）(cx, cy, rx, ry)：畫一撮一撮的毛用
        self.mane_path = None  # 照參考圖畫的緬因貓：臉旁的長毛、胸前圍兜的形狀（上色用）
        self.bib_path = None
        self.back_parts = []   # 畫在身體後面的部件（站起來、手放下時的手臂）
        self.back_arms = []
        self.back_paws = []
        self.back_beans = []   # 身體後面那層手掌上的肉球
        self.front_tail = False  # 尾巴畫在臉前面（小貓熊用尾巴蓋住臉睡覺）
        self.back_tail = False  # 尾巴畫在身體後面（站起來的時候）
        self.held = None       # 小貓熊手上抓著的食物 (x, y)
        self.drip = None       # 小貓熊沾水的手（滴水）
        self.head_rot = None   # 頭轉了幾度 (軸 x, 軸 y, 度)：臉也跟著轉
        self.ears_flat = None  # 轉之前的耳朵（畫臉時整張臉會一起轉）
        self.belly = None      # 仰躺時看得到的肚子（淺色那塊）
        self.face_up = 0.0     # 仰頭的程度（0~1）：五官往上移、看得到下巴
        self.arms = []         # 站起來舉手時的上臂 (肩, 手肘, 寬, group)：小貓熊塗深色用


def _ears(b, rig, hx, hy, r):
    fx = hx + r * 0.06
    if b["ear"] == "fold":
        for s in (-1, 1):
            p = QPainterPath()
            b1 = QPointF(fx + s * r * 0.80, hy - r * 0.58)
            b2 = QPointF(fx + s * r * 0.20, hy - r * 0.96)
            tip = QPointF(fx + s * r * 0.70, hy - r * 0.40)
            p.moveTo(b1)
            p.quadTo(QPointF(fx + s * r * 0.55, hy - r * 1.22), b2)
            p.quadTo(QPointF(fx + s * r * 0.36, hy - r * 0.55), tip)
            p.closeSubpath()
            rig.overlay.append(p)
        return
    ear = b["ear"]
    rounded = ear in ("small", "round", "panda")
    if ear == "big":
        shape = [(0.98, -0.22), (0.86, -1.58), (0.06, -0.86)]
    elif ear == "panda":                  # 小貓熊：大大圓圓、分得很開的耳朵
        shape = [(1.04, -0.34), (0.84, -1.2), (0.34, -0.86)]
    elif ear == "lynx":                   # 緬因貓：又大又尖，尖端有長長的毛
        shape = [(0.96, -0.24), (0.80, -1.55), (0.10, -0.86)]
    elif ear == "small":                  # 波斯貓、英國長毛：小小圓圓、分得很開
        shape = [(1.0, -0.42), (0.86, -1.08), (0.40, -0.88)]
    elif ear == "round":                  # 石虎：圓圓的耳朵
        shape = [(0.96, -0.32), (0.74, -1.30), (0.18, -0.90)]
    else:
        shape = [(0.92, -0.30), (0.72, -1.34), (0.12, -0.90)]
    fu = getattr(rig, "face_up", 0.0)
    if fu:                                # 仰頭：耳朵往後、往兩邊倒（看起來比較低、比較開）
        shape = [(x * (1 + 0.1 * fu) + (0.22 * fu if y < -1.0 else 0.0), y * (1 - 0.16 * fu)) for x, y in shape]
    for s in (-1, 1):
        pts = [(fx + s * r * x, hy + r * y) for x, y in shape]
        rig.ears.append(pts)
        if rounded:                       # 圓耳朵：尖端用曲線
            (x0, y0), (x1, y1), (x2, y2) = pts
            mx, my = (x0 + x2) / 2, (y0 + y2) / 2
            ear_p = QPainterPath()
            ear_p.moveTo(x0, y0)
            ear_p.quadTo(x1 + (x1 - mx) * 0.38 + s * r * 0.08, y1 + (y1 - my) * 0.38, x2, y2)
            ear_p.closeSubpath()
            rig.near.append(ear_p)
        else:
            rig.near.append(poly(pts))
        if ear in ("tuft", "lynx"):
            ax, ay = pts[1]
            ln = 9 if ear == "lynx" else 5
            rig.tufts.append(((ax, ay), (ax + s * 1.5, ay - ln)))
            if ear == "lynx":
                rig.tufts.append(((ax - s * 0.6, ay + 0.6), (ax - s * 1.2, ay - ln * 0.75)))


def _head(b, rig, hx, hy, r):
    n0 = len(rig.near)
    try:
        _head_parts(b, rig, hx, hy, r)
    finally:
        rig.head_parts = rig.near[n0:]        # 這顆頭的形狀（布偶貓站起來時換成參考圖的頭，要先拿掉）


def _head_parts(b, rig, hx, hy, r):
    rig.head = (hx, hy, r)
    f = fluff_of(b)
    if f >= 2:                                # 臉旁一圈蓬蓬的毛（像獅子一樣框住臉）
        mane = (hx, hy + r * 0.2, r * (1.36 if b.get("mane") else 1.28), r * (1.12 if b.get("mane") else 1.06))
        if ref_coon(b):                       # 照參考圖：臉頰兩邊長長的毛往外、往下垂
            mane = (hx, hy + r * 0.25, r * 1.22, r * 0.95)
            rig.mane_path = shag(*mane, -15, 195, 9, 0.44, 0.42, 0, True)
            rig.near.append(rig.mane_path)
        elif toon_coon(b):                    # 卡通緬因貓：臉旁一圈尖尖的毛（像獅子）
            mane = (hx, hy + r * 0.25, r * 1.42, r * 1.12)
            rig.near.append(spiky(*mane, 13, 0.34, math.pi * 0.08, 0.45))
        elif rag_doll(b):                     # 布偶貓：只有耳朵下面、臉頰兩側翹出去幾撮毛
            mane = (hx, hy + r * 0.24, r * 1.2, r * 0.92)
            for sd in (-1, 1):
                rig.near.append(_rag_cheek(hx + sd * r * 0.98, hy + r * 0.12, r, sd))
        else:
            rig.near.append(fluffy(*mane, 22, 0.08))
        rig.ruffs.append(mane)
    if b.get("curly"):                        # 捲毛貓：頭頂圓圓的，兩頰一圈捲捲的毛
        rig.near.append(ellipse(hx, hy + r * 0.02, r * 1.06, r * 0.96))
        rig.near.append(curly_shape(hx, hy + r * 0.3, r * 1.16, r * 0.72, size=5.2, amp=0.1))
    elif rag_doll(b):                         # 布偶貓：頭是乾淨的圓（耳側的蓬毛另外加）
        rig.near.append(ellipse(hx, hy + 1, r * 1.1, r * 0.98))
    elif f:
        rig.near.append(fluffy(hx, hy + 1, r * 1.12, r * 0.98, 16, 0.06))
    elif b.get("face") in ("flat", "round"):
        rig.near.append(ellipse(hx, hy + r * 0.06, r * 1.12, r * 0.98))
    else:
        rig.near.append(ellipse(hx, hy + r * 0.04, r * 1.06, r * 0.96))
    _ears(b, rig, hx, hy, r)


def rig_stand(look, t, phase=0.0, amp=0.0, lift=0.0, leg_angles=None, stretch=0.0, head_dx=0.0, head_dy=0.0):
    b = look.b()
    rig = Rig()
    L = b["leg_len"]
    rx, ry, r = b["body_rx"] * (1 + stretch), b["body_ry"], b["head_r"]
    bob = -abs(math.sin(phase)) * 1.4 if amp else 0.0
    cx = 68
    hip_y = GROUND_Y - L - lift
    cy = hip_y - ry * (0.62 if rag_doll(b) else 0.35) + bob      # 布偶貓：身體高一點，看得到短短胖胖的腳
    hx, hy = cx + rx * 0.82 + head_dx, cy - ry * 0.75 - r * 0.35 + bob * 0.4 + head_dy
    if rag_doll(b):                           # 布偶貓：頭抬高一點（參考圖）
        hy -= 3

    # 腳：近側前、遠側前、近側後、遠側後
    if leg_angles is None:
        s = math.sin(phase)
        leg_angles = (amp * s, -amp * s, -amp * s, amp * s)
    hips = [(cx + rx * 0.45, True), (cx + rx * 0.66, False),
            (cx - rx * 0.60, True), (cx - rx * 0.38, False)]
    for (x, near), ang in zip(hips, leg_angles):
        pth, foot = leg(x, hip_y, L, b["leg_w"], ang)
        (rig.near if near else rig.far).append(pth)
        rig.legs.append((QPointF(x, hip_y), foot, b["leg_w"], "near" if near else "far"))

    # 身體
    rig.near.append(body_shape(b, cx, cy, rx, ry))
    if fluff_of(b) >= 2:                      # 胸前的大圍脖
        ruff = (hx - r * 0.3, hy + r * 1.0, r * (1.05 if b.get("mane") else 0.92), r * 0.86)
        if ref_coon(b):                       # 照參考圖：胸前一大片往下垂的圍兜
            rig.bib_path = shag(ruff[0], ruff[1], ruff[2] * 1.05, ruff[3], 15, 165, 7, 0.75, 0.85, 1)
            rig.near.append(rig.bib_path)
        else:
            rig.near.append(spiky(*ruff, 12 if toon_coon(b) else 10, 0.26 if toon_coon(b) else 0.15, 0.0, 0.2)
                            if toon_coon(b) or rag_doll(b) else fluffy(*ruff, 14, 0.11))
        rig.ruffs.append(ruff)
    elif b.get("curly"):                      # 捲毛貓：胸前奶油色的捲毛圍兜
        ruff = (hx - r * 0.3, hy + r * 1.0, r * 0.8, r * 0.72)
        rig.bib_path = curly_shape(*ruff, size=5.0, amp=0.12)
        rig.near.append(rig.bib_path)
    elif b["fluffy"]:
        rig.near.append(fluffy(hx - r * 0.35, hy + r * 0.95, r * 0.72, r * 0.62, 9, 0.08))  # 胸前毛
    rig.torsos.append(("body", cx, cy, rx, ry))

    # 尾巴（往上翹，會左右輕擺）
    sway = 4 * math.sin(t * 2.1)
    sx, sy = cx - rx * 0.88, cy - ry * 0.2
    c = tail_path((sx, sy), (sx - 12, sy + 3), (sx - 21, sy - 11), (sx - 13 + sway, sy - 27))
    if ref_coon(b):                           # 參考圖：長長的大尾巴往上捲
        c = tail_path((sx, sy), (sx - 13, sy - 2), (sx - 26, sy - 38), (sx + 2 + sway, sy - 50))
    elif b.get("redpanda"):                   # 小貓熊：長長的尾巴往後拖，尾巴尖微微往上
        c = tail_path((sx + 2, sy), (sx - 9, sy + 1.5), (sx - 19, sy + 1.5), (sx - 28, sy + sway * 0.25))
    elif rag_doll(b):                         # 布偶貓：粗粗的尾巴往後、往上捲，尾巴尖往前彎
        c = tail_path((sx + 2, sy + 2), (sx - 14, sy), (sx - 24, sy - 22), (sx - 14 + sway, sy - 34))
    rig.tail = (c, b["tail_w"])
    rig.near.append(tail_shape(b, c, b["tail_w"]))

    _head(b, rig, hx, hy, r)
    rig.shadow = (cx, rx + 6)
    if b.get("sprite"):                       # 用參考圖畫的品種：站著／走路用零件圖（breed_sprite.py），這裡記下怎麼擺
        rig.rag = dict(breed=b["sprite"], dy=bob - lift, angles=tuple(leg_angles), sway=sway)
    return rig


def taper(a, b, r0, r1):
    """兩端粗細不一樣的圓頭管子（手臂用）：a 端半徑 r0、b 端半徑 r1"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = max(0.01, math.hypot(dx, dy))
    ux, uy = dx / d, dy / d
    nx, ny = -uy, ux
    p = QPainterPath()
    p.moveTo(a[0] + nx * r0, a[1] + ny * r0)
    p.lineTo(b[0] + nx * r1, b[1] + ny * r1)
    p.lineTo(b[0] - nx * r1, b[1] - ny * r1)
    p.lineTo(a[0] - nx * r0, a[1] - ny * r0)
    p.closeSubpath()
    p = p.united(ellipse(a[0], a[1], r0, r0)).united(ellipse(b[0], b[1], r1, r1))
    return p.simplified()


def leg_to(hx, hy, tx, ty, w):
    """從 (hx,hy) 伸向目標點的腳"""
    dx, dy = tx - hx, ty - hy
    length = max(4.0, math.hypot(dx, dy))
    deg = math.degrees(math.atan2(-dx, dy))
    return leg(hx, hy, length, w, deg)


def rig_sit(look, t, groom=False, head_dx=0.0, head_dy=0.0):
    b = look.b()
    rig = Rig()
    r = b["head_r"]
    cx = 64
    dl = (17 - b["leg_len"]) * 0.55
    hrx = b["body_rx"] * 0.64
    haunch = (cx - 8, GROUND_Y - 14, hrx, 14)
    short = b.get("sit_short", 0.0)          # 坐著時脖子（胸口）縮短多少：胸口往下、變矮一點，頭跟著低下來
    chest = (cx + 6, GROUND_Y - 27 + dl + short * 0.5, b["body_ry"] * 0.82 + short * 0.15, 20 - dl * 0.3 - short * 0.5)
    hx, hy = cx + 10 + head_dx, chest[1] - chest[3] - r * 0.35 + head_dy
    if groom:
        hy += 2.5 + math.sin(t * 9) * 0.8      # 低頭舔的時候頭跟著點

    # 前腳（筆直；理毛時近側那隻舉到嘴邊）
    leg_top = GROUND_Y - b["leg_len"] - 7
    for x, near in ((cx + 10, False), (cx + 2, True)):
        if near and groom:
            lick = math.sin(t * 9)
            mx = hx + r * 0.06 + r * 0.15 + lick * r * 0.06
            my = hy + r * 0.62 + lick * r * 0.12
            hip = (cx + 7, chest[1] + chest[3] * 0.15)
            pth, foot = leg_to(hip[0], hip[1], mx, my, b["leg_w"])
            rig.front.append(pth)
            rig.legs.append((QPointF(*hip), foot, b["leg_w"], "front"))
            rig.tongue = lick > -0.2
            continue
        pth, foot = leg(x, leg_top, b["leg_len"] + 7, b["leg_w"], 0)
        (rig.near if near else rig.far).append(pth)
        rig.legs.append((QPointF(x, leg_top), foot, b["leg_w"], "near" if near else "far"))

    rig.near.append(body_shape(b, *haunch, bumps=14))
    rig.near.append(body_shape(b, *chest, bumps=14))
    if fluff_of(b) >= 2:                      # 坐著時胸前蓬蓬的圍脖
        ruff = (hx - r * 0.05, hy + r * 1.05, r * (1.05 if b.get("mane") else 0.95), r * 0.8)
        if ref_coon(b):                       # 照參考圖：胸前一大片往下垂的圍兜
            rig.bib_path = shag(ruff[0], ruff[1], ruff[2] * 1.05, ruff[3], 15, 165, 7, 0.75, 0.85, 1)
            rig.near.append(rig.bib_path)
        else:
            rig.near.append(spiky(*ruff, 12 if toon_coon(b) else 10, 0.26 if toon_coon(b) else 0.15, 0.0, 0.2)
                            if toon_coon(b) or rag_doll(b) else fluffy(*ruff, 14, 0.11))
        rig.ruffs.append(ruff)
    elif b.get("curly"):                      # 捲毛貓：胸前奶油色的捲毛圍兜（坐著時大大一塊）
        ruff = (hx - r * 0.05, hy + r * 1.08, r * 0.9, r * 0.78)
        rig.bib_path = curly_shape(*ruff, size=5.0, amp=0.12)
        rig.near.append(rig.bib_path)
    rig.torsos += [("haunch",) + haunch, ("chest",) + chest]
    paw = (cx - 4, GROUND_Y - 3.6, 9.5, 3.9)
    rig.near.append(ellipse(*paw))
    rig.paws.append(paw)

    # 尾巴繞到前面，尾巴尖偶爾翹一下
    flick = max(0.0, math.sin(t * 1.7)) ** 3 * 7
    sx, sy = haunch[0] - haunch[2] * 0.8, GROUND_Y - 6
    c = tail_path((sx, sy), (sx - 12, GROUND_Y + 1), (cx - 6, GROUND_Y + 2), (cx + 22, GROUND_Y - 3 - flick))
    rig.tail = (c, b["tail_w"])
    rig.near.append(tail_shape(b, c, b["tail_w"]))

    _head(b, rig, hx, hy, r)
    rig.shadow = (cx, 30)
    return rig


def rig_sit_rp(look, t, mode="sit", amount=1.0):
    """小貓熊的坐姿：像小熊一樣屁股坐地、身體挺直，後腳掌往前伸，尾巴直直往後平放在地上（不會盤到前面）。
    mode：sit 坐著／groom 舔手洗臉／eat 一隻手抓著食物送到嘴邊吃／drink 手伸進水裡沾一沾再舉起來舔"""
    b = look.b()
    rig = Rig()
    r = b["head_r"]
    w = b["leg_w"]
    cx = 66
    breath = math.sin(t * 2.2) * 0.5
    haunch = (cx - 6, GROUND_Y - 13, 17.0, 13.5)
    chest = (cx + 4, GROUND_Y - 27 + breath * 0.3, 12.5, 17.0)
    hx, hy = cx + 11, chest[1] - chest[3] - r * 0.28
    held = None
    # 前腳：遠側那隻一直撐在地上
    sh_far = (cx + 9, chest[1] - 2)
    pth, foot = leg_to(sh_far[0], sh_far[1], cx + 13, GROUND_Y - w * 0.3, w * 0.95)
    rig.far.append(pth)
    rig.legs.append((QPointF(*sh_far), foot, w * 0.95, "far"))
    # 近側前腳：看在做什麼
    sh = (cx + 6, chest[1] - 4)
    raise_to = None
    if mode == "eat":                         # 抓著食物送到嘴邊，一口一口咬
        bite = math.sin(t * 7)
        hy += 1.5 + max(0.0, bite) * 0.8
        raise_to = (hx + r * 0.55, hy + r * 0.72 - max(0.0, bite) * 1.2)
        held = (raise_to[0] + 2.5, raise_to[1] - 3.5)
        rig.mouth = "open" if bite > 0.55 else "normal"
    elif mode == "drink":                     # 沾水 → 舉起來 → 舔
        ph = (t * 0.55) % 1.0
        dip = (cx + 30, GROUND_Y - 5)
        lick = (hx + r * 0.5, hy + r * 0.75)
        if ph < 0.3:                          # 手伸下去沾水
            k = math.sin(ph / 0.3 * math.pi / 2)
            raise_to = (lick[0] + (dip[0] - lick[0]) * k, lick[1] + (dip[1] - lick[1]) * k)
            hy += 3 * k
            hx += 2 * k
        elif ph < 0.45:                       # 舉回嘴邊
            k = (ph - 0.3) / 0.15
            raise_to = (dip[0] + (lick[0] - dip[0]) * k, dip[1] + (lick[1] - dip[1]) * k)
            hy += 3 * (1 - k)
            hx += 2 * (1 - k)
            rig.drip = raise_to
        else:                                 # 舔手
            l = math.sin(t * 10)
            raise_to = (lick[0], lick[1] + l * 1.2)
            rig.tongue = l > -0.3
            rig.drip = raise_to if ph < 0.6 else None
    elif mode == "groom":
        l = math.sin(t * 9)
        hy += 2.0 + l * 0.6
        raise_to = (hx + r * 0.45, hy + r * 0.72 + l * 1.4)
        rig.tongue = l > -0.2
    if raise_to:
        pth, foot = leg_to(sh[0], sh[1], raise_to[0], raise_to[1], w * 0.95)
        rig.front.append(pth)
        rig.legs.append((QPointF(*sh), foot, w * 0.95, "front"))
    else:
        pth, foot = leg_to(sh[0], sh[1], cx + 7, GROUND_Y - w * 0.3, w * 0.95)
        rig.near.append(pth)
        rig.legs.append((QPointF(*sh), foot, w * 0.95, "near"))
    # 身體：屁股、挺直的胸口
    rig.near.append(body_shape(b, *haunch, bumps=14))
    rig.near.append(body_shape(b, *chest, bumps=12))
    rig.torsos += [("haunch",) + haunch, ("chest",) + chest]
    # 後腳掌往前伸在地上（深色）
    paw = (cx + 1, GROUND_Y - 3.8, 9.0, 4.0)
    rig.near.append(ellipse(*paw))
    rig.paws.append(paw)
    # 尾巴：從屁股後面直直往後平放在地上，尾巴尖微微翹起、偶爾掃一下
    sway = math.sin(t * 1.3) * 1.5
    sx, sy = haunch[0] - haunch[2] * 0.55, GROUND_Y - 9
    c = tail_path((sx, sy), (sx - 11, GROUND_Y - 6), (sx - 24, GROUND_Y - 6 + sway * 0.3),
                  (sx - 34, GROUND_Y - 11 + sway))
    rig.tail = (c, b["tail_w"])
    rig.back_tail = True
    _head(b, rig, hx, hy, r)
    if held:
        rig.held = held
    rig.shadow = (cx - 6, 30)
    return rig


def rig_sleep_rp(look, t, style="curl"):
    """小貓熊睡覺。curl：縮成一顆球、長尾巴繞過來蓋住臉；sprawl：整隻趴平攤開（在高處納涼），下巴貼在平台上"""
    b = look.b()
    rig = Rig()
    breath = 1 + 0.035 * math.sin(t * 2.0)
    w = b["leg_w"]
    if style == "sprawl":
        cx = 62
        rx, ry = b["body_rx"] + 4, 9.0 * breath
        cy = GROUND_Y - ry + 1
        r = b["head_r"] * 0.92
        hx, hy = cx + rx * 0.95, GROUND_Y - r * 0.78
        # 四隻腳攤開：前腳往前伸、後腳往後伸，平貼在平台上
        for x0, x1, near in ((cx + rx * 0.55, hx + r * 1.05, False), (cx + rx * 0.45, hx + r * 0.95, True),
                             (cx - rx * 0.5, cx - rx * 1.32, False), (cx - rx * 0.4, cx - rx * 1.22, True)):
            y = GROUND_Y - w * 0.45 - (1.5 if not near else 0)
            pth = taper((x0, y), (x1, y + 0.5), w * 0.5, w * 0.45)
            (rig.near if near else rig.far).append(pth)
            rig.legs.append((QPointF(x0, y), QPointF(x1, y + 0.5), w * 0.9, "near" if near else "far"))
        rig.near.append(body_shape(b, cx, cy, rx, ry))
        rig.torsos.append(("body", cx, cy, rx, ry))
        sway = math.sin(t * 0.9) * 1.0
        sx = cx - rx * 0.9
        c = tail_path((sx, cy - 3), (sx - 12, cy - 5), (sx - 24, cy - 5), (sx - 32, cy - 6 + sway))
        rig.tail = (c, b["tail_w"])
        rig.back_tail = True
        _head(b, rig, hx, hy, r)
        rig.eyes = "closed"
        rig.shadow = (cx, rx + 8)
        return rig
    # curl：圓滾滾的一顆球，尾巴從屁股繞到前面蓋住臉
    cx = 60
    rx, ry = b["body_rx"] * 0.7 + 3, 15.0 * breath
    cy = GROUND_Y - ry + 0.5
    r = b["head_r"] * 0.9
    hx, hy = cx + rx * 0.92, GROUND_Y - r * 0.92
    rig.near.append(body_shape(b, cx, cy, rx, ry))
    rig.torsos.append(("body", cx, cy, rx, ry))
    paw = (hx + r * 0.2, GROUND_Y - 3.2, 7, 3.4)
    rig.near.append(ellipse(*paw))
    rig.paws.append(paw)
    _head(b, rig, hx, hy, r)
    flick = math.sin(t * 0.8) * 0.8
    sx, sy = cx - rx * 0.8, cy + ry * 0.3
    c = tail_path((sx, sy), (sx - 6, GROUND_Y + 4), (hx - r * 0.9, GROUND_Y + 3),
                  (hx + r * 0.7, hy + r * 0.38 + flick))
    rig.tail = (c, b["tail_w"])
    rig.front_tail = True
    rig.eyes = "closed"
    rig.shadow = (cx + 4, rx + 8)
    return rig


def rig_standup_side(look, t, amount=1.0, slim=0.72, arm=0.62, face_up=0.0, step=None):
    """站起來（從旁邊看，面向右）：比例跟正面站姿一樣（窄身體、短短直直的手），
    後腳蹲在地上、身體直直立起來，前腳往前舉、手心朝前看得到肉球，頭在上面往上仰"""
    b = look.b()
    rig = Rig()
    r = b["head_r"]
    k = max(0.0, min(1.0, amount))
    ease = k * k * (3 - 2 * k)
    w = b["leg_w"]
    sway = math.sin(t * 5.0) * 1.0 * k
    rx = (b["body_ry"] * 0.9 + 1) * slim * 0.92      # 前後厚度（側面）
    ry = 23.0
    cx = MIRROR_X - 2 + sway * 0.3
    cy = GROUND_Y - 15 - ry + 3
    if step is not None:                                  # 站著走路（穿造型衣）：身體一上一下、往前傾一點點
        cy -= 2.5 + abs(math.sin(step)) * 1.4
    # 尾巴：從屁股後面垂到地上，往後彎
    c = tail_path((cx - rx * 0.6, cy + ry * 0.6), (cx - rx - 6, cy + ry * 0.95),
                  (cx - rx - 14, GROUND_Y - 2), (cx - rx - 22, GROUND_Y - 7 - 2.5 * math.sin(t * 2)))
    rig.tail = (c, b["tail_w"])
    rig.back_tail = True
    # 後腳：大腿圓圓的蹲著，腳掌往前平放在地上（遠的那隻在後面）
    for grp, off in (("far", 3.0), ("near", -1.0)):
        hip = (cx - rx * 0.25 + off, cy + ry * 0.55)
        fx_, fy_ = cx + rx * 0.45 + off, GROUND_Y - w * 0.3
        if step is not None:                              # 兩隻腳一前一後輪流跨出去，往前跨的那隻抬起來
            ph = step + (0.0 if grp == "near" else math.pi)
            fx_ = hip[0] + 3 + math.sin(ph) * 8
            fy_ -= max(0.0, math.cos(ph)) * 4.5
        pth, foot = leg_to(hip[0], hip[1], fx_, fy_, w * 1.05)
        thigh = ellipse(hip[0] + 1, hip[1] + 2, w * 1.25, w * 1.45)
        path = pth.united(thigh).simplified()
        (rig.far if grp == "far" else rig.near).append(path)
        rig.legs.append((QPointF(*hip), foot, w * 1.05, grp))
    # 身體：直直立起來，稍微往後靠一點
    rig.near.append(body_shape(b, cx, cy, rx, ry, bumps=16))
    rig.torsos.append(("body", cx, cy, rx, ry))
    rig.belly = (cx + rx * 0.45, cy + 2, rx * 0.5, ry * 0.72)
    # 頭：在上面、往前一點，往上仰
    hx, hy = cx + rx * 0.35 + sway * 0.5, cy - ry - r * 0.32 - 4.5 * face_up
    rig.face_up = face_up
    _head(b, rig, hx, hy, r)
    # 前腳：短短直直、圓圓的，從胸口往前上方舉起來（遠的那隻畫在後面），舉高時看得到肉球
    rig.arms = []
    rig.beans = []
    for grp, off, ph in (("far", -3.0, 1.3), ("near", 2.0, 0.0)):
        wob = math.sin(t * 6 + ph) * 1.2 * k
        sh = (cx + rx * 0.5 + off * 0.3, cy - ry * (0.05 if step is not None else 0.45))   # 走路：手在胸口下面一點
        a0 = math.radians(80 + (math.sin(step + (0 if grp == "far" else math.pi)) * 18 if step is not None else 0))   # 手放下：垂在胸前（走路時前後擺）
        a1 = math.radians(-62 + wob * 3 + off * 2)              # 舉起來：往前上方
        ang = a0 + (a1 - a0) * ease
        L = 26 * arm
        pw = (sh[0] + math.cos(ang) * L, sh[1] + math.sin(ang) * L)
        aw = 0.75 + 0.25 * arm
        arm_p = taper(sh, pw, w * 0.78 * aw, w * 0.66 * aw)
        prx, pry = w * 0.82 * aw, w * 0.78 * aw
        if grp == "far":
            rig.far += [arm_p, ellipse(pw[0], pw[1], prx, pry)]
            rig.legs.append((QPointF(*sh), QPointF(*pw), w * 1.4 * aw, "far"))
        else:
            rig.front.append(arm_p)
            rig.arms.append((QPointF(*sh), QPointF(*pw), w * 1.4 * aw, "near"))
            rig.front.append(ellipse(pw[0], pw[1], prx, pry))
            rig.paws.append((pw[0], pw[1], prx, pry))
            if math.sin(ang) < -0.35:
                rig.beans.append((pw[0] + 1, pw[1], math.degrees(ang) + 90, w * 1.1, True))
    rig.look = (1.0, -0.8 * face_up)
    rig.shadow = (cx + 4, rx + 12)
    rig.upright = True
    return rig


def rig_belly_up(look, t):
    """仰躺（從旁邊看，面向右）：就是「摸毛站姿」整隻往後躺平 —
    窄窄的身體平躺、肚子朝上；短短直直的前腳垂在身體旁邊（往屁股那邊放）；
    後腳直直往後伸；尾巴接在後面平放在地上；頭在右邊、後腦勺貼地、臉朝天花板（耳朵朝右）"""
    b = look.b()
    rig = Rig()
    breath = 1 + 0.035 * math.sin(t * 1.8)
    w = b["leg_w"]
    r = b["head_r"]
    rx = 23.0                                        # 身體長度的一半（= 站姿的身高）
    ry = ((b["body_ry"] * 0.9 + 1) * 0.72) * 0.8 * breath   # 身體厚度（側面看比較扁）
    cx = 64
    cy = GROUND_Y - ry - 1
    top = cy - ry
    sw = math.sin(t * 1.2)
    # 尾巴：從屁股往左平放在地上，尾巴尖輕輕甩
    sx = cx - rx * 0.95
    c = tail_path((sx + 4, cy + ry * 0.3), (sx - 10, GROUND_Y - 3), (sx - 20, GROUND_Y - 2),
                  (sx - 28, GROUND_Y - 6 + sw * 2))
    rig.tail = (c, b["tail_w"])
    rig.back_tail = True
    # 後腳：直直往後（左邊）伸，稍微離開地面一點；遠的那隻在後面
    for grp, off in (("far", -2.5), ("near", 1.5)):
        hip = (cx - rx * 0.55 + off * 0.6, cy + ry * 0.35)
        foot = (hip[0] - 11 + off, GROUND_Y - w * 0.55)
        path = taper(hip, foot, w * 0.62, w * 0.5).united(ellipse(foot[0], foot[1], w * 0.62, w * 0.55)).simplified()
        (rig.far if grp == "far" else rig.front).append(path)
        rig.legs.append((QPointF(*hip), QPointF(*foot), w * 1.05, grp))
        if grp == "near":
            rig.paws.append((foot[0], foot[1], w * 0.62, w * 0.55))
    # 身體：窄窄的平躺
    rig.near.append(body_shape(b, cx, cy, rx, ry, bumps=16))
    rig.torsos.append(("body", cx, cy, rx, ry))
    rig.belly = (cx + 1, top + ry * 0.45, rx * 0.8, ry * 0.42)
    # 前腳：跟站姿手放下一樣短短直直、圓圓的，從肩膀垂在身體旁邊、往屁股方向放
    rig.arms = []
    for grp, off in (("far", -2.0), ("near", 2.0)):
        sh = (cx + rx * 0.55 + off * 0.6, cy + ry * 0.3)
        pw = (sh[0] - 12 + off * 0.5 + math.sin(t * 1.6 + off) * 0.4, sh[1] - off * 0.3)
        arm_p = taper(sh, pw, w * 0.55, w * 0.46)
        prx, pry = w * 0.56, w * 0.5
        if grp == "far":
            rig.far += [arm_p, ellipse(pw[0], pw[1], prx, pry)]
            rig.legs.append((QPointF(*sh), QPointF(*pw), w * 1.3, "far"))
        else:
            rig.front += [arm_p, ellipse(pw[0], pw[1], prx, pry)]
            rig.arms.append((QPointF(*sh), QPointF(*pw), w * 1.3, "near"))
            rig.paws.append((pw[0], pw[1], prx, pry))
    # 頭：在右邊，後腦勺貼地、臉朝上（整顆頭轉 90 度，耳朵朝右）
    ang = 90.0 + 2.5 * math.sin(t * 0.9)
    hx, hy = cx + rx + r * 0.62, GROUND_Y - r * 0.92
    n_near, n_ears = len(rig.near), len(rig.ears)
    rig.face_up = 0.6
    _head(b, rig, hx, hy, r)
    tr = QTransform()
    tr.translate(hx, hy)
    tr.rotate(ang)
    tr.translate(-hx, -hy)
    for i in range(n_near, len(rig.near)):
        if rig.mane_path is not None and rig.near[i] is rig.mane_path:
            rig.mane_path = tr.map(rig.mane_path)
            rig.near[i] = rig.mane_path
        else:
            rig.near[i] = tr.map(rig.near[i])
    rig.ears_flat = [list(e) for e in rig.ears]
    for i in range(n_ears, len(rig.ears)):
        rig.ears[i] = [(tr.map(QPointF(x, y)).x(), tr.map(QPointF(x, y)).y()) for x, y in rig.ears[i]]
    rig.head_parts = rig.near[n_near:]         # 轉過的頭（用參考圖畫的品種要換掉）
    rig.head_rot = (hx, hy, ang)
    rig.look = (0.0, 0.0)
    rig.shadow = (cx + 6, rx + 22)
    return rig


def rig_sleep(look, t):
    b = look.b()
    rig = Rig()
    breath = 1 + 0.035 * math.sin(t * 2.0)
    cx = 66
    rx, ry = b["body_rx"] + 5, 12.5 * breath
    cy = GROUND_Y - ry + 0.5
    r = b["head_r"] * 0.92
    hx, hy = cx + rx * 0.62, GROUND_Y - r * 0.9

    sx, sy = cx - rx * 0.95, GROUND_Y - 7
    c = tail_path((sx, sy), (sx - 9, GROUND_Y + 1), (cx - 5, GROUND_Y + 4), (cx + rx * 0.42, GROUND_Y - 2))

    rig.near.append(body_shape(b, cx, cy, rx, ry))
    rig.torsos.append(("body", cx, cy, rx, ry))
    rig.tail = (c, b["tail_w"])
    rig.near.append(tail_shape(b, c, b["tail_w"]))
    paw = (hx + r * 0.55, GROUND_Y - 3.2, 7, 3.4)
    rig.near.append(ellipse(*paw))
    rig.paws.append(paw)
    _head(b, rig, hx, hy, r)
    rig.eyes = "closed"
    rig.shadow = (cx, rx + 4)
    return rig


PEEK_UP = 0.92          # 探頭時，頭的中心在箱子前緣上面多高（乘上頭的半徑）：下巴剛好藏在箱子裡


def box_hide_depth(look):
    """躲進紙箱時，頭要往下沉多少（畫布單位）才會連耳朵尖都躲到箱子前緣下面"""
    b = look.b()
    r = b["head_r"]
    k = {"big": 1.6, "fold": 1.25, "lynx": 1.58, "small": 1.12, "round": 1.32}.get(b["ear"], 1.36)
    extra = {"tuft": 5.5, "lynx": 9.5}.get(b["ear"], 0.0)
    if b["fluffy"]:
        k = max(k, 1.15)
    return r * (PEEK_UP + k) + extra + 2.0


def rig_boxhead(look, t, cx, rim_y, sink=0.0, paw=None, clip=None):
    """從紙箱（或貓屋的洞）裡露出來的正面的頭。cx = 臉的中心 x、rim_y = 箱子前緣 / 洞口下緣的 y（畫布座標）
    sink：0 = 探頭（下巴藏起來）、1 = 整顆縮進去；paw：(肩膀, 爪子尖) 伸出來打滑鼠的手
    clip：貓屋洞口的形狀，頭只畫在洞裡面（手不受影響，會從洞口伸出來）"""
    b = look.b()
    rig = Rig()
    rig.no_flip = True
    rig.boxhead = True
    r = b["head_r"]
    hy = rim_y - r * PEEK_UP + sink * box_hide_depth(look) + 0.6 * math.sin(t * 1.6) * (1 - sink)
    _head(b, rig, cx - r * 0.06, hy, r)       # _head 會把臉往右挪 0.06r，這裡先扣掉，臉才會正好置中
    if paw:
        (sx, sy), (tx, ty) = paw
        w = b["leg_w"]
        ang = math.degrees(math.atan2(tx - sx, sy - ty))          # 0 = 往正上方
        a = math.radians(ang)
        px, py = tx - w * 0.35 * math.sin(a), ty + w * 0.35 * math.cos(a)   # 圓圓的手掌中心
        grp = "front" if clip is not None else "near"            # 有洞口的話，手要畫在洞口外面（不被裁掉）
        parts = rig.front if clip is not None else rig.near
        pth, foot = leg_to(sx, sy, px, py, w)
        parts.append(pth)
        rig.legs.append((QPointF(sx, sy), QPointF(px, py), w, grp))
        ball = ellipse(px, py, w * 0.82, w * 0.74)
        if ang:
            from PySide6.QtGui import QTransform
            tr = QTransform()
            tr.translate(px, py)
            tr.rotate(ang)
            tr.translate(-px, -py)
            ball = tr.map(ball)
        parts.append(ball)
        rig.paws.append((px, py, w * 0.82, w * 0.74))
        rig.beans = (px, py, ang, w)
    rig.shadow = (cx, 0.0)
    rig.head_clip = clip
    if b.get("sprite"):                        # 用參考圖畫的品種：用紙箱探頭那張的頭和前腳
        rig.rag = dict(breed=b["sprite"], pose="boxhead", cx=cx, rim_y=rim_y - 0.6 * math.sin(t * 1.6) * (1 - sink), sink=sink,
                       depth=box_hide_depth(look), t=t)
    return rig


def rig_stretch(look, t, k):
    """伸懶腰：前腳往前伸、胸口貼地、屁股翹高。k = 0（站著）~ 1（伸到底）"""
    from PySide6.QtGui import QTransform
    b = look.b()
    rig = Rig()
    L = b["leg_len"]
    rx, ry, r = b["body_rx"] * (1 + 0.06 * k), b["body_ry"], b["head_r"]
    cx = 66
    cy = GROUND_Y - L - ry * 0.35 + k * L * 0.35
    tilt = 15 * k

    def tp(x, y):          # 跟著身體傾斜後的位置
        return rot((x, y), (cx, cy), tilt)

    # 後腳：直直撐地
    for fx_, group in ((-0.38, "far"), (-0.58, "near")):
        hx_, hy_ = tp(cx + rx * fx_, cy + ry * 0.4)
        pth, foot = leg(hx_, hy_, GROUND_Y - hy_ + b["leg_w"] * 0.3, b["leg_w"], 0)
        (rig.near if group == "near" else rig.far).append(pth)
        rig.legs.append((QPointF(hx_, hy_), foot, b["leg_w"], group))
    # 前腳：往前伸直貼地
    for fx_, group, extra in ((0.66, "far", 4), (0.48, "near", 0)):
        hx_, hy_ = tp(cx + rx * fx_, cy + ry * 0.4)
        tx = hx_ + k * (L + 10 + extra)
        pth, foot = leg_to(hx_, hy_, tx, GROUND_Y - b["leg_w"] * 0.3, b["leg_w"])
        (rig.near if group == "near" else rig.far).append(pth)
        rig.legs.append((QPointF(hx_, hy_), foot, b["leg_w"], group))

    tr = QTransform()
    tr.translate(cx, cy)
    tr.rotate(tilt)
    tr.translate(-cx, -cy)
    body = body_shape(b, cx, cy, rx, ry)
    rig.near.append(tr.map(body))
    rig.torsos.append(("body", cx, cy, rx, ry))

    # 尾巴高高翹起
    sx, sy = tp(cx - rx * 0.88, cy - ry * 0.2)
    c = tail_path((sx, sy), (sx - 10, sy - 4 - 6 * k), (sx - 12, sy - 20 - 8 * k), (sx - 4 + 2 * math.sin(t * 3), sy - 32 - 6 * k))
    rig.tail = (c, b["tail_w"])
    rig.near.append(tail_shape(b, c, b["tail_w"]))

    hx = cx + rx * 0.86 + 4 * k
    hy = cy - ry * 0.75 - r * 0.35 + k * 12
    _head(b, rig, hx, hy, r)
    rig.shadow = (cx + 6, rx + 10)
    return rig


# ---------------------------------------------------------------- 正面打字
KB_ROWS, KB_COLS = 3, 10


def key_rect(i):
    """第 i 個鍵（0~29）的中心與大小；左半邊 0~4、15~19、...（欄 0~4 給左手）"""
    row, col = divmod(i, KB_COLS)
    kt, kb = GROUND_Y - 16.0, GROUND_Y - 1.5
    v = (row + 0.5) / KB_ROWS
    y = kt + 1.6 + v * (kb - kt - 3.2)
    hw = 33 + 6 * v
    x = MIRROR_X - hw + (col + 0.5) * (2 * hw / KB_COLS)
    return x, y, 2 * hw / KB_COLS - 1.3, (kb - kt - 3.2) / KB_ROWS - 1.1


def rig_type(look, t, ex):
    """正面坐在鍵盤後面。ex: L/R = 左右爪按下的程度 0~1，kL/kR = 各自敲的鍵"""
    b = look.b()
    rig = Rig()
    rig.no_flip = True
    r = b["head_r"]
    cx = MIRROR_X
    brx = b["body_ry"] * 1.2 + 2
    bry = 21.0
    cy = GROUND_Y - 22
    bob = math.sin(t * 1.3) * 0.4
    hx, hy = cx, cy - bry - r * 0.42 + bob

    sway = 3 * math.sin(t * 2.0)
    c = tail_path((cx + brx * 0.5, cy + bry * 0.75), (cx + brx + 12, cy + bry * 0.6),
                  (cx + brx + 15, cy - 4), (cx + brx + 8 + sway, cy - 17))
    rig.tail = (c, b["tail_w"])
    rig.near.append(tail_shape(b, c, b["tail_w"]))
    rig.near.append(body_shape(b, cx, cy, brx, bry, bumps=16))
    rig.torsos.append(("front", cx, cy, brx, bry))
    _head(b, rig, hx, hy, r)

    w = b["leg_w"] * 0.95
    for side, sgn in (("L", -1), ("R", 1)):
        press = ex.get(side, 0.0)
        k = ex.get("k" + side, 12 if sgn < 0 else 17)
        kx, ky, _, _ = key_rect(k)
        sh = (cx + sgn * brx * 0.48, cy - bry * 0.3)
        pth, foot = leg_to(sh[0], sh[1], kx, ky - 4.5 + press * 4.0, w)
        rig.front.append(pth)
        rig.legs.append((QPointF(*sh), foot, w, "front"))

    pressed = set()
    if ex.get("L", 0) > 0.5:
        pressed.add(ex.get("kL"))
    if ex.get("R", 0) > 0.5:
        pressed.add(ex.get("kR"))
    rig.keyboard = {"pressed": pressed}
    rig.look = ex.get("look", (0.0, 0.9))
    rig.shadow = (cx, 44)
    return rig


def _paint_keyboard(p, rig):
    kt, kb = GROUND_Y - 16.0, GROUND_Y - 1.5
    body = poly([(MIRROR_X - 35, kt), (MIRROR_X + 35, kt), (MIRROR_X + 41, kb), (MIRROR_X - 41, kb)])
    p.setPen(_pen(QColor("#1f2227"), 1.4))
    p.setBrush(QColor("#3d424b"))
    p.drawPath(body)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#2b2f35"))
    p.drawPath(poly([(MIRROR_X - 41, kb), (MIRROR_X + 41, kb), (MIRROR_X + 41, kb + 2), (MIRROR_X - 41, kb + 2)]))
    for i in range(KB_ROWS * KB_COLS):
        x, y, kw, kh = key_rect(i)
        if i == 25 or i == 24:            # 空白鍵（兩格合一）
            if i == 25:
                continue
            kw = kw * 2 + 1.3
            x += kw / 4 + 0.3
        hit = i in rig.keyboard["pressed"] or (i == 24 and 25 in rig.keyboard["pressed"])
        p.setBrush(QColor("#9fd8ff") if hit else QColor("#6c727d"))
        p.drawRoundedRect(QRectF(x - kw / 2, y - kh / 2 + (0.6 if hit else 0), kw, kh), 1.0, 1.0)


CLIMB_LIFT = 25


def climb_anchor(look):
    """爬牆時（面向右）：腳掌碰到視窗邊緣的 x，以及身體中心的 y（畫布座標）"""
    rig = rig_stand(look, 0.0, lift=CLIMB_LIFT)
    _, cx, cy, _, _ = rig.torsos[0]
    return cx + (GROUND_Y - CLIMB_LIFT - cy), cy


def rig_standup(look, t, amount=1.0, slim=0.72, arm=0.62, face_up=0.0, step=None, turn=0):
    """用後腳站起來、兩隻前腳高高舉起（像小貓熊那樣「你看我多大！」）。正面朝前。
    amount：0 = 剛站起來手還在身體兩邊，1 = 手舉到最高"""
    b = look.b()
    rig = Rig()
    rig.no_flip = True
    r = b["head_r"]
    k = max(0.0, min(1.0, amount))
    cx = MIRROR_X
    brx = (b["body_ry"] * 0.9 + 1) * slim                   # slim < 1：身體更窄（咬住滑鼠吊著的時候）
    bry = 23.0
    hind = 17.0
    sway = math.sin(t * 5.0) * 1.2 * k                     # 站著搖搖晃晃
    cy = GROUND_Y - hind - bry + 3
    if step is not None:                                    # 站著走路（穿造型衣）：左右腳輪流抬起來，身體一上一下、左右晃
        cy -= abs(math.sin(step)) * 1.6
        sway = math.sin(step) * (0.8 if turn else 1.4)
    cx += turn * 1.5                                        # 稍微側身（turn = 往哪邊走）：整隻往前一點
    hx, hy = cx + sway * 0.6 + turn * 3.0, cy - bry - r * 0.38 - 4.5 * face_up          # 仰頭：脖子伸長一點
    # 尾巴：從屁股後面垂到地上，往旁邊彎
    td = -turn if turn else 1                               # 側身走路：尾巴在後面那一邊
    c = tail_path((cx + td * brx * 0.35, cy + bry * 0.7), (cx + td * (brx + 5), cy + bry * 0.95),
                  (cx + td * (brx + 12), GROUND_Y - 2), (cx + td * (brx + 18), GROUND_Y - 7 - 2.5 * math.sin(t * 2)))
    rig.tail = (c, b["tail_w"])
    rig.back_tail = True
    # 後腳：兩隻短短的腳撐在地上
    w = b["leg_w"]
    for sd in (-1, 1):
        hip = (cx + sd * brx * 0.48, cy + bry * 0.5)
        lift = max(0.0, math.sin(step + (0 if sd < 0 else math.pi))) * 5.5 if step is not None else 0.0
        fx_ = cx + sd * brx * 0.66
        if step is not None and turn:                       # 側身走：腳一前一後跨出去（往前跨的那隻抬起來）
            ph = step + (0 if sd < 0 else math.pi)
            fx_ = cx + sd * brx * 0.62 + turn * math.cos(ph) * 5.5
            lift = max(0.0, math.sin(ph)) * 4.5
        pth, foot = leg_to(hip[0], hip[1], fx_, GROUND_Y - w * 0.3 - lift, w * 1.0)
        rig.near.append(pth)
        rig.legs.append((QPointF(*hip), foot, w * 1.05, "near"))
    # 身體（直直站著）
    rig.near.append(body_shape(b, cx + sway * 0.3, cy, brx, bry, bumps=16))
    rig.torsos.append(("front", cx + sway * 0.3, cy, brx, bry))
    rig.face_up = face_up
    _head(b, rig, hx, hy, r)
    # 前腳：直直的、圓圓胖胖的手臂，從肩膀往上舉到臉頰旁邊，手掌心朝前、看得到肉球
    #   手臂畫在身體裡（跟身體連成一個輪廓，肩膀才自然）；手掌畫在前面
    rig.arms = []
    rig.beans = []
    ease = k * k * (3 - 2 * k)
    for sd in (-1, 1):
        wob = math.sin(t * 6 + sd) * 1.3 * k
        sh = (cx + sway * 0.3 + sd * brx * 0.86, cy - bry * 0.45)
        top = (hx + sd * (r + 5.5 + wob * 0.4), hy - r * 0.1 + wob)       # 舉到最高：手掌在臉頰旁邊
        L = math.hypot(top[0] - sh[0], top[1] - sh[1]) * 0.94 * arm          # arm < 1：手短一點
        a1 = math.atan2(top[1] - sh[1], top[0] - sh[0])
        spread = 0.8 if step is not None else 0.35                          # 穿造型衣走路：手往外張開一點
        a0 = math.atan2(1.0, sd * spread)                                   # 還沒舉：手垂在身體兩側
        if sd < 0:
            a0 = math.pi - math.atan2(1.0, spread)
            if a1 < 0:
                a1 += 2 * math.pi                                           # 左手往外轉上去，不要穿過身體
        ang = a0 + (a1 - a0) * ease
        if step is not None and turn:                       # 側身走：手前後擺一點
            ang += turn * math.cos(step + (math.pi if sd < 0 else 0)) * 0.28
        pw = (sh[0] + math.cos(ang) * L, sh[1] + math.sin(ang) * L)
        aw = 0.75 + 0.25 * arm                                                  # 手短的時候也細一點、手掌小一點
        arm_p = taper(sh, pw, w * 0.78 * aw, w * 0.66 * aw)
        prx, pry = w * 0.82 * aw, w * 0.78 * aw
        behind = b.get("redpanda") or ease < 0.45      # 小貓熊：手臂一直在身體後面；貓咪：手放下時才在後面
        if behind:
            rig.back_parts += [arm_p, ellipse(pw[0], pw[1], prx, pry)]
            rig.back_arms.append((QPointF(*sh), QPointF(*pw), w * 1.4 * aw, "near"))
            rig.back_paws.append((pw[0], pw[1], prx, pry))
        else:
            rig.near.append(arm_p)
            rig.arms.append((QPointF(*sh), QPointF(*pw), w * 1.4 * aw, "near"))
            rig.front.append(ellipse(pw[0], pw[1], prx, pry))
            rig.paws.append((pw[0], pw[1], prx, pry))
        tilt = math.degrees(ang) + 90 if math.sin(ang) < 0 else math.degrees(ang) - 90
        if math.sin(ang) < -0.35:                                           # 手舉起來、手心朝前才看得到肉球
            (rig.back_beans if behind else rig.beans).append((pw[0], pw[1], tilt, w * 1.1, True))
    rig.shadow = (cx, brx + 10)
    rig.upright = True
    rig.turn = turn
    return rig


RAG_POSES = ("sit", "groom", "yawn", "lick", "sleep", "stretch", "crouch")


def build_rig(look, pose, t, phase=0.0, look_vec=(0.0, 0.0), eyes=None, mouth="normal", swing=0.0,
              amount=1.0, extra=None):
    rig = _build_rig(look, pose, t, phase, look_vec, eyes, mouth, swing, amount, extra)
    sb = look.b().get("sprite")
    if sb:                                     # 用參考圖畫的品種：這些動作用零件組出來（breed_sprite.py）
        ex = extra or {}
        if pose in RAG_POSES:
            rig.rag = dict(breed=sb, pose=pose, t=t, amount=amount, seed=look.seed % 997, nest=bool(ex.get("nest")))
        elif pose == "type":
            rig.rag = dict(breed=sb, pose="type", t=t)
        elif pose in ("standup", "belly_up"):
            if pose == "belly_up":             # 仰躺：跟站起來一樣，向量的身體四肢＋參考圖的頭（轉 90 度躺著）
                rig.rag = dict(breed=sb, pose="belly_side", t=t, hug=bool(ex.get("hug")))
            else:
                rig.rag = dict(breed=sb, pose="standup_side" if ex.get("side") else "standup", t=t, amount=amount,
                               face_up=ex.get("face_up", 0.0))
            hp = getattr(rig, "head_parts", [])     # 向量的頭不畫（換成參考圖的頭）
            rig.near = [q for q in rig.near if not any(q is h for h in hp)]
            rig.ears, rig.tufts = [], []
    return rig


def costume_face_only(look, rig, t):
    """參考圖畫的品種（布偶貓、緬因貓、加菲貓）穿造型衣（站著以外的動作）：
    參考圖的身體、腳、尾巴跟造型衣的形狀對不上（會從衣服裡露出來），所以改成跟一般貓一樣用向量的身體（被衣服蓋住），
    只有臉用參考圖的頭（側面動作用側面的頭、正面動作用正面的頭、仰躺用轉 90 度的正面頭），從帽子的洞露出來"""
    sb = look.b().get("sprite")
    if not sb:
        return rig
    rig.cs_face = True                                     # 畫的時候：身體用最簡單的短毛向量畫法、頭只畫在帽子的臉洞裡
    pose = "belly_side" if getattr(rig, "head_rot", None) else ("standup" if rig.no_flip else "standup_side")
    rig.rag = dict(breed=sb, pose=pose, t=t, amount=0.0, face_up=getattr(rig, "face_up", 0.0))
    hp = getattr(rig, "head_parts", [])
    rig.near = [q for q in rig.near if not any(q is h for h in hp)]
    rig.ears, rig.tufts = [], []
    return rig


def _build_rig(look, pose, t, phase=0.0, look_vec=(0.0, 0.0), eyes=None, mouth="normal", swing=0.0,
               amount=1.0, extra=None):
    if pose == "standup":
        ex = extra or {}
        fn = rig_standup_side if ex.get("side") else rig_standup
        if ex.get("side"):
            rig = fn(look, t, amount, ex.get("slim", 0.72), ex.get("arm", 0.62), ex.get("face_up", 0.0), ex.get("step"))
        else:
            rig = fn(look, t, amount, ex.get("slim", 0.72), ex.get("arm", 0.62), ex.get("face_up", 0.0), ex.get("step"),
                     ex.get("turn", 0))
        rig.face_up = ex.get("face_up", 0.0)
        if rig.face_up and not ex.get("side"):
            rig.look = (0.0, -1.0)                 # 眼睛往上看
        if eyes:
            rig.eyes = eyes
        else:
            rig.eyes = "wide" if amount > 0.5 else "open"
        rig.mouth = mouth
        if not rig.face_up:
            rig.look = (0.0, 0.15)
        return rig
    if pose == "type":
        rig = rig_type(look, t, extra or {})
        if eyes:
            rig.eyes = eyes
        rig.mouth = mouth
        return rig
    if look.b().get("redpanda") and pose in ("sit", "groom", "yawn", "rp_eat", "rp_drink"):
        mode = {"groom": "groom", "rp_eat": "eat", "rp_drink": "drink"}.get(pose, "sit")
        rig = rig_sit_rp(look, t, mode, amount)
        if pose == "groom":
            rig.eyes = "closed"
            rig.mouth = "normal"
        elif pose == "yawn":
            rig.mouth = "yawn"
            rig.mouth_amt = amount
            rig.eyes = "closed" if amount > 0.35 else (eyes or "open")
        else:
            rig.eyes = eyes or "open"
            if pose == "sit":
                rig.mouth = mouth
        rig.look = look_vec
        return rig
    if pose == "groom":
        rig = rig_sit(look, t, groom=True)
        rig.eyes = "closed"
        rig.look = look_vec
        rig.mouth = "normal"
        return rig
    if pose == "stretch":
        rig = rig_stretch(look, t, amount)
        rig.eyes = eyes or ("closed" if amount > 0.55 else "open")
        rig.mouth = "yawn" if amount > 0.45 else "normal"
        rig.mouth_amt = max(0.0, (amount - 0.45) / 0.55) * 0.75
        rig.look = look_vec
        return rig
    if pose == "yawn":
        rig = rig_sit(look, t)
        rig.mouth = "yawn"
        rig.mouth_amt = amount
        rig.eyes = "closed" if amount > 0.35 else (eyes or "open")
        rig.look = look_vec
        return rig
    if pose == "lick":         # 幫別的貓舔毛：頭往前伸、舌頭伸出來一下一下地舔
        k = math.sin(t * 7)
        rig = rig_sit(look, t, head_dx=5 + k * 1.6, head_dy=-1 + k * 1.3)
        rig.tongue = k > -0.3
        rig.eyes = "closed"
        rig.look = look_vec
        rig.mouth = "normal"
        return rig
    if pose == "crouch":       # 準備撲過去：壓低身體、屁股扭扭
        rig = rig_stretch(look, t, 0.45)
        _, cx, cy, rx, ry = rig.torsos[0]
        rig.rotate = (cx + rx, GROUND_Y, 2.5 * math.sin(t * 20))
        rig.keep_shadow = True
        rig.eyes = eyes if eyes == "blink" else "wide"
        rig.mouth = mouth
        rig.look = look_vec
        return rig
    if pose == "walk":
        rig = rig_stand(look, t, phase, 26)
    elif pose == "run":
        rig = rig_stand(look, t, phase, 42, stretch=0.08)
    elif pose == "sit":
        rig = rig_sit(look, t)
    elif pose == "sniff":      # 低頭往前聞，鼻子一動一動
        rig = rig_stand(look, t, head_dx=3, head_dy=6 + 0.6 * math.sin(t * 15))
    elif pose == "box":        # 打鬧：用後腳站起來、前腳揮來揮去。amount = 站起來的程度 0~1
        a = max(0.0, min(1.0, amount))
        sw = (extra or {}).get("swipe", 0.0)
        rig = rig_stand(look, t, leg_angles=(-(15 + 85 * a) + sw * 30 * a, -(10 + 60 * a) - sw * 25 * a,
                                             30 * a, 30 * a))
        if a > 0.01:
            _, cx, cy, rx, ry = rig.torsos[0]
            rig.rotate = (cx - rx * 0.6, GROUND_Y, -34 * a)
            rig.keep_shadow = True
        if not eyes:
            eyes = "wide"
    elif pose == "belly_up":   # 仰躺（從旁邊看）：肚子朝上、四腳朝天、頭倒過來躺在地上
        rig = rig_belly_up(look, t)
        rig.eyes = eyes or "closed"
        rig.mouth = "happy" if mouth == "normal" else mouth
    elif pose in ("sleep", "rp_sprawl") and look.b().get("redpanda"):
        rig = rig_sleep_rp(look, t, "sprawl" if pose == "rp_sprawl" else "curl")
    elif pose == "sleep":
        rig = rig_sleep(look, t)
    elif pose == "hang":       # 被抓起來
        sw = 8 * math.sin(t * 5)
        rig = rig_stand(look, t, lift=4, leg_angles=(8 + sw, -4 + sw, -8 + sw, 4 + sw))
        hx, hy, r = rig.head
        rig.rotate = (hx - r * 0.2, hy - r * 0.9, swing)
        rig.eyes = "wide"
    elif pose == "climb_down":  # 小貓熊頭朝下往下爬
        rig = rig_stand(look, t, phase, 30, lift=CLIMB_LIFT)
        _, cx, cy, _, _ = rig.torsos[0]
        rig.rotate = (cx, cy, 90)
    elif pose == "climb":      # 貼著視窗側邊往上爬（頭朝上、肚子貼著視窗）
        rig = rig_stand(look, t, phase, 30, lift=CLIMB_LIFT)
        _, cx, cy, _, _ = rig.torsos[0]
        rig.rotate = (cx, cy, -90)
    elif pose == "flip":       # 空翻：身體縮起來，整隻繞著身體中心轉 amount 度
        rig = rig_stand(look, t, lift=30, leg_angles=(-62, -48, 62, 48), stretch=-0.06)
        _, cx, cy, _, _ = rig.torsos[0]
        rig.rotate = (cx, cy, amount)
        rig.eyes = "happy"
    elif pose == "bounce":     # 充氣城堡裡彈跳：amount 0 = 站在墊子上，1 = 彈到最高、四隻腳張開（中間平順變化）
        k = max(0.0, min(1.0, amount))
        rig = rig_stand(look, t, lift=3 * k, leg_angles=(-38 * k, -26 * k, 36 * k, 24 * k), stretch=0.05 * k)
    elif pose == "leap":       # 跳起 / 落下
        rig = rig_stand(look, t, lift=3, leg_angles=(-42, -30, 40, 28), stretch=0.06)
        rig.eyes = "wide"
    else:
        rig = rig_stand(look, t)
    if eyes:
        rig.eyes = eyes
    rig.mouth = mouth
    rig.look = look_vec
    return rig


# ---------------------------------------------------------------- 花紋
def _union(paths):
    u = QPainterPath()
    for p in paths:
        u = u.united(p)
    return u


def _pen(color, w):
    pen = QPen(color, w)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def _tail_normal(path, t):
    a = math.radians(path.angleAtPercent(t))
    return path.pointAtPercent(t), (math.sin(a), math.cos(a))


def _paint_pattern(p: QPainter, look: CatLook, rig: Rig, group: str):
    pat = look.pattern
    pc = look.pat()
    near = group == "near"
    legs = [l for l in rig.legs if l[3] == group]

    def leg_segment(color, t0, extra=0.0):
        for hip, foot, w, _ in legs:
            a = QPointF(hip.x() + (foot.x() - hip.x()) * t0, hip.y() + (foot.y() - hip.y()) * t0)
            p.setPen(_pen(color, w + extra))
            p.drawLine(a, foot)
            p.setPen(Qt.NoPen)
            p.setBrush(color)
            p.drawEllipse(foot, w * 0.75, w * 0.6)

    if pat in ("solid", "tabby") and near:
        # 肚子淡一點，看起來比較立體
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 38 if lum(look.main()) < 0.25 else 55))
        for kind, cx, cy, rx, ry in rig.torsos:
            if kind == "body":
                p.drawEllipse(QPointF(cx + rx * 0.1, cy + ry * 0.75), rx * 0.75, ry * 0.5)
            elif kind == "front":
                p.drawEllipse(QPointF(cx, cy + ry * 0.3), rx * 0.55, ry * 0.62)

    if pat == "tabby":
        w = 3.0
        if look.b().get("shaggy"):
            pc = QColor(pc)
            pc.setAlpha(125)
            w = 4.6
        p.setBrush(Qt.NoBrush)
        p.setPen(_pen(pc, w))
        if near:
            for kind, cx, cy, rx, ry in rig.torsos:
                if kind == "front":
                    for s_ in (-1, 1):
                        for k in range(3):
                            y = cy - ry * 0.55 + k * ry * 0.4
                            q = QPainterPath()
                            q.moveTo(cx + s_ * rx * 1.05, y)
                            q.quadTo(cx + s_ * rx * 0.75, y + 1, cx + s_ * rx * 0.48, y + 4)
                            p.drawPath(q)
                    continue
                if kind == "chest":
                    for k in (0.0, 0.35):
                        q = QPainterPath()
                        q.moveTo(cx - rx, cy - ry * (0.35 - k))
                        q.quadTo(cx, cy + ry * k, cx + rx, cy - ry * (0.35 - k))
                        p.drawPath(q)
                    continue
                n = 3 if kind == "haunch" else 5
                for i in range(n):
                    x = cx - rx * 0.62 + i * (rx * 1.24 / (n - 1))
                    q = QPainterPath()
                    q.moveTo(x + 2, cy - ry * 1.15)
                    q.quadTo(x - 2.5, cy - ry * 0.3, x + 1, cy + ry * 0.2)
                    p.drawPath(q)
            hx, hy, r = rig.head
            fx = hx + r * 0.06
            p.setPen(_pen(pc, r * 0.09))
            for dx in (-0.26, 0.0, 0.26):
                p.drawLine(QPointF(fx + dx * r, hy - r * 0.98), QPointF(fx + dx * r * 0.75, hy - r * 0.52))
            for s in (-1, 1):
                p.drawLine(QPointF(hx + s * r * 1.08, hy + r * 0.02), QPointF(hx + s * r * 0.74, hy + r * 0.12))
                p.drawLine(QPointF(hx + s * r * 1.06, hy + r * 0.30), QPointF(hx + s * r * 0.78, hy + r * 0.32))
            if rig.tail:
                c, tw = rig.tail
                p.setPen(_pen(pc, 2.6))
                for k in range(5):
                    t = 0.28 + k * 0.17
                    pt, (nx, ny) = _tail_normal(c, min(t, 0.97))
                    p.drawLine(QPointF(pt.x() - nx * tw, pt.y() - ny * tw), QPointF(pt.x() + nx * tw, pt.y() + ny * tw))
        p.setPen(_pen(pc, 2.6))
        for hip, foot, w, _ in legs:
            for t in (0.4, 0.62):
                x = hip.x() + (foot.x() - hip.x()) * t
                y = hip.y() + (foot.y() - hip.y()) * t
                p.drawLine(QPointF(x - w, y), QPointF(x + w, y))

    elif pat == "bicolor":
        white = QColor(WHITE_FUR)
        p.setPen(Qt.NoPen)
        p.setBrush(white)
        if near:
            for kind, cx, cy, rx, ry in rig.torsos:
                if kind == "body":
                    p.drawEllipse(QPointF(cx + rx * 0.15, cy + ry * 0.78), rx * 0.78, ry * 0.62)
                elif kind == "chest":
                    p.drawEllipse(QPointF(cx + rx * 0.45, cy + ry * 0.05), rx * 0.85, ry * 0.95)
                elif kind == "front":
                    p.drawEllipse(QPointF(cx, cy + ry * 0.12), rx * 0.6, ry * 0.85)
                else:
                    p.drawEllipse(QPointF(cx + rx * 0.3, cy + ry * 0.9), rx * 0.7, ry * 0.45)
            hx, hy, r = rig.head
            fx = hx + r * 0.06
            p.drawEllipse(QPointF(fx, hy + r * 0.45), r * 0.62, r * 0.5)
            p.drawPath(poly([(fx - r * 0.24, hy + r * 0.15), (fx, hy - r * 0.6), (fx + r * 0.24, hy + r * 0.15)]))
            p.drawEllipse(QPointF(fx - r * 0.1, hy + r * 1.0), r * 0.5, r * 0.45)
            for cx, cy, rx, ry in rig.paws:
                p.drawEllipse(QPointF(cx, cy), rx + 1, ry + 1)
        leg_segment(white, 0.6, 1.0)

    elif pat == "calico":
        rnd = random.Random(look.seed)
        cols = [look.main(), pc]
        p.setPen(Qt.NoPen)
        if near:
            for kind, cx, cy, rx, ry in rig.torsos:
                for _ in range(3 if kind == "body" else 2):
                    u, v = rnd.uniform(-0.75, 0.6), rnd.uniform(-1.0, -0.1)
                    p.setBrush(cols[rnd.randrange(2)])
                    p.drawPath(blob(cx + u * rx, cy + v * ry, rx * rnd.uniform(0.3, 0.45),
                                    ry * rnd.uniform(0.5, 0.75), rnd))
            hx, hy, r = rig.head
            side = rnd.choice((-1, 1))
            p.setBrush(cols[0])
            p.drawPath(blob(hx + side * r * 0.55, hy - r * 0.55, r * 0.62, r * 0.6, rnd))
            p.setBrush(cols[1])
            p.drawPath(blob(hx - side * r * 0.6, hy - r * 0.75, r * 0.45, r * 0.45, rnd))
            if rig.tail:
                c, tw = rig.tail
                for k, (t0, t1) in enumerate(((0.15, 0.45), (0.6, 1.0))):
                    p.setPen(_pen(cols[(k + look.seed) % 2], tw + 2))
                    p.drawPath(sub_path(c, t0, t1))
                p.setPen(Qt.NoPen)

    elif pat == "leopard":
        rnd = random.Random(look.seed)
        p.setPen(Qt.NoPen)
        if near:
            # 肚子淡一點
            p.setBrush(QColor(255, 248, 232, 120))
            for kind, cx, cy, rx, ry in rig.torsos:
                if kind in ("body", "haunch"):
                    p.drawEllipse(QPointF(cx + rx * 0.1, cy + ry * 0.75), rx * 0.75, ry * 0.45)
            # 身上一顆一顆的斑點（有些是空心的小梅花）
            for kind, cx, cy, rx, ry in rig.torsos:
                n = 16 if kind == "body" else 9
                for i in range(n):
                    u, v = rnd.uniform(-0.85, 0.85), rnd.uniform(-0.9, 0.55)
                    if (u * u) / 0.8 + (v * v) / 0.9 > 1.0:
                        continue
                    x, y = cx + u * rx, cy + v * ry
                    sr = rnd.uniform(0.07, 0.12) * rx
                    if rnd.random() < 0.35:
                        p.setBrush(Qt.NoBrush)
                        p.setPen(_pen(pc, 1.6))
                        p.drawEllipse(QPointF(x, y), sr * 1.1, sr * 0.8)
                        p.setPen(Qt.NoPen)
                    else:
                        p.setBrush(pc)
                        p.drawEllipse(QPointF(x, y), sr, sr * 0.72)
            # 背上兩條深色的線
            p.setBrush(Qt.NoBrush)
            for kind, cx, cy, rx, ry in rig.torsos:
                if kind == "body":
                    p.setPen(_pen(pc, 2.0))
                    for dy in (0.82, 0.62):
                        q = QPainterPath()
                        q.moveTo(cx - rx * 0.6, cy - ry * dy + 2)
                        q.quadTo(cx, cy - ry * (dy + 0.12), cx + rx * 0.6, cy - ry * dy + 2)
                        p.drawPath(q)
            # 臉：白色的嘴邊、眼睛上方兩條白線、額頭的深色條紋、臉頰的黑線
            hx, hy, r = rig.head
            fx = hx + r * 0.06
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(WHITE_FUR))
            p.drawEllipse(QPointF(fx, hy + r * 0.46), r * 0.5, r * 0.36)
            p.setPen(_pen(QColor(WHITE_FUR), r * 0.11))
            for s_ in (-1, 1):
                p.drawLine(QPointF(fx + s_ * r * 0.2, hy - r * 0.12), QPointF(fx + s_ * r * 0.12, hy - r * 0.82))
            p.setPen(_pen(pc, r * 0.085))
            for dx in (-0.36, -0.03, 0.03, 0.36):
                p.drawLine(QPointF(fx + dx * r, hy - r * 0.98), QPointF(fx + dx * r * 0.85, hy - r * 0.5))
            p.setPen(_pen(pc, r * 0.07))
            for s_ in (-1, 1):
                q = QPainterPath()
                q.moveTo(fx + s_ * r * 0.55, hy + r * 0.12)
                q.quadTo(fx + s_ * r * 0.82, hy + r * 0.22, fx + s_ * r * 0.95, hy + r * 0.12)
                p.drawPath(q)
                q = QPainterPath()
                q.moveTo(fx + s_ * r * 0.5, hy + r * 0.32)
                q.quadTo(fx + s_ * r * 0.78, hy + r * 0.45, fx + s_ * r * 0.92, hy + r * 0.38)
                p.drawPath(q)
            # 尾巴：一圈一圈，尾巴尖是黑的
            if rig.tail:
                c, tw = rig.tail
                p.setPen(_pen(pc, 2.6))
                for k in range(4):
                    tt = 0.35 + k * 0.15
                    pt, (nx, ny) = _tail_normal(c, tt)
                    p.drawLine(QPointF(pt.x() - nx * tw, pt.y() - ny * tw), QPointF(pt.x() + nx * tw, pt.y() + ny * tw))
                p.setPen(_pen(pc, tw + 2))
                p.drawPath(sub_path(c, 0.9, 1.0))
                p.setPen(Qt.NoPen)
        # 腳上的小斑點
        p.setPen(Qt.NoPen)
        p.setBrush(pc)
        for hip, foot, w, _ in legs:
            for tt in (0.3, 0.55, 0.78):
                x = hip.x() + (foot.x() - hip.x()) * tt
                y = hip.y() + (foot.y() - hip.y()) * tt
                p.drawEllipse(QPointF(x + (w * 0.15 if tt == 0.55 else -w * 0.1), y), w * 0.22, w * 0.16)

    elif pat == "point":
        p.setPen(Qt.NoPen)
        if near:
            hx, hy, r = rig.head
            fx = hx + r * 0.06
            g = QRadialGradient(QPointF(fx, hy + r * 0.3), r * 1.0)
            c0 = QColor(pc)
            c1 = QColor(pc)
            c1.setAlpha(0)
            g.setColorAt(0.0, c0)
            g.setColorAt(0.5, c0)
            g.setColorAt(1.0, c1)
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(fx, hy + r * 0.3), r * 1.0, r * 0.85)
            p.setBrush(pc)
            for e in rig.ears:
                p.drawPath(poly(e))
            for cx, cy, rx, ry in rig.paws:
                p.drawEllipse(QPointF(cx, cy), rx + 1, ry + 1)
            if rig.tail:
                c, tw = rig.tail
                p.setPen(_pen(pc, tw + 2))
                p.drawPath(sub_path(c, 0.3, 1.0))
                p.setPen(Qt.NoPen)
        leg_segment(pc, 0.35, 1.0)


def ruff_rgb(look):
    if not toon_coon(look.b()):
        return 248, 248, 246
    m = look.main()
    k = 0.72
    return (int(m.red() * (1 - k) + 250 * k), int(m.green() * (1 - k) + 247 * k), int(m.blue() * (1 - k) + 240 * k))


def _paint_white_ruff(p, look, rig):
    """緬因貓：臉旁和胸前的蓬毛是白色的，邊緣慢慢融進灰色的毛裡"""
    hx, hy, r = rig.head
    R, G_, B = ruff_rgb(look)
    for cx, cy, rx, ry in rig.ruffs:
        p.setPen(Qt.NoPen)
        if abs(cx - hx) < 1e-6 and abs(cy - (hy + r * (0.25 if toon_coon(look.b()) else 0.2))) < 1e-6:
            # 臉旁的那圈：額頭、眼睛周圍保持灰色，只有臉頰下面、下巴那一圈白
            for ox, oy, k in ((0.0, 0.72, 0.62), (-0.78, 0.38, 0.34), (0.78, 0.38, 0.34)):
                g = QRadialGradient(QPointF(cx + rx * ox, cy + ry * oy), rx * k * 1.1)
                g.setColorAt(0.0, QColor(R, G_, B, 240))
                g.setColorAt(0.6, QColor(R, G_, B, 210))
                g.setColorAt(1.0, QColor(R, G_, B, 0))
                p.setBrush(QBrush(g))
                p.drawEllipse(QPointF(cx + rx * ox, cy + ry * oy), rx * k * 1.1, ry * k * 1.0)
            continue
        g = QRadialGradient(QPointF(cx, cy + ry * 0.25), max(rx, ry) * 1.05)
        g.setColorAt(0.0, QColor(R, G_, B, 245))
        g.setColorAt(0.62, QColor(R, G_, B, 225))
        g.setColorAt(1.0, QColor(R, G_, B, 0))
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(cx, cy + ry * 0.15), rx * 1.08, ry * 1.05)
    for kind, cx, cy, rx, ry in rig.torsos:          # 肚子下面也白白的
        g = QRadialGradient(QPointF(cx + rx * 0.2, cy + ry * 1.0), rx * 0.8)
        g.setColorAt(0.0, QColor(R, G_, B, 200))
        g.setColorAt(1.0, QColor(R, G_, B, 0))
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(cx + rx * 0.2, cy + ry * 0.95), rx * 0.85, ry * 0.6)
    accent = look.b().get("accent")
    if accent:                                # 胸口中間一撮橘色的毛（參考圖那樣）
        a = QColor(accent)
        for cx, cy, rx, ry in rig.ruffs:
            if abs(cx - hx) > 1e-6 and cy > hy + r * 0.5:
                g = QRadialGradient(QPointF(cx, cy + ry * 0.3), rx * 0.7)
                g.setColorAt(0.0, QColor(a.red(), a.green(), a.blue(), 230))
                g.setColorAt(1.0, QColor(a.red(), a.green(), a.blue(), 0))
                p.setBrush(QBrush(g))
                # 像火焰一樣、一撮一撮往下尖的 V 字
                path = QPainterPath()
                top = cy - ry * 0.25
                path.moveTo(cx - rx * 0.5, top)
                pts = [(-0.34, 0.55), (-0.26, 0.35), (-0.14, 0.95), (-0.06, 0.6), (0.0, 1.12), (0.06, 0.6),
                       (0.14, 0.95), (0.26, 0.35), (0.34, 0.55)]
                prev = (cx - rx * 0.5, top)
                for ux, uy in pts:
                    x, y = cx + rx * ux, cy + ry * uy
                    path.quadTo(QPointF((prev[0] + x) / 2, (prev[1] + y) / 2 - ry * 0.12), QPointF(x, y))
                    prev = (x, y)
                path.quadTo(QPointF(cx + rx * 0.45, cy + ry * 0.1), QPointF(cx + rx * 0.5, top))
                path.closeSubpath()
                p.drawPath(path)


def _paint_shaggy(p, look, rig):
    """緬因貓：身上、尾巴上一縷一縷往下垂的長毛（白的、深灰的交錯）"""
    rnd = random.Random(look.seed + 99)
    white = QColor(250, 250, 248, 105)
    dark = QColor(look.pat())
    dark.setAlpha(70)
    for kind, cx, cy, rx, ry in rig.torsos:
        n = 16 if kind == "body" else 9
        for i in range(n):
            x = cx + rnd.uniform(-0.85, 0.85) * rx
            y = cy + rnd.uniform(-0.85, 0.1) * ry
            ln = rnd.uniform(0.6, 1.0) * ry
            bend = rnd.uniform(-3.5, 3.5)
            p.setPen(_pen(white if rnd.random() < 0.6 else dark, rnd.uniform(0.7, 1.2)))
            q = QPainterPath()
            q.moveTo(x, y)
            q.quadTo(x + bend, y + ln * 0.5, x + bend * 0.4, y + ln)
            p.drawPath(q)
    if rig.tail:
        c, tw = rig.tail
        for k in range(16):
            tt = rnd.uniform(0.1, 0.95)
            pt, (nx, ny) = _tail_normal(c, tt)
            off = rnd.uniform(-0.45, 0.45) * tw
            a = c.pointAtPercent(min(1.0, tt + 0.08))
            p.setPen(_pen(white if k % 3 else dark, 1.1))
            p.drawLine(QPointF(pt.x() + nx * off, pt.y() + ny * off), QPointF(a.x() + nx * off * 1.3, a.y() + ny * off * 1.3))


def _paint_fur(p, look, rig):
    """超蓬的品種：在蓬毛和肚子邊緣畫一撮一撮的毛（亮一點和暗一點的短線），看起來毛茸茸"""
    b = look.b()
    if b.get("white_ruff"):
        _paint_white_ruff(p, look, rig)
    if b.get("shaggy"):
        _paint_shaggy(p, look, rig)
    base = look.base() if look.pattern != "point" else look.main()
    hi = QColor(base.lighter(118))
    hi.setAlpha(190)
    lo = QColor(base.darker(128))
    lo.setAlpha(110)
    for cx, cy, rx, ry in rig.ruffs:
        for i in range(22):
            a = math.radians(-20 + i * (220 / 21))           # 下半圈的外緣（往外、往下長的毛，不畫到臉上）
            ca, sa = math.cos(a), math.sin(a)
            p.setPen(_pen(lo if i % 2 else hi, 1.1))
            r0, r1 = (0.84, 1.0) if i % 2 else (0.8, 0.96)
            q = QPainterPath()
            q.moveTo(cx + rx * r0 * ca, cy + ry * r0 * sa)
            q.quadTo(cx + rx * (r0 + r1) / 2 * ca + 1.2, cy + ry * (r0 + r1) / 2 * sa,
                     cx + rx * r1 * ca, cy + ry * r1 * sa)
            p.drawPath(q)
    for kind, cx, cy, rx, ry in rig.torsos:
        n = 12 if kind == "body" else 7
        for i in range(n):
            x = cx - rx * 0.78 + i * (rx * 1.56 / (n - 1))
            p.setPen(_pen(lo if i % 2 else hi, 1.1))
            q = QPainterPath()
            q.moveTo(x, cy + ry * 0.45)
            q.quadTo(x + 1.5, cy + ry * 0.72, x + 0.5, cy + ry * 0.98)
            p.drawPath(q)
            if kind in ("body", "haunch", "front"):          # 背上也有幾撮
                q = QPainterPath()
                q.moveTo(x, cy - ry * 0.82)
                q.quadTo(x - 1.2, cy - ry * 0.6, x + 0.4, cy - ry * 0.4)
                p.setPen(_pen(hi if i % 2 else lo, 1.0))
                p.drawPath(q)
    if rig.tail:                                             # 尾巴上順著毛的方向
        c, tw = rig.tail
        for k in range(9):
            tt = 0.12 + k * 0.095
            pt, (nx, ny) = _tail_normal(c, tt)
            a = c.pointAtPercent(min(1.0, tt + 0.06))
            for side in (-1, 1):
                p.setPen(_pen(hi if (k + side) % 2 else lo, 1.0))
                off = tw * 0.32 * side
                p.drawLine(QPointF(pt.x() + nx * off, pt.y() + ny * off),
                           QPointF(a.x() + nx * off * 1.5, a.y() + ny * off * 1.5))


RP_LIGHT = "#cf9a62"      # 小貓熊尾巴上淺色的環


def _paint_redpanda(p, look, rig, group):
    """小貓熊的毛色：背上紅棕色（往上一點點亮），腳、肚子、胸口是深色，尾巴紅棕和淺橘一圈一圈，尾巴尖深色"""
    red = look.main()
    dark = QColor(look.pattern_color or "#1c1513")
    p.setPen(Qt.NoPen)
    if group == "front" and rig.arms:                  # 站起來舉手：前臂和手掌整片深色
        p.fillRect(QRectF(-500, -500, 1200, 1200), dark)
        return
    for a_, b_, w, g in rig.arms:                      # 舉起來的上臂也是深色的
        if g == group:
            p.setPen(_pen(dark, w + 2))
            p.drawLine(a_, b_)
            p.setPen(Qt.NoPen)
            p.setBrush(dark)
            p.drawEllipse(b_, w * 0.6, w * 0.6)
    legs = [l for l in rig.legs if l[3] == group]
    for hip, foot, w, _ in legs:                       # 整隻腳都是深色的（從身體下面開始）
        p.setPen(_pen(dark, w + 2))
        p.drawLine(QPointF(hip.x() + (foot.x() - hip.x()) * 0.1, hip.y() + (foot.y() - hip.y()) * 0.1), foot)
        p.setPen(Qt.NoPen)
        p.setBrush(dark)
        p.drawEllipse(foot, w * 0.85, w * 0.66)
    if group != "near":
        return
    for kind, cx, cy, rx, ry in rig.torsos:
        if kind == "body":
            p.setBrush(QColor(red.lighter(112)))       # 背上亮一點
            p.drawEllipse(QPointF(cx + rx * 0.05, cy - ry * 0.75), rx * 0.8, ry * 0.4)
            p.setBrush(dark)                           # 肚子、腳根是深色
            p.drawEllipse(QPointF(cx, cy + ry * 0.95), rx * 1.0, ry * 0.55)
            p.drawEllipse(QPointF(cx + rx * 0.55, cy + ry * 0.55), rx * 0.3, ry * 0.55)
            p.drawEllipse(QPointF(cx - rx * 0.55, cy + ry * 0.55), rx * 0.32, ry * 0.6)
        elif kind == "chest":                          # 坐著：胸口、肚子深色
            p.setBrush(dark)
            p.drawEllipse(QPointF(cx + rx * 0.2, cy + ry * 0.25), rx * 0.95, ry * 0.85)
        elif kind == "haunch":
            p.setBrush(QColor(red.lighter(110)))
            p.drawEllipse(QPointF(cx - rx * 0.1, cy - ry * 0.55), rx * 0.7, ry * 0.4)
            p.setBrush(dark)
            p.drawEllipse(QPointF(cx + rx * 0.35, cy + ry * 0.6), rx * 0.55, ry * 0.5)
        elif kind == "front":                          # 打字（正面）：胸口深色
            p.setBrush(dark)
            p.drawEllipse(QPointF(cx, cy + ry * 0.35), rx * 0.62, ry * 0.7)
    for cx, cy, rx, ry in rig.paws:
        p.setBrush(dark)
        p.drawEllipse(QPointF(cx, cy), rx + 1, ry + 1)
    if rig.tail:                                       # 尾巴：紅棕、淺橘一圈一圈，尾巴尖深色
        c, tw = rig.tail
        p.save()
        p.setClipPath(tail_shape(look.b(), c, tw), Qt.IntersectClip)
        p.setPen(_pen(QColor(RP_LIGHT), tw * 0.42))
        n = max(2, min(5, round(c.length() / 13)))      # 短尾巴少畫幾圈，才不會擠在一起
        for k in range(n):
            pt, (nx, ny) = _tail_normal(c, 0.18 + k * (0.62 / max(1, n - 1)))
            p.drawLine(QPointF(pt.x() - nx * tw, pt.y() - ny * tw), QPointF(pt.x() + nx * tw, pt.y() + ny * tw))
        p.setPen(_pen(QColor(red.darker(150)), tw * 1.4))
        p.drawPath(sub_path(c, 0.93, 1.0))
        p.restore()


def _paint_redpanda_face(p, look, rig):
    """小貓熊的臉：大圓耳（白色的耳緣、深色的耳朵裡）、白色的嘴筒和臉頰、眼睛上面兩點白眉毛、
    從眼睛往嘴角的紅棕色「淚痕」、黑黑圓圓的眼睛、黑鼻子"""
    hx, hy, r = rig.head
    fx = hx + r * 0.06
    red = look.main()
    white = QColor("#fbf6ee")
    ink = QColor("#1b1210")
    for (x0, y0), (x1, y1), (x2, y2) in rig.ears:      # 耳朵：深色的裡面，白色的耳緣
        cxm, cym = (x0 + x1 + x2) / 3, (y0 + y1 + y2) / 3 + 1.0
        inner = poly([(cxm + (x - cxm) * 0.62, cym + (y - cym) * 0.62) for x, y in ((x0, y0), (x1, y1), (x2, y2))])
        p.setPen(_pen(white, r * 0.16))
        p.setBrush(QColor("#3a2219"))
        p.drawPath(inner)
    # 白色的臉妝：嘴筒＋兩頰、眼睛上面的白眉毛
    p.setPen(Qt.NoPen)
    p.setBrush(white)
    p.drawEllipse(QPointF(fx, hy + r * 0.48), r * 0.46, r * 0.36)
    for s in (-1, 1):
        p.drawEllipse(QPointF(fx + s * r * 0.72, hy + r * 0.3), r * 0.32, r * 0.3)
        p.drawEllipse(QPointF(fx + s * r * 0.4, hy - r * 0.36), r * 0.17, r * 0.12)
    # 淚痕：從眼睛往下到嘴角的紅棕色
    p.setBrush(QColor(red.darker(118)))
    for s in (-1, 1):
        tear = QPainterPath()
        tear.moveTo(fx + s * r * 0.28, hy + r * 0.0)
        tear.quadTo(fx + s * r * 0.55, hy + r * 0.25, fx + s * r * 0.48, hy + r * 0.62)
        tear.quadTo(fx + s * r * 0.38, hy + r * 0.3, fx + s * r * 0.2, hy + r * 0.1)
        tear.closeSubpath()
        p.drawPath(tear)
    # 眼睛：黑黑圓圓、有大大的亮點
    for s in (-1, 1):
        c = QPointF(fx + s * r * 0.38, hy + r * 0.06)
        if rig.eyes in ("open", "wide", "sad", "grumpy"):
            ey = r * (0.2 if rig.eyes != "sad" else 0.12)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(look.eye_color))
            p.drawEllipse(c, r * 0.17, ey)
            p.setBrush(QColor(255, 255, 255, 240))
            p.drawEllipse(QPointF(c.x() - r * 0.06, c.y() - ey * 0.4), r * 0.065, r * 0.065)
            p.drawEllipse(QPointF(c.x() + r * 0.06, c.y() + ey * 0.35), r * 0.03, r * 0.03)
            if rig.eyes == "grumpy":                   # 不爽：倒八字的眼皮蓋住上半
                lid = QPainterPath()
                lid.moveTo(c.x() - s * r * 0.24, c.y() + ey * 0.1)
                lid.lineTo(c.x() + s * r * 0.24, c.y() - ey * 0.75)
                lid.lineTo(c.x() + s * r * 0.24, c.y() - ey * 1.6)
                lid.lineTo(c.x() - s * r * 0.24, c.y() - ey * 1.6)
                lid.closeSubpath()
                p.setBrush(QColor("#f4efe6"))
                p.drawPath(lid)
                p.setPen(_pen(ink, 1.3))
                p.drawLine(QPointF(c.x() - s * r * 0.2, c.y() + ey * 0.05), QPointF(c.x() + s * r * 0.2, c.y() - ey * 0.66))
        else:
            p.setBrush(Qt.NoBrush)
            p.setPen(_pen(ink, 1.3))
            q = QPainterPath()
            if rig.eyes == "happy":
                q.moveTo(c.x() - r * 0.16, c.y() + r * 0.05)
                q.quadTo(c.x(), c.y() - r * 0.2, c.x() + r * 0.16, c.y() + r * 0.05)
            else:
                q.moveTo(c.x() - r * 0.16, c.y())
                q.quadTo(c.x(), c.y() + r * 0.16, c.x() + r * 0.16, c.y())
            p.drawPath(q)
    # 黑鼻子、嘴巴
    ny = hy + r * 0.38
    nose = QPainterPath()
    nose.moveTo(fx - r * 0.13, ny - r * 0.05)
    nose.quadTo(fx, ny - r * 0.12, fx + r * 0.13, ny - r * 0.05)
    nose.quadTo(fx + r * 0.08, ny + r * 0.08, fx, ny + r * 0.1)
    nose.quadTo(fx - r * 0.08, ny + r * 0.08, fx - r * 0.13, ny - r * 0.05)
    p.setPen(Qt.NoPen)
    p.setBrush(ink)
    p.drawPath(nose)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(ink, 1.0))
    if rig.mouth == "yawn" and rig.mouth_amt > 0.05:
        a = rig.mouth_amt
        p.setBrush(QColor("#5a1f2b"))
        p.drawEllipse(QPointF(fx, ny + r * (0.22 + 0.15 * a)), r * (0.12 + 0.1 * a), r * (0.08 + 0.22 * a))
    elif rig.mouth == "open":
        p.setBrush(QColor("#c95668"))
        p.drawEllipse(QPointF(fx, ny + r * 0.24), r * 0.1, r * 0.11)
    else:
        p.drawLine(QPointF(fx, ny + r * 0.1), QPointF(fx, ny + r * 0.17))
        for s in (-1, 1):
            q = QPainterPath()
            q.moveTo(fx, ny + r * 0.17)
            q.quadTo(fx + s * r * 0.05, ny + r * 0.25, fx + s * r * 0.14, ny + r * 0.19)
            p.drawPath(q)
        if rig.tongue:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#ee8a9c"))
            p.drawEllipse(QPointF(fx + r * 0.05, ny + r * 0.27), r * 0.07, r * 0.08)
    if rig.eyes == "happy" or rig.mouth == "happy":
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 120, 140, 90))
        for s in (-1, 1):
            p.drawEllipse(QPointF(fx + s * r * 0.62, hy + r * 0.42), r * 0.15, r * 0.09)
    wc = QColor(255, 255, 255, 200)                    # 白鬍鬚
    p.setPen(_pen(wc, 0.7))
    for s in (-1, 1):
        for k in range(3):
            x0, y0 = fx + s * r * 0.3, ny + r * (0.1 + k * 0.06)
            p.drawLine(QPointF(x0, y0), QPointF(x0 + s * r * 0.6, y0 + r * (k * 0.07 - 0.05)))


def _paint_ref_coat(p, look, rig, group):
    """照參考圖畫的緬因貓上色：平塗的色塊、火焰形的深色條紋、奶油色的長毛、橘色的胸毛和尾巴"""
    dark = QColor(look.pat())
    cream, orange, _, _ = ref_pal(look)
    accent = orange
    legs = [l for l in rig.legs if l[3] == group]
    p.setPen(Qt.NoPen)
    # 腳：上半段幾道條紋，下半段是鬃毛色的「襪子」，腳掌也是淺色的
    for hip, foot, w, _ in legs:
        for tt in (0.22, 0.42):
            x = hip.x() + (foot.x() - hip.x()) * tt
            y = hip.y() + (foot.y() - hip.y()) * tt
            p.setBrush(dark)
            p.drawPath(flame(x - w * 0.6, y, w * 1.2, w * 0.34, 10))
        a = QPointF(hip.x() + (foot.x() - hip.x()) * 0.66, hip.y() + (foot.y() - hip.y()) * 0.66)
        p.setPen(_pen(cream, w * 1.15))
        p.drawLine(a, foot)
        p.setPen(Qt.NoPen)
        p.setBrush(cream)
        p.drawEllipse(foot, w * 0.82, w * 0.62)
    if group != "near":
        return
    # 身體（重新設計的花紋）：
    #   背上一條深色的背脊線 → 從背脊往後下方掃的火焰條紋（越往後越長）→ 條紋中間夾著雜色的淡色塊
    #   → 肚子下面一撮一撮鬃毛色的長毛；坐著時屁股上是一圈大大的漩渦條紋
    for kind, cx, cy, rx, ry in rig.torsos:
        if kind == "haunch":
            p.setBrush(accent)
            p.drawPath(flame(cx + rx * 0.35, cy - ry * 0.75, ry * 0.9, rx * 0.22, 125))
            p.setBrush(Qt.NoBrush)
            p.setPen(_pen(dark, ry * 0.22))
            p.drawArc(QRectF(cx - rx * 0.45, cy - ry * 0.75, rx * 0.95, ry * 1.25), 20 * 16, 250 * 16)
            p.setPen(_pen(dark, ry * 0.14))
            p.drawArc(QRectF(cx - rx * 0.18, cy - ry * 0.35, rx * 0.42, ry * 0.55), 40 * 16, 230 * 16)
            p.setPen(Qt.NoPen)
            continue
        if kind == "chest":                       # 坐著的胸口：被圍兜蓋住，兩邊各一道往下的條紋
            p.setBrush(dark)
            for s_ in (-1, 1):
                p.drawPath(flame(cx + s_ * rx * 0.75, cy - ry * 0.6, ry * 1.0, rx * 0.22, 90 - s_ * 8))
            continue
        # 雜色：條紋之間淡淡的色塊
        p.setBrush(accent)
        for i in range(4):
            x = cx - rx * 0.55 + i * rx * 0.38
            p.drawPath(flame(x, cy - ry * 0.45, ry * 0.85, rx * 0.16, 118))
        # 背脊線
        spine = QPainterPath()
        spine.moveTo(cx + rx * 0.75, cy - ry * 0.98)
        spine.quadTo(cx, cy - ry * 1.12, cx - rx * 0.95, cy - ry * 0.7)
        p.setBrush(Qt.NoBrush)
        p.setPen(_pen(dark, ry * 0.34))
        p.drawPath(spine)
        p.setPen(Qt.NoPen)
        # 往後下方掃的火焰條紋
        p.setBrush(dark)
        for i in range(5):
            u = i / 4
            x = cx + rx * (0.6 - 1.25 * u)
            y = cy - ry * (1.0 - 0.15 * u)
            p.drawPath(flame(x, y, ry * (0.75 + 0.45 * u), rx * (0.15 + 0.05 * u), 112 + 10 * u))
        # 肚子下面的長毛
        p.setBrush(cream)
        for i in range(5):
            x = cx - rx * 0.55 + i * rx * 0.28
            p.drawPath(flame(x, cy + ry * 0.4, ry * 0.7, rx * 0.1, 95))
    # 尾巴：靠近屁股是橘色，中間奶油色和深色一段一段，尾巴尖是深色
    if rig.tail:
        c, tw = rig.tail
        p.save()
        p.setClipPath(ref_tail(c, tw), Qt.IntersectClip)
        p.setPen(Qt.NoPen)
        # 參考圖：顏色是順著尾巴一條一條長長的尖毛片（上下分岔），不是一圈一圈
        p.setBrush(orange)
        p.drawPath(_tail_band(c, tw, 0.0, 0.2))
        # 一排一排交錯：奶油色、深色長毛片順著尾巴，起點錯開
        rows = (-0.85, -0.5, -0.15, 0.2, 0.55, 0.9)
        for i, v in enumerate(rows):
            for j, base in enumerate((0.1, 0.42, 0.68)):
                u0 = base + (0.12 if i % 2 else 0.0) + 0.03 * ((i * 7 + j * 3) % 3)
                ln = 0.34 + 0.06 * ((i + j) % 3)
                if base == 0.1:                     # 靠屁股那段：橘色往上伸一點點，中間夾深色
                    col = (orange, dark, orange, cream)[i % 4]
                    ln *= 0.75
                else:
                    col = (cream, dark, cream, QColor(look.main()), cream, dark)[(i + j * 3) % 6]
                p.setBrush(col)
                wd = 0.2 if col == dark else 0.26
                p.drawPath(_tail_streak(c, tw, u0, min(1.0, u0 + ln), v, wd))
        p.setBrush(dark)
        p.drawPath(_tail_band(c, tw, 0.88, 1.01))
        p.restore()
    hx, hy, r = rig.head
    fx = hx + r * 0.06
    # 胸前的圍兜：奶油色，中間火焰形的橘色 V
    if rig.bib_path is not None:
        p.setBrush(cream)
        p.drawPath(rig.bib_path)
        bx, by, brx, bry = rig.ruffs[-1]
        p.setBrush(orange)
        top = max(by - bry * 0.35, hy + r * 0.9)            # 從下巴下面開始，不要畫到臉上
        for k, (ox, ln, ang) in enumerate(((-0.14, 1.05, 96), (0.14, 1.05, 84), (0.0, 1.35, 90))):
            p.drawPath(flame(bx + brx * ox, top + bry * 0.15, bry * ln, brx * 0.2, ang))
        p.setBrush(dark)
        for s_ in (-1, 1):
            p.drawPath(flame(bx + s_ * brx * 0.62, max(by - bry * 0.2, hy + r * 0.9), bry * 1.0, brx * 0.1, 90 - s_ * 12))
    # 臉旁的長毛：奶油色，夾幾撮深色
    if rig.mane_path is not None:
        p.setBrush(cream)
        p.drawPath(rig.mane_path)
        p.setBrush(accent)
        for s_ in (-1, 1):
            for k, (ox, oy, ang) in enumerate(((1.15, 0.55, 70), (1.0, 0.85, 80), (1.3, 0.3, 40))):
                p.drawPath(flame(hx + s_ * r * ox * 0.85, hy + r * oy, r * 0.55, r * 0.09, 90 - s_ * (90 - ang)))
        m = look.main()                                          # 臉的部分蓋回本來的毛色，邊緣慢慢融進長毛裡
        # 額頭、眼睛周圍、鼻樑是本來的毛色；臉頰下半、嘴巴下面留給奶油色的長毛（參考圖那樣）
        R = r * 1.08
        fg = QRadialGradient(QPointF(0, 0), R)
        fg.setColorAt(0.0, QColor(m.red(), m.green(), m.blue(), 255))
        fg.setColorAt(0.8, QColor(m.red(), m.green(), m.blue(), 255))
        fg.setColorAt(0.92, QColor(m.red(), m.green(), m.blue(), 120))
        fg.setColorAt(1.0, QColor(m.red(), m.green(), m.blue(), 0))
        p.save()
        p.translate(hx, hy - r * 0.18)
        p.scale(1.0, 0.82)
        p.setBrush(QBrush(fg))
        p.drawEllipse(QPointF(0, 0), R, R)
        p.restore()
    # 額頭：M 字的火焰條紋；外眼角往後的深色線
    p.setBrush(dark)
    for dx, ln, ang in ((-0.18, 0.62, 95), (0.0, 0.7, 90), (0.18, 0.62, 85)):
        p.drawPath(flame(fx + dx * r, hy - r * 0.95, r * ln, r * 0.1, ang))
    for s_ in (-1, 1):
        p.drawPath(flame(fx + s_ * r * 0.42, hy - r * 0.78, r * 0.42, r * 0.09, 90 + s_ * 30))
        p.drawPath(flame(fx + s_ * r * 0.62, hy + r * 0.0, r * 0.45, r * 0.08, 90 - s_ * 75))
        p.drawPath(flame(fx + s_ * r * 0.66, hy + r * 0.2, r * 0.38, r * 0.07, 90 - s_ * 62))


def _tail_streak(c, w, u0, u1, v, wd):
    """順著尾巴的一條尖尖毛片：在 u0 寬、往 u1（尾巴尖方向）收成尖；v 是橫向位置（-1~1），wd 是寬度"""
    far = w * 1.2
    pts_l, pts_r = [], []
    steps = 10
    for i in range(steps + 1):
        f = i / steps
        u = u0 + (u1 - u0) * f
        pt = c.pointAtPercent(max(0.0, min(1.0, u)))
        a = math.radians(c.angleAtPercent(max(0.0, min(1.0, u))))
        nx, ny = math.sin(a), math.cos(a)
        half = wd * math.sin(math.pi * f) ** 0.6 * (1 - f) ** 0.35
        cv = v + 0.12 * math.sin(f * math.pi)                # 微微彎一點
        for vv, lst in ((cv + half, pts_l), (cv - half, pts_r)):
            lst.append(QPointF(pt.x() + nx * far * vv, pt.y() + ny * far * vv))
    path = QPainterPath()
    path.moveTo(pts_l[0])
    for q in pts_l[1:]:
        path.lineTo(q)
    for q in reversed(pts_r):
        path.lineTo(q)
    path.closeSubpath()
    return path


def _tail_band(c, w, t0, t1):
    """尾巴上從 t0 到 t1 的那一段（兩頭是一撮一撮尖尖的鋸齒，像毛片交錯），上色用"""
    def at(u, v):                                     # u：沿著尾巴 0~1，v：橫向 -1（右）~ 1（左）
        u = max(0.0, min(1.0, u))
        pt = c.pointAtPercent(u)
        a = math.radians(c.angleAtPercent(u))
        nx, ny = math.sin(a), math.cos(a)
        far = w * 2.2
        return QPointF(pt.x() + nx * far * v, pt.y() + ny * far * v)

    teeth = 7
    path = QPainterPath()
    path.moveTo(at(t0, 1))
    for i in range(1, 9):                             # 左邊（往尾巴尖）
        path.lineTo(at(t0 + (t1 - t0) * i / 8, 1))
    if t1 >= 1.0:                                     # 尾巴尖：一路蓋到底
        end = c.pointAtPercent(1.0)
        a = math.radians(c.angleAtPercent(1.0))
        path.lineTo(QPointF(end.x() + math.cos(a) * w * 3, end.y() - math.sin(a) * w * 3))
        path.lineTo(at(1.0, -1))
    else:                                             # 前緣：尖尖的毛往尾巴尖伸
        for j in range(teeth + 1):
            v = 1 - 2 * j / teeth
            path.lineTo(at(t1 + (0.05 if j % 2 else -0.015), v))
    for i in range(8, -1, -1):                        # 右邊（回到尾巴根）
        path.lineTo(at(t0 + (t1 - t0) * i / 8, -1))
    for j in range(teeth + 1):                        # 後緣：也是一撮一撮的
        v = -1 + 2 * j / teeth
        path.lineTo(at(t0 + (0.04 if j % 2 else -0.012), v))
    path.closeSubpath()
    return path


def _paint_curls(p, look, rig):
    """捲毛貓：胸前奶油色的圍兜，身上一個一個捲捲的漩渦（深一點的毛色）"""
    base = look.base() if look.pattern != "point" else look.main()
    line = QColor(base.darker(128))
    line.setAlpha(200)
    if rig.bib_path is not None:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(look.b().get("bib", "#f3e6d4")))
        p.drawPath(rig.bib_path)
        p.setBrush(Qt.NoBrush)
        p.setPen(_pen(QColor(214, 196, 170), 0.9))          # 圍兜上幾個淡淡的小捲
        br = rig.bib_path.boundingRect()
        for fx_, fy_ in ((0.32, 0.55), (0.6, 0.72), (0.5, 0.38)):
            x, y = br.left() + br.width() * fx_, br.top() + br.height() * fy_
            p.drawArc(QRectF(x - 2.2, y - 1.8, 4.4, 3.6), 200 * 16, 220 * 16)
    p.setBrush(Qt.NoBrush)

    def swirl(cx, cy, r, turns=1.35, w=1.2):
        q = QPainterPath()
        for i in range(29):
            u = i / 28
            a = u * turns * 2 * math.pi
            rr = r * (1 - u * 0.75)
            pt = QPointF(cx + rr * math.cos(a + 0.6), cy + rr * 0.85 * math.sin(a + 0.6))
            if i == 0:
                q.moveTo(pt)
            else:
                q.lineTo(pt)
        p.setPen(_pen(line, w))
        p.drawPath(q)

    rnd = random.Random(look.seed + 7)
    for kind, cx, cy, rx, ry in rig.torsos:
        if kind == "haunch":                                 # 坐著時屁股上一個大大的漩渦（參考圖那樣）
            swirl(cx + rx * 0.15, cy - ry * 0.05, ry * 0.62, 1.2, 1.4)
            continue
        n = 6 if kind == "body" else 3
        for i in range(n):
            u, v = -0.7 + 1.4 * (i + 0.5) / n + rnd.uniform(-0.08, 0.08), rnd.uniform(-0.5, 0.35)
            p.setPen(_pen(line, 1.1))
            x, y = cx + u * rx, cy + v * ry
            rr = rnd.uniform(0.16, 0.24) * ry
            p.drawArc(QRectF(x - rr, y - rr, rr * 2, rr * 2), rnd.randint(150, 220) * 16, 230 * 16)
    if rig.tail:                                             # 尾巴上也有幾個小捲
        c, tw = rig.tail
        for k in range(3):
            pt, (nx, ny) = _tail_normal(c, 0.3 + k * 0.25)
            p.setPen(_pen(line, 1.0))
            rr = tw * 0.28
            p.drawArc(QRectF(pt.x() - rr, pt.y() - rr, rr * 2, rr * 2), 30 * 16, 240 * 16)


RAG_SADDLE_K = 0.45      # 背上斑塊：主色和花紋色混合的比例（淺奶茶色）
RAG_MID_K = 0.62         # 尾巴中段：淺灰棕


def _rag_mix(a, b2, k):
    return QColor(int(a.red() * (1 - k) + b2.red() * k), int(a.green() * (1 - k) + b2.green() * k),
                  int(a.blue() * (1 - k) + b2.blue() * k))


def _rag_band(c, tw, u0, u1, zig=True):
    """尾巴上 u0~尾巴尖 這一段的色塊（比尾巴寬，會被尾巴的形狀裁切）；開頭那一邊是一撮撮的鋸齒。
    用描邊產生寬帶再合併，尾巴彎得很厲害時也不會自己打結"""
    st = QPainterPathStroker()
    st.setWidth(tw * 1.9)
    st.setCapStyle(Qt.FlatCap)
    st.setJoinStyle(Qt.RoundJoin)
    path = st.createStroke(sub_path(c, u0, 1.0, 24))
    tip = c.pointAtPercent(1.0)
    path = path.united(ellipse(tip.x(), tip.y(), tw * 1.2, tw * 1.2))
    if zig:                                     # 交界：往尾巴根那邊伸出去的幾撮毛
        pt = c.pointAtPercent(u0)
        a = math.radians(c.angleAtPercent(u0))
        nx, ny = math.sin(a), math.cos(a)
        tx, ty = math.cos(a), -math.sin(a)
        for v in (-0.62, -0.12, 0.38):
            base1 = QPointF(pt.x() + nx * tw * (v - 0.22), pt.y() + ny * tw * (v - 0.22))
            base2 = QPointF(pt.x() + nx * tw * (v + 0.22), pt.y() + ny * tw * (v + 0.22))
            tipp = QPointF(pt.x() + nx * tw * (v + 0.05) - tx * tw * 0.32, pt.y() + ny * tw * (v + 0.05) - ty * tw * 0.32)
            tooth = QPainterPath()
            tooth.moveTo(base1)
            tooth.lineTo(tipp)
            tooth.lineTo(base2)
            tooth.closeSubpath()
            path = path.united(tooth)
    return path.simplified()


def _paint_rag_coat(p, look, rig, group):
    """布偶貓（重點色，照參考圖，全部平塗）：灰褐色的倒 V 臉罩和耳朵、背上大塊的淺奶茶色斑、
    尾巴三段（尾根奶油白、中段淺灰棕、尾尖深灰棕）；手腳是白的"""
    if group != "near":
        return
    pc = QColor(look.pat())
    main = look.main()
    saddle = _rag_mix(main, pc, RAG_SADDLE_K)
    mid = _rag_mix(main, pc, RAG_MID_K)
    dark = QColor(pc.darker(112))
    p.setPen(Qt.NoPen)
    rng = random.Random(look.seed)
    # 背上的斑塊（邊緣清楚、形狀不規則）
    for kind, cx, cy, rx, ry in rig.torsos:
        if kind not in ("body", "haunch"):
            continue
        spots = [(-0.05, -0.72, 0.52, 0.42), (-0.55, -0.5, 0.32, 0.36), (0.42, -0.62, 0.26, 0.3)]
        if kind == "haunch":
            spots = [(-0.1, -0.55, 0.55, 0.42)]
        p.setBrush(saddle)
        for ox, oy, kx, ky in spots:
            x, y = cx + rx * (ox + rng.uniform(-0.04, 0.04)), cy + ry * (oy + rng.uniform(-0.04, 0.04))
            p.drawPath(blob(x, y, rx * kx, ry * ky, rng, 8))
    # 尾巴：中段淺灰棕、尾尖深灰棕（交界是一撮撮的毛）
    if rig.tail:
        c, tw = rig.tail
        for col, u0 in ((mid, 0.22), (dark, 0.62)):      # 分段色塊，交界畫深色描邊
            band = _rag_band(c, tw, u0, 1.0)
            p.setPen(_pen(RAG_LINE, 1.2))
            p.setBrush(col)
            p.drawPath(band)
        p.setPen(Qt.NoPen)
    # 耳朵外側
    p.setBrush(pc)
    for e in rig.ears:
        p.drawPath(poly(e))
    # 臉罩
    if rig.head:
        hx, hy, r = rig.head
        fx = hx + r * 0.06
        mask = QPainterPath()
        mask.addEllipse(QPointF(fx, hy - r * 0.14), r * 1.1, r * 0.84)
        blaze = QPainterPath()                  # 額頭中間一道白，往下變寬
        blaze.moveTo(fx - r * 0.06, hy - r * 1.05)
        blaze.lineTo(fx + r * 0.06, hy - r * 1.05)
        blaze.quadTo(fx + r * 0.1, hy - r * 0.4, fx + r * 0.36, hy + r * 0.18)
        blaze.lineTo(fx - r * 0.36, hy + r * 0.18)
        blaze.quadTo(fx - r * 0.1, hy - r * 0.4, fx - r * 0.06, hy - r * 1.05)
        blaze.closeSubpath()
        muzzle = QPainterPath()
        muzzle.addEllipse(QPointF(fx, hy + r * 0.44), r * 0.66, r * 0.42)
        mask = mask.subtracted(blaze).subtracted(muzzle)
        p.save()
        p.setClipPath(ellipse(hx, hy + 1, r * 1.12, r * 0.98), Qt.IntersectClip)
        p.setBrush(pc)
        p.drawPath(mask)
        p.setClipPath(mask, Qt.IntersectClip)   # 眼睛周圍深一階
        p.setBrush(QColor(pc.darker(116)))
        for s_ in (-1, 1):
            p.drawEllipse(QPointF(fx + s_ * r * 0.45, hy + r * 0.02), r * 0.34, r * 0.3)
        p.restore()


_OUTLINE = None          # (顏色, 粗細)：有設定時 _paint_group 的輪廓一律用這個


def _paint_group(p, look, rig, parts, group):
    if not parts:
        return
    shape = _union(parts)
    base = look.base()
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(base)
    p.drawPath(shape)
    p.setClipPath(shape, Qt.IntersectClip)       # 用 Intersect：外面設的裁切（例如毯子下緣）才不會被蓋掉
    if ref_coon(look.b()):
        _paint_ref_coat(p, look, rig, group)
    elif rag_doll(look.b()) and look.pattern == "point":
        _paint_rag_coat(p, look, rig, group)
    elif look.b().get("redpanda"):
        _paint_redpanda(p, look, rig, group)
    else:
        _paint_pattern(p, look, rig, group)
        if group == "near" and fluff_of(look.b()) >= 2:
            _paint_fur(p, look, rig)
        if group == "near" and look.b().get("curly"):
            _paint_curls(p, look, rig)
    if group == "far":
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 55))
        p.drawPath(shape)
    p.restore()
    p.setBrush(Qt.NoBrush)
    if _OUTLINE:                                # 參考圖品種站起來時：向量身體的輪廓跟頭上的線一樣細、一樣顏色
        p.setPen(_pen(*_OUTLINE))
    elif look.b().get("curly"):                 # 捲毛貓：細一點、偏毛色的柔和輪廓（像參考圖）
        p.setPen(_pen(QColor(look.main()).darker(190), 1.25))
    elif look.b().get("soft_outline") and not toon_coon(look.b()):
        p.setPen(_pen(QColor(60, 62, 68, 150), 1.0))
    elif rag_doll(look.b()):                    # 布偶貓：深色輪廓（粗細跟緬因貓一樣）
        p.setPen(_pen(RAG_LINE, 1.7))      # 跟緬因貓一樣粗
    else:
        p.setPen(_pen(outline_of(look.main() if look.pattern != "calico" else QColor("#6b5a50")),
                      1.0 if ref_coon(look.b()) else 1.7))
    p.drawPath(shape)


def _face_color(look):
    if rag_doll(look.b()):                      # 布偶貓：口鼻、下巴是白的（臉罩另外畫）
        return look.main()
    return look.pat() if look.pattern == "point" else look.base()


FACE_UP_SHIFT = 0.42     # 仰頭時五官往上移幾個頭半徑


def _paint_face(p: QPainter, look: CatLook, rig: Rig):
    if rig.head_rot:                          # 頭轉了：整張臉跟著轉
        px, py, ang = rig.head_rot
        saved_rot, saved_ears = rig.head_rot, rig.ears
        rig.head_rot = None
        rig.ears = rig.ears_flat or rig.ears
        p.save()
        p.translate(px, py)
        p.rotate(ang)
        p.translate(-px, -py)
        try:
            _paint_face(p, look, rig)
        finally:
            rig.head_rot = saved_rot
            rig.ears = saved_ears
            p.restore()
        return
    if rig.face_up:                           # 仰頭：五官整個往上移（下巴露出來），耳朵稍微往後倒
        hx, hy, r = rig.head
        k = rig.face_up
        saved = rig.head
        rig.head = (hx, hy - r * FACE_UP_SHIFT * k, r)
        # 下巴底下：一塊比較亮的毛（仰頭時看得到的下巴、脖子）
        jaw_c = QColor(_face_color(look)) if not look.b().get("redpanda") else QColor("#f4efe6")
        jaw_c = jaw_c.lighter(112)
        jaw_c.setAlpha(230)
        p.save()
        p.setPen(Qt.NoPen)
        p.setBrush(jaw_c)
        p.drawEllipse(QPointF(hx + r * 0.04, hy + r * 0.42), r * 0.58 * k, r * 0.4 * k)
        p.setPen(_pen(QColor(0, 0, 0, 45), 1.0))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(hx - r * 0.5, hy + r * 0.02, r * 1.08, r * 0.8), 200 * 16, 140 * 16)
        p.restore()
        p.save()
        p.translate(hx, hy - r * FACE_UP_SHIFT * k)
        p.scale(1.0, 1.0 - 0.22 * k)              # 臉壓扁，看起來像往後仰
        p.translate(-hx, -(hy - r * FACE_UP_SHIFT * k))
        rig.face_up = 0.0
        try:
            _paint_face(p, look, rig)
        finally:
            rig.face_up = k
            rig.head = saved
            p.restore()
        return
    if look.b().get("redpanda"):
        _paint_redpanda_face(p, look, rig)
        return
    hx, hy, r = rig.head
    fx = hx + r * 0.06
    face = _face_color(look)
    dark_face = lum(face) < 0.3
    line = QColor("#efe6dc") if dark_face else QColor("#2a1f1d")
    ink = QColor("#1b1414")

    # 耳朵內側
    inner = QColor("#7d5560") if lum(look.base()) < 0.3 or look.pattern == "point" else QColor("#f2b1bb")
    if look.b().get("accent") and toon_coon(look.b()):
        inner = QColor(look.b()["accent"])
    if ref_coon(look.b()):
        inner = ref_pal(look)[2]
    if rag_doll(look.b()):
        inner = QColor("#f2aebd")
    p.setPen(Qt.NoPen)
    p.setBrush(inner)
    inner_k = 0.72 if ref_coon(look.b()) else 0.52
    for (x1, y1), (x2, y2), (x3, y3) in rig.ears:
        cxm, cym = (x1 + x2 + x3) / 3, (y1 + y2 + y3) / 3 + 1.2
        p.drawPath(poly([(cxm + (x - cxm) * inner_k, cym + (y - cym) * inner_k) for x, y in ((x1, y1), (x2, y2), (x3, y3))]))
    coon = look.b().get("face") == "coon"
    if coon and ref_coon(look.b()):
        _ref_ears(p, look, rig)
    elif coon:                                # 緬因貓：耳朵裡長長的白毛（往耳尖散開）
        p.setPen(_pen(QColor(250, 250, 248, 235), 1.0))
        for (x1, y1), (x2, y2), (x3, y3) in rig.ears:
            bx, by = (x1 + x3) / 2, (y1 + y3) / 2 + 1.5
            ref = ref_coon(look.b())
            for k, u in enumerate((0.3, 0.5, 0.7) if ref else (0.25, 0.42, 0.58, 0.75)):
                reach = 0.42 if ref else 0.72                  # 參考圖：短短的三根
                tx = x1 + (x3 - x1) * u + (x2 - (x1 + x3) / 2) * reach
                ty = y1 + (y3 - y1) * u + (y2 - (y1 + y3) / 2) * reach
                q = QPainterPath()
                q.moveTo(bx, by)
                q.quadTo((bx + tx) / 2 + (k - 1.5) * 0.6, (by + ty) / 2, tx, ty)
                p.drawPath(q)
    if rag_doll(look.b()):                    # 布偶貓：耳朵裡幾撮白毛
        p.setPen(_pen(QColor(255, 255, 255, 220), 0.55))
        for (x1, y1), (x2, y2), (x3, y3) in rig.ears:
            bx, by = (x1 + x3) / 2, (y1 + y3) / 2
            for u in (0.38, 0.5, 0.62):
                sx_, sy_ = x1 + (x3 - x1) * u, y1 + (y3 - y1) * u
                p.drawLine(QPointF(sx_ + (bx - sx_) * 0.2, sy_ - 0.6),
                           QPointF(sx_ + (x2 - sx_) * 0.32, sy_ + (y2 - sy_) * 0.32))
    p.setPen(_pen(QColor("#f4efe8") if not dark_face else QColor("#d8cfc6"), 1.6 if coon else 1.1))
    for a, b2 in ([] if ref_coon(look.b()) else rig.tufts):
        p.drawLine(QPointF(*a), QPointF(*b2))
    if coon:                                  # 緬因貓：寫實版 / 卡通版的五官，不用下面一般貓的眼睛鼻子
        if toon_coon(look.b()):
            _paint_coon_face_toon(p, look, rig)
        else:
            _paint_coon_face(p, look, rig)
        return

    # 眼睛（扁臉、圓臉的貓眼睛又大又圓）
    shape = look.b().get("face")
    ex, ey = r * 0.19, r * 0.23
    eye_y, eye_x = hy + r * 0.02, r * 0.40
    if shape == "flat":
        ex, ey, eye_y, eye_x = r * 0.225, r * 0.24, hy + r * 0.1, r * 0.43
    elif shape == "round":
        ex, ey, eye_y, eye_x = r * 0.215, r * 0.225, hy + r * 0.05, r * 0.42
    elif shape == "coon":                     # 緬因貓：斜斜的杏仁眼（細節看 COON_FACES）
        cf = coon_face(look)
        ex, ey, eye_y, eye_x = r * cf["ex"], r * cf["ey"], hy + r * cf["eye_y"], r * cf["eye_x"]
    rag = rag_doll(look.b())                  # 布偶貓：眼睛的形狀、高光跟其他貓一樣，只有顏色不同
    lx, ly = rig.look
    for s in (-1, 1):
        c = QPointF(fx + s * eye_x, eye_y)
        if rig.eyes in ("sad", "grumpy"):  # sad：半開、眼皮往下垂（好餓、沒力氣）；grumpy：不爽的斜眼
            lid = QPainterPath()             # sad：內眼角高、外眼角低；grumpy：反過來（生氣的倒八字）
            if rig.eyes == "grumpy":
                inner, outer = c.y() + ey * 0.05, c.y() - ey * 0.55
            else:
                inner, outer = c.y() - ey * 0.35, c.y() + ey * 0.05
            x_in, x_out = c.x() - s * ex * 1.2, c.x() + s * ex * 1.2
            lid.moveTo(x_in, inner)
            lid.lineTo(x_out, outer)
            lid.lineTo(x_out, c.y() + ey * 2)
            lid.lineTo(x_in, c.y() + ey * 2)
            lid.closeSubpath()
            p.save()
            p.setClipPath(lid, Qt.IntersectClip)
            p.setPen(_pen(ink, 0.9))
            p.setBrush(QColor(look.eye_color))
            p.drawEllipse(c, ex, ey)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#120c0c"))
            p.drawEllipse(QPointF(c.x(), c.y() + ey * 0.25), ex * 0.42, ey * 0.6)
            p.restore()
            p.setPen(_pen(line, 1.3))
            p.drawLine(QPointF(c.x() - s * ex * 1.05, inner + ey * 0.02 * s), QPointF(c.x() + s * ex * 1.05, outer))
            continue
        if rig.eyes in ("open", "wide") and coon:
            _coon_eye(p, look, c, s, ex, ey * (1.3 if rig.eyes == "wide" else 1.0), lx, ly, r, ink, line,
                      coon_face(look))
            continue
        if rig.eyes in ("open", "wide"):
            p.setPen(_pen(ink, 0.9))
            p.setBrush(QColor(look.eye_color))
            p.drawEllipse(c, ex, ey)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#120c0c"))
            prx, pry = (ex * 0.72, ey * 0.78) if rig.eyes == "wide" else (ex * 0.40, ey * 0.82)
            pc_ = QPointF(c.x() + lx * ex * 0.35, c.y() + ly * ey * 0.22)
            p.drawEllipse(pc_, prx, pry)
            p.setBrush(QColor(255, 255, 255, 235))
            p.drawEllipse(QPointF(c.x() - ex * 0.28, c.y() - ey * 0.38), ex * 0.3, ex * 0.3)
        else:
            p.setBrush(Qt.NoBrush)
            p.setPen(_pen(line, 1.3))
            q = QPainterPath()
            if rig.eyes == "happy":            # ^ ^
                q.moveTo(c.x() - ex, c.y() + ey * 0.3)
                q.quadTo(c.x(), c.y() - ey * 1.1, c.x() + ex, c.y() + ey * 0.3)
            elif rig.eyes == "closed":         # 睡覺：彎彎的線
                q.moveTo(c.x() - ex, c.y())
                q.quadTo(c.x(), c.y() + ey * 0.9, c.x() + ex, c.y())
            else:                              # 眨眼
                q.moveTo(c.x() - ex, c.y() + ey * 0.1)
                q.quadTo(c.x(), c.y() + ey * 0.4, c.x() + ex, c.y() + ey * 0.1)
            p.drawPath(q)

    # 腮紅
    if rig.eyes == "happy" or rig.mouth == "happy":
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 120, 140, 90))
        for s in (-1, 1):
            p.drawEllipse(QPointF(fx + s * r * 0.56, hy + r * 0.36), r * 0.17, r * 0.1)

    # 鼻子與嘴巴
    nose = QColor("#5e3d44") if dark_face else QColor("#e8899a")
    ny = hy + r * 0.30
    nw = r * 0.09
    if shape == "flat":                       # 波斯貓：鼻子短短的、在兩眼中間偏下
        ny, nw = hy + r * 0.27, r * 0.075
    if coon:                                  # 緬因貓：粉紅的鼻子，有深色的邊
        cf = coon_face(look)
        ny, nw = hy + r * cf["nose_y"], r * cf["nose_w"]
        nose = QColor(cf["nose"])
        p.setPen(_pen(QColor("#5a3a3a"), 0.9))
        p.setBrush(nose)
        p.drawPath(poly([(fx - nw, ny - r * 0.05), (fx + nw, ny - r * 0.05), (fx, ny + nw * 0.8)]))
        nw = 0
    if rag:                                   # 布偶貓：粉紅色的小鼻子，有深色的邊
        nose, nw = QColor("#f39aae"), r * 0.085
        p.setPen(_pen(ink, 0.8))
    else:
        p.setPen(Qt.NoPen)
    p.setBrush(nose)
    p.drawPath(poly([(fx - nw, ny - r * 0.04), (fx + nw, ny - r * 0.04), (fx, ny + nw * 0.78)]))
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(line, 1.0))
    if rig.mouth == "yawn" and rig.mouth_amt > 0.05:
        a = rig.mouth_amt
        mw, mh = r * (0.16 + 0.16 * a), r * (0.12 + 0.34 * a)
        mc = QPointF(fx, ny + r * 0.1 + mh)
        p.setPen(_pen(outline_of(face) if not dark_face else QColor("#1b1414"), 1.0))
        p.setBrush(QColor("#5a1f2b"))
        p.drawEllipse(mc, mw, mh)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#e5788a"))
        p.drawEllipse(QPointF(fx, mc.y() + mh * 0.55), mw * 0.7, mh * 0.38)
        p.setBrush(QColor("#ffffff"))
        for s in (-1, 1):   # 小虎牙
            x0 = fx + s * mw * 0.55
            y0 = mc.y() - mh * 0.78
            p.drawPath(poly([(x0 - r * 0.04, y0), (x0 + r * 0.04, y0), (x0, y0 + r * 0.1 * (0.5 + a))]))
    elif rig.mouth == "open":
        p.setPen(_pen(line, 0.9))
        p.setBrush(QColor("#c95668"))
        p.drawEllipse(QPointF(fx, ny + r * 0.24), r * 0.13, r * 0.14)
    else:
        if rig.tongue:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#ee8a9c"))
            p.drawEllipse(QPointF(fx + r * 0.08, ny + r * 0.24), r * 0.08, r * 0.1)
            p.setBrush(Qt.NoBrush)
            p.setPen(_pen(line, 1.0))
        if rag:                               # 布偶貓：黑色 w 字的微笑嘴
            p.setPen(_pen(ink, 1.1))
        for s in (-1, 1):
            q = QPainterPath()
            q.moveTo(fx, ny + r * 0.07)
            if rag:
                q.quadTo(fx + s * r * 0.02, ny + r * 0.21, fx + s * r * 0.11, ny + r * 0.19)
                q.quadTo(fx + s * r * 0.18, ny + r * 0.17, fx + s * r * 0.2, ny + r * 0.1)
            else:
                q.quadTo(fx + s * r * 0.02, ny + r * 0.2, fx + s * r * 0.14, ny + r * 0.16)
            p.drawPath(q)

    # 鬍鬚
    wc = QColor("#ece6df") if lum(face) < 0.55 else QColor("#6d5c56")
    if coon or rag:                           # 緬因貓、布偶貓：長長的白鬍鬚
        wc = QColor("#fbfbf8")
    wc.setAlpha(190)
    p.setPen(_pen(wc, 0.7))
    for s in (-1, 1):
        for k, dy in enumerate((-0.06, 0.04, 0.14)):
            x0, y0 = fx + s * r * 0.48, ny + r * dy
            p.drawLine(QPointF(x0, y0), QPointF(x0 + s * r * 0.62, y0 + r * (dy * 1.6 - 0.06 + k * 0.02)))


def _paint_coon_face(p, look, rig):
    """緬因貓的臉（照著照片畫）：
    額頭深淺交錯的細條紋、眼睛周圍一圈白、上眼皮平平壓低的半月眼（內眼角低、外眼角高）、
    內眼角往鼻子旁邊的深色淚痕線、外眼角往臉頰的深色線、長長的灰褐色鼻樑、小小的褐粉色鼻頭、
    白色鼓鼓的鬍鬚墊上有一排排小黑點、白下巴、長長的白鬍鬚。沒有眉毛。"""
    hx, hy, r = rig.head
    fx = hx + r * 0.06
    dark = QColor(look.pat())
    white = QColor(250, 250, 248)
    lx, ly = rig.look
    ex, ey = r * 0.235, r * 0.19            # 眼睛大小
    eye_x, eye_y = r * 0.4, hy + r * 0.04
    ny = hy + r * 0.47                       # 鼻頭的位置（鼻樑長）
    p.setPen(Qt.NoPen)

    # 額頭：深色、白色的細條紋交錯（M 字）
    for k, dx in enumerate((-0.42, -0.26, -0.1, 0.06, 0.22, 0.38)):
        col = QColor(dark) if k % 2 == 0 else QColor(white)
        col.setAlpha(170 if k % 2 == 0 else 150)
        p.setPen(_pen(col, r * (0.055 if k % 2 == 0 else 0.045)))
        q = QPainterPath()
        x0 = fx + dx * r
        q.moveTo(x0 + dx * r * 0.25, hy - r * 0.92)
        q.quadTo(x0, hy - r * 0.6, x0 - dx * r * 0.15, hy - r * 0.3)
        p.drawPath(q)

    # 長長的鼻樑：灰褐色，兩旁淡淡的白
    p.setPen(Qt.NoPen)
    # 眼睛下面的臉頰：灰色、有一點陰影
    for s_ in (-1, 1):
        cg = QRadialGradient(QPointF(fx + s_ * r * 0.42, hy + r * 0.32), r * 0.3)
        cg.setColorAt(0.0, QColor(dark.red(), dark.green(), dark.blue(), 70))
        cg.setColorAt(1.0, QColor(dark.red(), dark.green(), dark.blue(), 0))
        p.setBrush(QBrush(cg))
        p.drawEllipse(QPointF(fx + s_ * r * 0.42, hy + r * 0.32), r * 0.3, r * 0.24)
    m = QColor(look.main())                  # 鼻樑：比較寬的灰褐色
    bc = QColor.fromHslF(0.06, 0.1, max(0.0, m.lightnessF() * 0.88), 1.0)
    br = QLinearGradient(QPointF(fx, hy - r * 0.25), QPointF(fx, ny))
    br.setColorAt(0.0, QColor(bc.red(), bc.green(), bc.blue(), 0))
    br.setColorAt(0.45, QColor(bc.red(), bc.green(), bc.blue(), 90))
    br.setColorAt(1.0, QColor(bc.red(), bc.green(), bc.blue(), 150))
    bridge = QPainterPath()
    bridge.moveTo(fx - r * 0.12, hy - r * 0.2)
    bridge.quadTo(fx, hy - r * 0.26, fx + r * 0.12, hy - r * 0.2)
    bridge.lineTo(fx + r * 0.2, ny - r * 0.05)
    bridge.quadTo(fx, ny + r * 0.02, fx - r * 0.2, ny - r * 0.05)
    bridge.closeSubpath()
    p.setBrush(QBrush(br))
    p.drawPath(bridge)

    # 白色的鬍鬚墊、下巴（嘴邊鼓鼓的兩團）
    g = QRadialGradient(QPointF(fx, ny + r * 0.3), r * 0.6)
    g.setColorAt(0.0, QColor(250, 250, 248, 250))
    g.setColorAt(0.75, QColor(250, 250, 248, 230))
    g.setColorAt(1.0, QColor(250, 250, 248, 0))
    p.setBrush(QBrush(g))
    p.drawEllipse(QPointF(fx, ny + r * 0.3), r * 0.58, r * 0.42)
    p.setBrush(white)
    for s_ in (-1, 1):
        p.drawEllipse(QPointF(fx + s_ * r * 0.17, ny + r * 0.17), r * 0.2, r * 0.15)
    p.drawEllipse(QPointF(fx, ny + r * 0.38), r * 0.17, r * 0.1)            # 下巴

    # 眼睛
    for s in (-1, 1):
        c = QPointF(fx + s * eye_x, eye_y)
        inner = QPointF(c.x() - s * ex * 1.12, c.y() + ey * 0.42)
        outer = QPointF(c.x() + s * ex * 1.12, c.y() - ey * 0.3)
        up_c = QPointF(c.x() + s * ex * 0.1, c.y() - ey * 0.75)          # 上眼皮幾乎是平的（壓得很低）
        lo_c = QPointF(c.x() + s * ex * 0.05, c.y() + ey * 1.6)          # 下緣圓圓的
        eye = QPainterPath()
        eye.moveTo(inner)
        eye.quadTo(up_c, outer)
        eye.quadTo(lo_c, inner)
        eye.closeSubpath()
        # 眼睛周圍一圈白毛
        ring = QPainterPath()
        ring.addEllipse(QPointF(c.x(), c.y() + ey * 0.3), ex * 1.35, ey * 1.4)
        rg = QRadialGradient(QPointF(c.x(), c.y() + ey * 0.3), ex * 1.4)
        rg.setColorAt(0.6, QColor(250, 250, 248, 150))
        rg.setColorAt(1.0, QColor(250, 250, 248, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(rg))
        p.drawPath(ring)
        # 外眼角往臉頰的深色線、內眼角往鼻子旁邊的淚痕線
        p.setPen(_pen(QColor(dark.red(), dark.green(), dark.blue(), 200), r * 0.06))
        q = QPainterPath()
        q.moveTo(outer)
        q.quadTo(outer.x() + s * r * 0.14, outer.y() + r * 0.08, outer.x() + s * r * 0.2, outer.y() + r * 0.28)
        p.drawPath(q)
        q = QPainterPath()
        q.moveTo(inner)
        q.quadTo(inner.x() - s * r * 0.02, inner.y() + r * 0.15, inner.x() + s * r * 0.02, inner.y() + r * 0.32)
        p.drawPath(q)
        if rig.eyes in ("open", "wide", "sad"):
            # 眼珠：偏暗的橄欖黃綠，中間亮一點
            base = QColor(look.eye_color)
            if look.eye_color.lower() == "#c9b04a":
                base = QColor("#a9ad5a")
            ig = QRadialGradient(QPointF(c.x(), c.y() + ey * 0.2), ex * 1.15)
            ig.setColorAt(0.0, base.lighter(140))
            ig.setColorAt(0.6, base)
            ig.setColorAt(1.0, base.darker(150))
            p.save()
            p.setClipPath(eye, Qt.IntersectClip)
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(ig))
            p.drawPath(eye)
            ph = 1.0 if rig.eyes == "wide" else 0.85
            pc_ = QPointF(c.x() + lx * ex * 0.25, c.y() + ey * 0.15 + ly * ey * 0.1)
            p.setBrush(QColor("#141010"))
            p.drawEllipse(pc_, ex * (0.42 if rig.eyes == "wide" else 0.3), ey * ph)
            p.setBrush(QColor(255, 255, 255, 210))
            p.drawEllipse(QPointF(c.x() - s * ex * 0.2, c.y() - ey * 0.05), ex * 0.12, ex * 0.12)
            # 上眼皮的陰影（看起來眼皮蓋住一點眼珠）
            sh = QLinearGradient(QPointF(c.x(), c.y() - ey * 0.6), QPointF(c.x(), c.y() + ey * 0.1))
            sh.setColorAt(0.0, QColor(30, 25, 20, 150))
            sh.setColorAt(1.0, QColor(30, 25, 20, 0))
            p.setBrush(QBrush(sh))
            p.drawPath(eye)
            p.restore()
            p.setBrush(Qt.NoBrush)
            p.setPen(_pen(QColor("#221c18"), r * 0.07))      # 粗粗的上眼皮
            up = QPainterPath()
            up.moveTo(inner)
            up.quadTo(up_c, outer)
            p.drawPath(up)
            p.setPen(_pen(QColor("#221c18"), r * 0.035))
            lo = QPainterPath()
            lo.moveTo(inner)
            lo.quadTo(lo_c, outer)
            p.drawPath(lo)
        else:                                                # 閉眼、眨眼、開心：沿著下眼皮的一條彎線
            p.setBrush(Qt.NoBrush)
            p.setPen(_pen(QColor("#221c18"), r * 0.06))
            q = QPainterPath()
            q.moveTo(inner)
            if rig.eyes == "happy":
                q.quadTo(QPointF(c.x(), c.y() - ey * 1.0), outer)
            else:
                q.quadTo(QPointF(c.x(), c.y() + ey * 0.9), outer)
            p.drawPath(q)

    # 鼻頭：小小的褐粉色，上緣圓、下面尖，有深色的邊和鼻孔
    nw = r * 0.11
    nose = QPainterPath()
    nose.moveTo(fx - nw, ny - nw * 0.45)
    nose.quadTo(fx, ny - nw * 0.95, fx + nw, ny - nw * 0.45)
    nose.quadTo(fx + nw * 0.55, ny + nw * 0.35, fx, ny + nw * 0.7)
    nose.quadTo(fx - nw * 0.55, ny + nw * 0.35, fx - nw, ny - nw * 0.45)
    nose.closeSubpath()
    p.setPen(_pen(QColor("#3a2a28"), r * 0.04))
    p.setBrush(QColor("#a5807a"))
    p.drawPath(nose)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#3a2a28"))
    for s_ in (-1, 1):
        p.drawEllipse(QPointF(fx + s_ * nw * 0.45, ny + nw * 0.05), nw * 0.17, nw * 0.12)
    # 人中 + 嘴巴
    line = QColor("#4a3a36")
    p.setPen(_pen(line, r * 0.035))
    p.setBrush(Qt.NoBrush)
    mouth_y = ny + r * 0.2
    p.drawLine(QPointF(fx, ny + nw * 0.7), QPointF(fx, mouth_y))
    if rig.mouth == "yawn" and rig.mouth_amt > 0.05:
        a = rig.mouth_amt
        mw, mh = r * (0.14 + 0.14 * a), r * (0.08 + 0.3 * a)
        p.setBrush(QColor("#5a1f2b"))
        p.drawEllipse(QPointF(fx, mouth_y + mh), mw, mh)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#e5788a"))
        p.drawEllipse(QPointF(fx, mouth_y + mh * 1.55), mw * 0.7, mh * 0.38)
    elif rig.mouth == "open":
        p.setBrush(QColor("#a84a5a"))
        p.drawEllipse(QPointF(fx, mouth_y + r * 0.08), r * 0.1, r * 0.09)
    else:
        for s_ in (-1, 1):
            q = QPainterPath()
            q.moveTo(fx, mouth_y)
            q.quadTo(fx + s_ * r * 0.05, mouth_y + r * 0.06, fx + s_ * r * 0.14, mouth_y + r * 0.02)
            p.drawPath(q)
        if rig.tongue:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#ee8a9c"))
            p.drawEllipse(QPointF(fx + r * 0.04, mouth_y + r * 0.08), r * 0.07, r * 0.08)
    # 鬍鬚墊上一排排的小黑點
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(60, 55, 55, 170))
    for s_ in (-1, 1):
        for row in range(3):
            for k in range(3 - (row == 2)):
                p.drawEllipse(QPointF(fx + s_ * r * (0.12 + k * 0.08 + row * 0.03), ny + r * (0.08 + row * 0.07)),
                              r * 0.018, r * 0.018)
    # 長長的白鬍鬚
    p.setPen(_pen(QColor(252, 252, 250, 220), 0.7))
    for s_ in (-1, 1):
        for k in range(4):
            x0, y0 = fx + s_ * r * 0.3, ny + r * (0.08 + k * 0.06)
            q = QPainterPath()
            q.moveTo(x0, y0)
            q.quadTo(x0 + s_ * r * 0.5, y0 - r * 0.06 + k * r * 0.03, x0 + s_ * r * (1.05 - k * 0.05),
                     y0 + r * (k * 0.08 - 0.02))
            p.drawPath(q)
    # 腮紅（開心的時候）
    if rig.eyes == "happy" or rig.mouth == "happy":
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 120, 140, 80))
        for s_ in (-1, 1):
            p.drawEllipse(QPointF(fx + s_ * r * 0.55, hy + r * 0.42), r * 0.15, r * 0.09)


REF_NOSE_Y = 0.4          # 照參考圖畫的緬因貓：鼻頭在臉上的高度（乘上頭的半徑）


def _ref_ears(p, look, rig):
    """照參考圖的耳朵：耳尖那一段整個是黑的、尖端幾根細細的黑毛像小刷子；
    耳朵裡是橘色，奶油白的長毛從耳朵內側橫著往臉的方向伸出來"""
    hx, hy, r = rig.head
    ink = QColor("#1e1a17")
    cream = QColor(248, 242, 226, 240)
    for (x0, y0), (x1, y1), (x2, y2) in rig.ears:        # 外側的底、耳尖、內側的底
        s = 1 if x1 > hx else -1
        ear = poly([(x0, y0), (x1, y1), (x2, y2)])
        # 耳尖那一段（上面 35%）塗黑
        k = ref_pal(look)[3]
        a = (x1 + (x0 - x1) * k, y1 + (y0 - y1) * k)
        b = (x1 + (x2 - x1) * k, y1 + (y2 - y1) * k)
        p.save()
        p.setClipPath(ear, Qt.IntersectClip)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(look.pat()))
        tipz = QPainterPath()
        tipz.moveTo(x1, y1 - 3)
        tipz.lineTo(a[0], a[1])
        tipz.quadTo((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 2.5, b[0], b[1])
        tipz.closeSubpath()
        p.drawPath(tipz)
        p.restore()
        # 耳尖細細的黑毛（像小刷子，微微散開）
        p.setBrush(Qt.NoBrush)
        tuft = QColor(look.pat()) if look.pattern_color else ink      # 耳尖的小毛刷：跟條紋同色
        for dx, ln, w in ((-1.1, 3.8, 0.9), (0.0, 5.2, 1.1), (1.2, 3.6, 0.8)):
            p.setPen(_pen(tuft, w))
            q = QPainterPath()
            q.moveTo(x1 + dx * 0.5, y1 + 1.5)
            q.quadTo(x1 + dx * 1.2, y1 - ln * 0.5, x1 + dx * 2.2 + s * 0.6, y1 - ln)
            p.drawPath(q)
        # 從耳朵內側橫著伸出來的奶油白長毛（往臉的方向、微微往下）
        for k2, t in enumerate((0.55, 0.7, 0.85)):
            # 橫著穿過耳朵：從靠內側開始，往外伸出耳朵外緣一點點（參考圖那樣）
            ox_, oy_ = x1 + (x0 - x1) * t, y1 + (y0 - y1) * t     # 外緣上的點
            ix_, iy_ = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t     # 內緣上的點
            sx_, sy_ = ix_ + (ox_ - ix_) * 0.25, iy_ + (oy_ - iy_) * 0.25
            ex_, ey_ = ox_ + s * r * 0.13, oy_ + r * 0.03
            p.setPen(_pen(cream, 1.3 - k2 * 0.15))
            q = QPainterPath()
            q.moveTo(sx_, sy_)
            q.quadTo((sx_ + ex_) / 2, (sy_ + ey_) / 2 - r * 0.05, ex_, ey_)
            p.drawPath(q)


def _soft_blob(p, cx, cy, rx, ry, col):
    """中間實、邊緣柔柔的色塊（不會有硬邊）"""
    R = max(rx, ry)
    g = QRadialGradient(QPointF(0, 0), R)                  # 在縮放後的座標裡畫，中心就是 (0, 0)
    g.setColorAt(0.0, QColor(col.red(), col.green(), col.blue(), 255))
    g.setColorAt(0.72, QColor(col.red(), col.green(), col.blue(), 250))
    g.setColorAt(1.0, QColor(col.red(), col.green(), col.blue(), 0))
    p.save()
    p.translate(cx, cy)
    p.scale(rx / R, ry / R)
    p.setBrush(QBrush(g))
    p.drawEllipse(QPointF(0, 0), R, R)
    p.restore()


def _ref_muzzle(p, look, fx, hy, r):
    """照參考圖：鼻樑深一點的棕、兩旁深色的線；鼻子兩邊白白的上唇、兩團白色鼓鼓的鬍鬚墊、白下巴"""
    ny = hy + REF_NOSE_Y * r
    p.setPen(Qt.NoPen)
    m = QColor(look.main()).darker(118)
    bg = QLinearGradient(QPointF(fx, hy - r * 0.15), QPointF(fx, ny))
    bg.setColorAt(0.0, QColor(m.red(), m.green(), m.blue(), 0))
    bg.setColorAt(0.5, QColor(m.red(), m.green(), m.blue(), 200))
    bg.setColorAt(1.0, QColor(m.red(), m.green(), m.blue(), 230))
    bridge = QPainterPath()
    bridge.moveTo(fx - r * 0.09, hy - r * 0.15)
    bridge.lineTo(fx + r * 0.09, hy - r * 0.15)
    bridge.lineTo(fx + r * 0.13, ny - r * 0.04)
    bridge.lineTo(fx - r * 0.13, ny - r * 0.04)
    bridge.closeSubpath()
    p.setBrush(QBrush(bg))
    p.drawPath(bridge)
    p.setBrush(QColor(look.pat()))
    for s_ in (-1, 1):                         # 內眼角往鼻子兩旁的深色線
        p.drawPath(flame(fx + s_ * r * 0.19, hy + r * 0.12, r * 0.3, r * 0.06, 90 - s_ * 8))
    white = QColor(250, 250, 248)
    for s_ in (-1, 1):
        _soft_blob(p, fx + s_ * r * 0.14, ny - r * 0.03, r * 0.16, r * 0.15, white)    # 鼻子兩邊的上唇
        _soft_blob(p, fx + s_ * r * 0.21, ny + r * 0.16, r * 0.31, r * 0.23, white)    # 鬍鬚墊
    _soft_blob(p, fx, ny + r * 0.38, r * 0.28, r * 0.19, white)                       # 下巴
    p.setBrush(QColor(70, 60, 58, 170))       # 鬍鬚墊上的小黑點
    for s_ in (-1, 1):
        for row in range(2):
            for k in range(3 - row):
                p.drawEllipse(QPointF(fx + s_ * r * (0.12 + k * 0.07 + row * 0.03), ny + r * (0.1 + row * 0.07)),
                              r * 0.018, r * 0.018)


def _ref_nose(p, fx, ny, r):
    """照參考圖：上緣圓、下面尖的粉褐色鼻頭，有深色的邊、鼻孔和一點亮光"""
    nw = r * 0.12
    nose = QPainterPath()
    nose.moveTo(fx - nw, ny - nw * 0.5)
    nose.quadTo(fx, ny - nw * 1.0, fx + nw, ny - nw * 0.5)
    nose.quadTo(fx + nw * 0.6, ny + nw * 0.3, fx, ny + nw * 0.7)
    nose.quadTo(fx - nw * 0.6, ny + nw * 0.3, fx - nw, ny - nw * 0.5)
    nose.closeSubpath()
    p.setPen(_pen(QColor("#3a2522"), r * 0.04))
    p.setBrush(QColor("#c4826f"))
    p.drawPath(nose)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 235, 225, 150))
    p.drawEllipse(QPointF(fx - nw * 0.25, ny - nw * 0.5), nw * 0.3, nw * 0.16)
    p.setBrush(QColor("#3a2522"))
    for s_ in (-1, 1):
        p.drawEllipse(QPointF(fx + s_ * nw * 0.42, ny + nw * 0.05), nw * 0.15, nw * 0.1)


def _round_eye(p, look, rig, c, ex, ey, s, ink):
    """大大圓圓的卡通眼睛（捲毛貓那種）：細眼線、黑色瞳孔、左上一顆亮點"""
    lx, ly = rig.look
    line = QColor("#2a1f1d")
    if rig.eyes in ("open", "wide", "sad", "grumpy"):
        p.save()
        if rig.eyes == "sad":                         # 沒力氣：上眼皮垂下來
            lid = QPainterPath()
            lid.addRect(QRectF(c.x() - ex * 1.5, c.y() - ey * 0.25, ex * 3, ey * 2))
            p.setClipPath(lid, Qt.IntersectClip)
        elif rig.eyes == "grumpy":                    # 不爽：倒八字的斜眼皮
            si = 1 if c.x() < rig.head[0] else -1     # 內眼角在靠近鼻子那邊
            lid = QPainterPath()
            lid.moveTo(c.x() + si * ex * 1.3, c.y() + ey * 0.05)
            lid.lineTo(c.x() - si * ex * 1.3, c.y() - ey * 0.6)
            lid.lineTo(c.x() - si * ex * 1.3, c.y() + ey * 2)
            lid.lineTo(c.x() + si * ex * 1.3, c.y() + ey * 2)
            lid.closeSubpath()
            p.setClipPath(lid, Qt.IntersectClip)
        p.setPen(_pen(ink, 0.9))
        p.setBrush(QColor(look.eye_color))
        p.drawEllipse(c, ex, ey)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#120c0c"))
        prx, pry = (ex * 0.72, ey * 0.78) if rig.eyes == "wide" else (ex * 0.40, ey * 0.82)
        p.drawEllipse(QPointF(c.x() + lx * ex * 0.35, c.y() + ly * ey * 0.22), prx, pry)
        p.setBrush(QColor(255, 255, 255, 235))
        p.drawEllipse(QPointF(c.x() - ex * 0.28, c.y() - ey * 0.38), ex * 0.3, ex * 0.3)
        p.restore()
        if rig.eyes == "sad":
            p.setPen(_pen(line, 1.2))
            p.drawLine(QPointF(c.x() - ex * 1.05, c.y() - ey * 0.25), QPointF(c.x() + ex * 1.05, c.y() - ey * 0.25))
        elif rig.eyes == "grumpy":
            si = 1 if c.x() < rig.head[0] else -1
            p.setPen(_pen(line, 1.4))
            p.drawLine(QPointF(c.x() + si * ex * 1.1, c.y() + ey * 0.02), QPointF(c.x() - si * ex * 1.1, c.y() - ey * 0.56))
        return
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(line, 1.2))
    q = QPainterPath()
    if rig.eyes == "happy":
        q.moveTo(c.x() - ex, c.y() + ey * 0.3)
        q.quadTo(c.x(), c.y() - ey * 1.1, c.x() + ex, c.y() + ey * 0.3)
    elif rig.eyes == "closed":
        q.moveTo(c.x() - ex, c.y())
        q.quadTo(c.x(), c.y() + ey * 0.9, c.x() + ex, c.y())
    else:
        q.moveTo(c.x() - ex, c.y() + ey * 0.1)
        q.quadTo(c.x(), c.y() + ey * 0.4, c.x() + ex, c.y() + ey * 0.1)
    p.drawPath(q)


def _paint_coon_face_toon(p, look, rig):
    """卡通緬因貓的臉（跟其他貓一樣的卡通畫風）：
    杏仁形的大眼睛（內眼角低、外眼角高，粗黑眼線）、琥珀黃的眼珠、直直的瞳孔，
    白色的嘴邊和下巴、粉褐色的鼻子、白鬍鬚。沒有眉毛。"""
    hx, hy, r = rig.head
    fx = hx + r * 0.06
    ink = QColor("#1b1414")
    lx, ly = rig.look
    ex, ey = r * 0.23, r * 0.19
    eye_y = hy + r * 0.04
    R, G_, B = ruff_rgb(look)
    muzzle = QColor(R, G_, B) if toon_coon(look.b()) and not ref_coon(look.b()) else QColor(250, 250, 248)
    ref = ref_coon(look.b())
    if ref:
        _ref_muzzle(p, look, fx, hy, r)
    else:
        # 白色的嘴邊、下巴
        p.setPen(Qt.NoPen)
        p.setBrush(muzzle)
        for s_ in (-1, 1):
            p.drawEllipse(QPointF(fx + s_ * r * 0.2, hy + r * 0.48), r * 0.25, r * 0.2)
        p.drawEllipse(QPointF(fx, hy + r * 0.66), r * 0.2, r * 0.13)
        p.drawPath(poly([(fx - r * 0.1, hy + r * 0.05), (fx + r * 0.1, hy + r * 0.05), (fx + r * 0.2, hy + r * 0.42),
                         (fx - r * 0.2, hy + r * 0.42)]))
    for s in (-1, 1):
        if ref:                                       # 跟捲毛貓一樣的圓眼睛
            _round_eye(p, look, rig, QPointF(fx + s * r * 0.42, hy + r * 0.05), r * 0.215, r * 0.225, s, ink)
            continue
        c = QPointF(fx + s * r * 0.4, eye_y)
        inner = QPointF(c.x() - s * ex * 1.15, c.y() + ey * 0.4)
        outer = QPointF(c.x() + s * ex * 1.15, c.y() - ey * 0.45)
        up_c = QPointF(c.x() - s * ex * 0.05, c.y() - ey * 1.35)
        lo_c = QPointF(c.x() + s * ex * 0.12, c.y() + ey * 1.4)
        if rig.eyes in ("open", "wide", "sad"):
            eye = QPainterPath()
            eye.moveTo(inner)
            eye.quadTo(up_c, outer)
            eye.quadTo(lo_c, inner)
            eye.closeSubpath()
            base = QColor(look.eye_color)
            ig = QRadialGradient(QPointF(c.x(), c.y() + ey * 0.1), ex * 1.2)
            ig.setColorAt(0.0, base.lighter(130))
            ig.setColorAt(1.0, base.darker(125))
            p.save()
            p.setClipPath(eye, Qt.IntersectClip)
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(ig))
            p.drawPath(eye)
            if rig.eyes == "sad":                     # 沒力氣：上眼皮垂下來
                p.setBrush(QColor(look.main()))
                p.drawRect(QRectF(c.x() - ex * 2, c.y() - ey * 2, ex * 4, ey * 1.7))
            p.setBrush(QColor("#120c0c"))
            pw = 0.42 if rig.eyes == "wide" else 0.24
            p.drawEllipse(QPointF(c.x() + lx * ex * 0.3, c.y() + ly * ey * 0.15), ex * pw, ey * 0.9)
            p.setBrush(QColor(255, 255, 255, 235))
            p.drawEllipse(QPointF(c.x() - s * ex * 0.25, c.y() - ey * 0.35), ex * 0.2, ex * 0.2)
            p.restore()
            p.setBrush(Qt.NoBrush)
            p.setPen(_pen(ink, 0.9 if ref_coon(look.b()) else 1.5))
            p.drawPath(eye)
        else:
            p.setBrush(Qt.NoBrush)
            p.setPen(_pen(ink, 1.0 if ref_coon(look.b()) else 1.4))
            q = QPainterPath()
            q.moveTo(inner)
            if rig.eyes == "happy":
                q.quadTo(QPointF(c.x(), c.y() - ey * 1.3), outer)
            else:
                q.quadTo(QPointF(c.x(), c.y() + ey * 1.0), outer)
            p.drawPath(q)
    # 腮紅
    if rig.eyes == "happy" or rig.mouth == "happy":
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 120, 140, 90))
        for s_ in (-1, 1):
            p.drawEllipse(QPointF(fx + s_ * r * 0.56, hy + r * 0.36), r * 0.17, r * 0.1)
    # 鼻子（粉褐色、比一般貓大一點）+ 嘴巴
    ny = hy + r * 0.36
    nw = r * 0.11
    line = QColor("#2a1f1d")
    if ref:
        ny = hy + REF_NOSE_Y * r
        line = QColor("#3a2522")
        _ref_nose(p, fx, ny, r)
    else:
        p.setPen(_pen(QColor("#4a2e2a"), 0.9))
        p.setBrush(QColor("#c98a7e"))
        p.drawPath(poly([(fx - nw, ny - r * 0.05), (fx + nw, ny - r * 0.05), (fx, ny + nw * 0.8)]))
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(line, 1.0))
    if rig.mouth == "yawn" and rig.mouth_amt > 0.05:
        a = rig.mouth_amt
        mw, mh = r * (0.16 + 0.16 * a), r * (0.12 + 0.34 * a)
        p.setBrush(QColor("#5a1f2b"))
        p.drawEllipse(QPointF(fx, ny + r * 0.1 + mh), mw, mh)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#e5788a"))
        p.drawEllipse(QPointF(fx, ny + r * 0.1 + mh * 1.55), mw * 0.7, mh * 0.38)
    elif rig.mouth == "open":
        p.setPen(_pen(line, 0.9))
        p.setBrush(QColor("#c95668"))
        p.drawEllipse(QPointF(fx, ny + r * 0.24), r * 0.13, r * 0.14)
    else:
        if rig.tongue:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#ee8a9c"))
            p.drawEllipse(QPointF(fx + r * 0.08, ny + r * 0.24), r * 0.08, r * 0.1)
            p.setBrush(Qt.NoBrush)
            p.setPen(_pen(line, 1.0))
        if ref:                                   # 參考圖：人中往下，嘴巴在鬍鬚墊下面彎彎的
            p.setPen(_pen(line, r * 0.04))
            my = ny + r * 0.19
            p.drawLine(QPointF(fx, ny + r * 0.07), QPointF(fx, my))
            for s_ in (-1, 1):
                q = QPainterPath()
                q.moveTo(fx, my)
                q.quadTo(fx + s_ * r * 0.06, my + r * 0.07, fx + s_ * r * 0.15, my + r * 0.02)
                p.drawPath(q)
        else:
            for s_ in (-1, 1):
                q = QPainterPath()
                q.moveTo(fx, ny + r * 0.07)
                q.quadTo(fx + s_ * r * 0.02, ny + r * 0.2, fx + s_ * r * 0.15, ny + r * 0.16)
                p.drawPath(q)
    # 白鬍鬚
    p.setPen(_pen(QColor(252, 252, 250, 230), 0.8))
    for s_ in (-1, 1):
        for k, dy in enumerate((-0.04, 0.06, 0.16)):
            x0, y0 = fx + s_ * r * (0.3 if ref else 0.42), ny + r * (dy + (0.08 if ref else 0))
            p.drawLine(QPointF(x0, y0), QPointF(x0 + s_ * r * 0.75, y0 + r * (dy * 1.6 - 0.08 + k * 0.03)))


def _coon_eye(p, look, c, s, ex, ey, lx, ly, r, ink, line, cf):
    """緬因貓的杏仁眼：內眼角低、外眼角往上斜，黃綠色的眼睛，粗粗的上眼線，眼睛上方一道白眉"""
    sl, hood = cf["slant"], cf["hood"]
    inner = QPointF(c.x() - s * ex * 1.18, c.y() + ey * sl * 0.8)
    outer = QPointF(c.x() + s * ex * 1.2, c.y() - ey * sl)
    up_c = QPointF(c.x() + s * ex * (0.25 * hood - 0.05), c.y() - ey * (1.45 - 0.85 * hood))   # 眼皮壓低：上緣變平
    lo_c = QPointF(c.x() + s * ex * 0.1, c.y() + ey * 1.35)
    eye = QPainterPath()
    eye.moveTo(inner)
    eye.quadTo(up_c, outer)
    eye.quadTo(lo_c, inner)
    eye.closeSubpath()
    # 眼睛上方的白眉毛（照片裡很明顯的一道白）
    brow = QPainterPath()
    brow.moveTo(c.x() - s * ex * 1.1, c.y() - ey * 1.2)
    brow.quadTo(c.x() + s * ex * 0.1, c.y() - ey * 2.5, c.x() + s * ex * 1.35, c.y() - ey * 1.75)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(QColor(250, 250, 248, 225), r * 0.085))
    p.drawPath(brow)
    # 眼珠：中間亮黃、外圈偏綠
    g = QRadialGradient(c, ex * 1.2)
    base = QColor(look.eye_color)
    if cf.get("iris") and look.eye_color.lower() == "#c9b04a":    # 照片版：預設的眼睛顏色換成偏暗的橄欖黃綠
        base = QColor(cf["iris"])
    g.setColorAt(0.0, base.lighter(135))
    g.setColorAt(1.0, QColor.fromHslF(max(0.0, base.hslHueF() + 0.06) % 1.0, base.hslSaturationF(),
                                       base.lightnessF() * 0.8))
    p.save()
    p.setClipPath(eye, Qt.IntersectClip)
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(g))
    p.drawPath(eye)
    p.setBrush(QColor("#120c0c"))             # 瞳孔
    pc_ = QPointF(c.x() + lx * ex * 0.3, c.y() + ly * ey * 0.15)
    pw, ph = {"slit": (0.22, 0.95), "oval": (0.34, 0.85), "round": (0.46, 0.72)}[cf["pupil"]]
    p.drawEllipse(pc_, ex * pw, ey * ph if cf["pupil"] != "round" else ex * ph)
    p.setBrush(QColor(255, 255, 255, 230))
    p.drawEllipse(QPointF(c.x() - s * ex * 0.25, c.y() - ey * 0.35), ex * 0.16, ex * 0.16)
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(ink, 1.6))                  # 粗粗的上眼線
    up = QPainterPath()
    up.moveTo(inner)
    up.quadTo(up_c, outer)
    p.drawPath(up)
    p.setPen(_pen(ink, 0.8))
    lo = QPainterPath()
    lo.moveTo(inner)
    lo.quadTo(lo_c, outer)
    p.drawPath(lo)
    p.setPen(_pen(QColor(look.pat()), r * 0.05))   # 外眼角往臉頰延伸的深色線
    p.drawLine(outer, QPointF(outer.x() + s * r * 0.2, outer.y() + r * 0.06))
    if cf["tear"]:                            # 內眼角往下的深色淚痕線
        p.setPen(_pen(QColor(look.pat()), r * 0.045))
        q = QPainterPath()
        q.moveTo(inner)
        q.quadTo(inner.x() - s * r * 0.01, inner.y() + r * 0.12, inner.x() + s * r * 0.03, inner.y() + r * 0.24)
        p.drawPath(q)
    if cf["frown"]:                           # 眼睛上方往內斜的深色眉線：看起來在皺眉、很有威嚴
        p.setPen(_pen(QColor(look.pat()), r * 0.06))
        p.drawLine(QPointF(inner.x() + s * ex * 0.1, inner.y() - ey * 1.1),
                   QPointF(outer.x() - s * ex * 0.1, outer.y() - ey * 1.25))


def _paint_overlay(p, look, rig):
    if not rig.overlay:
        return
    col = look.pat() if look.pattern == "point" else look.base()
    if look.pattern == "calico":
        col = look.main()
    shape = _union(rig.overlay)
    p.setPen(_pen(outline_of(col), 1.5))
    p.setBrush(col)
    p.drawPath(shape)
    if look.pattern == "tabby":
        p.save()
        p.setClipPath(shape, Qt.IntersectClip)
        p.setPen(_pen(look.pat(), 1.6))
        for (path) in rig.overlay:
            br = path.boundingRect()
            p.drawLine(QPointF(br.left(), br.center().y()), QPointF(br.right(), br.center().y() - 2))
        p.restore()


def paint_cat(p: QPainter, look: CatLook, rig: Rig, scale: float, flip: bool):
    """把貓畫在 painter 上，(0,0) 是畫布左上角。"""
    global _OUTLINE
    _OUTLINE = None
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.scale(scale, scale)
    if flip and not rig.no_flip:
        p.translate(2 * MIRROR_X, 0)
        p.scale(-1, 1)

    # 地上的影子
    sx, srx = rig.shadow or (MIRROR_X, 0)
    if (rig.rotate is None or rig.keep_shadow) and srx > 0:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 38))
        p.drawEllipse(QPointF(sx, GROUND_Y + 1.5), srx, 3.2)

    if rig.rotate:
        px, py, deg = rig.rotate
        p.translate(px, py)
        p.rotate(deg)
        p.translate(-px, -py)

    if rig.head_clip is not None:
        p.save()
        p.setClipPath(rig.head_clip, Qt.IntersectClip)
    if getattr(rig, "rag", None) is not None and look.b().get("sprite"):
        try:
            import breed_sprite
            done = breed_sprite.paint(p, rig, GROUND_Y, (look.main_color, look.pattern_color, look.eye_color))
        except Exception:                   # noqa: BLE001  圖讀不到：用向量畫法
            done = False
        if done == "overlay":               # 側面站姿：身體用向量畫，最後再蓋上參考圖的頭
            rig.rag_overlay = True
            rig.rag_colors = (look.main_color, look.pattern_color, look.eye_color)
            done = False
            _OUTLINE = (QColor(breed_sprite.INK), breed_sprite.OUTLINE_W)
            vs = look.b().get("vector_as")  # 向量身體用比較簡單的畫法（緬因貓的向量畫法跟參考圖差太多）
            if getattr(rig, "cs_face", False):   # 穿造型衣：身體被衣服蓋住，用短毛（長毛的胸毛會從衣服下面跑出來）
                vs = "shorthair"
            if vs:                           # 向量身體畫成虎斑；固定純色的品種（狐狸）畫純色，不然尾巴、身體會有條紋
                solid = FIXED_LOOK.get(look.breed, {}).get("pattern") == "solid" and not getattr(rig, "cs_face", False)
                pat = "solid" if solid else "tabby"
                look = CatLook(name=look.name, breed=vs, pattern=pat, main_color=look.main_color,
                               pattern_color=look.pattern_color, eye_color=look.eye_color, seed=look.seed)
        if done is True:
            if rig.head_clip is not None:
                p.restore()
            p.restore()
            return
    sprite_tail = None                          # 參考圖品種（狐狸）：站起來、仰躺也用參考圖的尾巴
    if getattr(rig, "rag_overlay", False) and rig.tail and not getattr(rig, "cs_face", False):
        import breed_sprite
        if breed_sprite.BREED_CONFIG.get(rig.rag.get("breed"), {}).get("VEC_TAIL"):
            c = rig.tail[0]
            sprite_tail = (rig.rag.get("breed"), rig.rag_colors, c.pointAtPercent(0.0), c.pointAtPercent(1.0), rig.front_tail)
            ts = tail_shape(BREEDS[rig.rag.get("breed")], *rig.tail)   # 向量尾巴的形狀從身體零件裡拿掉
            for lst in (rig.far, rig.near, rig.front, rig.back_parts):
                if lst:
                    lst[:] = [s for s in lst if not (isinstance(s, QPainterPath) and s == ts)]
            rig.tail = None
            if not sprite_tail[4]:
                breed_sprite.paint_vec_tail(p, *sprite_tail[:4])
    front_tail = rig.tail if rig.front_tail else None
    if front_tail:
        rig.tail = None
    if rig.back_parts:                          # 身體後面的手臂
        ar = Rig()
        ar.head, ar.arms, ar.paws = rig.head, rig.back_arms, rig.back_paws
        _paint_group(p, look, ar, rig.back_parts, "near")
        for bn in rig.back_beans:
            _paint_beans(p, look, bn)
    if rig.back_tail and rig.tail:              # 尾巴在身體後面：自己先畫一層（只有尾巴的花紋）
        tr = Rig()
        tr.tail, tr.head = rig.tail, rig.head
        _paint_group(p, look, tr, [tail_shape(look.b(), *rig.tail)], "near")
        keep_tail, rig.tail = rig.tail, None      # 身體、腳上色的時候不要再畫一次尾巴的花紋（會溢到腳上）
    _paint_group(p, look, rig, rig.far, "far")
    _paint_group(p, look, rig, rig.near, "near")
    if rig.back_tail and rig.tail is None and 'keep_tail' in locals():
        rig.tail = keep_tail
    if rig.belly:                             # 仰躺：肚子那一塊淺色的毛
        bx, by, brx, bry = rig.belly
        if look.b().get("redpanda"):
            bc = QColor("#2a1d18")
        else:
            bc = QColor("#fbf5ea")                   # 大部分貓咪的肚子是淺色的
            if getattr(rig, "rag_overlay", False):   # 參考圖品種：肚子跟著選的毛色（換成藍色重點、奶油色…時才不會不搭）
                bc = QColor(getattr(rig, "rag_colors", ("#fbf5ea",))[0]).lighter(103)
            if look.pattern in ("solid", "tabby") and QColor(look.base()).lightness() > 90:
                bc = QColor(look.base()).lighter(135)
        g = QRadialGradient(QPointF(bx, by), max(brx, bry))
        c0, c1 = QColor(bc), QColor(bc)
        c0.setAlpha(240)
        c1.setAlpha(0)
        g.setColorAt(0.0, c0)
        g.setColorAt(0.75, c0)
        g.setColorAt(1.0, c1)
        p.save()
        p.setClipPath(_union(rig.near), Qt.IntersectClip)
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(bx, by), brx, bry)
        p.restore()
    _paint_overlay(p, look, rig)
    if getattr(rig, "rag_overlay", False):      # 布偶貓側面站姿：不畫向量的臉，改蓋參考圖的頭
        import breed_sprite
        breed_sprite.paint_overlay(p, rig, getattr(rig, "rag_colors", None))
    else:
        _paint_face(p, look, rig)
    if sprite_tail and sprite_tail[4]:          # 參考圖的尾巴蓋在前面
        import breed_sprite
        breed_sprite.paint_vec_tail(p, *sprite_tail[:4])
    if front_tail:                              # 尾巴蓋在臉前面
        rig.tail = front_tail
        tr = Rig()
        tr.tail, tr.head = front_tail, rig.head
        _paint_group(p, look, tr, [tail_shape(look.b(), *front_tail)], "near")
    if rig.keyboard:
        _paint_keyboard(p, rig)
    if rig.head_clip is not None:
        p.restore()
    _paint_group(p, look, rig, rig.front, "front")
    if rig.held:                                 # 小貓熊手上抓著的食物
        x, y = rig.held
        p.setPen(_pen(QColor("#5b3b1c"), 1.0))
        p.setBrush(QColor(rig.held_color if hasattr(rig, "held_color") else "#d9a35b"))
        p.drawEllipse(QPointF(x, y), 4.2, 3.4)
    if rig.drip:                                 # 沾過水的手：掛著一滴水
        x, y = rig.drip
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(120, 190, 235, 220))
        p.drawEllipse(QPointF(x + 1, y + 6.5), 1.6, 2.2)
    if rig.beans:
        for bn in (rig.beans if isinstance(rig.beans, list) else [rig.beans]):
            _paint_beans(p, look, bn)
    p.restore()
    _OUTLINE = None


def _paint_beans(p, look, beans):
    """手掌心朝外的粉紅色肉球"""
    x, y, ang, w = beans[:4]
    dim = len(beans) > 4 and beans[4]
    dark = lum(look.main()) < 0.3 and look.pattern not in ("bicolor", "calico")
    col = QColor("#6e4a55") if dark else QColor("#f29aab")
    if look.b().get("redpanda"):
        col = QColor("#c98a8f")
    if dim:                                          # 站起來舉手：暗一點
        col = col.darker(150) if look.b().get("redpanda") else col.darker(125)
    p.save()
    p.translate(x, y)
    p.rotate(ang)
    p.setPen(Qt.NoPen)
    p.setBrush(col)
    p.drawEllipse(QPointF(0, w * 0.18), w * 0.34, w * 0.27)
    for dx, dy in ((-0.42, -0.2), (-0.14, -0.4), (0.14, -0.4), (0.42, -0.2)):
        p.drawEllipse(QPointF(dx * w, dy * w), w * 0.12, w * 0.14)
    p.restore()


def head_anchor(rig: Rig, scale: float, flip: bool):
    """頭頂上方的位置（視窗座標），用來放對話框"""
    hx, hy, r = rig.head
    if flip and not rig.no_flip:
        hx = 2 * MIRROR_X - hx
    return QPointF(hx * scale, (hy - r * 1.5) * scale)


_REACH = {}


def face_reach(look, pose):
    """面向右時，鼻尖離畫布中心線多遠（畫布單位）。用來算兩隻貓要站多近"""
    key = (look.breed, pose)
    if key not in _REACH:
        rig = build_rig(CatLook(breed=look.breed), pose, 0.0)
        hx, hy, r = rig.head
        _REACH[key] = hx + r * 1.05 - MIRROR_X
    return _REACH[key]


def head_front(look):
    """坐著時，額頭前緣離中心線多遠（舔毛要舔的位置）"""
    key = (look.breed, "_head")
    if key not in _REACH:
        hx, hy, r = rig_sit(CatLook(breed=look.breed), 0.0).head
        _REACH[key] = hx + r * 0.55 - MIRROR_X
    return _REACH[key]


def random_look():
    names = ["小橘", "麻糬", "布丁", "芝麻", "可可", "奶茶", "黑糖", "湯圓", "豆花", "雪球", "飯糰", "毛毛"]
    breed = random.choice(list(BREEDS))
    pattern = random.choice(["solid", "tabby", "tabby", "bicolor", "calico"])
    look = CatLook(name=random.choice(names), breed=breed, pattern=pattern,
                   main_color=random.choice(COAT_COLORS)[1], eye_color=random.choice(EYE_COLORS)[1])
    if pattern == "calico":
        look.main_color = "#f0a04b"
    if breed == "siamese":
        look.pattern, look.main_color, look.pattern_color, look.eye_color = "point", "#f3e3c8", "#4a3428", "#6fb3e8"
    preset = BREEDS[breed].get("preset")
    if preset and (breed in ("ragdoll", "milkrag", "fox", "leopardcat", "redpanda") or random.random() < 0.6):
        for k, v in preset.items():
            setattr(look, k, v)
    return look
