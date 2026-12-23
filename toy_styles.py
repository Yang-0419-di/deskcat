"""
toy_styles.py — 玩具的其他款式（每種玩具 3 款）＋ 懸空小平台

每個款式就是 TOYS 裡多一筆，family 跟原本的玩具一樣，貓咪的玩法完全相同；
形狀上貓咪會用到的地方（站的平台、窩的開口、抓的柱子、隧道的兩頭…）位置都跟原本那款一樣，
所以只是長得不一樣。toy_render.py 最後會 import 這個檔案，把款式加進 TOYS 和 DRAW。
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainterPath, QColor, QLinearGradient, QRadialGradient, QTransform

from toy_render import (TOYS, DRAW, _pen, _fill, _rrect, _ellipse, _poly, _shadow, _clip_lines, _pompom, _tc,
                        _sisal_post, _carpet_board, _draw_box, _draw_litter, _draw_tunnel, _draw_wheel, _ring,
                        BOX_PAD_X, BOX_PAD_Y, WHEEL_C, WHEEL_R, WHEEL_IN)


def _style(base, key, style, tint, draw, emoji=None, desc=None, **extra):
    """新增一個款式：從原本那款複製尺寸、平台、玩法，再換掉長相"""
    sp = dict(TOYS[base])
    sp.update(family=TOYS[base].get("family", base), style=style, tint=tint, **extra)
    if emoji:
        sp["emoji"] = emoji
    if desc:
        sp["desc"] = desc
    TOYS[key] = sp
    DRAW[key] = draw


def _set_style(kind, style):
    TOYS[kind]["style"] = style


def _heart(cx, cy, r):
    path = QPainterPath()
    path.moveTo(cx, cy + r * 0.9)
    path.cubicTo(cx - r * 1.6, cy - r * 0.1, cx - r * 0.7, cy - r * 1.2, cx, cy - r * 0.35)
    path.cubicTo(cx + r * 0.7, cy - r * 1.2, cx + r * 1.6, cy - r * 0.1, cx, cy + r * 0.9)
    path.closeSubpath()
    return path


def _star(cx, cy, r, n=5, inner=0.45, rot=-90):
    pts = []
    for k in range(n * 2):
        rr = r if k % 2 == 0 else r * inner
        a = math.radians(rot + k * 180 / n)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return _poly(pts)


def _dots(p, color, pts, r):
    p.setPen(Qt.NoPen)
    p.setBrush(_tc(QColor(color)))
    for x, y in pts:
        p.drawEllipse(QPointF(x, y), r, r)


# ======================================================================== 原本那款的名字
for _k, _n in (("cat_tree", "經典三層"), ("bed", "甜甜圈窩"), ("box", "牛皮紙箱"), ("blanket", "格子毛毯"),
               ("cushion", "方坐墊"), ("scratcher", "麻繩柱"), ("yarn", "毛線球"), ("mouse", "灰老鼠"),
               ("wand", "羽毛棒"), ("grass", "貓草盆"), ("tunnel", "紫色隧道"), ("wheel", "原木跑輪"),
               ("sunbeam", "午後陽光"), ("litter", "薄荷砂盆")):
    _set_style(_k, _n)


# ======================================================================== 貓跳台：森林樹屋
def draw_cat_tree_forest(p, st, t, layer):
    sp = TOYS["cat_tree_forest"]
    G = sp["ground"]
    bark, bark_dk, line = "#9a6a42", "#7a4f2e", "#4f3018"
    leaf, leaf_dk, leaf_line = "#7cc35a", "#5aa63f", "#2f6a22"
    _shadow(p, 70, G, 58)
    # 樹冠（在平台後面）
    for cx, cy, r in ((40, 24, 20), (68, 12, 22), (98, 22, 20), (24, 40, 13), (116, 40, 14), (68, 34, 18)):
        _fill(p, _ellipse(cx, cy, r, r * 0.85), leaf if (cx + cy) % 2 else leaf_dk, leaf_line, 1.2)
    # 樹幹 + 樹根
    trunk = QPainterPath()
    trunk.moveTo(50, 30)
    trunk.lineTo(86, 30)
    trunk.lineTo(88, 176)
    trunk.quadTo(100, 184, 108, G - 4)
    trunk.lineTo(28, G - 4)
    trunk.quadTo(36, 184, 48, 176)
    trunk.closeSubpath()
    _fill(p, trunk, bark, line, 1.6)
    _clip_lines(p, trunk, QColor(bark_dk), 1.2, [((54 + k * 7, 30), (52 + k * 7 + (k % 2) * 3, 176)) for k in range(5)])
    # 下半截纏麻繩（貓咪磨爪的地方）
    rope = QPainterPath()
    rope.addRect(QRectF(50, 128, 38, 48))
    _fill(p, rope, "#e3c591", "#7a5a32", 1.3)
    rows = [((50, 130 + k * 3.4 + 1), (88, 130 + k * 3.4 - 1)) for k in range(14)]
    _clip_lines(p, rope, QColor("#c6a265"), 1.0, rows)
    fray = st.get("fray", 0.0)
    if fray:
        p.setPen(_pen("#c6a265", 0.9))
        for k in range(5):
            fy = 170 - k * 8
            p.drawLine(QPointF(88, fy), QPointF(88 + 2.5 * fray, fy - 1.5))
    # 樹洞（貓咪可以躲進去）
    from toy_render import den_path
    _fill(p, den_path(sp["dens"][3]), "#3a2414", line, 1.6)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#c0915f", 2.0))
    p.drawEllipse(QPointF(68, 58), 13.5, 13.5)
    # 底座
    _fill(p, _rrect(20, G - 8, 100, 8, 4), "#b98a5a", line, 1.4)
    # 三個圓木平台（樹枝撐著）
    p.setPen(_pen(line, 1.3))
    for (x1, x2, y), (bx, by) in (((8, 50, 128), (50, 146)), ((86, 134, 88), (88, 104)), ((34, 102, 26), (68, 30))):
        if bx != 68:
            br = _poly([(bx, by), (bx, by - 6), ((x1 + x2) / 2, y + 6), ((x1 + x2) / 2 + (4 if bx > 70 else -4), y + 6)])
            _fill(p, br, bark, line, 1.2)
        disc = _rrect(x1, y, x2 - x1, 7, 3.5)
        _fill(p, disc, "#d7a86e", line, 1.4)
        _clip_lines(p, disc, QColor("#f0c890"), 2, [((x1, y + 1.4), (x2, y + 1.4))])
        p.setBrush(Qt.NoBrush)
        p.setPen(_pen(line, 1.4))
        p.drawPath(disc)
    # 掛在枝頭的小松果
    _pompom(p, 118, 94, st.get("sway", 0.0) + 6 * math.sin(t * 1.5), r=4.2, color="#b07a46")


_style("cat_tree", "cat_tree_forest", "森林樹屋", "#9a6a42", draw_cat_tree_forest, emoji="🌳",
       desc="一棵大樹做的貓跳台：三片圓木平台、樹幹纏著麻繩可以磨爪，還有一個樹洞可以躲進去探頭、伸手打滑鼠。",
       w=140, h=196, ground=192,
       plats=[(8, 50, 128, "perch"), (86, 134, 88, "perch"), (34, 102, 26, "perch"), (52, 84, 74, "hole")],
       dens={3: ("round", 68, 58, 12, 74)}, scratch=(69, 19, None), cap=4)


# ======================================================================== 貓窩
def _bed_front_path(G):
    front = QPainterPath()
    front.moveTo(3, 28)
    front.cubicTo(18, 23, 82, 23, 97, 28)
    front.cubicTo(99, 38, 94, G, 84, G)
    front.lineTo(16, G)
    front.cubicTo(6, G, 1, 38, 3, 28)
    front.closeSubpath()
    return front


def draw_bed_basket(p, st, t, layer):
    G = TOYS["bed"]["ground"]
    rim, line = "#d9b27c", "#7a5530"
    front = _bed_front_path(G)
    if layer == "all":
        _shadow(p, 50, G, 46)
        _fill(p, _ellipse(50, 25, 47, 17), rim, line)
        _fill(p, _ellipse(50, 27, 37, 9), "#cfe3f2", "#5a7d9a", 1.2)        # 裡面的小墊子
        _dots(p, "#ffffff", [(30 + k * 10, 27 + (k % 2)) for k in range(5)], 1.1)
    _fill(p, front, rim, line)
    # 編織紋路
    lines = []
    for k in range(12):
        x = 6 + k * 8
        lines.append(((x, 24), (x + 6, G)))
        lines.append(((x + 6, 24), (x, G)))
    _clip_lines(p, front, QColor("#b98d55"), 1.1, lines)
    _clip_lines(p, front, QColor("#f0d3a2"), 2.2, [((0, 27), (100, 27)), ((0, 35), (100, 35))])
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(line, 1.6))
    p.drawPath(front)
    # 籃子把手兩邊的小蝴蝶結
    for x in (12, 88):
        _fill(p, _poly([(x, 31), (x - 4, 28), (x - 4, 34)]), "#f4a3b8", "#a8475f", 0.9)
        _fill(p, _poly([(x, 31), (x + 4, 28), (x + 4, 34)]), "#f4a3b8", "#a8475f", 0.9)


def draw_bed_cloud(p, st, t, layer):
    G = TOYS["bed"]["ground"]
    col, line = "#dfe8f7", "#7d8bab"
    bumps = [(10, 31, 9), (26, 27, 10), (44, 26, 10), (62, 26, 10), (78, 27, 10), (91, 31, 9)]
    front = QPainterPath()
    front.addRoundedRect(QRectF(3, 30, 94, G - 30), 10, 10)
    for cx, cy, r in bumps:
        front = front.united(_ellipse(cx, cy, r, r * 0.8))
    if layer == "all":
        _shadow(p, 50, G, 46)
        back = QPainterPath()
        for cx, cy, r in ((14, 22, 10), (32, 16, 12), (52, 14, 12), (70, 16, 12), (86, 22, 10)):
            back = back.united(_ellipse(cx, cy, r, r * 0.9))
        back = back.united(_ellipse(50, 24, 46, 10))
        _fill(p, back, "#cbd7ee", line, 1.4)
        _fill(p, _ellipse(50, 27, 37, 8), "#eef3fb", line, 1.0)
    _fill(p, front, col, line)
    _clip_lines(p, front, QColor(255, 255, 255, 170), 2.4, [((6, 30), (94, 30))])
    # 小小的臉
    p.setPen(_pen("#5d6886", 1.1))
    p.setBrush(Qt.NoBrush)
    for x in (44, 56):
        p.drawArc(QRectF(x - 2.2, 34, 4.4, 3), 0, -180 * 16)
    _dots(p, "#f4a3b8", [(39, 38.5), (61, 38.5)], 1.6)


_style("bed", "bed_basket", "藤編籃", "#d9b27c", draw_bed_basket, emoji="🧺",
       desc="藤編的小籃子，裡面鋪著軟墊：貓咪會跳進去踩踩，然後縮成一團睡覺。")
_style("bed", "bed_cloud", "雲朵窩", "#dfe8f7", draw_bed_cloud, emoji="☁️",
       desc="軟綿綿的雲朵貓窩：貓咪會跳進去踩踩，然後縮成一團睡覺。")


# ======================================================================== 紙箱
def _gift_deco(p, face, G):
    gold = "#f6d77a"
    _clip_lines(p, face, QColor(gold), 7, [((42, 26), (42, G))])
    _clip_lines(p, face, QColor("#fff2c0"), 1.4, [((40, 26), (40, G))])
    # 正面的蝴蝶結
    for d in (-1, 1):
        _fill(p, _poly([(42, 44), (42 + d * 13, 37), (42 + d * 13, 51)]), gold, "#a07a20", 1.1)
    _fill(p, _ellipse(42, 44, 3.4, 3.4), "#f9e49e", "#a07a20", 1.0)
    _fill(p, _poly([(40, 46), (35, 58), (39, 57)]), gold, "#a07a20", 0.9)
    _fill(p, _poly([(44, 46), (49, 58), (45, 57)]), gold, "#a07a20", 0.9)
    _dots(p, "#ffffff", [(18, 38), (64, 60), (22, 62), (66, 36)], 1.6)


def draw_box_gift(p, st, t, layer):
    _draw_box(p, st, t, layer, card="#e86a7e", dark="#b2445a", line="#7a2335", deco=_gift_deco,
              tape=QColor(246, 215, 122, 220))


def _stripe_deco(p, face, G):
    _clip_lines(p, face, QColor(255, 255, 255, 220), 5, [((8, 40 + k * 11), (76, 40 + k * 11)) for k in range(4)])
    # 小魚貼紙
    fish = QPainterPath()
    fish.moveTo(26, 52)
    fish.quadTo(36, 44, 46, 52)
    fish.quadTo(36, 60, 26, 52)
    fish.closeSubpath()
    fish.addPolygon(_poly([(46, 52), (53, 47), (53, 57)]).toFillPolygon())
    _fill(p, fish, "#f5b080", "#a0532a", 1.1)
    _dots(p, "#3a2a2a", [(31, 51)], 1.1)


def draw_box_stripe(p, st, t, layer):
    _draw_box(p, st, t, layer, card="#8fbfe6", dark="#5f8fb8", line="#2f5d8a", deco=_stripe_deco, tape=None)


_style("box", "box_gift", "禮物盒", "#e86a7e", draw_box_gift, emoji="🎁",
       desc="綁著蝴蝶結的禮物盒：上蓋平常是打開的，貓咪跳進去後蓋子會左右蓋起來，不時探頭出來看看，"
            "滑鼠靠近時還會從縫裡伸手打。")
_style("box", "box_stripe", "藍白條紋箱", "#8fbfe6", draw_box_stripe, emoji="📦",
       desc="藍白條紋、貼著小魚貼紙的箱子：貓咪跳進去後蓋子會蓋起來，不時探頭，滑鼠靠近時從縫裡伸手打。")


# ======================================================================== 毯子
def _blanket_body(G):
    body = QPainterPath()
    body.moveTo(10, G)
    body.lineTo(8, 7)
    for k in range(6):
        x0 = 8 + k * 19
        body.quadTo(x0 + 9.5, 2 + (k % 2) * 3, x0 + 19, 7)
    body.lineTo(122, G)
    body.closeSubpath()
    return body


def draw_blanket_heart(p, st, t, layer):
    G = TOYS["blanket"]["ground"]
    if layer == "all":
        _shadow(p, 65, G, 60)
    body = _blanket_body(G)
    _fill(p, body, "#f4a3b8", "#a8475f")
    p.save()
    p.setClipPath(body, Qt.IntersectClip)
    for k in range(8):
        x = 16 + k * 14.5
        y = 9 if k % 2 else 12.5
        _fill(p, _heart(x, y, 2.6), "#ffffff", "#ffffff", 0.1)
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#a8475f", 1.6))
    p.drawPath(body)
    p.setPen(_pen("#f7c4d1", 1.2))
    for x0, d in ((8, -1), (122, 1)):
        for k in range(4):
            y = 8 + k * 2
            p.drawLine(QPointF(x0, y), QPointF(x0 + d * 4, y + 1.2))


def draw_blanket_knit(p, st, t, layer):
    G = TOYS["blanket"]["ground"]
    if layer == "all":
        _shadow(p, 65, G, 60)
    body = _blanket_body(G)
    _fill(p, body, "#efe1c6", "#8a7350")
    lines = []
    for x in range(10, 122, 8):                      # 麻花針織的 V 形紋
        for y in (6, 11):
            lines.append(((x, y), (x + 4, y + 4)))
            lines.append(((x + 4, y + 4), (x + 8, y)))
    _clip_lines(p, body, QColor("#d6c19a"), 1.2, lines)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#8a7350", 1.6))
    p.drawPath(body)
    for x in (6, 124):                               # 兩角的小毛球
        _fill(p, _ellipse(x, 6, 3.4, 3.4), "#f4a3b8", "#a8475f", 1.0)


_style("blanket", "blanket_heart", "愛心毯", "#f4a3b8", draw_blanket_heart, emoji="💗",
       desc="粉紅色的愛心小毯子：貓咪會在上面踩踩（踏奶），踩完就躺下來睡。")
_style("blanket", "blanket_knit", "針織毯", "#efe1c6", draw_blanket_knit, emoji="🧶",
       desc="奶油色的麻花針織毯：貓咪會在上面踩踩（踏奶），踩完就躺下來睡。")


# ======================================================================== 坐墊
def draw_cushion_round(p, st, t, layer):
    G = TOYS["cushion"]["ground"]
    _shadow(p, 42, G, 40)
    body = _rrect(4, 9, 76, G - 9, (G - 9) / 2)
    _fill(p, body, "#9fd9bf", "#3f7a5f")
    _clip_lines(p, body, QColor("#c8eedc"), 2.4, [((10, 11.5), (74, 11.5))])
    p.setPen(_pen("#3f7a5f", 1.0))                  # 一顆一顆的釦子
    for x in (22, 42, 62):
        _fill(p, _ellipse(x, 15.5, 1.9, 1.5), "#78bb9c", "#3f7a5f", 0.9)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#3f7a5f", 1.6))
    p.drawPath(body)


def draw_cushion_melon(p, st, t, layer):
    G = TOYS["cushion"]["ground"]
    _shadow(p, 42, G, 40)
    body = QPainterPath()
    body.moveTo(8, 12)
    body.cubicTo(20, 6, 64, 6, 76, 12)
    body.cubicTo(82, 15, 82, G, 74, G)
    body.lineTo(10, G)
    body.cubicTo(2, G, 2, 15, 8, 12)
    body.closeSubpath()
    _fill(p, body, "#ef6f86", "#8f2d42")
    p.save()
    p.setClipPath(body, Qt.IntersectClip)
    p.setPen(Qt.NoPen)
    p.setBrush(_tc(QColor("#f4f1d8")))
    p.drawRect(QRectF(0, G - 6, 90, 3))
    p.setBrush(_tc(QColor("#6fbf5a")))
    p.drawRect(QRectF(0, G - 3, 90, 4))
    p.restore()
    _dots(p, "#3a2a2a", [(18 + k * 8, 13.5 + (k % 2) * 1.6) for k in range(7)], 0.9)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#8f2d42", 1.6))
    p.drawPath(body)


_style("cushion", "cushion_round", "圓餅墊", "#9fd9bf", draw_cushion_round, emoji="🟢",
       desc="圓圓胖胖的薄荷色坐墊：貓咪會跳上去踩踩、坐著發呆或打盹。")
_style("cushion", "cushion_melon", "西瓜墊", "#ef6f86", draw_cushion_melon, emoji="🍉",
       desc="像一片西瓜的坐墊：貓咪會跳上去踩踩、坐著發呆或打盹。")


# ======================================================================== 貓抓柱
def draw_scratcher_cactus(p, st, t, layer):
    G = TOYS["scratcher"]["ground"]
    green, gline = "#78c08a", "#2f6a3e"
    _shadow(p, 26, G, 22)
    fray = st.get("fray", 0.0)
    # 兩隻手臂
    for pts in (((18, 62), (8, 62), (8, 40), (14, 40), (14, 56), (18, 56)),
                ((34, 50), (44, 50), (44, 30), (38, 30), (38, 44), (34, 44))):
        arm = _poly(pts)
        _fill(p, arm, green, gline, 1.3)
    for cx, cy in ((11, 40), (41, 30)):
        _fill(p, _ellipse(cx, cy, 3, 2), green, gline, 1.2)
    # 主幹（綠色麻繩，可以抓）
    post = _rrect(18, 18, 16, 74, 8)
    _fill(p, post, green, gline, 1.4)
    _clip_lines(p, post, QColor("#5ea872"), 1.0, [((18, 22 + k * 3.4 + 1), (34, 22 + k * 3.4 - 1)) for k in range(21)])
    if fray:
        p.setPen(_pen("#5ea872", 0.9))
        for k in range(5):
            fy = 88 - k * 12
            p.drawLine(QPointF(18, fy), QPointF(18 - 2.5 * fray, fy - 1.5))
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(gline, 1.4))
    p.drawPath(post)
    # 頭上的小花（會晃）
    sway = st.get("sway", 0.0) * 0.15 + 2 * math.sin(t * 1.7)
    p.save()
    p.translate(26, 18)
    p.rotate(sway)
    for k in range(5):
        a = math.radians(k * 72 - 90)
        _fill(p, _ellipse(3.6 * math.cos(a), -4 + 3.6 * math.sin(a), 2.6, 2.6), "#f4a3b8", "#a8475f", 0.9)
    _fill(p, _ellipse(0, -4, 2, 2), "#f6d77a", "#a07a20", 0.8)
    p.restore()
    # 花盆
    pot = _poly([(4, 90), (48, 90), (44, G), (8, G)])
    _fill(p, pot, "#d9774b", "#7a3a1e", 1.4)
    _fill(p, _rrect(2, 88, 48, 5, 2), "#e58a5e", "#7a3a1e", 1.2)


def draw_scratcher_rocket(p, st, t, layer):
    G = TOYS["scratcher"]["ground"]
    _shadow(p, 26, G, 22)
    red, rline = "#e86a7e", "#7a2335"
    # 尾翼
    _fill(p, _poly([(18, 70), (8, 86), (8, 92), (18, 86)]), red, rline, 1.3)
    _fill(p, _poly([(34, 70), (44, 86), (44, 92), (34, 86)]), red, rline, 1.3)
    # 機身：上下白色、中間一段麻繩（可以抓）
    body = _rrect(18, 26, 16, 64, 3)
    _fill(p, body, "#f4f1ea", "#5a5a66", 1.4)
    _sisal_post(p, 18, 44, 16, 80, st.get("fray", 0))
    # 窗戶
    _fill(p, _ellipse(26, 35, 4, 4), "#9cc8ea", "#2f5d8a", 1.2)
    _dots(p, "#ffffff", [(24.6, 33.6)], 1.1)
    # 鼻錐
    nose = QPainterPath()
    nose.moveTo(18, 27)
    nose.quadTo(18, 12, 26, 6)
    nose.quadTo(34, 12, 34, 27)
    nose.closeSubpath()
    _fill(p, nose, red, rline, 1.4)
    # 噴火（一閃一閃）
    k = 0.75 + 0.25 * math.sin(t * 14)
    flame = _poly([(21, 90), (31, 90), (26, 90 + 7 * k)])
    _fill(p, flame, "#f6c453", "#e07020", 0.8)
    # 發射台
    _carpet_board(p, 4, 92, 44, 8)


_style("scratcher", "scratcher_cactus", "仙人掌", "#78c08a", draw_scratcher_cactus, emoji="🌵",
       desc="仙人掌造型的貓抓柱（不會刺！）：貓咪會站起來用前爪抓抓抓，頭上的小花還會晃。")
_style("scratcher", "scratcher_rocket", "小火箭", "#e86a7e", draw_scratcher_rocket, emoji="🚀",
       desc="準備發射的小火箭：機身中間纏著麻繩，貓咪會站起來用前爪抓抓抓。")


# ======================================================================== 毛線球
def draw_yarn_rainbow(p, st, t, layer):
    G = TOYS["yarn"]["ground"]
    cx, cy, r = 15, G - 10.5, 10.5
    _shadow(p, cx, G, 10)
    p.save()
    p.translate(cx, cy)
    p.rotate(st.get("angle", 0.0))
    ball = _ellipse(0, 0, r, r)
    _fill(p, ball, "#f4a3b8", "#7a3a5a")
    cols = ["#f4a3b8", "#f5b080", "#f6d77a", "#9fd9bf", "#9cc8ea", "#b6a6de"]
    p.save()
    p.setClipPath(ball, Qt.IntersectClip)
    p.setPen(Qt.NoPen)
    for k, c in enumerate(cols):
        p.setBrush(_tc(QColor(c)))
        p.drawRect(QRectF(-r, -r + k * (2 * r / 6), 2 * r, 2 * r / 6 + 0.4))
    p.restore()
    _dots(p, "#ffffff", [(-4, -4)], 2.2)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#7a3a5a", 1.5))
    p.drawPath(ball)
    p.restore()


def draw_yarn_bell(p, st, t, layer):
    G = TOYS["yarn"]["ground"]
    cx, cy, r = 15, G - 10.5, 10.5
    _shadow(p, cx, G, 10)
    p.save()
    p.translate(cx, cy)
    ang = st.get("angle", 0.0)
    p.rotate(ang)
    ball = _ellipse(0, 0, r, r)
    c = _tc(QColor("#9cc8ea"))
    c.setAlpha(150)
    p.setBrush(c)
    p.setPen(_pen("#2f5d8a", 1.5))
    p.drawPath(ball)
    # 球上的洞
    for a in range(0, 360, 60):
        x, y = 6.2 * math.cos(math.radians(a)), 6.2 * math.sin(math.radians(a))
        _fill(p, _ellipse(x, y, 1.8, 1.8), "#ffffff", "#2f5d8a", 0.8)
    p.restore()
    # 裡面的鈴鐺（不跟著轉，滾的時候會晃）
    jig = math.sin(math.radians(ang) * 2) * 1.5
    _fill(p, _ellipse(cx + jig, cy + 2, 4.2, 4.2), "#f6d77a", "#a07a20", 1.0)
    p.setPen(_pen("#a07a20", 0.9))
    p.drawLine(QPointF(cx + jig - 2.6, cy + 2.6), QPointF(cx + jig + 2.6, cy + 2.6))
    _dots(p, "#ffffff", [(cx - 4, cy - 4)], 2)


_style("yarn", "yarn_rainbow", "彩虹球", "#f4a3b8", draw_yarn_rainbow, emoji="🌈",
       desc="彩虹條紋的軟球：貓咪會壓低身體、撲過去一拍，球滾走了再追上去拍。點一下也能把球踢走。")
_style("yarn", "yarn_bell", "鈴鐺球", "#9cc8ea", draw_yarn_bell, emoji="🔔",
       desc="裡面有小鈴鐺的透明球：貓咪會撲過去拍，球滾走了再追上去。點一下也能把球踢走。")


# ======================================================================== 老鼠玩具
def draw_mouse_fish(p, st, t, layer):
    G = TOYS["mouse"]["ground"]
    _shadow(p, 20, G, 14)
    wig = math.sin(t * 6 + st.get("angle", 0) * 0.05) * 2.2
    tail = _poly([(10, G - 7), (2, G - 12 + wig), (3, G - 1 + wig)])
    _fill(p, tail, "#f5b080", "#a0532a", 1.2)
    body = _ellipse(23, G - 7, 14, 7)
    _fill(p, body, "#f5b080", "#a0532a")
    _clip_lines(p, body, QColor("#ffffff"), 1.6, [((14, G - 14), (12, G)), ((20, G - 14), (18, G))])
    _fill(p, _poly([(20, G - 13), (26, G - 17), (28, G - 13)]), "#f5b080", "#a0532a", 1.0)
    _dots(p, "#2a2a33", [(31, G - 8.5)], 1.3)
    _dots(p, "#ffffff", [(31.5, G - 9)], 0.45)
    p.setPen(_pen("#a0532a", 0.9))
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(33, G - 7, 3, 2.5), 90 * 16, 180 * 16)


def draw_mouse_bird(p, st, t, layer):
    G = TOYS["mouse"]["ground"]
    _shadow(p, 21, G, 12)
    wig = math.sin(t * 5 + st.get("angle", 0) * 0.05) * 2.5
    # 羽毛尾巴
    for k, c in enumerate(("#9cc8ea", "#f4a3b8", "#9fd9bf")):
        a = math.radians(200 + k * 14 + wig * 2)
        f = QPainterPath()
        f.moveTo(11, G - 7)
        f.quadTo(11 + 7 * math.cos(a) + 2, G - 7 + 7 * math.sin(a), 11 + 12 * math.cos(a), G - 7 + 12 * math.sin(a))
        p.setPen(_pen(c, 2.2))
        p.setBrush(Qt.NoBrush)
        p.drawPath(f)
    body = _ellipse(22, G - 8, 11, 8)
    _fill(p, body, "#f6d77a", "#a07a20")
    wing = QPainterPath()
    wing.moveTo(16, G - 9)
    wing.quadTo(22, G - 15 + wig * 0.5, 27, G - 8)
    wing.quadTo(21, G - 5, 16, G - 9)
    _fill(p, wing, "#f0c040", "#a07a20", 1.0)
    _fill(p, _poly([(32, G - 10), (37, G - 8.5), (32, G - 7)]), "#f5934a", "#a0532a", 0.9)
    _dots(p, "#2a2a33", [(29, G - 11)], 1.2)
    _dots(p, "#f4a3b8", [(28, G - 7.5)], 1.2)


_style("mouse", "mouse_fish", "小魚", "#f5b080", draw_mouse_fish, emoji="🐟",
       desc="橘色的小魚玩偶：貓咪會埋伏、偷襲、一路追著拍。點一下也能讓牠溜走。")
_style("mouse", "mouse_bird", "小鳥", "#f6d77a", draw_mouse_bird, emoji="🐤",
       desc="黃色的小鳥玩偶，尾巴有三根羽毛：貓咪會埋伏、偷襲、一路追著拍。點一下也能讓牠溜走。")


# ======================================================================== 逗貓棒
def _wand_rod(p, st, t, rod, rod_hi, base, base_line, L=52):
    G = TOYS["wand"]["ground"]
    _shadow(p, 22, G, 18)
    tip = QPointF(72, 14)
    rpath = QPainterPath()
    rpath.moveTo(20, 106)
    rpath.quadTo(14, 22, tip.x(), tip.y())
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(rod, 3.6))
    p.drawPath(rpath)
    p.setPen(_pen(rod_hi, 1.6))
    p.drawPath(rpath)
    _fill(p, _rrect(6, 102, 30, 12, 6), base, base_line)
    p.setPen(_pen(QColor(255, 255, 255, 120), 1.6))
    p.drawLine(QPointF(11, 105), QPointF(30, 105))
    sway = st.get("sway", 0.0) + 9 * math.sin(t * 2.3) + 4 * math.sin(t * 3.7)
    a = math.radians(sway)
    ex, ey = tip.x() + L * math.sin(a), tip.y() + L * math.cos(a)
    p.setPen(_pen("#6a5a4a", 0.9))
    string = QPainterPath()
    string.moveTo(tip)
    string.quadTo(tip.x() + L * 0.5 * math.sin(a * 0.6), tip.y() + L * 0.5, ex, ey)
    p.drawPath(string)
    return ex, ey, sway


def draw_wand_fish(p, st, t, layer):
    ex, ey, sway = _wand_rod(p, st, t, "#b07a46", "#e0b07a", "#d9b27c", "#7a5530")
    p.save()
    p.translate(ex, ey)
    p.rotate(-sway * 0.8 + 90)
    wig = math.sin(t * 7) * 2
    _fill(p, _poly([(-9, 0), (-15, -5 + wig), (-15, 5 + wig)]), "#9cc8ea", "#2f5d8a", 1.0)
    _fill(p, _ellipse(0, 0, 10, 5.5), "#9cc8ea", "#2f5d8a")
    _clip_lines(p, _ellipse(0, 0, 10, 5.5), QColor("#ffffff"), 1.2, [((-4, -6), (-5, 6)), ((0, -6), (-1, 6))])
    _dots(p, "#2a2a33", [(5, -1.4)], 1.1)
    p.restore()


def draw_wand_butterfly(p, st, t, layer):
    ex, ey, sway = _wand_rod(p, st, t, "#e86a9a", "#f7b4cf", "#f4a3b8", "#a8475f")
    p.save()
    p.translate(ex, ey + 4)
    p.rotate(-sway * 0.6)
    flap = 0.35 + 0.65 * abs(math.sin(t * 7))
    for d in (-1, 1):
        p.save()
        p.scale(d * flap, 1)
        _fill(p, _ellipse(6, -4, 6.5, 5.5), "#b6a6de", "#5a4a8a", 1.0)
        _fill(p, _ellipse(5, 4, 4.5, 3.8), "#f4a3b8", "#a8475f", 1.0)
        _dots(p, "#ffffff", [(7, -5)], 1.4)
        p.restore()
    _fill(p, _rrect(-1.2, -7, 2.4, 14, 1.2), "#5a4a5a", "#2a2a33", 0.8)
    p.setPen(_pen("#2a2a33", 0.7))
    p.drawLine(QPointF(0, -7), QPointF(-3, -11))
    p.drawLine(QPointF(0, -7), QPointF(3, -11))
    p.restore()


_style("wand", "wand_fish", "小魚釣竿", "#d9b27c", draw_wand_fish, emoji="🎣",
       desc="木頭釣竿吊著一條小魚，會一直晃：貓咪會用後腳站起來揮爪。點一下小魚會晃得更厲害。")
_style("wand", "wand_butterfly", "蝴蝶棒", "#f4a3b8", draw_wand_butterfly, emoji="🦋",
       desc="吊著一隻會拍翅膀的蝴蝶：貓咪會用後腳站起來揮爪。點一下蝴蝶會晃得更厲害。")


# ======================================================================== 貓草盆栽
def draw_grass_mint(p, st, t, layer):
    G = TOYS["grass"]["ground"]
    _shadow(p, 22, G, 17)
    eaten = st.get("eaten", 0.0)
    for k in range(5):                               # 一根一根的貓薄荷，兩兩對生的圓葉子
        bx = 12 + k * 5
        h = (24 + 6 * math.sin(k * 2.1) ** 2) * (1 - 0.3 * eaten * (k % 2))
        sway = 2.5 * math.sin(t * 1.5 + k) + st.get("sway", 0.0) * 0.12
        top = QPointF(bx + (k - 2) * 1.5 + sway, 34 - h)
        p.setPen(_pen("#4f8a3a", 1.2))
        p.setBrush(Qt.NoBrush)
        stem = QPainterPath()
        stem.moveTo(bx, 34)
        stem.quadTo(bx, 34 - h * 0.5, top.x(), top.y())
        p.drawPath(stem)
        for j in range(3):
            u = 0.35 + j * 0.28
            x = bx + (top.x() - bx) * u
            y = 34 - h * u
            for d in (-1, 1):
                _fill(p, _ellipse(x + d * 3.2, y, 3.0, 2.2), "#8fd07a" if j % 2 else "#6fbf5a", "#3f7a2a", 0.8)
    pot = _poly([(9, 34), (35, 34), (32, G), (12, G)])
    _fill(p, pot, "#9cc8ea", "#2f5d8a")
    _fill(p, _rrect(6, 30, 32, 7, 2), "#b5d6f0", "#2f5d8a", 1.4)
    _dots(p, "#ffffff", [(16, 42), (24, 46), (29, 40)], 1.3)


def draw_grass_bowl(p, st, t, layer):
    G = TOYS["grass"]["ground"]
    _shadow(p, 22, G, 17)
    eaten = st.get("eaten", 0.0)
    for k in range(15):                              # 短短密密的麥草
        bx = 9 + k * 1.85
        h = (16 + 6 * math.sin(k * 1.9) ** 2) * (1 - 0.3 * eaten * (k % 3 == 0))
        sway = 2 * math.sin(t * 1.8 + k * 0.6) + st.get("sway", 0.0) * 0.12
        blade = QPainterPath()
        blade.moveTo(bx - 1, 36)
        blade.quadTo(bx - 0.5, 36 - h * 0.6, bx + sway + (k - 7) * 0.4, 36 - h)
        blade.quadTo(bx + 0.8, 36 - h * 0.5, bx + 1, 36)
        blade.closeSubpath()
        _fill(p, blade, "#8fd07a" if k % 2 else "#6fbf5a", "#3f7a2a", 0.7)
    # 貓臉碗
    for d in (-1, 1):
        _fill(p, _poly([(22 + d * 13, 37), (22 + d * 16, 28), (22 + d * 7, 35)]), "#f4f1ea", "#6a6a74", 1.2)
    bowl = QPainterPath()
    bowl.moveTo(4, 35)
    bowl.lineTo(40, 35)
    bowl.quadTo(40, G, 22, G)
    bowl.quadTo(4, G, 4, 35)
    bowl.closeSubpath()
    _fill(p, bowl, "#f4f1ea", "#6a6a74")
    p.setPen(_pen("#4a4a54", 1.1))
    p.setBrush(Qt.NoBrush)
    for x in (16, 28):
        p.drawArc(QRectF(x - 2.2, 41, 4.4, 3), 0, -180 * 16)
    _dots(p, "#f4a3b8", [(22, 45.5)], 1.2)
    _dots(p, "#f7c4d1", [(11, 46), (33, 46)], 2)


_style("grass", "grass_mint", "貓薄荷", "#9cc8ea", draw_grass_mint, emoji="🌿",
       desc="一盆圓葉子的貓薄荷：貓咪會聞一聞、咬兩口，然後開心到冒愛心或翻個跟斗。")
_style("grass", "grass_bowl", "貓臉麥草碗", "#f4f1ea", draw_grass_bowl, emoji="🐱",
       desc="種在貓臉小碗裡的麥草：貓咪會聞一聞、咬兩口，然後開心到冒愛心或翻個跟斗。")


# ======================================================================== 貓隧道
def draw_tunnel_rainbow(p, st, t, layer):
    _draw_tunnel(p, st, t, layer, col="#f4a3b8", line="#6a4a6a", dark="#3a2a40", rim="#ffffff",
                 bands=["#f4a3b8", "#f5b080", "#f6d77a", "#9fd9bf", "#9cc8ea", "#b6a6de"])


def _caterpillar_face(p, st, t, layer, top, bot):
    if layer != "all":
        return
    G = TOYS["tunnel"]["ground"]
    # 底下的小腳
    _dots(p, "#3f7a2a", [(30 + k * 18, bot + 0.5) for k in range(7)], 2.2)
    # 右邊那頭的眼睛和觸角
    for d, x in ((-1, 140), (1, 152)):
        p.setPen(_pen("#2f6a22", 1.2))
        p.drawLine(QPointF(x, top + 2), QPointF(x + d * 4, top - 5))
        _fill(p, _ellipse(x + d * 4, top - 5.5, 2, 2), "#f4a3b8", "#a8475f", 0.8)


def draw_tunnel_caterpillar(p, st, t, layer):
    _draw_tunnel(p, st, t, layer, col="#8fd07a", line="#2f6a22", dark="#1e3a16", rim="#c8f0b0",
                 bands=["#8fd07a", "#6fbf5a"] * 3, deco=_caterpillar_face)


_style("tunnel", "tunnel_rainbow", "彩虹隧道", "#f4a3b8", draw_tunnel_rainbow, emoji="🌈",
       desc="彩虹顏色的隧道：貓咪會從一頭衝進去、從另一頭跑出來，有時候躲在裡面不出來。")
_style("tunnel", "tunnel_caterpillar", "毛毛蟲", "#8fd07a", draw_tunnel_caterpillar, emoji="🐛",
       desc="綠色毛毛蟲造型的隧道：貓咪會從一頭衝進去、從另一頭跑出來，有時候躲在裡面不出來。")


# ======================================================================== 跑步機
def _a_frame_base(p, G, wood, dark, line):
    for x1, x2 in ((30, 50), (102, 82)):
        _fill(p, _poly([(x1, G), (x1 + (4 if x1 < x2 else -4), G), (x2 + (3 if x1 < x2 else -3), 112), (x2, 112)]),
              dark, line, 1.3)
    _fill(p, _rrect(24, G - 4, 86, 4, 2), dark, line, 1.2)


def draw_wheel_white(p, st, t, layer):
    _draw_wheel(p, st, t, layer, wood="#f4f3ef", dark="#c9cbd0", line="#5d6070", track="#b9c4cc", seams=0,
                base=_a_frame_base, spokes=24)


def _candy_base(p, G, wood, dark, line):
    base = QPainterPath()
    base.moveTo(26, G)
    base.quadTo(26, 118, 66, 118)
    base.quadTo(106, 118, 106, G)
    base.closeSubpath()
    _fill(p, base, wood, line, 1.6)
    p.save()
    p.setClipPath(base, Qt.IntersectClip)
    for k, c in enumerate(("#f6d77a", "#9fd9bf", "#9cc8ea", "#b6a6de")):
        _fill(p, _star(40 + k * 17, 133 + (k % 2) * 3, 4.5), c, "#ffffff", 0.8)
    p.restore()


def draw_wheel_candy(p, st, t, layer):
    _draw_wheel(p, st, t, layer, wood="#f7b6c8", dark="#e88aa6", line="#8a3f5a", track="#f3e6ec", seams=16,
                base=_candy_base)


_style("wheel", "wheel_white", "白色簡約", "#f4f3ef", draw_wheel_white, emoji="⚪",
       desc="白色簡約的跑步機，用 A 字腳架撐著：貓咪會跳進去狂奔，輪子跟著轉，跑累了就休息或跳出來。")
_style("wheel", "wheel_candy", "糖果跑輪", "#f7b6c8", draw_wheel_candy, emoji="🍬",
       desc="粉紅色的糖果跑輪，底座有星星：貓咪會跳進去狂奔，輪子跟著轉，跑累了就休息或跳出來。")


# ======================================================================== 陽光
def draw_sunbeam_moon(p, st, t, layer):
    G = TOYS["sunbeam"]["ground"]
    g = QLinearGradient(QPointF(130, 0), QPointF(70, G))
    g.setColorAt(0, _tc(QColor(190, 210, 255, 0)))
    g.setColorAt(1, _tc(QColor(170, 195, 255, 80)))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawPath(_poly([(110, 0), (150, 0), (128, G - 8), (20, G - 8)]))
    patch = _poly([(24, G - 9), (132, G - 9), (146, G), (6, G)])
    rg = QRadialGradient(QPointF(76, G - 4), 76)
    rg.setColorAt(0, _tc(QColor(185, 205, 255, 200)))
    rg.setColorAt(1, _tc(QColor(150, 175, 240, 100)))
    p.setBrush(rg)
    p.drawPath(patch)
    # 一閃一閃的小星星
    for k in range(7):
        ph = (t * 0.5 + k * 0.37) % 1.0
        a = int(230 * math.sin(math.pi * ph))
        x = 30 + (k * 37) % 110
        y = 6 + (k * 23) % (G - 22)
        c = _tc(QColor(255, 255, 230, a))
        p.setBrush(c)
        p.drawPath(_star(x, y, 2.6 + 0.8 * math.sin(math.pi * ph), 4, 0.35, 0))


def draw_sunbeam_rainbow(p, st, t, layer):
    G = TOYS["sunbeam"]["ground"]
    cols = [(255, 140, 160), (255, 185, 120), (255, 230, 130), (160, 225, 170), (150, 200, 245), (190, 170, 235)]
    p.setPen(Qt.NoPen)
    for k, c in enumerate(cols):                      # 斜斜照下來的彩虹光
        x0 = 106 + k * 7
        g = QLinearGradient(QPointF(x0, 0), QPointF(x0 - 60, G))
        g.setColorAt(0, _tc(QColor(*c, 0)))
        g.setColorAt(1, _tc(QColor(*c, 90)))
        p.setBrush(g)
        p.drawPath(_poly([(x0, 0), (x0 + 7, 0), (24 + k * 18 + 18, G - 8), (24 + k * 18, G - 8)]))
    patch = _poly([(24, G - 9), (132, G - 9), (146, G), (6, G)])
    p.save()
    p.setClipPath(patch, Qt.IntersectClip)
    for k, c in enumerate(cols):
        p.setBrush(_tc(QColor(*c, 170)))
        p.drawRect(QRectF(6 + k * 23.4, G - 9, 23.6, 10))
    p.restore()
    p.setPen(_pen(QColor(255, 255, 255, 140), 1.2))
    p.drawLine(QPointF(28, G - 6), QPointF(140, G - 6))
    for k in range(6):                                # 飄著的亮點
        ph = (t * 0.12 + k * 0.17) % 1.0
        p.setPen(Qt.NoPen)
        p.setBrush(_tc(QColor(255, 255, 255, int(200 * math.sin(math.pi * ph)))))
        p.drawEllipse(QPointF(120 - ph * 70 + 8 * math.sin(t * 0.7 + k), 4 + ph * (G - 16)), 1.3, 1.3)


_style("sunbeam", "sunbeam_moon", "月光", "#aec3ff", draw_sunbeam_moon, emoji="🌙",
       desc="窗邊灑下來的月光，還有一閃一閃的小星星：貓咪會過去伸懶腰，然後躺在月光裡睡覺。")
_style("sunbeam", "sunbeam_rainbow", "彩虹光", "#ffb98c", draw_sunbeam_rainbow, emoji="🌈",
       desc="陽光穿過玻璃變成一道彩虹：貓咪會過去伸懶腰，然後躺在暖暖的彩虹裡睡午覺。")


# ======================================================================== 貓砂盆
def _litter_cat_front():
    G = TOYS["litter"]["ground"]
    front = _rrect(4, 38, 84, G - 38, 6)
    for d in (-1, 1):
        front = front.united(_poly([(46 + d * 30, 40), (46 + d * 36, 29), (46 + d * 20, 39)]))
    return front


def _litter_cat_face(p, front, G):
    p.setPen(_pen("#5a2a3a", 1.2))
    p.setBrush(Qt.NoBrush)
    for x in (38, 54):
        p.drawArc(QRectF(x - 2.6, 44, 5.2, 3.4), 0, -180 * 16)
    _dots(p, "#a8475f", [(46, 49.5)], 1.4)
    _dots(p, "#ffffff", [(24, 49), (68, 49)], 2.6)
    p.setPen(_pen(QColor(90, 42, 58, 160), 0.8))
    for d in (-1, 1):
        for k in range(2):
            p.drawLine(QPointF(46 + d * 5, 50 + k * 1.6), QPointF(46 + d * 12, 49 + k * 2.6))


def draw_litter_cat(p, st, t, layer):
    _draw_litter(p, st, t, layer, tub="#f4a3b8", line="#8a3f5a", deco=_litter_cat_face, front_path=_litter_cat_front())


def _litter_wood_deco(p, front, G):
    _clip_lines(p, front, QColor("#b98d55"), 1.1, [((4, 45), (88, 45)), ((4, 50.5), (88, 50.5))])
    _dots(p, "#7a5530", [(10, 42), (82, 42), (10, 52), (82, 52)], 0.9)


def draw_litter_wood(p, st, t, layer):
    _draw_litter(p, st, t, layer, tub="#d9b27c", line="#6a4422", deco=_litter_wood_deco)


_style("litter", "litter_cat", "貓臉砂盆", "#f4a3b8", draw_litter_cat, emoji="😺",
       desc="有貓耳朵和貓臉的粉紅砂盆：貓咪想便便時就會跑進來，不會亂大在地上。便便多了會發臭，記得鏟乾淨！")
_style("litter", "litter_wood", "原木砂盆", "#d9b27c", draw_litter_wood, emoji="🪵",
       desc="木頭拼板做的砂盆：貓咪想便便時就會跑進來，不會亂大在地上。便便多了會發臭，記得鏟乾淨！")


# ======================================================================== 懸空小平台（新玩具）
SHELF_TOP = 7


def draw_shelf(p, st, t, layer):
    """木板層架：上面一片木板，下面兩個鐵架"""
    G = TOYS["shelf"]["ground"]
    for x in (16, 68):
        br = _poly([(x - 2, SHELF_TOP + 6), (x + 2, SHELF_TOP + 6), (x + 2, G), (x - 2, G)])
        _fill(p, br, "#4a4a54", "#22222a", 1.0)
        p.setPen(_pen("#4a4a54", 2.0))
        d = 1 if x < 42 else -1
        p.drawLine(QPointF(x, G - 2), QPointF(x + d * 12, SHELF_TOP + 7))
    plank = _rrect(2, SHELF_TOP, 80, 7, 2.5)
    _fill(p, plank, "#c99d62", "#6a4422", 1.5)
    _clip_lines(p, plank, QColor("#e3c08f"), 2, [((2, SHELF_TOP + 1.4), (82, SHELF_TOP + 1.4))])
    _clip_lines(p, plank, QColor("#a87a45"), 0.8, [((14, SHELF_TOP + 4), (40, SHELF_TOP + 4.6)),
                                                   ((50, SHELF_TOP + 3.6), (74, SHELF_TOP + 4.2))])
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#6a4422", 1.5))
    p.drawPath(plank)


def draw_shelf_cloud(p, st, t, layer):
    """雲朵平台：上面是平的（貓咪站的地方），下面一顆一顆蓬蓬的"""
    G = TOYS["shelf"]["ground"]
    body = _rrect(4, SHELF_TOP, 76, 10, 5)
    for cx, cy, r in ((14, 16, 8), (30, 20, 9), (48, 21, 9), (64, 18, 8), (76, 13, 6)):
        body = body.united(_ellipse(cx, cy, r, r * 0.8))
    _fill(p, body, "#eef3fb", "#7d8bab", 1.5)
    _clip_lines(p, body, QColor(255, 255, 255, 200), 2.4, [((6, SHELF_TOP + 1.6), (78, SHELF_TOP + 1.6))])
    p.setPen(_pen("#5d6886", 1.0))
    p.setBrush(Qt.NoBrush)
    for x in (37, 47):
        p.drawArc(QRectF(x - 2, 15, 4, 2.6), 0, -180 * 16)
    _dots(p, "#f4a3b8", [(32, 18.5), (52, 18.5)], 1.6)
    # 底下飄的小雨滴（慢慢晃）
    for k in range(2):
        y = G - 3 + 1.5 * math.sin(t * 2 + k)
        _fill(p, _ellipse(30 + k * 24, y, 1.6, 2.2), "#9cc8ea", "#2f5d8a", 0.7)


def draw_shelf_moon(p, st, t, layer):
    """月亮平台：彎彎的月亮像小船，上面平平的，下面吊一顆小星星"""
    G = TOYS["shelf"]["ground"]
    moon = QPainterPath()
    moon.moveTo(2, SHELF_TOP)
    moon.lineTo(82, SHELF_TOP)
    moon.cubicTo(80, 26, 4, 26, 2, SHELF_TOP)
    moon.closeSubpath()
    _fill(p, moon, "#f6d77a", "#a07a20", 1.5)
    _clip_lines(p, moon, QColor("#fff2c0"), 2.4, [((4, SHELF_TOP + 1.5), (80, SHELF_TOP + 1.5))])
    _dots(p, "#e9c35a", [(24, 13), (54, 15), (40, 19)], 2)
    sway = st.get("sway", 0.0) * 0.3 + 6 * math.sin(t * 1.4)
    a = math.radians(sway)
    sx, sy = 42 + 6 * math.sin(a), 20 + 6 * math.cos(a)
    p.setPen(_pen("#a07a20", 0.8))
    p.drawLine(QPointF(42, 19), QPointF(sx, sy))
    _fill(p, _star(sx, sy + 3, 3.4), "#fff2c0", "#a07a20", 0.9)


TOYS["shelf"] = dict(tint="#c99d62", name="懸空小平台", emoji="🪵", w=84, h=30, ground=28, float=True,
                     style="木板層架",
                     desc="可以放在任何高度的小平台（不會掉下去）：貓咪會跳上去坐著、打盹，"
                          "太高的話會借別的平台一層一層跳上去，也會在平台之間跳來跳去。",
                     plats=[(6, 78, SHELF_TOP, "perch")], acts=["perch"], cap=1, weight=1.0)
DRAW["shelf"] = draw_shelf
_style("shelf", "shelf_cloud", "雲朵平台", "#eef3fb", draw_shelf_cloud, emoji="☁️",
       desc="軟綿綿的雲朵平台，可以放在任何高度：貓咪會跳上去坐著、打盹，也會在平台之間跳來跳去。")
_style("shelf", "shelf_moon", "月亮平台", "#f6d77a", draw_shelf_moon, emoji="🌙",
       desc="彎彎的月亮小船，下面吊著一顆星星，可以放在任何高度：貓咪會跳上去坐著、打盹，也會在平台之間跳來跳去。")


# ======================================================================== 貓吊床（新玩具，懸空擺放）
# 三款共用同一個「躺進去」的平台（布面）和前緣：貓咪躺在布上，下半身被前面那條邊擋住
HM_W, HM_H, HM_G = 124, 78, 74
HM_PLAT_Y = 60          # 布面（貓咪的腳）
HM_LIP = 55             # 前緣的上緣


def _suction(p, cx, cy, r=6.0):
    """吸盤：半透明的圓盤 + 中間的小鈕"""
    _fill(p, _ellipse(cx, cy, r, r * 0.42), QColor(190, 225, 245, 170), "#5f8fae", 1.0)
    _fill(p, _rrect(cx - 2, cy - 1, 4, 5, 1.5), "#e8eef3", "#5f8fae", 0.9)


def draw_hammock(p, st, t, layer):
    """木框吊床：兩條繩子吊到上面的吸盤，木頭前框，中間撐著一片灰褐色毛氈"""
    felt, felt_hi, felt_line = "#8a7d72", "#a3978c", "#4a4038"
    wood, wood_dark, wood_line = "#e8cf9f", "#c9a66b", "#7a5a32"
    if layer == "all":
        p.setPen(_pen("#9c8f78", 2.4))
        for (x0, y0), (x1, y1) in (((36, 9), (12, 54)), ((88, 9), (112, 54))):
            p.drawLine(QPointF(x0, y0), QPointF(x1, y1))
        p.setPen(_pen("#efe6d4", 1.4))
        for (x0, y0), (x1, y1) in (((36, 9), (12, 54)), ((88, 9), (112, 54))):
            p.drawLine(QPointF(x0, y0), QPointF(x1, y1))
        p.setPen(_pen("#b9ab90", 0.6))
        for (x0, y0), (x1, y1) in (((36, 9), (12, 54)), ((88, 9), (112, 54))):
            for k in range(1, 9):
                u = k / 9
                x, y = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
                p.drawLine(QPointF(x - 1, y - 0.6), QPointF(x + 1, y + 0.6))
        for x in (36, 88):
            _suction(p, x, 6)
        # 毛氈：上面那一片（貓咪躺的地方）和往下垂的肚子
        top = QPainterPath()
        top.moveTo(10, 54)
        top.cubicTo(30, 49, 94, 49, 114, 54)
        top.lineTo(114, 60)
        top.lineTo(10, 60)
        top.closeSubpath()
        _fill(p, top, felt_hi, felt_line, 1.2)
        belly = QPainterPath()
        belly.moveTo(12, 62)
        belly.cubicTo(30, 74, 94, 74, 112, 62)
        belly.closeSubpath()
        _fill(p, belly, felt, felt_line, 1.3)
    # 前框：木頭橫條 + 兩頭的方塊 + 金屬勾
    rail = _rrect(6, HM_LIP, 112, 7, 2.5)
    _fill(p, rail, wood, wood_line, 1.4)
    _clip_lines(p, rail, QColor("#f6e3bd"), 1.6, [((6, HM_LIP + 1.4), (118, HM_LIP + 1.4))])
    _clip_lines(p, rail, QColor(wood_dark), 0.7, [((20, HM_LIP + 4.5), (50, HM_LIP + 5)),
                                                    ((66, HM_LIP + 4), (100, HM_LIP + 4.6))])
    for x in (4, 108):
        _fill(p, _rrect(x, HM_LIP - 3, 12, 13, 2), wood_dark, wood_line, 1.3)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#9aa1a8", 1.3))
    for x in (12, 112):
        p.drawArc(QRectF(x - 3, HM_LIP - 7, 6, 6), 0, 360 * 16)


def draw_hammock_fluffy(p, st, t, layer):
    """絨毛吸盤床：奶油色的羊羔絨，白色鐵框，兩邊的支架吸在上面的大吸盤"""
    fur, fur_hi, fur_line = "#efe4d2", "#fbf5ea", "#9b8a72"
    frame = "#f4f4f2"
    if layer == "all":
        for x in (10, 114):                     # 支架：從框往上到吸盤
            arm = _rrect(x - 2.5, 20, 5, 38, 2.5)
            _fill(p, arm, frame, "#8f949a", 1.1)
            _fill(p, _ellipse(x, 16, 9, 9), QColor(190, 225, 245, 150), "#5f8fae", 1.1)
            _fill(p, _ellipse(x, 16, 3.2, 3.2), "#ffffff", "#5f8fae", 0.9)
            p.setPen(_pen("#8f949a", 1.2))
            p.drawLine(QPointF(x - 2, 36), QPointF(x + 2, 36))
        top = QPainterPath()
        top.moveTo(12, 54)
        top.cubicTo(30, 48, 94, 48, 112, 54)
        top.lineTo(112, 60)
        top.lineTo(12, 60)
        top.closeSubpath()
        _fill(p, top, fur_hi, fur_line, 1.1)
        belly = QPainterPath()
        belly.moveTo(14, 62)
        belly.cubicTo(32, 76, 92, 76, 110, 62)
        belly.closeSubpath()
        _fill(p, belly, fur, fur_line, 1.2)
        _dots(p, "#e3d4bb", [(40, 67), (54, 69.5), (70, 69.5), (84, 67), (62, 66)], 1.3)
    # 蓬蓬的前緣（一顆一顆的羊羔絨）
    lip = _rrect(8, HM_LIP, 108, 7, 3.5)
    for k in range(13):
        x = 12 + k * 8.3
        lip = lip.united(_ellipse(x, HM_LIP + 1.2 + (k % 2) * 0.6, 4.6, 3.6))
    _fill(p, lip, fur, fur_line, 1.3)
    _dots(p, "#ffffff", [(14 + k * 16.6, HM_LIP + 0.5) for k in range(7)], 1.2)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#8f949a", 1.6))
    p.drawLine(QPointF(8, HM_LIP + 6.5), QPointF(116, HM_LIP + 6.5))


def draw_hammock_canvas(p, st, t, layer):
    """條紋帆布吊床：兩條繩子收到上面的一個圓環（掛著小愛心），兩頭有木棍和會晃的流蘇"""
    pink, cream, line = "#f4a3b8", "#fff6ee", "#9a4f63"
    if layer == "all":
        p.setPen(_pen("#d9c7a8", 1.5))
        for x in (10, 114):
            p.drawLine(QPointF(62, 8), QPointF(x, 46))
        _fill(p, _ring(62, 6, 4.2, 2.6), "#d7b16a", "#8a6420", 0.9)
        sw = st.get("sway", 0.0) * 0.2 + 7 * math.sin(t * 1.3)
        hx = 62 + 3 * math.sin(math.radians(sw))
        p.setPen(_pen("#8a6420", 0.7))
        p.drawLine(QPointF(62, 10), QPointF(hx, 15))
        _fill(p, _heart(hx, 17.5, 3.2), "#ef6f86", "#9a3348", 0.8)
        back = QPainterPath()
        back.moveTo(10, 47)
        back.cubicTo(36, 50, 88, 50, 114, 47)
        back.lineTo(114, 52)
        back.cubicTo(88, 62, 36, 62, 10, 52)
        back.closeSubpath()
        _fill(p, back, "#f9d3dd", line, 1.1)
    sling = QPainterPath()
    sling.moveTo(8, 47)
    sling.cubicTo(30, 64, 94, 64, 116, 47)
    sling.cubicTo(110, 72, 14, 72, 8, 47)
    sling.closeSubpath()
    p.save()
    _fill(p, sling, cream, line, 1.3)
    p.setClipPath(sling, Qt.IntersectClip)
    p.setPen(Qt.NoPen)
    p.setBrush(_tc(QColor(pink)))
    for k in range(-1, 9):
        x = 6 + k * 14
        p.drawPath(_poly([(x, 40), (x + 7, 40), (x + 9, 80), (x + 2, 80)]))
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(line, 1.3))
    p.drawPath(sling)
    for x in (8, 116):                          # 木棍 + 流蘇
        _fill(p, _rrect(x - 2.2, 42, 4.4, 10, 2), "#d9a86b", "#7a5a32", 1.0)
        a = math.radians(st.get("sway", 0.0) * 0.3 + 9 * math.sin(t * 1.7 + x))
        tx, ty = x + 7 * math.sin(a), 52 + 7 * math.cos(a)
        p.setPen(_pen("#f6d77a", 1.4))
        for dx in (-1.2, 0, 1.2):
            p.drawLine(QPointF(x, 52), QPointF(tx + dx, ty))
        _fill(p, _ellipse(x, 52.5, 1.8, 1.6), "#f6d77a", "#a07a20", 0.7)


TOYS["hammock"] = dict(tint="#8a7d72", name="貓吊床", emoji="🛏️", w=HM_W, h=HM_H, ground=HM_G, float=True,
                       front=True, style="木框吊床",
                       desc="吸在窗邊的貓吊床，可以放在任何高度（不會掉下去）：貓咪會跳上去躺著、"
                            "踩踩布面，然後縮成一團睡午覺；太高的話會借別的平台一層一層跳上去。",
                       plats=[(22, 102, HM_PLAT_Y, "nest")], rim=HM_LIP - 4, acts=["nest"], cap=1, weight=1.1)
DRAW["hammock"] = draw_hammock
_style("hammock", "hammock_fluffy", "絨毛吸盤床", "#efe4d2", draw_hammock_fluffy, emoji="☁️",
       desc="奶油色羊羔絨的吸盤吊床，可以放在任何高度：貓咪會跳上去躺著踩踩，然後睡得很香。")
_style("hammock", "hammock_canvas", "條紋帆布床", "#f4a3b8", draw_hammock_canvas, emoji="🎀",
       desc="粉紅條紋的帆布吊床，上面掛著小愛心、兩頭有流蘇，可以放在任何高度：貓咪會跳上去躺著睡午覺。")


# ======================================================================== 自動喝水機（新玩具）
FT_W, FT_H, FT_G = 58, 62, 58
FT_WATER_Y = 46        # 盆子裡的水面（跟水碗差不多高，貓咪低頭剛好喝得到）
FT_D = FT_WATER_Y - 40  # 盆子上面的裝飾（花、貓頭、水箱）往下移多少
FT_DRINK_U = 29        # 貓咪低頭喝水的地方（畫布 x）


def _water_surface(p, cx, cy, rx, st, t):
    """盆子裡的水面 + 一圈一圈的漣漪"""
    _fill(p, _ellipse(cx, cy, rx, rx * 0.16), "#8fd0ff", "#3d7fb3", 0.9)
    rip = st.get("ripple", 0.0)
    p.setBrush(Qt.NoBrush)
    for k in range(2):
        ph = (t * 0.7 + k * 0.5) % 1.0
        rr = 3 + ph * (rx * 0.6 + 6 * rip)
        p.setPen(_pen(QColor(255, 255, 255, int(170 * (1 - ph))), 0.8))
        p.drawEllipse(QPointF(cx, cy), min(rr, rx - 1), min(rr, rx - 1) * 0.16)


def _stream(p, x0, y0, x1, y1, t, w=2.2):
    """一道流下來的水（上面有一點一點往下跑的亮光）"""
    path = QPainterPath()
    path.moveTo(x0, y0)
    path.quadTo((x0 + x1) / 2 + (x1 - x0) * 0.3, y0 - 2, x1, y1)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(QColor(143, 208, 255, 220), w))
    p.drawPath(path)
    for k in range(3):
        u = (t * 1.6 + k / 3) % 1.0
        pt = path.pointAtPercent(u)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 220))
        p.drawEllipse(pt, w * 0.35, w * 0.35)


def draw_fountain(p, st, t, layer):
    """花朵飲水機：薄荷綠的圓盆，中間一朵花，水從花心冒出來往四周流"""
    G = FT_G
    body, line = "#9fd9bf", "#2f6f55"
    _shadow(p, 29, G, 26)
    basin = QPainterPath()
    basin.moveTo(3, FT_WATER_Y - 2)
    basin.lineTo(55, FT_WATER_Y - 2)
    basin.quadTo(54, G - 4, 46, G)
    basin.lineTo(12, G)
    basin.quadTo(4, G - 4, 3, FT_WATER_Y - 2)
    basin.closeSubpath()
    _fill(p, basin, body, line, 1.5)
    _clip_lines(p, basin, QColor(255, 255, 255, 120), 2.2, [((8, FT_WATER_Y + 2), (20, FT_WATER_Y + 2))])
    _water_surface(p, 29, FT_WATER_Y - 2, 24, st, t)
    # 花莖 + 花瓣
    p.save()
    p.translate(0, FT_D)
    _fill(p, _rrect(26.5, 26, 5, 13, 2), "#7cc39a", line, 1.1)
    for k in range(6):
        a = math.radians(k * 60 + 10 * math.sin(t * 0.8))
        _fill(p, _ellipse(29 + 6 * math.cos(a), 22 + 3.2 * math.sin(a), 4.2, 3.0), "#ffffff", line, 1.0)
    _fill(p, _ellipse(29, 22, 3.4, 2.6), "#f6d77a", "#a07a20", 0.9)
    for d in (-1, 1):
        _stream(p, 29 + d * 2, 21, 29 + d * 15, FT_WATER_Y - 2 - FT_D, t + (0.3 if d > 0 else 0))
    p.setPen(Qt.NoPen)                      # 冒泡的水花
    p.setBrush(QColor(143, 208, 255, 200))
    bub = (t * 2.2) % 1.0
    p.drawEllipse(QPointF(29, 19 - 3 * bub), 1.4 * (1 - bub) + 0.3, 1.4 * (1 - bub) + 0.3)
    p.restore()
    # 正面的小水滴圖案
    _fill(p, _ellipse(29, (FT_WATER_Y + G) / 2 + 1, 2.2, 2.2), "#ffffff", line, 0.8)


def draw_fountain_ceramic(p, st, t, layer):
    """陶瓷貓臉飲水機：白色陶瓷碗，中間坐著一顆貓頭，水從貓咪的嘴巴流下來"""
    G = FT_G
    body, line, blue = "#f7f4ee", "#5f7a96", "#7f9fd6"
    _shadow(p, 29, G, 26)
    basin = QPainterPath()
    basin.moveTo(2, FT_WATER_Y - 2)
    basin.lineTo(56, FT_WATER_Y - 2)
    basin.cubicTo(56, G - 2, 46, G, 29, G)
    basin.cubicTo(12, G, 2, G - 2, 2, FT_WATER_Y - 2)
    basin.closeSubpath()
    _fill(p, basin, body, line, 1.5)
    _clip_lines(p, basin, QColor(blue), 1.4, [((2, FT_WATER_Y + 3.5), (56, FT_WATER_Y + 3.5))])
    _water_surface(p, 29, FT_WATER_Y - 2, 25, st, t)
    # 坐在中間的貓頭（藍色的耳朵、鬍子）
    p.save()
    p.translate(0, FT_D)
    head = _ellipse(29, 25, 10, 8.5)
    for d in (-1, 1):
        head = head.united(_poly([(29 + d * 9.5, 22), (29 + d * 8.2, 13), (29 + d * 3, 18)]))
    _fill(p, head, body, line, 1.3)
    for d in (-1, 1):
        _fill(p, _poly([(29 + d * 8.3, 19.5), (29 + d * 7.8, 15.5), (29 + d * 5, 18.4)]), blue, None, 0.1)
        p.setPen(_pen(line, 1.0))
        p.drawArc(QRectF(29 + d * 4.2 - 1.6, 23, 3.2, 2.4), 0, 180 * 16)
        p.setPen(_pen(blue, 0.7))
        p.drawLine(QPointF(29 + d * 6, 28), QPointF(29 + d * 11, 27))
        p.drawLine(QPointF(29 + d * 6, 29), QPointF(29 + d * 11, 29.6))
    _fill(p, _ellipse(29, 27, 1.3, 0.9), "#f4a3b8", "#9a4f63", 0.6)
    _stream(p, 29, 29.5, 31.5, FT_WATER_Y - 2 - FT_D, t, 2.0)
    p.restore()
    # 碗正面的小魚
    fy = (FT_WATER_Y + G) / 2 + 1.5
    fish = _ellipse(29, fy, 4.5, 2.4).united(_poly([(33, fy), (37, fy - 2.5), (37, fy + 2.5)]))
    _fill(p, fish, blue, line, 0.8)


def draw_fountain_tank(p, st, t, layer):
    """透明水箱飲水機：上面一個看得到水的水箱（泡泡往上冒），下面的盆子有藍色小燈"""
    G = FT_G
    body, line = "#b6a6de", "#4e4270"
    _shadow(p, 29, G, 26)
    p.save()
    p.translate(0, FT_D)
    tank = _rrect(14, 4, 30, 33, 7)
    _fill(p, tank, QColor(220, 240, 252, 170), "#5f8fae", 1.3)
    level = 13 + 2 * math.sin(t * 0.5)
    water = _rrect(15, level, 28, 37 - level - 1, 6)
    p.save()
    p.setClipPath(tank, Qt.IntersectClip)
    _fill(p, water, QColor(143, 208, 255, 190), "#3d7fb3", 0.8)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 200))
    for k in range(4):
        u = (t * 0.45 + k * 0.27) % 1.0
        y = 35 - u * (35 - level)
        p.drawEllipse(QPointF(21 + (k * 5) % 16 + math.sin(t * 3 + k), y), 1.3, 1.3)
    p.restore()
    p.setPen(_pen(QColor(255, 255, 255, 200), 1.6))
    p.drawLine(QPointF(18, 9), QPointF(18, 22))
    _fill(p, _rrect(24, 1, 10, 5, 2), body, line, 1.1)          # 蓋子
    p.restore()
    basin = QPainterPath()
    basin.moveTo(3, FT_WATER_Y - 2)
    basin.lineTo(55, FT_WATER_Y - 2)
    basin.quadTo(54, G - 3, 47, G)
    basin.lineTo(11, G)
    basin.quadTo(4, G - 3, 3, FT_WATER_Y - 2)
    basin.closeSubpath()
    _fill(p, basin, body, line, 1.5)
    _clip_lines(p, basin, QColor("#cdc1ec"), 2.0, [((3, FT_WATER_Y + 1.5), (55, FT_WATER_Y + 1.5))])
    _water_surface(p, 29, FT_WATER_Y - 2, 24, st, t)
    _stream(p, 29, 37 + FT_D, 36, FT_WATER_Y - 2, t, 1.8)
    glow = 150 + int(80 * math.sin(t * 2))
    _fill(p, _ellipse(29, (FT_WATER_Y + G) / 2 + 1, 2.4, 2.4), QColor(120, 200, 255, glow), "#2f5d8a", 0.8)


TOYS["fountain"] = dict(tint="#9fd9bf", name="自動喝水機", emoji="⛲", w=FT_W, h=FT_H, ground=FT_G, style="花朵款",
                        desc="會一直流動的循環飲水機，水永遠喝不完：貓咪口渴就會過來低頭喝水。"
                             "吃了乾乾會比較口渴，喝飽水也比較吃得下飯，飲食才會均衡。",
                        acts=["drink"], drink_u=FT_DRINK_U, cap=2, weight=0, fountain=True)
DRAW["fountain"] = draw_fountain
_style("fountain", "fountain_ceramic", "陶瓷貓臉款", "#7f9fd6", draw_fountain_ceramic, emoji="🐱",
       desc="白色陶瓷碗，中間坐著一顆貓頭，水從貓咪的嘴巴流下來：貓咪口渴就會過來喝水。")
_style("fountain", "fountain_tank", "透明水箱款", "#b6a6de", draw_fountain_tank, emoji="💧",
       desc="上面是看得到水的透明水箱，泡泡會往上冒，下面的盆子還有藍色小燈：貓咪口渴就會過來喝水。")


# ======================================================================== 充氣城堡（新玩具）
# 左邊是彈跳區（貓咪跳進去在彈跳墊上彈彈彈），右邊是溜滑梯（跳上塔頂，再從滑道溜下來）
# 三款共用同一個形狀：彈跳墊、塔頂、滑道的位置都一樣，只有顏色和裝飾不一樣
CS_W, CS_H, CS_G = 236, 156, 152
CS_FLOOR = 120          # 彈跳墊（貓咪的腳）
CS_TOP = 56             # 溜滑梯塔頂（貓咪的腳）
CS_WALL = 116           # 彈跳區前面那道牆的上緣
CS_SLIDE = ((168, 58), (192, 58), (200, 134), (226, 140))   # 滑道表面（貓咪溜下來的路線，三次貝茲曲線）


def castle_slide_pt(u):
    """滑道上 u（0~1）那一點的位置和斜率（玩具畫布座標）"""
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = CS_SLIDE
    m = 1 - u
    x = m ** 3 * x0 + 3 * m * m * u * x1 + 3 * m * u * u * x2 + u ** 3 * x3
    y = m ** 3 * y0 + 3 * m * m * u * y1 + 3 * m * u * u * y2 + u ** 3 * y3
    dx = 3 * m * m * (x1 - x0) + 6 * m * u * (x2 - x1) + 3 * u * u * (x3 - x2)
    dy = 3 * m * m * (y1 - y0) + 6 * m * u * (y2 - y1) + 3 * u * u * (y3 - y2)
    return x, y, math.degrees(math.atan2(dy, dx))


def _slide_curve(dy=0.0, rev=False):
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = CS_SLIDE
    path = QPainterPath()
    if rev:
        path.moveTo(x3, y3 + dy)
        path.cubicTo(x2, y2 + dy, x1, y1 + dy, x0, y0 + dy)
    else:
        path.moveTo(x0, y0 + dy)
        path.cubicTo(x1, y1 + dy, x2, y2 + dy, x3, y3 + dy)
    return path


def _puff(p, path, color, line, w=1.5, hi=None):
    """充氣的一塊：上面亮、下面暗的漸層＋描邊"""
    c = _tc(QColor(color))
    r = path.boundingRect()
    g = QLinearGradient(0, r.top(), 0, r.bottom())
    g.setColorAt(0, (_tc(QColor(hi)) if hi else c.lighter(118)))
    g.setColorAt(0.55, c)
    g.setColorAt(1, c.darker(112))
    p.setBrush(g)
    p.setPen(_pen(line, w))
    p.drawPath(path)


def _tube(p, path_line, width, color, line, shine=True):
    """沿著一條線畫一根充氣管子（描邊 → 本體 → 亮光）"""
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(line, width + 2.6))
    p.drawPath(path_line)
    p.setPen(_pen(color, width))
    p.drawPath(path_line)
    if shine:
        p.save()
        p.translate(0, -width * 0.22)
        p.setPen(_pen(QColor(255, 255, 255, 110), max(1.0, width * 0.25)))
        p.drawPath(path_line)
        p.restore()


def _hline(x0, x1, y):
    path = QPainterPath()
    path.moveTo(x0, y)
    path.lineTo(x1, y)
    return path


def _cloud(p, cx, cy, s=1.0, color="#ffffff", line="#9fb3c8"):
    c = _ellipse(cx, cy, 9 * s, 6 * s)
    for dx, dy, r in ((-8, 1, 5.5), (8, 1, 5.5), (-3, -4, 6), (4, -4, 5.5)):
        c = c.united(_ellipse(cx + dx * s, cy + dy * s, r * s, r * s))
    _puff(p, c, color, line, 1.1)


def _castle_mat(p, st, pal):
    """彈跳墊：貓咪踩下去會凹一塊"""
    dip = st.get("dip", 0.0) * 5.0
    du = st.get("dip_u", 70.0)
    mat = QPainterPath()
    mat.moveTo(12, CS_FLOOR - 4)
    n = 24
    for k in range(n + 1):
        x = 12 + (122 - 12) * k / n
        y = CS_FLOOR - 4 + dip * math.exp(-((x - du) / 16.0) ** 2)
        mat.lineTo(x, y)
    mat.lineTo(122, CS_FLOOR + 8)
    mat.lineTo(12, CS_FLOOR + 8)
    mat.closeSubpath()
    _puff(p, mat, pal["mat"], pal["line"], 1.2)
    p.save()
    p.setClipPath(mat, Qt.IntersectClip)
    p.setPen(_pen(QColor(255, 255, 255, 90), 1.2))
    for k in range(1, 6):
        x = 12 + k * 18
        p.drawLine(QPointF(x, CS_FLOOR - 6), QPointF(x - 3, CS_FLOOR + 8))
    p.restore()


def _draw_castle(p, st, t, layer, pal, back_deco, front_deco):
    line = pal["line"]
    G = CS_G
    if layer == "all":
        _shadow(p, 118, G, 116)
        # ---- 彈跳區的背板（中間有圖案）
        panel = _rrect(10, 40, 118, 82, 10)
        _puff(p, panel, pal["panel"], line, 1.4)
        # ---- 溜滑梯：塔、側面的大斜坡
        tower = _rrect(130, CS_TOP - 2, 42, G - CS_TOP + 2, 6)
        _puff(p, tower, pal["tower"], line, 1.5)
        for k in range(5):                           # 塔正面的階梯（一格一格鼓起來）
            y = CS_TOP + 14 + k * 16
            _tube(p, _hline(138, 164, y), 6, pal["step"], line)
        wedge = _slide_curve(4)
        wedge.lineTo(228, G)
        wedge.lineTo(168, G)
        wedge.closeSubpath()
        _puff(p, wedge, pal["slide"], line, 1.5)
        p.save()
        p.setClipPath(wedge, Qt.IntersectClip)
        p.setPen(_pen(QColor(255, 255, 255, 70), 2.0))
        for k in range(1, 5):
            x = 168 + k * 14
            p.drawLine(QPointF(x, 40), QPointF(x, G))
        p.restore()
        # 塔頂後面的扶手、滑道後面那根管子、滑道表面
        _tube(p, _hline(132, 170, CS_TOP - 18), 9, pal["rail"], line)
        for x in (132, 170):
            _tube(p, _hline(x, x + 0.1, CS_TOP - 18), 9, pal["rail"], line)
            post = _rrect(x - 4.5, CS_TOP - 20, 9, 22, 4.5)
            _puff(p, post, pal["rail"], line, 1.3)
        _tube(p, _slide_curve(-6), 7, pal["rail"], line)
        lane = _slide_curve(-3)
        lane.connectPath(_slide_curve(5, rev=True))
        lane.closeSubpath()
        _puff(p, lane, pal["lane"], line, 1.3)
        back_deco(p, st, t)
        # ---- 塔頂的平台
        _puff(p, _rrect(130, CS_TOP - 2, 42, 8, 4), pal["tower"], line, 1.3)
        _castle_mat(p, st, pal)
    # ======== 前面（擋在貓咪前面）：彈跳區的前牆、兩邊的柱子、塔頂前緣、滑道前面那根管子
    wall = _rrect(4, CS_WALL + 2, 132, G - CS_WALL - 2, 8)
    _puff(p, wall, pal["base"], line, 1.6)
    p.save()
    p.setClipPath(wall, Qt.IntersectClip)
    p.setPen(_pen(QColor(pal["base"]).darker(118), 1.2))
    for k in range(1, 6):
        x = 4 + k * 22
        p.drawLine(QPointF(x, CS_WALL + 6), QPointF(x, G))
    p.restore()
    _tube(p, _hline(8, 132, CS_WALL + 3), 8, pal["trim"], line)
    for x in (10, 130):                              # 兩邊的柱子，頂端一顆球
        col = _rrect(x - 7, 34, 14, G - 34, 7)
        _puff(p, col, pal["pillar"], line, 1.5)
        _puff(p, _ellipse(x, 30, 9, 9), pal["ball"], line, 1.4)
        _fill(p, _ellipse(x - 3, 27, 2.4, 1.6), QColor(255, 255, 255, 170), QColor(0, 0, 0, 0), 0.1)
    _tube(p, _hline(134, 168, CS_TOP + 3), 7, pal["trim"], line)
    _tube(p, _slide_curve(6), 7, pal["rail"], line)
    front_deco(p, st, t)


# ---------- 三款的裝飾
def _unicorn_back(p, st, t):
    """彩虹獨角獸：背板上的彩虹拱門、雲朵、塔頂的獨角和星星"""
    for k, c in enumerate(("#ff8fb1", "#ffd36b", "#8fe3c8", "#9fb7ff")):
        arch = QPainterPath()
        r = 46 - k * 6
        arch.moveTo(69 - r, 118)
        arch.arcTo(QRectF(69 - r, 72 - r, 2 * r, 2 * r), 180, -180)
        p.setBrush(Qt.NoBrush)
        p.setPen(_pen("#6d5aa8", 7.4))
        p.drawPath(arch)
        p.setPen(_pen(c, 5.4))
        p.drawPath(arch)
    _cloud(p, 26, 108, 1.0)
    _cloud(p, 112, 108, 1.0)
    _cloud(p, 60, 50, 0.7)
    horn = _poly([(146, CS_TOP - 24), (151, CS_TOP - 46), (156, CS_TOP - 24)])
    _puff(p, horn, "#ffd36b", "#a0761c", 1.2)
    p.setPen(_pen("#e0a92a", 1.0))
    for k in range(3):
        y = CS_TOP - 28 - k * 6
        p.drawLine(QPointF(147 + k * 1.2, y), QPointF(155 - k * 1.2, y - 2))
    tw = 0.5 + 0.5 * math.sin(t * 3)
    _puff(p, _star(196, 40, 7 + tw, 5, 0.5), "#ffe066", "#b08a14", 1.2)


def _unicorn_front(p, st, t):
    for x, c in ((34, "#ff8fb1"), (70, "#9fb7ff"), (106, "#8fe3c8")):
        _puff(p, _star(x, CS_WALL + 18, 5, 5, 0.5), c, "#6d5aa8", 1.0)


def _castle_back(p, st, t):
    """粉紅城堡：背板上的城門和窗戶、柱子上的尖塔和旗子、愛心"""
    gate = QPainterPath()
    gate.moveTo(52, 118)
    gate.lineTo(52, 86)
    gate.arcTo(QRectF(52, 70, 34, 32), 180, -180)
    gate.lineTo(86, 118)
    gate.closeSubpath()
    _puff(p, gate, "#c58bd6", "#7a3f8f", 1.3)
    p.setPen(_pen("#a46cb8", 1.0))
    for x in (60, 69, 78):
        p.drawLine(QPointF(x, 80), QPointF(x, 118))
    for x in (28, 110):
        win = _rrect(x - 7, 60, 14, 18, 7)
        _puff(p, win, "#fff3a8", "#9b6a1c", 1.1)
    _puff(p, _heart(69, 54, 6), "#ff6f9a", "#a3324f", 1.1)
    roof = _poly([(128, CS_TOP - 20), (151, CS_TOP - 50), (174, CS_TOP - 20)])
    _puff(p, roof, "#b38ce6", "#5e3c8f", 1.3)
    p.setPen(_pen("#7a5a32", 1.2))
    p.drawLine(QPointF(151, CS_TOP - 50), QPointF(151, CS_TOP - 62))
    wave = 2 * math.sin(t * 4)
    _fill(p, _poly([(151, CS_TOP - 62), (162, CS_TOP - 58 + wave), (151, CS_TOP - 54)]), "#ff6f9a", "#a3324f", 1.0)


def _castle_front(p, st, t):
    for x in (10, 130):                             # 柱子上的尖屋頂
        roof = _poly([(x - 10, 30), (x, 8), (x + 10, 30)])
        _puff(p, roof, "#b38ce6", "#5e3c8f", 1.2)
    for x in (34, 70, 106):
        _puff(p, _heart(x, CS_WALL + 19, 4.6), "#ff8fb1", "#a3324f", 1.0)


def _ocean_back(p, st, t):
    """藍色海洋：背板上的波浪、魚、泡泡，塔頂上一隻會噴水的鯨魚"""
    p.save()
    p.setClipPath(_rrect(10, 40, 118, 82, 10), Qt.IntersectClip)
    for k, c in enumerate(("#8fd6ff", "#5ab8f0")):
        wv = QPainterPath()
        y0 = 92 + k * 12
        wv.moveTo(10, 130)
        wv.lineTo(10, y0)
        for i in range(9):
            x = 10 + i * 14
            wv.quadTo(x + 7, y0 - 6 + 2 * math.sin(t * 2 + i + k), x + 14, y0)
        wv.lineTo(128, 130)
        wv.closeSubpath()
        _fill(p, wv, c, "#2f6fa8", 1.0)
    p.restore()
    for (x, y, c) in ((34, 64, "#ffb347"), (96, 74, "#ff8fb1")):
        fish = _ellipse(x, y, 7, 4.5).united(_poly([(x - 6, y), (x - 12, y - 4.5), (x - 12, y + 4.5)]))
        _puff(p, fish, c, "#8a4a1c", 1.0)
        _fill(p, _ellipse(x + 3.5, y - 1, 1, 1), "#2a2a2a", "#2a2a2a", 0.4)
    for k in range(4):                                # 泡泡往上飄
        u = (t * 0.3 + k * 0.25) % 1.0
        x = 54 + k * 9 + 2 * math.sin(t * 2 + k)
        y = 86 - u * 40
        p.setBrush(Qt.NoBrush)
        p.setPen(_pen(QColor(255, 255, 255, int(200 * (1 - u))), 1.0))
        p.drawEllipse(QPointF(x, y), 2.2, 2.2)
    whale = _ellipse(151, CS_TOP - 28, 22, 11).united(
        _poly([(129, CS_TOP - 30), (120, CS_TOP - 42), (124, CS_TOP - 26), (118, CS_TOP - 20)]))
    _puff(p, whale, "#4f9be0", "#1f4f80", 1.3)
    belly = _ellipse(154, CS_TOP - 23, 15, 5)
    _fill(p, belly, "#d8f1ff", "#1f4f80", 0.9)
    _fill(p, _ellipse(163, CS_TOP - 31, 1.6, 1.6), "#1a2a3a", "#1a2a3a", 0.4)
    _fill(p, _ellipse(166, CS_TOP - 27, 2.2, 1.3), QColor(255, 140, 160, 150), QColor(0, 0, 0, 0), 0.1)
    sp = 0.5 + 0.5 * math.sin(t * 2.5)                  # 噴水
    p.setPen(_pen("#8fd6ff", 2.0))
    for dx in (-5, 0, 5):
        p.drawLine(QPointF(156, CS_TOP - 39), QPointF(156 + dx * (1 + sp * 0.3), CS_TOP - 48 - sp * 4))


def _ocean_front(p, st, t):
    for x in (10, 130):
        _fill(p, _ellipse(x, 22, 3, 3), QColor(255, 255, 255, 200), "#2f6fa8", 0.8)
    for x in (34, 70, 106):
        sh = _ellipse(x, CS_WALL + 19, 5, 4).united(_poly([(x - 4, CS_WALL + 21), (x, CS_WALL + 26), (x + 4, CS_WALL + 21)]))
        _puff(p, sh, "#ffe0b8", "#a06a3a", 1.0)


PAL_UNICORN = dict(line="#3f4f8f", panel="#a8ecef", base="#4f86d9", trim="#ffd84f", pillar="#ff9fc4",
                   ball="#ffd84f", tower="#4f86d9", step="#8fe3ff", slide="#5ccfd0", rail="#ffd84f",
                   lane="#ff9f43", mat="#7fe0d0")
PAL_CASTLE = dict(line="#8a3f63", panel="#ffe0ec", base="#f58fb3", trim="#ffffff", pillar="#ffc4d8",
                  ball="#b38ce6", tower="#f58fb3", step="#ffd6e6", slide="#c7a6f5", rail="#ffffff",
                  lane="#ff9fc4", mat="#ffd6e6")
PAL_OCEAN = dict(line="#1f4f80", panel="#d6f2ff", base="#2f78c4", trim="#ffffff", pillar="#5ab8f0",
                 ball="#ffffff", tower="#2f78c4", step="#8fd6ff", slide="#2ec4b6", rail="#ffffff",
                 lane="#7fe3ff", mat="#9fe7ff")


def draw_castle(p, st, t, layer):
    _draw_castle(p, st, t, layer, PAL_UNICORN, _unicorn_back, _unicorn_front)


def draw_castle_pink(p, st, t, layer):
    _draw_castle(p, st, t, layer, PAL_CASTLE, _castle_back, _castle_front)


def draw_castle_ocean(p, st, t, layer):
    _draw_castle(p, st, t, layer, PAL_OCEAN, _ocean_back, _ocean_front)


TOYS["castle"] = dict(tint="#4f86d9", name="充氣城堡", emoji="🏰", w=CS_W, h=CS_H, ground=CS_G, front=True,
                      style="彩虹獨角獸",
                      desc="軟綿綿的充氣城堡：貓咪會跳進彈跳區彈彈彈，也會爬上塔頂，從溜滑梯咻～地溜下來。",
                      plats=[(30, 110, CS_FLOOR, "bounce"), (136, 166, CS_TOP, "slidetop")],
                      acts=["bounce", "bounce", "slide", "slide"], cap=2, weight=1.2, default_size=1.6)
DRAW["castle"] = draw_castle
_style("castle", "castle_pink", "粉紅城堡", "#f58fb3", draw_castle_pink, emoji="👑",
       desc="粉紅色的公主城堡，有尖尖的屋頂和小旗子：貓咪會在裡面彈彈彈，再從紫色溜滑梯溜下來。")
_style("castle", "castle_ocean", "藍色海洋", "#2f78c4", draw_castle_ocean, emoji="🐳",
       desc="藍色海洋風的充氣城堡，塔頂有一隻會噴水的鯨魚：貓咪會在浪花裡彈跳，再從滑水道溜下來。")


# 第二批新玩具（泡泡機、魚缸、窗台觀景台、滑板、鞦韆）
import toy_extra  # noqa: E402,F401
