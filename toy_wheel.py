"""
toy_wheel.py — 貓跑步機（三款重畫）：薄荷靜音跑輪、北歐原木跑輪、草莓甜甜圈跑輪

三款輪子的圓心、大小、貓咪跑的那條線都跟原本一樣（WHEEL_C / WHEEL_R / WHEEL_IN、平台 y=113），
所以貓咪的跑法不用改，只換長相。toy_extra.py 會 import 這個檔案，蓋掉原本 wheel / wheel_white / wheel_candy 的畫法。
st["spin"] = 輪子轉了幾度（跑道紋路、輪框上的裝飾都跟著轉）。
"""
import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QPainterPath, QColor

from toy_render import TOYS, DRAW, _pen, _fill, _rrect, _ellipse, _poly, _shadow, _tc
from toy_render import WHEEL_C, WHEEL_R, WHEEL_IN, WHEEL_BACK

G = TOYS["wheel"]["ground"]
CX, CY = WHEEL_C
BX, BY = CX + WHEEL_BACK[0], CY + WHEEL_BACK[1]


def _circle(cx, cy, r):
    path = QPainterPath()
    path.addEllipse(QPointF(cx, cy), r, r)
    return path


def _ring(cx, cy, r1, r2):
    return _circle(cx, cy, r1).subtracted(_circle(cx, cy, r2))


def _pt(r, deg, cx=CX, cy=CY):
    a = math.radians(deg)
    return QPointF(cx + r * math.cos(a), cy + r * math.sin(a))


def _arc(p, r, a0, a1, color, w, cx=CX, cy=CY):
    """沿著圓畫一段弧（角度：0 = 右邊，順時針往下）"""
    path = QPainterPath()
    n = max(2, int(abs(a1 - a0) / 4))
    for k in range(n + 1):
        q = _pt(r, a0 + (a1 - a0) * k / n, cx, cy)
        if k == 0:
            path.moveTo(q)
        else:
            path.lineTo(q)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(color, w))
    p.drawPath(path)


def _track_path():
    """看得到的那一彎跑道（前面那圈的內圈 減掉 後面那圈的內圈）"""
    return _circle(CX, CY, WHEEL_IN).subtracted(_circle(BX, BY, WHEEL_IN))


def _clipped(p, path, fn):
    p.save()
    p.setClipPath(path, Qt.IntersectClip)
    fn()
    p.restore()


def _extrude(p, path, side, line, depth=WHEEL_BACK):
    """底座的厚度：把底座往後面（右上，跟輪子後面那圈同一個方向）推出去，畫出斜斜的側面。
    要在輪子之前畫，輪子才會蓋在底座上面"""
    dx, dy = depth
    n = 12
    p.setPen(Qt.NoPen)
    p.setBrush(_tc(QColor(side)))
    for k in range(n, 0, -1):
        p.drawPath(path.translated(dx * k / n, dy * k / n))
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(line, 1.4))
    p.drawPath(path.translated(dx, dy))
    # 側面的轉角線：底座每個轉角往後拉一條線
    pts = [path.elementAt(i) for i in range(path.elementCount())]
    return pts


def _edges(p, pts, line, w=1.2, depth=WHEEL_BACK):
    p.setPen(_pen(line, w))
    for q in pts:
        p.drawLine(QPointF(q[0], q[1]), QPointF(q[0] + depth[0], q[1] + depth[1]))


def _paw(p, x, y, s, color, line=None, rot=0.0):
    """小肉球（一顆大的 + 三顆小的）"""
    p.save()
    p.translate(x, y)
    p.rotate(rot)
    p.scale(s, s)
    _fill(p, _ellipse(0, 1.2, 2.3, 1.9), color, line or color, 0.3)
    for dx, dy in ((-2.2, -1.6), (0, -2.6), (2.2, -1.6)):
        _fill(p, _ellipse(dx, dy, 0.95, 1.1), color, line or color, 0.3)
    p.restore()


# ======================================================================== 1. 薄荷靜音跑輪（照參考圖）
MINT = "#a9dccb"
MINT_D = "#86c2ae"
MINT_L = "#d3f0e5"
MINT_LINE = "#3f7d6c"
FELT = "#55595f"


def _mint_cradle():
    """底座：托住輪子下面的弧形座，兩端往外收成一片貼地的底板"""
    path = QPainterPath()
    path.moveTo(_pt(WHEEL_R + 1, 130))
    n = 20
    for k in range(1, n + 1):                      # 上緣貼著輪子
        path.lineTo(_pt(WHEEL_R + 1, 130 - 80 * k / n))
    q = _pt(WHEEL_R + 1, 50)
    path.cubicTo(QPointF(q.x() + 5, q.y() + 6), QPointF(110, G - 12), QPointF(122, G - 6))
    path.quadTo(QPointF(126, G), QPointF(119, G))
    path.lineTo(QPointF(15, G))
    path.quadTo(QPointF(6, G), QPointF(10, G - 6))
    q = _pt(WHEEL_R + 1, 130)
    path.cubicTo(QPointF(24, G - 12), QPointF(q.x() - 5, q.y() + 6), q)
    path.closeSubpath()
    return path


def draw_wheel_mint(p, st, t, layer):
    spin = st.get("spin", 0.0)
    if layer == "all":
        _shadow(p, 72, G, 64)
        _extrude(p, _mint_cradle(), MINT_D, MINT_LINE)       # 底座的斜側面（厚度）
        _edges(p, [(122, G - 6), (119, G)], MINT_LINE)
        # 後面那圈輪框（比較暗）
        _fill(p, _ring(BX, BY, WHEEL_R, WHEEL_IN), MINT_D, MINT_LINE, 1.4)
        # 深灰色的毛氈跑道
        track = _track_path()
        _fill(p, track, FELT, "#2f3237", 1.0)

        def felt():
            p.setPen(Qt.NoPen)
            p.setBrush(_tc(QColor(255, 255, 255, 26)))
            for k in range(60):                    # 毛氈的小點點，跟著轉
                a = spin + k * 6
                r = WHEEL_IN - 3 - (k * 7 % 9)
                q = _pt(r, a)
                p.drawEllipse(q, 0.8, 0.8)
            p.setPen(_pen(QColor(255, 255, 255, 40), 1.6))
            for k in range(12):                    # 接縫
                a = spin + k * 30
                p.drawLine(_pt(WHEEL_IN - 14, a), _pt(WHEEL_IN + 2, a))
            p.setPen(_pen(QColor(0, 0, 0, 60), 3))  # 靠後面那圈的陰影
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(BX, BY), WHEEL_IN + 1, WHEEL_IN + 1)
        _clipped(p, track, felt)
    # ---- 前面那圈輪框
    ring = _ring(CX, CY, WHEEL_R, WHEEL_IN)
    _fill(p, ring, MINT, MINT_LINE, 1.6)
    _clipped(p, ring, lambda: (_arc(p, WHEEL_R - 2.5, 190, 300, MINT_L, 2.6),        # 左上的亮面
                               _arc(p, WHEEL_R - 2.5, 20, 120, MINT_D, 2.6),         # 右下的暗面
                               _arc(p, WHEEL_IN + 1.5, 0, 360, MINT_D, 1.2)))         # 內緣的倒角
    for k in range(8):                              # 側板的小螺絲，跟著轉
        q = _pt((WHEEL_R + WHEEL_IN) / 2, spin + k * 45)
        _fill(p, _ellipse(q.x(), q.y(), 1.1, 1.1), MINT_L, MINT_LINE, 0.6)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(MINT_LINE, 1.6))
    p.drawPath(ring)
    # ---- 底座
    cr = _mint_cradle()
    _fill(p, cr, MINT, MINT_LINE, 1.6)
    _clipped(p, cr, lambda: (_arc(p, WHEEL_R + 4, 54, 126, MINT_L, 2.2),
                             p.setPen(_pen(MINT_D, 3)), p.drawLine(QPointF(4, G - 2), QPointF(130, G - 2))))
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(MINT_LINE, 1.6))
    p.drawPath(cr)
    # 煞車小輪
    _fill(p, _ellipse(116, G - 5, 5.2, 5.2), "#8d949c", "#3b4047", 1.3)
    _fill(p, _ellipse(116, G - 5, 1.8, 1.8), "#d7dbe0", "#3b4047", 0.8)


# ======================================================================== 2. 北歐原木跑輪（發揮）
BIRCH = "#ecd3a4"
BIRCH_D = "#d2ae74"
BIRCH_L = "#f8ead0"
BIRCH_LINE = "#7b5730"
SLAT = "#d9b884"


def _birch_back(p):
    """後面那組腳架、底板的厚度（在輪子後面）"""
    dx, dy = WHEEL_BACK
    for x0, deg in ((20, 128), (114, 52)):
        q = _pt(WHEEL_R - 1, deg, BX, BY)
        leg = _poly([(x0 - 5 + dx, G - 8 + dy), (x0 + 5 + dx, G - 8 + dy), (q.x() + 4, q.y()), (q.x() - 4, q.y())])
        _fill(p, leg, BIRCH_D, BIRCH_LINE, 1.4)
    _extrude(p, _rrect(8, G - 10, 118, 10, 4), BIRCH_D, BIRCH_LINE)
    _edges(p, [(124, G - 9)], BIRCH_LINE)


def _birch_stand(p):
    # 兩支斜腳（A 字架）＋ 中間的軸心板 ＋ 一塊貼地的厚底板
    for x0, deg in ((20, 128), (114, 52)):          # 腳從地上斜斜撐到輪子外緣的下半部（不擋到裡面的貓）
        q = _pt(WHEEL_R - 1, deg)
        leg = _poly([(x0 - 5, G - 8), (x0 + 5, G - 8), (q.x() + 4, q.y()), (q.x() - 4, q.y())])
        _fill(p, leg, BIRCH, BIRCH_LINE, 1.5)
        p.setPen(_pen(BIRCH_D, 1.0))
        p.drawLine(QPointF(x0, G - 10), QPointF(q.x(), q.y() + 2))
        _fill(p, _ellipse(q.x(), q.y() + 1, 3.2, 3.2), BIRCH_D, BIRCH_LINE, 1.2)   # 軸承
    _fill(p, _rrect(30, 128, 74, 6, 3), BIRCH_D, BIRCH_LINE, 1.4)        # 橫桿（在輪子下面）
    base = _rrect(8, G - 10, 118, 10, 4)
    _fill(p, base, BIRCH, BIRCH_LINE, 1.6)
    _clipped(p, base, lambda: (p.setPen(_pen(BIRCH_L, 1.6)), p.drawLine(QPointF(12, G - 8), QPointF(122, G - 8)),
                               p.setPen(_pen(BIRCH_D, 1.0)),
                               [p.drawLine(QPointF(x, G - 10), QPointF(x + 4, G)) for x in (30, 58, 86, 110)]))
    # 前面的小燈牌：一塊圓角木牌刻了一隻貓
    tag = _rrect(54, G - 20, 26, 12, 4)
    _fill(p, tag, BIRCH_L, BIRCH_LINE, 1.2)
    cat = QPainterPath()
    cat.moveTo(61, G - 11)
    cat.lineTo(61, G - 15.5)
    cat.lineTo(62.5, G - 17.5)
    cat.lineTo(64, G - 15.8)
    cat.lineTo(66, G - 15.8)
    cat.lineTo(67.5, G - 17.5)
    cat.lineTo(69, G - 15.5)
    cat.lineTo(69, G - 11)
    cat.closeSubpath()
    _fill(p, cat, BIRCH_D, BIRCH_LINE, 0.8)
    p.setPen(_pen(BIRCH_D, 1.6))
    p.drawLine(QPointF(71, G - 12), QPointF(75, G - 15))


def draw_wheel_birch(p, st, t, layer):
    spin = st.get("spin", 0.0)
    if layer == "all":
        _shadow(p, 72, G, 62)
        _birch_back(p)
        _fill(p, _ring(BX, BY, WHEEL_R, WHEEL_IN), BIRCH_D, BIRCH_LINE, 1.4)
        track = _track_path()
        _fill(p, track, SLAT, BIRCH_LINE, 1.0)

        def slats():                                # 一條一條的木條跑道，跟著轉
            p.setPen(_pen(BIRCH_LINE, 1.0))
            for k in range(30):
                a = spin + k * 12
                p.drawLine(_pt(WHEEL_IN - 16, a), _pt(WHEEL_IN + 2, a))
            p.setPen(_pen(BIRCH_L, 1.0))
            for k in range(30):
                a = spin + k * 12 + 2.5
                p.drawLine(_pt(WHEEL_IN - 16, a), _pt(WHEEL_IN + 2, a))
            p.setPen(_pen(QColor(0, 0, 0, 50), 3))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(BX, BY), WHEEL_IN + 1, WHEEL_IN + 1)
        _clipped(p, track, slats)
    ring = _ring(CX, CY, WHEEL_R, WHEEL_IN)
    _fill(p, ring, BIRCH, BIRCH_LINE, 1.6)

    def grain():
        _arc(p, WHEEL_R - 2.5, 190, 300, BIRCH_L, 2.4)
        for k in range(10):                          # 拼接的木塊，每塊都有一條木紋
            a = spin + k * 36
            p.setPen(_pen(BIRCH_D, 1.3))
            p.drawLine(_pt(WHEEL_IN, a), _pt(WHEEL_R, a))
            _arc(p, (WHEEL_R + WHEEL_IN) / 2 + (1.5 if k % 2 else -1.5), a + 7, a + 26, BIRCH_D, 0.9)
    _clipped(p, ring, grain)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(BIRCH_LINE, 1.6))
    p.drawPath(ring)
    _birch_stand(p)


# ======================================================================== 3. 草莓甜甜圈跑輪（發揮：可愛風）
DOUGH = "#f2cf98"
DOUGH_D = "#d9a865"
DOUGH_LINE = "#8a5a32"
ICING = "#f8a9c6"
ICING_L = "#ffd4e4"
CREAM = "#fff3e6"
SPRINKLES = ("#ffffff", "#8fd3ef", "#ffe07a", "#a8e3b8", "#c7a8f0")


def _icing_path():
    """前面那圈上的草莓糖霜：蓋住外面那一大半，內緣是一滴一滴往內流的波浪"""
    path = QPainterPath()
    n = 120
    for k in range(n + 1):
        a = k * 360 / n
        r = WHEEL_IN + 3.2 + 2.6 * math.sin(math.radians(a * 9))
        if k == 0:
            path.moveTo(_pt(r, a))
        else:
            path.lineTo(_pt(r, a))
    path.closeSubpath()
    return _circle(CX, CY, WHEEL_R - 1.6).subtracted(path)


def _paw_foot(p, x, flip, dark=False):
    """粉紅色的大貓掌腳（dark = 後面那隻，顏色暗一點）"""
    s = -1 if flip else 1
    c = "#e488aa" if dark else ICING
    _fill(p, _ellipse(x, G - 6, 15, 7), c, DOUGH_LINE, 1.5)
    for dx, dy in ((-9, -10.5), (-3, -13), (3, -13), (9, -10.5)):
        _fill(p, _ellipse(x + dx * s, G + dy, 3.4, 3.4), c, DOUGH_LINE, 1.2)
    if not dark:
        _fill(p, _ellipse(x, G - 5, 7, 3.6), ICING_L, ICING_L, 0.2)


def draw_wheel_donut(p, st, t, layer):
    spin = st.get("spin", 0.0)
    if layer == "all":
        _shadow(p, 72, G, 62)
        _extrude(p, _donut_stand(), "#f1d9c2", DOUGH_LINE)            # 座子的斜側面
        _edges(p, [(104, G - 9)], DOUGH_LINE)
        for x, f in ((30, False), (106, True)):                        # 後面那兩隻貓掌腳
            p.save()
            p.translate(*WHEEL_BACK)
            _paw_foot(p, x, f, dark=True)
            p.restore()
        _fill(p, _ring(BX, BY, WHEEL_R, WHEEL_IN), DOUGH_D, DOUGH_LINE, 1.4)
        track = _track_path()
        _fill(p, track, CREAM, DOUGH_LINE, 1.0)

        def paws():                                  # 奶油色跑道上一圈粉紅腳印，跟著轉
            for k in range(14):
                a = spin + k * (360 / 14)
                q = _pt(WHEEL_IN - 4.5, a)
                _paw(p, q.x(), q.y(), 0.9, ICING, None, a + 90)
            p.setPen(_pen(QColor(150, 90, 60, 45), 3))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(BX, BY), WHEEL_IN + 1, WHEEL_IN + 1)
        _clipped(p, track, paws)
    ring = _ring(CX, CY, WHEEL_R, WHEEL_IN)
    _fill(p, ring, DOUGH, DOUGH_LINE, 1.6)
    p.save()                                         # 糖霜和彩色糖粒一起轉
    p.translate(CX, CY)
    p.rotate(spin)
    p.translate(-CX, -CY)
    ic = _icing_path()
    _fill(p, ic, ICING, "#c9688c", 1.1)
    _clipped(p, ic, lambda: _arc(p, WHEEL_R - 4, 195, 290, ICING_L, 2.6))
    for k in range(22):
        a = k * (360 / 22) + (k * 37 % 11)
        r = (WHEEL_R + WHEEL_IN) / 2 + 1.5 + (k * 5 % 3) - 1
        q = _pt(r, a)
        ang = (k * 53) % 180
        p.setPen(_pen(SPRINKLES[k % len(SPRINKLES)], 1.8))
        dx, dy = 1.6 * math.cos(math.radians(ang)), 1.6 * math.sin(math.radians(ang))
        p.drawLine(QPointF(q.x() - dx, q.y() - dy), QPointF(q.x() + dx, q.y() + dy))
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(DOUGH_LINE, 1.6))
    p.drawPath(ring)
    # 底座：奶油色的雲朵座 + 兩隻粉紅貓掌腳 + 一個蝴蝶結
    stand = _donut_stand()
    _fill(p, stand, CREAM, DOUGH_LINE, 1.6)
    _clipped(p, stand, lambda: _arc(p, WHEEL_R + 4, 64, 116, "#ffffff", 2.2))
    _paw_foot(p, 30, False)
    _paw_foot(p, 106, True)
    _bow(p)


def _donut_stand():
    stand = QPainterPath()
    stand.moveTo(_pt(WHEEL_R + 1, 120))
    for k in range(1, 21):
        stand.lineTo(_pt(WHEEL_R + 1, 120 - 60 * k / 20))
    stand.cubicTo(QPointF(106, 122), QPointF(112, G - 12), QPointF(104, G - 9))
    stand.lineTo(QPointF(32, G - 9))
    stand.cubicTo(QPointF(24, G - 12), QPointF(30, 122), _pt(WHEEL_R + 1, 120))
    stand.closeSubpath()
    return stand


def _bow(p):
    bow = QPainterPath()
    bx, by = 68, 133
    bow.moveTo(bx, by)
    bow.cubicTo(bx - 4, by - 7, bx - 12, by - 5, bx - 11, by)
    bow.cubicTo(bx - 12, by + 5, bx - 4, by + 7, bx, by)
    bow.cubicTo(bx + 4, by - 7, bx + 12, by - 5, bx + 11, by)
    bow.cubicTo(bx + 12, by + 5, bx + 4, by + 7, bx, by)
    _fill(p, bow, ICING, "#c9688c", 1.2)
    _fill(p, _ellipse(bx, by, 2.6, 2.6), ICING_L, "#c9688c", 1.0)


# ======================================================================== 換上新的三款
_NEW = {
    "wheel": ("薄荷靜音", "#a9dccb", "🌿", draw_wheel_mint,
              "薄荷綠的靜音大跑輪，裡面鋪深灰毛氈，下面是托住輪子的弧形底座：貓咪會跳進去狂奔，輪子跟著轉，跑累了就休息或跳出來。"),
    "wheel_white": ("北歐原木", "#ecd3a4", "🪵", draw_wheel_birch,
                    "樺木拼接的輪框、一條一條木條跑道，A 字腳架和刻了小貓的木牌：貓咪會跳進去狂奔，輪子跟著轉，跑累了就休息或跳出來。"),
    "wheel_candy": ("草莓甜甜圈", "#f8a9c6", "🍩", draw_wheel_donut,
                    "淋了草莓糖霜、撒滿彩色糖粒的甜甜圈跑輪，跑道上有一圈粉紅腳印，底下是兩隻貓掌腳：貓咪會跳進去狂奔，糖霜跟著轉。"),
}
for _k, (_name, _tint, _emoji, _draw, _desc) in _NEW.items():
    TOYS[_k].update(style=_name, tint=_tint, emoji=_emoji, desc=_desc)
    DRAW[_k] = _draw
