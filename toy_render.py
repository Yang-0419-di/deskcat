"""
toy_render.py — 用程式畫貓咪玩具（不需要任何圖檔）

每個玩具有自己的「畫布單位」大小（w x h），底部 ground 那條線就是地面。
比例跟貓咪一樣：玩具 100% 大小時，1 畫布單位 = 0.9 像素（和 100% 的貓一樣大）。
玩具畫成面向右邊；翻轉時整張左右鏡射。

有些玩具（紙箱、貓窩、隧道、毯子）分成兩層：
  "all"   畫整個玩具（放在貓咪後面的那個視窗）
  "front" 只畫前面那一片（放在貓咪前面的視窗），貓咪鑽進去時才會被擋住
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen, QPixmap, QLinearGradient, QRadialGradient

from cat_render import outline_of

TOY_SCALE = 0.9        # 和貓咪一樣：100% = 0.9 像素 / 單位


# ---------------------------------------------------------------- 玩具清單
# plats：貓咪可以站上去（或躺進去）的平面 (x1, x2, y, 種類)。種類 "nest" = 躺進去、會被前面那片擋住；
#        "hole" = 貓屋的洞：貓咪鑽進去躲著，從洞口探頭、伸手（洞的形狀在 dens：{plats 的第幾個: 形狀}）
# family / style：同一種玩具的不同款式（玩具箱裡可以左右切換），family 相同的就是同一種
# rim：跳進去時要越過的邊緣高度（畫布 y）
# acts：貓咪會怎麼玩
TOYS = {
    "cat_tree": dict(tint="#b6a6de", name="貓跳台", emoji="🗼", w=140, h=180, ground=176, style="經典三層",
                     desc="三層的貓跳台：貓咪會跳上去坐著、睡覺、在柱子上磨爪，從最上層往下看；"
                          "也會鑽進貓屋躲起來，從洞口探頭，滑鼠經過還會伸手打。",
                     plats=[(12, 72, 126, "perch"), (76, 136, 81, "perch"), (6, 74, 26, "perch"),
                            (24, 60, 166, "hole")],
                     dens={3: ("arch", 42, 138, 24, 166)},
                     scratch=(102, 6, "right"),
                     acts=["perch", "perch", "scratch"], cap=4, weight=1.3),
    "cat_tree_condo": dict(tint="#d5d6da", name="貓跳台", emoji="🏰", w=150, h=262, ground=258, family="cat_tree",
                           style="貓屋豪宅",
                           desc="灰色絨毛的高高貓跳台，有兩層貓屋、四個洞：貓咪會跳上平台，也會各自鑽進"
                                "貓屋的洞裡躲著，從洞口探頭，滑鼠經過還會伸手打。",
                           plats=[(32, 92, 14, "perch"), (106, 150, 52, "perch"), (0, 40, 64, "perch"),
                                  (70, 116, 90, "perch"), (6, 44, 146, "perch"),
                                  (28, 64, 196, "hole"), (66, 102, 196, "hole"),
                                  (46, 82, 144, "hole"), (84, 112, 144, "hole")],
                           dens={5: ("arch", 46, 164, 26, 196), 6: ("arch", 84, 164, 26, 196),
                                 7: ("round", 64, 122, 11, 144), 8: ("arch", 94, 108, 26, 144)},
                           scratch=(125, 5, "right"),
                           acts=["perch", "perch", "scratch"], cap=9, weight=1.3),
    "bed": dict(tint="#ec8f8f", name="貓窩", emoji="🛏️", w=100, h=46, ground=42, front=True,
                desc="軟綿綿的甜甜圈貓窩：貓咪會跳進去踩踩，然後縮成一團睡覺。",
                plats=[(22, 78, 36, "nest")], rim=14, acts=["nest"], cap=1, weight=1.2),
    "box": dict(tint="#d9aa70", name="紙箱", emoji="📦", w=112, h=82, ground=78, front=True,
                desc="如果合適，我就坐進去！上蓋平常是打開的，貓咪跳進去後蓋子會左右蓋起來，"
                     "然後不時用頭頂開蓋子探出頭來看看。",
                plats=[(30, 82, 72, "nest")], rim=28, acts=["nest"], cap=1, weight=1.4),
    "blanket": dict(tint="#9cc8ea", name="毯子", emoji="🧣", w=130, h=20, ground=16, front=True,
                    desc="格子毛毯：貓咪會在上面踩踩（踏奶），踩完就躺下來睡。",
                    acts=["knead"], cap=2, weight=1.0),
    "cushion": dict(tint="#f6c453", name="坐墊", emoji="🛋️", w=84, h=26, ground=22,
                    desc="蓬蓬的方坐墊：貓咪會跳上去踩踩、坐著發呆或打盹。",
                    plats=[(12, 72, 11, "perch")], acts=["nest"], cap=1, weight=0.9),
    "scratcher": dict(tint="#b6a6de", name="貓抓柱", emoji="🪵", w=52, h=104, ground=100,
                      desc="麻繩貓抓柱：貓咪會站起來用前爪抓抓抓，頂上還有一顆會晃的小球。",
                      acts=["scratch"], cap=1, weight=1.0),
    "yarn": dict(tint="#ef6f86", name="毛線球", emoji="🧶", w=30, h=30, ground=27, roll=True,
                 desc="毛線球：貓咪會壓低身體、撲過去一拍，球滾走了再追上去拍。點一下也能把球踢走。",
                 acts=["bat"], cap=1, weight=1.2),
    "mouse": dict(tint="#a9aab5", name="老鼠玩具", emoji="🐭", w=40, h=22, ground=19, roll=True,
                  desc="灰色小老鼠：貓咪會埋伏、偷襲、一路追著拍。點一下也能讓牠溜走。",
                  acts=["bat"], cap=1, weight=1.1),
    "wand": dict(tint="#6b8fd6", name="逗貓棒", emoji="🪶", w=96, h=118, ground=114,
                 desc="插在底座上的逗貓棒，羽毛會一直晃：貓咪會用後腳站起來揮爪。點一下羽毛會晃得更厲害。",
                 acts=["swat"], cap=1, weight=1.2),
    "food": dict(tint="#6fa8dc", name="飯碗", emoji="🍚", w=46, h=22, ground=19,
                 desc="裝滿乾乾的飯碗：貓咪會跑來喀滋喀滋吃。",
                 acts=["eat"], cap=1, weight=0.8),
    "water": dict(tint="#f19bb0", name="水碗", emoji="💧", w=46, h=22, ground=19,
                  desc="水碗：貓咪會過來啪搭啪搭喝水，水面還會起漣漪。",
                  acts=["drink"], cap=1, weight=0.7),
    "grass": dict(tint="#d9774b", name="貓草盆栽", emoji="🌱", w=44, h=56, ground=52,
                  desc="一盆貓草：貓咪會聞一聞、咬兩口，然後開心到冒愛心或翻個跟斗。",
                  acts=["nibble"], cap=1, weight=0.8),
    "tunnel": dict(tint="#8f7ddb", name="貓隧道", emoji="🌀", w=160, h=80, ground=76, front=True,
                   desc="沙沙響的貓隧道：貓咪會從一頭衝進去、從另一頭跑出來，有時候躲在裡面不出來。",
                   acts=["tunnel"], cap=1, weight=1.0),
    "sunbeam": dict(tint="#ffce50", name="陽光", emoji="☀️", w=150, h=60, ground=56,
                    desc="窗邊灑下來的一塊陽光：貓咪會過去伸懶腰，然後躺在暖暖的地方睡午覺。",
                    acts=["bask"], cap=2, weight=0.9),
    "wheel": dict(tint="#e3c08f", name="貓跑步機", emoji="🎡", w=140, h=152, ground=148, front=True,
                  desc="木頭大輪子跑步機：貓咪會跳進去狂奔，輪子跟著轉，跑累了就坐著休息或跳出來。",
                  plats=[(40, 92, 113, "wheel")], acts=["wheel"], cap=1, weight=1.1),
    "litter": dict(tint="#8fd3c7", name="貓砂盆", emoji="🚽", w=92, h=58, ground=54, front=True,
                   desc="放了貓砂盆，貓咪想便便時就會跑進來，不會再亂大在地上。便便多了會發臭，記得用鏟屎鏟乾淨！",
                   plats=[(16, 76, 36, "nest")], rim=22, acts=["litter"], cap=1, weight=0, default_size=1.3),
}

# 飯碗、水碗搬到「🍽️ 餵食」菜單了（真的能吃飽）；舊設定裡已經放好的還是會顯示
TOY_ORDER = ["cat_tree", "shelf", "hammock", "perch", "castle", "swing", "skate", "cannon", "balloon", "robot", "plush", "costume", "bed", "box", "blanket", "cushion", "fountain", "feeder", "scratcher", "yarn",
             "mouse", "wand", "bubble", "aquarium", "grass", "tunnel", "wheel", "sunbeam", "litter", "scoop"]


def spec(kind):
    return TOYS.get(kind, TOYS["box"])


def family(kind):
    """這個玩具是哪一種（不同款式的貓跳台都是 "cat_tree"）"""
    return TOYS.get(kind, {}).get("family", kind)


def styles(fam):
    """某一種玩具的所有款式（玩具箱裡左右切換的順序）"""
    return [k for k in TOYS if family(k) == fam]


# ---------------------------------------------------------------- 貓屋的洞
def den_path(shape):
    """洞的形狀（玩具畫布座標）"""
    path = QPainterPath()
    if shape[0] == "round":
        _, cx, cy, r, _ = shape
        path.addEllipse(QPointF(cx, cy), r, r)
    else:
        _, cx, top, w, bottom = shape
        path.moveTo(cx - w / 2, bottom)
        path.lineTo(cx - w / 2, top + w / 2)
        path.arcTo(QRectF(cx - w / 2, top, w, w), 180, -180)
        path.lineTo(cx + w / 2, bottom)
        path.closeSubpath()
    return path


def den_center(shape):
    """洞的中心 (x, y)"""
    if shape[0] == "round":
        return shape[1], shape[2]
    _, cx, top, w, bottom = shape
    return cx, (top + bottom) / 2


def den_rim(shape):
    """探頭時下巴靠著的地方（洞的下緣）"""
    if shape[0] == "round":
        return shape[2] + shape[3] * 0.8
    return shape[4] - 1


# ---------------------------------------------------------------- 小工具
# ---------------------------------------------------------------- 換顏色
# 玩具箱裡可以幫玩具換顏色。做法：玩具的主色（tint）和跟它同色系的顏色（亮面、暗面、輪廓）一起換成新顏色，
# 麻繩、小草、白色亮光這些點綴色不動。灰色的玩具（貓屋豪宅、老鼠）就把灰色系染成新顏色。
TOY_COLORS = [("原色", None), ("草莓粉", "#f4a3b8"), ("蜜桃橘", "#f5b080"), ("奶油黃", "#f6d77a"),
              ("薄荷綠", "#9fd9bf"), ("天空藍", "#9cc8ea"), ("薰衣草", "#b6a6de"), ("可可棕", "#a7795a"),
              ("雲朵灰", "#c9cbd0"), ("夜空黑", "#55566a")]

_TINT = None          # 現在正在畫的玩具要換成什麼顏色（paint_toy 會設定）
_TINT_CACHE = {}


def _make_tint(base, target):
    b, t = QColor(base), QColor(target)
    bh, bs, bl, _ = b.getHslF()
    th, ts, tl, _ = t.getHslF()
    return dict(key=(base, target), gray=bs < 0.12 or bh < 0, bh=max(0.0, bh), bs=max(bs, 0.01), bl=bl,
                th=max(0.0, th), ts=ts, tl=tl)


def _map_l(l, bl, tl):
    """亮度：主色的亮度對到新顏色的亮度，比它亮的、暗的照比例跟著移"""
    if l <= bl:
        return l * tl / max(bl, 1e-3)
    return tl + (l - bl) * (1 - tl) / max(1 - bl, 1e-3)


def _tc(color):
    """把一個顏色換成目前玩具選的顏色（沒選就原樣）"""
    c = QColor(color)
    T = _TINT
    if T is None:
        return c
    key = (c.rgba(), T["key"])
    hit = _TINT_CACHE.get(key)
    if hit is not None:
        return QColor(hit)
    h, s, l, a = c.getHslF()
    out = c
    if T["gray"]:
        if (h < 0 or s < 0.15) and 0.12 < l < 0.97:          # 灰色系才染
            out = QColor.fromHslF(T["th"], min(1.0, T["ts"] * 0.85), _map_l(l, T["bl"], T["tl"]), a)
    elif h >= 0 and s >= 0.1:
        d = abs(h - T["bh"]) * 360
        if min(d, 360 - d) <= 45:                              # 跟主色同色系的才換
            nh = (h + T["th"] - T["bh"]) % 1.0
            ns = max(0.0, min(1.0, s * T["ts"] / T["bs"]))
            out = QColor.fromHslF(nh, ns, max(0.0, min(1.0, _map_l(l, T["bl"], T["tl"]))), a)
    _TINT_CACHE[key] = out.rgba()
    return QColor(out)


def _pen(color, w):
    pen = QPen(_tc(color), w)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def _fill(p, path, color, line=None, w=1.6):
    c = QColor(color)
    p.setBrush(_tc(c))
    p.setPen(_pen(line or outline_of(c), w))
    p.drawPath(path)


def _rrect(x, y, w, h, r):
    path = QPainterPath()
    path.addRoundedRect(QRectF(x, y, w, h), r, r)
    return path


def _ellipse(cx, cy, rx, ry):
    path = QPainterPath()
    path.addEllipse(QPointF(cx, cy), rx, ry)
    return path


def _poly(pts):
    path = QPainterPath()
    path.moveTo(QPointF(*pts[0]))
    for pt in pts[1:]:
        path.lineTo(QPointF(*pt))
    path.closeSubpath()
    return path


def _shadow(p, cx, gy, rx):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 0, 0, 38))
    p.drawEllipse(QPointF(cx, gy + 1.5), rx, 3.2)


def _clip_lines(p, path, color, w, lines):
    """在 path 裡面畫線條（紋路）"""
    p.save()
    p.setClipPath(path, Qt.IntersectClip)
    p.setPen(_pen(color, w))
    for a, b in lines:
        p.drawLine(QPointF(*a), QPointF(*b))
    p.restore()


CARPET = "#b6a6de"
CARPET_TOP = "#cdc1ec"
CARPET_LINE = "#4e4270"
SISAL = "#e3c591"
SISAL_ROPE = "#c6a265"
SISAL_LINE = "#7a5a32"


def _carpet_board(p, x, y, w, h):
    path = _rrect(x, y, w, h, min(4, h / 2))
    _fill(p, path, CARPET, CARPET_LINE)
    _clip_lines(p, path, CARPET_TOP, 3, [((x, y + 1.5), (x + w, y + 1.5))])
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(CARPET_LINE, 1.6))
    p.drawPath(path)


def _sisal_post(p, x, y1, w, y2, frayed=0.0):
    path = QPainterPath()
    path.addRect(QRectF(x, y1, w, y2 - y1))
    _fill(p, path, SISAL, SISAL_LINE, 1.4)
    rows = []
    yy = y1 + 3
    while yy < y2:
        rows.append(((x, yy + 1.2), (x + w, yy - 1.2)))
        yy += 3.6
    _clip_lines(p, path, SISAL_ROPE, 1.1, rows)
    if frayed > 0:        # 剛被抓過：冒出幾根毛毛的麻繩
        p.setPen(_pen(SISAL_ROPE, 0.9))
        for k in range(5):
            fy = y2 - (y2 - y1) * (0.25 + 0.11 * k)
            p.drawLine(QPointF(x, fy), QPointF(x - 2.5 * frayed, fy - 1.5 + k % 2))
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(SISAL_LINE, 1.4))
    p.drawPath(path)


def _pompom(p, x, y, sway, r=5.0, color="#ff8fab"):
    """吊在繩子上的小毛球，sway = 擺動角度（度）"""
    L = 22
    a = math.radians(sway)
    bx, by = x + L * math.sin(a), y + L * math.cos(a)
    p.setPen(_pen("#7a6a5a", 0.9))
    p.drawLine(QPointF(x, y), QPointF(bx, by))
    _fill(p, _ellipse(bx, by + r * 0.6, r, r), color)
    p.setPen(_pen(QColor(255, 255, 255, 170), 1.2))
    p.drawArc(QRectF(bx - r * 0.55, by + r * 0.6 - r * 0.55, r * 1.1, r * 1.1), 100 * 16, 70 * 16)


# ---------------------------------------------------------------- 各個玩具
def draw_cat_tree(p, st, t, layer):
    sp = TOYS["cat_tree"]
    G = sp["ground"]
    _shadow(p, 70, G, 62)
    _sisal_post(p, 96, 84, 12, 168, st.get("fray", 0))          # 往中間那層的柱子
    _sisal_post(p, 36, 30, 12, 128)                               # 往最上層的柱子
    # 底座
    _carpet_board(p, 8, 166, 124, 10)
    # 貓屋
    condo = _rrect(12, 126, 60, 40, 5)
    _fill(p, condo, CARPET, CARPET_LINE)
    _clip_lines(p, condo, CARPET_TOP, 4, [((12, 128), (72, 128))])
    _fill(p, den_path(sp["dens"][3]), "#3d3358", CARPET_LINE, 1.4)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(CARPET_LINE, 1.6))
    p.drawPath(condo)
    # 平台
    _carpet_board(p, 76, 81, 60, 8)
    _carpet_board(p, 6, 26, 68, 8)
    # 吊著的小球
    _pompom(p, 130, 89, st.get("sway", 0.0) + 6 * math.sin(t * 1.7))


def draw_bed(p, st, t, layer):
    sp = TOYS["bed"]
    G = sp["ground"]
    rim, inner, line = QColor("#ec8f8f"), QColor("#fbe6d8"), QColor("#8a3f45")
    front = QPainterPath()
    front.moveTo(3, 28)
    front.cubicTo(18, 23, 82, 23, 97, 28)
    front.cubicTo(99, 38, 94, G, 84, G)
    front.lineTo(16, G)
    front.cubicTo(6, G, 1, 38, 3, 28)
    front.closeSubpath()
    if layer == "all":
        _shadow(p, 50, G, 46)
        back = _ellipse(50, 25, 47, 17)
        _fill(p, back, rim, line)
        _fill(p, _ellipse(50, 27, 37, 9), inner, line, 1.2)
        p.setPen(_pen(QColor("#f6d2c0"), 2))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(20, 21, 60, 14), 30 * 16, 120 * 16)
    _fill(p, front, rim, line)
    # 縫線
    pen = _pen(QColor(255, 255, 255, 190), 1.1)
    pen.setDashPattern([2.2, 2.2])
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    stitch = QPainterPath()
    stitch.moveTo(9, 31.5)
    stitch.cubicTo(24, 27.5, 76, 27.5, 91, 31.5)
    p.drawPath(stitch)
    # 前面的小骨頭圖案
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 150))
    for dx in (-6, 6):
        p.drawEllipse(QPointF(50 + dx, 35.5), 2.2, 2.2)
        p.drawEllipse(QPointF(50 + dx, 38.5), 2.2, 2.2)
    p.drawRect(QRectF(44, 35.5, 12, 3))


BOX_PAD_X, BOX_PAD_Y = 14, 10      # 紙箱畫布四周留給「打開的蓋子」的空間
BOX_OPEN = 125.0                    # 蓋子完全打開的角度（0 = 蓋起來）
BOX_PEEK = 108.0                    # 貓咪探頭時蓋子打開的角度
BOX_PAW = 38.0                      # 伸手打滑鼠時蓋子微開的角度（中間剛好留一條縫讓手伸出來）
BOX_RIM_Y = BOX_PAD_Y + 26          # 箱子前緣（正面那片的上緣）的畫布 y
BOX_MOUTH_Y = BOX_PAD_Y + 18        # 箱子開口後緣（蓋子的轉軸）的畫布 y


def _box_flaps(p, ang, card, line, tape=QColor(233, 201, 149, 160)):
    """左右兩片蓋子。ang：0 = 平平蓋在箱子上，90 = 直直立起來，125 = 往外打開"""
    r = math.radians(ang)
    c, s = math.cos(r), math.sin(r)
    inner = card.darker(118)            # 蓋子內側（打開時看到的那一面）
    for hb, hf, d in (((14, 18), (8, 26), 1), ((70, 18), (76, 26), -1)):
        vb = (d * 28 * c, -28 * s)
        vf = (d * 34 * c, -28 * s)
        pts = [hb, hf, (hf[0] + vf[0], hf[1] + vf[1]), (hb[0] + vb[0], hb[1] + vb[1])]
        _fill(p, _poly(pts), card.lighter(104) if ang < 90 else inner, line, 1.4)
        if ang < 60:                    # 蓋著的時候，蓋子上的膠帶
            mid = [(hb[0] + vb[0] * 0.55, hb[1] + vb[1] * 0.55), (hf[0] + vf[0] * 0.55, hf[1] + vf[1] * 0.55)]
            if tape is not None:
                p.setPen(_pen(tape, 3.0))
                p.drawLine(QPointF(*mid[0]), QPointF(*mid[1]))


def _box_kraft_deco(p, face, G):
    """紙箱正面：封箱膠帶 + 小貓掌印"""
    _clip_lines(p, face, QColor("#e9c995"), 7, [((42, 26), (42, G))])
    p.setPen(Qt.NoPen)
    p.setBrush(_tc(QColor(110, 74, 38, 120)))
    cx, cy = 62, 52
    p.drawEllipse(QPointF(cx, cy + 2), 4, 3.3)
    for dx, dy in ((-4.2, -2.6), (-1.5, -4.6), (1.5, -4.6), (4.2, -2.6)):
        p.drawEllipse(QPointF(cx + dx, cy + dy), 1.4, 1.7)


def draw_box(p, st, t, layer):
    _draw_box(p, st, t, layer)


def _draw_box(p, st, t, layer, card="#d9aa70", dark="#a8763f", line="#6e4a26", deco=_box_kraft_deco,
              tape=QColor(233, 201, 149, 160), lip=True):
    """紙箱（各種款式共用）：形狀、蓋子的動作都一樣，顏色和正面的裝飾不同"""
    G = TOYS["box"]["ground"] - BOX_PAD_Y
    p.translate(BOX_PAD_X, BOX_PAD_Y)
    card, dark, line = QColor(card), QColor(dark), QColor(line)
    ang = st.get("lid", BOX_OPEN)
    if layer == "all":
        _shadow(p, 42, G, 38)
        # 後面那片蓋子（立著）
        _fill(p, _poly([(16, 18), (68, 18), (64, 8), (20, 8)]), card.darker(108), line, 1.4)
        # 開口（看得到箱子裡面）
        _fill(p, _poly([(14, 18), (70, 18), (76, 26), (8, 26)]), dark, line, 1.4)
        _fill(p, _poly([(14, 18), (70, 18), (70, 22), (14, 22)]), dark.darker(125), line, 0.01)
        if ang >= 90:                   # 往外打開的蓋子在貓咪後面
            _box_flaps(p, ang, card, line, tape)
    face = _poly([(8, 26), (76, 26), (76, G), (8, G)])
    _fill(p, face, card, line)
    if deco:
        deco(p, face, G)
    # 前面那片蓋子往前垂下
    if lip:
        _fill(p, _poly([(10, 26), (74, 26), (70, 34), (14, 34)]), card.lighter(106), line, 1.4)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(line, 1.6))
    p.drawPath(face)
    if ang < 90:                        # 蓋起來（或被頭頂開一點）的蓋子在貓咪前面
        _box_flaps(p, ang, card, line, tape)
    # 小小的「沙沙」：裡面的貓在動
    rustle = st.get("rustle", 0.0)
    if rustle and ang < 30:
        p.setPen(_pen(QColor(110, 74, 38, int(200 * rustle)), 1.4))
        for x0, d in ((4, -1), (80, 1)):
            for k in range(2):
                y = 14 + k * 6
                p.drawLine(QPointF(x0, y), QPointF(x0 + d * 4, y - 2))


def draw_blanket(p, st, t, layer):
    # 整條毯子都畫在貓咪前面那一層：貓咪在上面踩踩、睡覺時，看起來是窩在毯子後面
    sp = TOYS["blanket"]
    G = sp["ground"]
    if layer == "all":                      # 影子只畫在後面那層，不然前後兩層疊起來會變太深
        _shadow(p, 65, G, 60)
    body = QPainterPath()
    body.moveTo(10, G)
    body.lineTo(8, 7)
    for k in range(6):                      # 有點皺皺的上緣
        x0 = 8 + k * 19
        body.quadTo(x0 + 9.5, 2 + (k % 2) * 3, x0 + 19, 7)
    body.lineTo(122, G)
    body.closeSubpath()
    _fill(p, body, "#9cc8ea", "#3f6a8d")
    lines = [((x, 0), (x, G)) for x in range(16, 122, 12)] + [((0, 10), (130, 10))]
    _clip_lines(p, body, QColor(255, 255, 255, 150), 2.6, lines)
    _clip_lines(p, body, QColor("#e88aa0"), 1.0, [((x + 3, 0), (x + 3, G)) for x in range(18, 120, 24)])
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#3f6a8d", 1.6))
    p.drawPath(body)
    p.setPen(_pen("#7fb0d8", 1.2))           # 流蘇
    for x0, d in ((8, -1), (122, 1)):
        for k in range(4):
            y = 8 + k * 2
            p.drawLine(QPointF(x0, y), QPointF(x0 + d * 4, y + 1.2))


def draw_cushion(p, st, t, layer):
    sp = TOYS["cushion"]
    G = sp["ground"]
    _shadow(p, 42, G, 40)
    body = QPainterPath()
    body.moveTo(8, 12)
    body.cubicTo(20, 6, 64, 6, 76, 12)
    body.cubicTo(82, 15, 82, G, 74, G)
    body.lineTo(10, G)
    body.cubicTo(2, G, 2, 15, 8, 12)
    body.closeSubpath()
    _fill(p, body, "#f6c453", "#8a6420")
    p.setPen(_pen(QColor("#fbe09a"), 2.2))
    p.setBrush(Qt.NoBrush)
    hi = QPainterPath()
    hi.moveTo(14, 12.5)
    hi.cubicTo(26, 9, 58, 9, 70, 12.5)
    p.drawPath(hi)
    # 中間的釦子
    p.setPen(_pen("#8a6420", 1.0))
    p.drawLine(QPointF(36, 14), QPointF(42, 15.5))
    p.drawLine(QPointF(48, 14), QPointF(42, 15.5))
    _fill(p, _ellipse(42, 15.5, 2.4, 2), "#e0a42d", "#8a6420", 1.0)
    # 四角的流蘇
    p.setPen(_pen("#e0a42d", 1.4))
    for x, d in ((5, -1), (79, 1)):
        for k in range(3):
            p.drawLine(QPointF(x, 13 + k * 2.5), QPointF(x + d * 3.5, 14 + k * 2.8))


def draw_scratcher(p, st, t, layer):
    sp = TOYS["scratcher"]
    G = sp["ground"]
    _shadow(p, 26, G, 24)
    _sisal_post(p, 18, 20, 16, 92, st.get("fray", 0))
    _carpet_board(p, 4, 90, 44, 10)
    _carpet_board(p, 12, 15, 28, 8)
    _pompom(p, 38, 23, st.get("sway", 0.0) + 5 * math.sin(t * 1.9), r=4.5, color="#7dd3c0")


def draw_yarn(p, st, t, layer):
    sp = TOYS["yarn"]
    G = sp["ground"]
    cx, cy, r = 15, G - 10.5, 10.5
    _shadow(p, cx, G, 10)
    # 拖在地上的毛線尾巴
    p.setPen(_pen("#d24d66", 1.3))
    p.setBrush(Qt.NoBrush)
    tail = QPainterPath()
    tail.moveTo(cx - 3, G - 1)
    tail.cubicTo(cx - 10, G + 1, cx - 13, G - 3, cx - 14, G)
    p.drawPath(tail)
    p.save()
    p.translate(cx, cy)
    p.rotate(st.get("angle", 0.0))
    ball = _ellipse(0, 0, r, r)
    _fill(p, ball, "#ef6f86", "#8f2d42")
    lines = []
    for k in range(5):
        y = -r + 3.5 + k * 3.6
        lines.append(((-r, y - 5), (r, y + 5)))
    _clip_lines(p, ball, QColor("#c9455f"), 1.2, lines)
    _clip_lines(p, ball, QColor("#ffb3c1"), 1.0, [((-r + 2 + k * 4.5, -r), (-r + 2 + k * 4.5 - 6, r)) for k in range(5)])
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#8f2d42", 1.5))
    p.drawPath(ball)
    p.restore()


def draw_mouse(p, st, t, layer):
    sp = TOYS["mouse"]
    G = sp["ground"]
    _shadow(p, 22, G, 13)
    wig = math.sin(t * 6 + st.get("angle", 0) * 0.05) * 2.5
    p.setPen(_pen("#e58fa3", 1.2))
    p.setBrush(Qt.NoBrush)
    tail = QPainterPath()
    tail.moveTo(11, G - 4)
    tail.cubicTo(4, G - 2 + wig, 6, G - 12 - wig, 1.5, G - 9)
    p.drawPath(tail)
    body = QPainterPath()
    body.moveTo(10, G - 1)
    body.cubicTo(8, G - 14, 26, G - 15, 36, G - 4)
    body.quadTo(37, G - 1, 33, G - 0.5)
    body.lineTo(12, G - 0.5)
    body.closeSubpath()
    _fill(p, body, "#a9aab5", "#4b4c58")
    _fill(p, _ellipse(26, G - 11, 4.2, 4.2), "#a9aab5", "#4b4c58", 1.3)
    _fill(p, _ellipse(26, G - 11, 2.4, 2.4), "#f2a7b8", "#f2a7b8", 0.1)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#2a2a33"))
    p.drawEllipse(QPointF(31, G - 7), 1.1, 1.1)
    p.setBrush(QColor("#ef7f98"))
    p.drawEllipse(QPointF(36.3, G - 3.6), 1.3, 1.3)
    p.setPen(_pen(QColor(75, 76, 88, 150), 0.6))
    p.drawLine(QPointF(35, G - 4), QPointF(39.5, G - 6))
    p.drawLine(QPointF(35, G - 3.5), QPointF(39.5, G - 2.5))


def draw_wand(p, st, t, layer):
    sp = TOYS["wand"]
    G = sp["ground"]
    _shadow(p, 22, G, 18)
    # 桿子
    tip = QPointF(72, 14)
    p.setPen(_pen("#3f5fa8", 3.6))
    p.setBrush(Qt.NoBrush)
    rod = QPainterPath()
    rod.moveTo(20, 106)
    rod.quadTo(14, 22, tip.x(), tip.y())
    p.drawPath(rod)
    p.setPen(_pen("#7f9ee6", 1.6))
    p.drawPath(rod)
    # 底座
    _fill(p, _rrect(6, 102, 30, 12, 6), "#6b8fd6", "#2f4a85")
    p.setPen(_pen(QColor(255, 255, 255, 120), 1.6))
    p.drawLine(QPointF(11, 105), QPointF(30, 105))
    # 線 + 羽毛
    sway = st.get("sway", 0.0) + 9 * math.sin(t * 2.3) + 4 * math.sin(t * 3.7)
    a = math.radians(sway)
    L = 52
    ex, ey = tip.x() + L * math.sin(a), tip.y() + L * math.cos(a)
    p.setPen(_pen("#6a5a4a", 0.9))
    string = QPainterPath()
    string.moveTo(tip)
    string.quadTo(tip.x() + L * 0.5 * math.sin(a * 0.6), tip.y() + L * 0.5, ex, ey)
    p.drawPath(string)
    p.save()
    p.translate(ex, ey)
    p.rotate(-sway * 0.8)
    for ang, col, ln in ((-22, "#f2a65a", 17), (0, "#5cc6c0", 19), (22, "#e86a8a", 16)):
        p.save()
        p.rotate(ang)
        f = QPainterPath()
        f.moveTo(0, 0)
        f.cubicTo(-5, ln * 0.35, -4, ln * 0.8, 0, ln)
        f.cubicTo(4, ln * 0.8, 5, ln * 0.35, 0, 0)
        _fill(p, f, col, None, 1.0)
        p.setPen(_pen(QColor(255, 255, 255, 160), 0.7))
        p.drawLine(QPointF(0, 1), QPointF(0, ln - 2))
        p.restore()
    _fill(p, _ellipse(0, 0, 2.8, 2.8), "#f5d04a", "#8a6a12", 1.0)     # 小鈴鐺
    p.restore()


def _bowl(p, G, color, line):
    _shadow(p, 23, G, 20)
    body = QPainterPath()
    body.moveTo(3, 8)
    body.lineTo(43, 8)
    body.quadTo(41, 15, 37, G)
    body.lineTo(9, G)
    body.quadTo(5, 15, 3, 8)
    body.closeSubpath()
    _fill(p, body, color, line)
    p.setPen(_pen(QColor(255, 255, 255, 130), 2))
    p.drawLine(QPointF(8, 11), QPointF(14, 11))
    # 小掌印
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 150))
    cx, cy = 28, 14.5
    p.drawEllipse(QPointF(cx, cy), 2.2, 1.8)
    for dx in (-2.4, 0, 2.4):
        p.drawEllipse(QPointF(cx + dx, cy - 2.8 - (0.6 if dx == 0 else 0)), 0.9, 1.0)


def draw_food(p, st, t, layer):
    G = TOYS["food"]["ground"]
    full = st.get("level", 1.0)
    # 碗裡的乾乾
    if full > 0.05:
        pile = QPainterPath()
        top = 8 - 5 * full
        pile.moveTo(6, 8.5)
        pile.cubicTo(10, top, 36, top, 40, 8.5)
        pile.closeSubpath()
        _fill(p, pile, "#b8743a", "#6a3e18", 1.2)
        p.setPen(Qt.NoPen)
        cols = [QColor("#d08a48"), QColor("#9c5a26"), QColor("#e0a060")]
        for k in range(10):
            x = 10 + k * 2.8
            y = 8 - (4.2 * full) * math.sin(math.pi * (x - 6) / 34) + (k % 3) * 0.9
            p.setBrush(cols[k % 3])
            p.drawEllipse(QPointF(x, y), 1.6, 1.3)
    _bowl(p, G, "#6fa8dc", "#2f5d8a")


def draw_water(p, st, t, layer):
    G = TOYS["water"]["ground"]
    _bowl(p, G, "#f19bb0", "#8c3d55")
    _fill(p, _ellipse(23, 8, 18, 2.6), "#8fd0ff", "#3d7fb3", 1.0)
    rip = st.get("ripple", 0.0)
    p.setBrush(Qt.NoBrush)
    for k in range(2):
        ph = (t * 0.6 + k * 0.5) % 1.0
        rr = 3 + ph * (10 + 6 * rip)
        c = QColor(255, 255, 255, int(170 * (1 - ph)))
        p.setPen(_pen(c, 0.8))
        p.drawEllipse(QPointF(23, 8), rr, rr * 0.16)


def draw_grass(p, st, t, layer):
    sp = TOYS["grass"]
    G = sp["ground"]
    _shadow(p, 22, G, 17)
    eaten = st.get("eaten", 0.0)
    # 草
    for k in range(11):
        bx = 11 + k * 2.2
        h = (26 + 10 * math.sin(k * 2.7) ** 2) * (1 - 0.25 * eaten * (k % 3 == 1))
        sway = 3 * math.sin(t * 1.6 + k * 0.7) + st.get("sway", 0.0) * 0.15
        lean = (k - 5) * 1.3
        tip = QPointF(bx + lean + sway, 34 - h)
        blade = QPainterPath()
        blade.moveTo(bx - 1.4, 34)
        blade.quadTo(bx + lean * 0.4 - 1, 34 - h * 0.55, tip.x(), tip.y())
        blade.quadTo(bx + lean * 0.4 + 1.2, 34 - h * 0.5, bx + 1.4, 34)
        blade.closeSubpath()
        _fill(p, blade, "#7cc35a" if k % 2 else "#5aa63f", "#2f6a22", 0.9)
    # 盆子
    pot = _poly([(9, 34), (35, 34), (32, G), (12, G)])
    _fill(p, pot, "#d9774b", "#7a3a1e")
    _fill(p, _rrect(6, 30, 32, 7, 2), "#e58a5e", "#7a3a1e", 1.4)
    p.setPen(_pen(QColor(255, 255, 255, 110), 1.4))
    p.drawLine(QPointF(14, 40), QPointF(14.8, 48))


def draw_tunnel(p, st, t, layer):
    _draw_tunnel(p, st, t, layer)


def _draw_tunnel(p, st, t, layer, col="#8f7ddb", line="#3f3470", dark="#2d2545", rim="#b7a9f0", bands=None,
                 deco=None):
    """貓隧道（各種款式共用）：兩頭開口的位置一樣。bands：一段一段不同顏色；deco：最後加上的裝飾"""
    sp = TOYS["tunnel"]
    G = sp["ground"]
    if layer == "all":
        _shadow(p, 80, G, 72)
    col, line, dark = QColor(col), QColor(line), QColor(dark)
    top, bot = 6, G
    cy, ry = (top + bot) / 2, (bot - top) / 2
    body = QPainterPath()
    body.moveTo(14, top)
    body.lineTo(146, top)
    body.lineTo(146, bot)
    body.lineTo(14, bot)
    body.closeSubpath()
    _fill(p, body, col, line)
    if bands:                               # 彩色的一段一段
        n = len(bands)
        p.save()
        p.setClipPath(body, Qt.IntersectClip)
        p.setPen(Qt.NoPen)
        for k in range(n):
            x1 = 14 + (146 - 14) * k / n
            p.setBrush(_tc(QColor(bands[k])))
            p.drawRect(QRectF(x1, top, (146 - 14) / n + 0.6, bot - top))
        p.restore()
    rings = []
    shake = st.get("rustle", 0.0) * math.sin(t * 40) * 1.2
    for k in range(12):
        x = 22 + k * 11 + shake * (k % 2)
        rings.append(((x, top), (x + 4, cy)))
        rings.append(((x + 4, cy), (x, bot)))
    _clip_lines(p, body, col.darker(122), 1.4, rings)
    _clip_lines(p, body, QColor(255, 255, 255, 70), 5, [((14, top + 9), (146, top + 9))])
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(line, 1.6))
    p.drawPath(body)
    # 兩頭的開口
    for x in (14, 146):
        _fill(p, _ellipse(x, cy, 9, ry), dark, line, 1.6)
        p.setBrush(Qt.NoBrush)
        p.setPen(_pen(QColor(rim), 2.4))
        p.drawEllipse(QPointF(x, cy), 9, ry)
        p.setPen(_pen(line, 1.2))
        p.drawEllipse(QPointF(x, cy), 10.3, ry + 1.2)
    if deco:
        deco(p, st, t, layer, top, bot)


def draw_sunbeam(p, st, t, layer):
    sp = TOYS["sunbeam"]
    G = sp["ground"]
    # 斜斜照下來的光線
    g = QLinearGradient(QPointF(130, 0), QPointF(70, G))
    g.setColorAt(0, _tc(QColor(255, 236, 160, 0)))
    g.setColorAt(1, _tc(QColor(255, 222, 110, 85)))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawPath(_poly([(110, 0), (150, 0), (128, G - 8), (20, G - 8)]))
    # 地上那一塊亮亮的
    patch = _poly([(24, G - 9), (132, G - 9), (146, G), (6, G)])
    rg = QRadialGradient(QPointF(76, G - 4), 76)
    rg.setColorAt(0, _tc(QColor(255, 206, 80, 205)))
    rg.setColorAt(1, _tc(QColor(255, 206, 80, 110)))
    p.setBrush(rg)
    p.drawPath(patch)
    p.setPen(_pen(QColor(255, 255, 255, 140), 1.2))
    p.drawLine(QPointF(70, G - 9), QPointF(64, G))          # 窗框的影子
    p.drawLine(QPointF(28, G - 6), QPointF(140, G - 6))
    # 飄著的灰塵亮點
    p.setPen(Qt.NoPen)
    for k in range(7):
        ph = (t * 0.12 + k * 0.143) % 1.0
        x = 120 - ph * 70 + 8 * math.sin(t * 0.7 + k)
        y = 4 + ph * (G - 16)
        a = int(200 * math.sin(math.pi * ph))
        p.setBrush(_tc(QColor(255, 250, 220, a)))
        p.drawEllipse(QPointF(x, y), 1.3, 1.3)


LITTER_SPOTS = [(30, 0.0), (58, 0.5), (44, 1.0), (22, 1.4), (68, 1.8), (37, 2.3), (52, 2.7), (62, 3.1)]


def _litter_paw(p, front, G):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 170))
    cx, cy = 46, 47.5
    p.drawEllipse(QPointF(cx, cy + 1.6), 3.2, 2.6)
    for dx, dy in ((-3.4, -2), (-1.2, -3.6), (1.2, -3.6), (3.4, -2)):
        p.drawEllipse(QPointF(cx + dx, cy + dy), 1.1, 1.3)


def draw_litter(p, st, t, layer):
    _draw_litter(p, st, t, layer)


def _draw_litter(p, st, t, layer, tub="#8fd3c7", line="#2f6f66", deco=_litter_paw, front_path=None):
    """貓砂盆（各種款式共用）：沙、便便、臭臭都一樣，盆子的顏色和正面不同"""
    G = TOYS["litter"]["ground"]
    tub, line = QColor(tub), QColor(line)
    n = int(st.get("poops", 0))
    if layer == "all":
        _shadow(p, 46, G, 44)
        # 後面的邊 + 貓砂
        _fill(p, _rrect(6, 23, 80, 14, 5), tub.darker(108), line)
        sand = QPainterPath()
        sand.moveTo(8, 39)
        sand.cubicTo(26, 29, 66, 29, 84, 39)
        sand.lineTo(84, 42)
        sand.lineTo(8, 42)
        sand.closeSubpath()
        _fill(p, sand, "#ecdcb8", "#a88a58", 1.1)
        p.setPen(Qt.NoPen)
        p.setBrush(_tc(QColor("#d6c294")))
        for k in range(14):
            p.drawEllipse(QPointF(14 + k * 5.2, 36 - 2 * math.sin(k * 1.7) ** 2), 0.8, 0.8)
        # 埋在沙裡的便便
        if n:
            from poop import paint_poop
            for k in range(min(n, len(LITTER_SPOTS))):
                x, _ = LITTER_SPOTS[k]
                p.save()
                p.translate(x - 20 * 0.34, 37.5 - 35 * 0.34 + (k // 4) * -3)
                paint_poop(p, 0.34, t + k, blink=((t + k * 0.7) % 4) < 0.15)
                p.restore()
    # 前面那片
    front = front_path if front_path is not None else _rrect(4, 38, 84, G - 38, 6)
    _fill(p, front, tub, line)
    _clip_lines(p, front, QColor(255, 255, 255, 120), 3, [((4, 41), (88, 41))])
    if deco:
        deco(p, front, G)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(line, 1.6))
    p.drawPath(front)
    # 超過 3 坨：發臭（綠色臭臭線 + 小蒼蠅）
    if n > 3 and layer == "all":
        strength = min(1.0, (n - 3) / 3 + 0.4)
        for k in range(3):
            ph = (t * 0.45 + k / 3) % 1.0
            a = int(200 * math.sin(math.pi * ph) * strength)
            p.setPen(_pen(QColor(120, 190, 90, a), 2.0))
            x0 = 30 + k * 16
            y0 = 28 - ph * 20
            w = QPainterPath()
            w.moveTo(x0, y0)
            w.cubicTo(x0 - 4, y0 - 3, x0 + 4, y0 - 6, x0, y0 - 9)
            w.cubicTo(x0 - 4, y0 - 12, x0 + 4, y0 - 15, x0, y0 - 18)
            p.drawPath(w)
        fx = 46 + 18 * math.cos(t * 2.3)
        fy = 12 + 5 * math.sin(t * 4.1)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 190))
        wing = 1.6 + 0.8 * math.sin(t * 40)
        p.drawEllipse(QPointF(fx - 1.2, fy - 1.6), wing, 1.3)
        p.drawEllipse(QPointF(fx + 1.2, fy - 1.6), wing, 1.3)
        p.setBrush(QColor("#3a3f4a"))
        p.drawEllipse(QPointF(fx, fy), 1.6, 1.3)


PLUSH = "#d5d6da"
PLUSH_TOP = "#e7e8eb"
PLUSH_LINE = "#686b73"
PLUSH_HOLE = "#4b4d55"
ROPE = "#efe6d2"
ROPE_TWIST = "#d6c9a8"
ROPE_LINE = "#8f8064"


def _plush_board(p, x, y, w, h):
    path = _rrect(x, y, w, h, min(3.5, h / 2))
    _fill(p, path, PLUSH, PLUSH_LINE, 1.4)
    _clip_lines(p, path, PLUSH_TOP, 2.6, [((x, y + 1.3), (x + w, y + 1.3))])
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(PLUSH_LINE, 1.4))
    p.drawPath(path)


def _plush_post(p, x, y1, w, y2):
    path = QPainterPath()
    path.addRect(QRectF(x, y1, w, y2 - y1))
    _fill(p, path, PLUSH, PLUSH_LINE, 1.3)
    _clip_lines(p, path, PLUSH_TOP, 2.0, [((x + 2, y1), (x + 2, y2))])
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(PLUSH_LINE, 1.3))
    p.drawPath(path)


def _rope_post(p, x, y1, w, y2, frayed=0.0):
    path = QPainterPath()
    path.addRect(QRectF(x, y1, w, y2 - y1))
    _fill(p, path, ROPE, ROPE_LINE, 1.3)
    rows = []
    yy = y1 + 2.5
    while yy < y2:
        rows.append(((x, yy + 1.0), (x + w, yy - 1.0)))
        yy += 3.0
    _clip_lines(p, path, ROPE_TWIST, 0.9, rows)
    if frayed > 0:
        p.setPen(_pen(ROPE_TWIST, 0.9))
        for k in range(5):
            fy = y2 - (y2 - y1) * (0.2 + 0.12 * k)
            p.drawLine(QPointF(x + w, fy), QPointF(x + w + 2.5 * frayed, fy - 1.5 + k % 2))
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(ROPE_LINE, 1.3))
    p.drawPath(path)


def _plush_condo(p, x, y, w, h, holes):
    body = _rrect(x, y, w, h, 3)
    _fill(p, body, PLUSH, PLUSH_LINE, 1.5)
    _clip_lines(p, body, PLUSH_TOP, 3.0, [((x, y + 2), (x + w, y + 2))])
    for shape in holes:
        hole = den_path(shape)
        _fill(p, hole, PLUSH_HOLE, PLUSH_LINE, 1.3)
        _clip_lines(p, hole, QColor(0, 0, 0, 60), 4, [((x, shape[4] - 2), (x + w, shape[4] - 2))])
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(PLUSH_LINE, 1.5))
    p.drawPath(body)


def draw_cat_tree_condo(p, st, t, layer):
    """灰色絨毛的高貓跳台：兩層貓屋（下層兩個拱門、上層一個圓窗一個拱門）、梯子、吊球"""
    sp = TOYS["cat_tree_condo"]
    G = sp["ground"]
    d = sp["dens"]
    _shadow(p, 75, G, 66)
    fray = st.get("fray", 0)
    # 柱子（在平台後面）
    _plush_post(p, 14, 70, 10, 247)
    _rope_post(p, 120, 56, 10, 247, fray)
    _plush_post(p, 58, 20, 8, 91)
    # 底座
    _plush_board(p, 8, 246, 134, 12)
    # 下層貓屋 + 第一層
    _plush_board(p, 2, 198, 118, 8)
    _plush_condo(p, 26, 154, 78, 44, [d[5], d[6]])
    # 梯子（從底座斜斜接到第一層）
    ramp = _poly([(5, 206), (27, 206), (37, 246), (13, 246)])
    _fill(p, ramp, PLUSH, PLUSH_LINE, 1.3)
    p.setPen(_pen(PLUSH_LINE, 1.1))
    for k in range(1, 5):
        u = k / 5
        p.drawLine(QPointF(5 + 8 * u + 1.5, 206 + 40 * u), QPointF(27 + 10 * u - 1.5, 206 + 40 * u))
    # 第二層 + 上層貓屋
    _plush_board(p, 4, 146, 130, 8)
    _plush_condo(p, 46, 98, 68, 48, [d[7], d[8]])
    _plush_board(p, 42, 90, 76, 8)
    # 上面的三個平台
    _plush_board(p, 0, 64, 40, 7)
    _plush_board(p, 104, 52, 46, 6)
    _plush_board(p, 30, 14, 64, 7)
    # 吊著的小毛球
    _pompom(p, 36, 21, st.get("sway", 0.0) + 6 * math.sin(t * 1.6), r=4.5, color="#e8e8ec")


WHEEL_C = (66, 64)        # 輪子正面那圈的圓心
WHEEL_R, WHEEL_IN = 58, 50
WHEEL_BACK = (9, -4)      # 後面那圈往右上錯開一點，看起來有深度
WOOD = "#e3c08f"
WOOD_DARK = "#c99d62"
WOOD_LINE = "#7a5530"
TRACK = "#6f7b8c"


def _ring(cx, cy, r1, r2):
    path = QPainterPath()
    path.addEllipse(QPointF(cx, cy), r1, r1)
    inner = QPainterPath()
    inner.addEllipse(QPointF(cx, cy), r2, r2)
    return path.subtracted(inner)


def draw_wheel(p, st, t, layer):
    _draw_wheel(p, st, t, layer)


def _wood_base(p, G, wood, dark, line):
    base = QPainterPath()
    base.moveTo(22, G)
    base.lineTo(34, 116)
    base.quadTo(66, 128, 98, 116)
    base.lineTo(112, G)
    base.closeSubpath()
    _fill(p, base, wood, line, 1.6)
    _fill(p, _poly([(98, 116), (112, G), (122, G - 4), (108, 113)]), dark, line, 1.4)
    _clip_lines(p, base, QColor(dark), 1.0, [((40 + k * 12, 118), (38 + k * 12, G)) for k in range(6)])
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(line, 1.6))
    p.drawPath(base)


def _draw_wheel(p, st, t, layer, wood=None, dark=None, line=None, track=None, seams=12, base=_wood_base,
                spokes=0, deco=None):
    """貓跑步機（各種款式共用）：輪子的位置大小一樣，顏色、底座、輻條不同。spin = 輪子轉了幾度"""
    WOOD_, WOOD_DARK_, WOOD_LINE_, TRACK_ = wood or WOOD, dark or WOOD_DARK, line or WOOD_LINE, track or TRACK
    G = TOYS["wheel"]["ground"]
    cx, cy = WHEEL_C
    bx, by = cx + WHEEL_BACK[0], cy + WHEEL_BACK[1]
    spin = st.get("spin", 0.0)
    if layer == "all":
        _shadow(p, 70, G, 60)
        # 後面那圈木頭
        _fill(p, _ring(bx, by, WHEEL_R, WHEEL_IN), WOOD_DARK_, WOOD_LINE_, 1.4)
        # 輪子內側的地毯跑道（看得到的那一彎）
        front_in = QPainterPath()
        front_in.addEllipse(QPointF(cx, cy), WHEEL_IN, WHEEL_IN)
        back_in = QPainterPath()
        back_in.addEllipse(QPointF(bx, by), WHEEL_IN, WHEEL_IN)
        track = front_in.subtracted(back_in)
        _fill(p, track, TRACK_, "#3e4653", 1.0)
        lines = []
        for k in range(24):                     # 地毯上的條紋，跟著輪子轉
            a = math.radians(spin + k * 15)
            lines.append(((cx + 40 * math.cos(a), cy + 40 * math.sin(a)),
                          (cx + 62 * math.cos(a), cy + 62 * math.sin(a))))
        _clip_lines(p, track, QColor(255, 255, 255, 45), 2.2, lines)
    # ---- 前面（貓咪前面那一層）
    ring = _ring(cx, cy, WHEEL_R, WHEEL_IN)
    _fill(p, ring, WOOD_, WOOD_LINE_, 1.6)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#f2dcb6", 1.6))                # 內緣的亮線
    p.drawEllipse(QPointF(cx, cy), WHEEL_IN + 2, WHEEL_IN + 2)
    p.setPen(_pen(WOOD_DARK_, 1.2))                # 木頭拼接的縫，跟著輪子轉
    for k in range(seams):
        a = math.radians(spin + k * 360 / max(1, seams))
        p.drawLine(QPointF(cx + (WHEEL_IN + 1) * math.cos(a), cy + (WHEEL_IN + 1) * math.sin(a)),
                   QPointF(cx + (WHEEL_R - 1) * math.cos(a), cy + (WHEEL_R - 1) * math.sin(a)))
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(WOOD_LINE_, 1.6))
    p.drawPath(ring)
    if spokes:                                    # 輪子內緣的小齒（跟著轉）
        p.setPen(_pen(WOOD_LINE_, 1.2))
        for k in range(spokes):
            a = math.radians(spin + k * 360 / spokes)
            p.drawLine(QPointF(cx + (WHEEL_IN - 1) * math.cos(a), cy + (WHEEL_IN - 1) * math.sin(a)),
                       QPointF(cx + (WHEEL_IN - 6) * math.cos(a), cy + (WHEEL_IN - 6) * math.sin(a)))
    # 底座
    if base:
        base(p, G, WOOD_, WOOD_DARK_, WOOD_LINE_)
    if deco:
        deco(p, st, t, layer)


DRAW = {
    "wheel": draw_wheel,
    "cat_tree_condo": draw_cat_tree_condo,
    "litter": draw_litter,
    "cat_tree": draw_cat_tree, "bed": draw_bed, "box": draw_box, "blanket": draw_blanket,
    "cushion": draw_cushion, "scratcher": draw_scratcher, "yarn": draw_yarn, "mouse": draw_mouse,
    "wand": draw_wand, "food": draw_food, "water": draw_water, "grass": draw_grass,
    "tunnel": draw_tunnel, "sunbeam": draw_sunbeam,
}


def paint_toy(p: QPainter, kind, scale, flip, st=None, t=0.0, layer="all", color=None):
    """把玩具畫在 painter 上，(0,0) 是玩具畫布左上角。color：換成這個顏色（None = 原色）"""
    global _TINT
    sp = spec(kind)
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.scale(scale, scale)
    if flip:
        p.translate(sp["w"], 0)
        p.scale(-1, 1)
    old = _TINT
    _TINT = _make_tint(sp["tint"], color) if color and sp.get("tint") else None
    try:
        DRAW.get(kind, draw_box)(p, st or {}, t, layer)
    finally:
        _TINT = old
    p.restore()


def toy_pixmap(kind, size=64, t=0.0, color=None):
    """清單用的小圖示"""
    sp = spec(kind)
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    sc = min((size - 6) / sp["w"], (size - 6) / sp["h"], size / 48)   # 小東西不要放太大
    p.translate((size - sp["w"] * sc) / 2, (size - sp["h"] * sc) / 2)
    paint_toy(p, kind, sc, False, {}, t, color=color)
    p.end()
    return pm


# 其他款式（每種玩具 3 款）和懸空小平台：放在最後，才用得到上面所有的畫圖小工具
import toy_styles  # noqa: E402,F401
