"""
food_render.py — 用程式畫貓咪的食物（不需要任何圖檔）

和玩具一樣用「畫布單位」，ground 是地面那條線。
value = 整份吃完能補多少飽足度（0~100），bites = 分幾口吃完。
moist = 整份吃完水分會變多少（乾乾會口渴是負的，濕食、水是正的）。
act = 吃的樣子：eat 低頭吃、drink 低頭喝、lick 坐著舔。
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPixmap, QLinearGradient, QRadialGradient

from toy_render import _pen, _fill, _rrect, _ellipse, _poly, _shadow, _clip_lines

FOODS = {
    "can": dict(name="貓罐罐", emoji="🥫", w=40, h=30, ground=27, value=35, bites=3, bite_secs=1.6, act="eat",
                eat_u=20, tag="人氣 No.1",
                moist=12, desc="一打開就香噴噴的鮪魚罐罐，聽到開罐聲貓咪就會衝過來。",
                say=["喀滋喀滋", "（大口吃）", "罐罐～♥"], done=["罐罐最棒了！", "好好吃～♥", "還要！"]),
    "kibble": dict(name="飼料一碗", emoji="🥣", w=46, h=24, ground=21, value=40, bites=4, bite_secs=1.4, act="eat",
                   eat_u=23, tag="營養均衡",
                   moist=-14, desc="滿滿一碗小魚形狀的乾乾，吃得很飽。",
                   say=["喀滋喀滋", "（咔啦咔啦）"], done=["吃飽了～", "（舔嘴巴）"]),
    "water": dict(name="一碗水", emoji="💧", w=46, h=22, ground=19, value=8, bites=2, bite_secs=1.8, act="drink",
                  eat_u=23, tag="記得喝水",
                  moist=45, desc="乾淨的水。補一點點飽足度，喝完心情變好。",
                  say=["（啪搭啪搭）"], done=["呼～", "好清涼"]),
    "stick": dict(name="貓條", emoji="🍬", w=54, h=26, ground=23, value=15, bites=3, bite_secs=1.5, act="lick",
                  eat_u=8, tag="貓咪最愛",
                  moist=8, desc="擠出來的肉泥條，貓咪會一直舔、一直冒愛心。",
                  say=["（舔舔舔）", "嗯嗯嗯♥", "（瘋狂舔）"], done=["還有嗎？還有嗎？", "最愛貓條了♥"]),
    "feeder": dict(name="自動餵食機", emoji="🤖", w=60, h=96, ground=92, value=12, bites=1, bite_secs=1.5,
                   act="eat", eat_u=30, tag="會自己出飼料", permanent=True,
                   moist=-6, desc="貓咪走過去就會「叮！」掉出一份飼料到下面的小盤子，放著不用管。",
                   say=["喀滋喀滋"], done=["謝謝機器人～", "喵♪"]),
    "fish": dict(name="小魚乾", emoji="🐟", w=44, h=18, ground=15, value=12, bites=3, bite_secs=1.0, act="eat",
                 eat_u=22, tag="脆脆的",
                 moist=-8, desc="三條烤得脆脆的小魚乾，一口一條。",
                 say=["喀滋！", "（咬咬）"], done=["魚魚好香～", "喵♪"]),
    "sushi": dict(name="鮭魚壽司", emoji="🍣", w=50, h=24, ground=21, value=25, bites=2, bite_secs=1.6, act="eat",
                  eat_u=25, tag="主廚推薦",
                  moist=4, desc="兩貫鮭魚握壽司（貓咪版：沒有芥末和醬油）。",
                  say=["吧唧吧唧", "（嚼嚼）"], done=["好高級～", "鮭魚♥"]),
    "chicken": dict(name="雞胸肉", emoji="🍗", w=46, h=24, ground=21, value=28, bites=3, bite_secs=1.4, act="eat",
                    eat_u=23, tag="高蛋白",
                    moist=0, desc="燙熟、切成小塊的雞胸肉，還冒著熱氣。",
                    say=["吧唧吧唧", "（嚼嚼）"], done=["肉肉好好吃", "力氣回來了！"]),
    "milk": dict(name="貓咪羊奶", emoji="🥛", w=50, h=34, ground=31, value=15, bites=2, bite_secs=1.8, act="lick",
                 eat_u=18, tag="香香的",
                 moist=20, desc="貓咪專用的羊奶，倒在小碟子裡，舔起來嘴邊會有白鬍子。",
                 say=["（啪搭啪搭）", "嗯～♪"], done=["奶奶好香～", "（舔鬍子）"]),
    "freeze": dict(name="凍乾零食", emoji="🧊", w=40, h=20, ground=17, value=10, bites=2, bite_secs=1.0, act="eat",
                   eat_u=20, tag="小點心",
                   moist=-8, desc="一小堆雞肉凍乾，酥酥脆脆。",
                   say=["喀滋喀滋！"], done=["還要還要！", "喵♪"]),
    "cake": dict(name="貓咪蛋糕", emoji="🎂", w=48, h=48, ground=45, value=45, bites=4, bite_secs=1.5, act="eat",
                 eat_u=24, tag="特別的日子",
                 moist=0, desc="用肉泥和南瓜做的貓咪蛋糕，上面有一根小蠟燭，吃完會超開心。",
                 say=["（大口吃）", "生日快樂喵～", "好幸福～"], done=["今天是最棒的一天！", "謝謝你♥"]),
}

FOOD_ORDER = ["can", "kibble", "water", "stick", "fish", "sushi", "chicken", "milk", "freeze", "cake"]


def menu_kinds():
    """菜單上要列出來的食物：內建的 + 自己做的料理"""
    return FOOD_ORDER + [k for k, v in FOODS.items() if v.get("custom") and not v.get("hidden")]


# ---------------------------------------------------------------- 小工具
def _bowl(p, G, color, line, cx=23, w=40):
    _shadow(p, cx, G, w / 2)
    x0 = cx - w / 2
    body = QPainterPath()
    body.moveTo(x0, G - 11)
    body.lineTo(x0 + w, G - 11)
    body.quadTo(x0 + w - 2, G - 4, x0 + w - 6, G)
    body.lineTo(x0 + 6, G)
    body.quadTo(x0 + 2, G - 4, x0, G - 11)
    body.closeSubpath()
    _fill(p, body, color, line)
    p.setPen(_pen(QColor(255, 255, 255, 130), 2))
    p.drawLine(QPointF(x0 + 5, G - 8), QPointF(x0 + 11, G - 8))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 150))
    px, py = cx + 5, G - 4.5
    p.drawEllipse(QPointF(px, py), 2.2, 1.8)
    for dx in (-2.4, 0, 2.4):
        p.drawEllipse(QPointF(px + dx, py - 2.8 - (0.6 if dx == 0 else 0)), 0.9, 1.0)


def _kibble_piece(p, x, y, k, color):
    """小魚形狀的乾乾"""
    p.setBrush(QColor(color))
    p.setPen(_pen(QColor("#6a3e18"), 0.6))
    if k % 3 == 0:
        f = QPainterPath()
        f.moveTo(x - 2.4, y)
        f.quadTo(x, y - 1.8, x + 1.6, y)
        f.quadTo(x, y + 1.8, x - 2.4, y)
        f.moveTo(x + 1.4, y)
        f.lineTo(x + 2.8, y - 1.3)
        f.lineTo(x + 2.8, y + 1.3)
        f.closeSubpath()
        p.drawPath(f)
    else:
        p.drawEllipse(QPointF(x, y), 1.8, 1.4)


def _steam(p, x, y, t, n=2):
    for k in range(n):
        ph = (t * 0.5 + k * 0.5) % 1.0
        a = int(150 * math.sin(math.pi * ph))
        p.setPen(_pen(QColor(255, 255, 255, a), 1.4))
        p.setBrush(Qt.NoBrush)
        s = QPainterPath()
        yy = y - ph * 8
        xx = x + k * 6
        s.moveTo(xx, yy)
        s.cubicTo(xx - 2.5, yy - 2, xx + 2.5, yy - 4, xx, yy - 6)
        p.drawPath(s)


def _plate(p, cx, G, w, color="#ffffff", line="#9aa8b8"):
    _shadow(p, cx, G, w / 2)
    _fill(p, _ellipse(cx, G - 2.5, w / 2, 3.4), color, line, 1.3)
    p.setPen(_pen(QColor(0, 0, 0, 25), 1))
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(QPointF(cx, G - 3), w / 2 - 4, 2)


# ---------------------------------------------------------------- 各種食物（st["left"] = 還剩幾成）
def draw_can(p, st, t, layer):
    G = FOODS["can"]["ground"]
    left = st.get("left", 1.0)
    _shadow(p, 20, G, 17)
    # 往後翻開的蓋子
    _fill(p, _ellipse(27, 7, 10, 3.2), "#d7dde5", "#5f6b7a", 1.2)
    body = QPainterPath()
    body.moveTo(5, 11)
    body.lineTo(5, G - 2)
    body.quadTo(20, G + 2.5, 35, G - 2)
    body.lineTo(35, 11)
    body.closeSubpath()
    _fill(p, body, "#c9d1db", "#5f6b7a")
    label = QPainterPath()
    label.addRect(QRectF(5, 14, 30, 9))
    _fill(p, label, "#ff9eb5", "#c9546f", 1.0)
    # 標籤上的小魚
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 230))
    f = QPainterPath()
    f.moveTo(14, 18.5)
    f.quadTo(19, 15, 24, 18.5)
    f.quadTo(19, 22, 14, 18.5)
    f.moveTo(24, 18.5)
    f.lineTo(27, 16)
    f.lineTo(27, 21)
    f.closeSubpath()
    p.drawPath(f)
    p.setBrush(QColor("#c9546f"))
    p.drawEllipse(QPointF(16.5, 18), 0.8, 0.8)
    # 罐口和肉泥
    _fill(p, _ellipse(20, 11, 15, 4), "#e4e9ef", "#5f6b7a", 1.3)
    if left > 0.05:
        meat = _ellipse(20, 11.2 - 1.5 * left, 12.5 * (0.5 + 0.5 * left), 2.4 + 1.2 * left)
        _fill(p, meat, "#e8a08c", "#a35a48", 1.0)
        p.setPen(_pen(QColor(255, 220, 210, 180), 1))
        p.drawLine(QPointF(14, 10.2 - left), QPointF(19, 9.4 - left))
    _steam(p, 16, 6, t)


def draw_kibble(p, st, t, layer):
    G = FOODS["kibble"]["ground"]
    left = st.get("left", 1.0)
    if left > 0.03:
        pile = QPainterPath()
        top = G - 11 - 7 * left
        pile.moveTo(6, G - 10.5)
        pile.cubicTo(10, top, 36, top, 40, G - 10.5)
        pile.closeSubpath()
        _fill(p, pile, "#c98a4a", "#6a3e18", 1.1)
        cols = ["#d9985a", "#a7672e", "#e8b070"]
        n = int(4 + 10 * left)
        for k in range(n):
            x = 9 + k * (28 / max(1, n - 1))
            y = G - 11 - (6 * left) * math.sin(math.pi * (x - 6) / 34) + (k % 3) * 0.8
            _kibble_piece(p, x, y, k, cols[k % 3])
    _bowl(p, G, "#7fb6e8", "#2f5d8a")


def draw_water(p, st, t, layer):
    G = FOODS["water"]["ground"]
    left = st.get("left", 1.0)
    _bowl(p, G, "#a0d8c8", "#2f7a66")
    if left > 0.03:
        _fill(p, _ellipse(23, G - 11, 17 * (0.7 + 0.3 * left), 2.6), "#8fd0ff", "#3d7fb3", 1.0)
        p.setBrush(Qt.NoBrush)
        for k in range(2):
            ph = (t * 0.6 + k * 0.5) % 1.0
            rr = 2 + ph * 9
            p.setPen(_pen(QColor(255, 255, 255, int(170 * (1 - ph))), 0.8))
            p.drawEllipse(QPointF(23, G - 11), rr, rr * 0.18)


def draw_stick(p, st, t, layer):
    G = FOODS["stick"]["ground"]
    left = st.get("left", 1.0)
    _shadow(p, 28, G, 24)
    p.save()
    p.translate(30, G - 6)
    p.rotate(-12)
    body = _rrect(-22, -5, 44, 10, 4)
    _fill(p, body, "#b9a3f0", "#4e3f8c")
    _clip_lines(p, body, QColor(255, 255, 255, 110), 2, [((-22 + k * 6, -5), (-22 + k * 6, 5)) for k in range(1, 3)])
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#ffffff"))
    p.drawRoundedRect(QRectF(-8, -3.2, 16, 6.4), 3, 3)
    p.setPen(_pen(QColor("#4e3f8c"), 0.9))
    p.setBrush(QColor("#ffb3c6"))
    p.drawEllipse(QPointF(0, 0), 2.2, 1.6)                  # 小貓頭的商標
    p.drawLine(QPointF(-1.6, -1.2), QPointF(-1.8, -2.6))
    p.drawLine(QPointF(1.6, -1.2), QPointF(1.8, -2.6))
    p.restore()
    # 擠出來的肉泥（左邊開口）
    if left > 0.05:
        r = 2.5 + 3 * left
        blob = QPainterPath()
        blob.moveTo(8, G - 2)
        blob.cubicTo(8 - r, G - 2, 8 - r, G - 2 - r * 1.4, 8, G - 2 - r * 1.6)
        blob.cubicTo(8 + r * 0.6, G - 2 - r * 1.2, 8 + r, G - 2, 8, G - 2)
        _fill(p, blob, "#f0b090", "#a35a48", 1.0)


def _feeder_bottom(p, st, G, tray_col="#ffb3c6", tray_line="#8c3d55", ding=(52, 30)):
    """自動餵食機共用：下面的小盤子、盤子裡的飼料、正在掉下來的飼料（三款都一樣的位置）"""
    # 下面的小盤子
    tray = QPainterPath()
    tray.moveTo(4, G - 10)
    tray.lineTo(56, G - 10)
    tray.quadTo(54, G - 2, 50, G)
    tray.lineTo(10, G)
    tray.quadTo(6, G - 2, 4, G - 10)
    tray.closeSubpath()
    portions = st.get("tray", 0)
    if portions > 0:
        pile = QPainterPath()
        h = 3 + 2.2 * min(3, portions)
        pile.moveTo(9, G - 9.5)
        pile.cubicTo(14, G - 10 - h, 46, G - 10 - h, 51, G - 9.5)
        pile.closeSubpath()
        _fill(p, pile, "#c98a4a", "#6a3e18", 1.0)
        for k in range(4 + 3 * min(3, portions)):
            x = 12 + (k * 5.1) % 36
            y = G - 10.5 - h * 0.55 * math.sin(math.pi * (x - 9) / 42)
            _kibble_piece(p, x, y, k, ["#d9985a", "#a7672e", "#e8b070"][k % 3])
    _fill(p, tray, tray_col, tray_line)
    # 正在掉下來的飼料
    drop = st.get("drop", 0.0)
    if drop > 0:
        u = 1 - drop
        for k in range(5):
            y = 62 + u * (G - 74) + k * 2.5 - 4
            if 62 < y < G - 10:
                _kibble_piece(p, 27 + (k * 3.1) % 7, y, k, ["#d9985a", "#a7672e", "#e8b070"][k % 3])
        if drop > 0.6:
            p.setPen(_pen(QColor("#f2b134"), 1.2))
            for a in (-40, 0, 40):
                rad = math.radians(a - 90)
                p.drawLine(QPointF(ding[0] + 3 * math.cos(rad), ding[1] + 3 * math.sin(rad)),
                           QPointF(ding[0] + 7 * math.cos(rad), ding[1] + 7 * math.sin(rad)))



def draw_feeder(p, st, t, layer):
    G = FOODS["feeder"]["ground"]
    _shadow(p, 30, G, 28)
    line = QColor("#55607a")
    # 機身
    body = _rrect(8, 34, 44, 46, 8)
    _fill(p, body, "#fdfdfd", line)
    # 上面透明的飼料桶（貓耳造型蓋子）
    _fill(p, _poly([(14, 14), (12, 6), (19, 11)]), "#ffb3c6", line, 1.2)
    _fill(p, _poly([(46, 14), (48, 6), (41, 11)]), "#ffb3c6", line, 1.2)
    _fill(p, _rrect(10, 10, 40, 6, 3), "#ffb3c6", line, 1.3)
    hop = _rrect(13, 15, 34, 20, 3)
    p.setBrush(QColor(210, 235, 255, 150))
    p.setPen(_pen(line, 1.3))
    p.drawPath(hop)
    lvl = st.get("hopper", 0.75)
    p.save()
    p.setClipPath(hop)
    top = 35 - 18 * lvl
    for k in range(26):
        x = 15 + (k * 7.3) % 31
        y = 33 - (k // 5) * 3.2
        if y > top:
            _kibble_piece(p, x, y, k, ["#d9985a", "#a7672e", "#e8b070"][k % 3])
    p.restore()
    p.setPen(_pen(QColor(255, 255, 255, 180), 1.6))
    p.drawLine(QPointF(16, 18), QPointF(16, 30))
    # 螢幕笑臉
    _fill(p, _rrect(18, 40, 24, 13, 4), "#7fe0c8", "#2f7a66", 1.2)
    p.setPen(_pen(QColor("#1f4a40"), 1.1))
    blink = (t % 4.0) < 0.15
    for ex in (25, 35):
        if blink:
            p.drawLine(QPointF(ex - 1.2, 45), QPointF(ex + 1.2, 45))
        else:
            p.drawPoint(QPointF(ex, 45))
            p.setBrush(QColor("#1f4a40"))
            p.drawEllipse(QPointF(ex, 45), 1.1, 1.1)
    p.setBrush(Qt.NoBrush)
    m = QPainterPath()
    m.moveTo(28, 48.5)
    m.quadTo(30, 50.5, 32, 48.5)
    p.drawPath(m)
    # 出口
    _fill(p, _rrect(23, 58, 14, 8, 3), "#3c4458", line, 1.2)
    _feeder_bottom(p, st, G)


def _hopper_kibble(p, clip, lvl, x0, x1, y_bottom, y_top):
    """透明桶子裡的飼料（lvl：剩多少 0~1）"""
    p.save()
    p.setClipPath(clip)
    top = y_bottom - (y_bottom - y_top) * lvl
    n = int((x1 - x0) / 6) + 1
    for k in range(n * 6):
        x = x0 + 2 + (k * 7.3) % (x1 - x0 - 4)
        y = y_bottom - 2 - (k // n) * 3.2
        if y > top:
            _kibble_piece(p, x, y, k, ["#d9985a", "#a7672e", "#e8b070"][k % 3])
    p.restore()


def draw_feeder_house(p, st, t, layer):
    """小木屋款：尖尖的屋頂、窗戶裡看得到飼料，門口就是出飼料的地方"""
    G = FOODS["feeder"]["ground"]
    _shadow(p, 30, G, 28)
    line = QColor("#6a4424")
    _fill(p, _rrect(43, 4, 6, 14, 1.5), "#b06a4a", line, 1.1)                  # 煙囪
    for k in range(2):                                                         # 煙
        u = (t * 0.35 + k * 0.5) % 1.0
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, int(170 * (1 - u))))
        p.drawEllipse(QPointF(46 + 3 * math.sin(t + k), 2 - u * 10), 2 + u * 2.4, 1.8 + u * 2)
    body = _rrect(8, 26, 44, 52, 3)
    _fill(p, body, "#e8b878", line, 1.5)
    _clip_lines(p, body, QColor("#c99d62"), 1.0, [((8, 34 + k * 7), (52, 34 + k * 7)) for k in range(7)])
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(line, 1.5))
    p.drawPath(body)
    roof = _poly([(2, 29), (30, 6), (58, 29)])
    _fill(p, roof, "#d9604c", "#7a2a20", 1.5)
    _clip_lines(p, roof, QColor("#b8483a"), 1.2, [((2, 22 - k * 5), (58, 22 - k * 5)) for k in range(4)])
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#7a2a20", 1.5))
    p.drawPath(roof)
    win = _ellipse(30, 40, 11, 9)                                              # 圓窗戶：裡面是飼料
    p.setBrush(QColor(220, 240, 255, 150))
    p.setPen(_pen(line, 1.3))
    p.drawPath(win)
    _hopper_kibble(p, win, st.get("hopper", 0.75), 19, 41, 49, 31)
    p.setPen(_pen(line, 1.1))
    p.drawLine(QPointF(19, 40), QPointF(41, 40))
    p.drawLine(QPointF(30, 31), QPointF(30, 49))
    p.setPen(_pen(QColor(255, 255, 255, 170), 1.4))
    p.drawLine(QPointF(23, 34), QPointF(25, 32))
    _fill(p, _rrect(10, 52, 9, 7, 2), "#f6e3bd", line, 1.0)                    # 小招牌
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#8a5a30"))
    p.drawEllipse(QPointF(14.5, 56.2), 1.4, 1.1)
    for dx in (-1.6, 0, 1.6):
        p.drawEllipse(QPointF(14.5 + dx, 54.3 - (0.3 if dx == 0 else 0)), 0.55, 0.6)
    door = QPainterPath()                                                      # 拱門（出飼料口）
    door.moveTo(23, 66)
    door.lineTo(23, 60)
    door.arcTo(QRectF(23, 55, 14, 10), 180, -180)
    door.lineTo(37, 66)
    door.closeSubpath()
    _fill(p, door, "#4a2c18", line, 1.2)
    _fill(p, _ellipse(30, 70, 9, 2.2), "#c99d62", line, 1.0)                   # 門前的小台階
    _feeder_bottom(p, st, G, "#c99d62", "#6a4424", ding=(54, 20))


def draw_feeder_gacha(p, st, t, layer):
    """復古扭蛋機款：上面是裝滿飼料的玻璃球，紅色機台、旋鈕會轉，叮一聲掉出一份"""
    G = FOODS["feeder"]["ground"]
    _shadow(p, 30, G, 28)
    line = QColor("#7a1f28")
    _fill(p, _rrect(24, 2, 12, 5, 2), "#ef5a5a", line, 1.2)                    # 頂蓋
    globe = _ellipse(30, 22, 20, 18)
    p.setBrush(QColor(225, 242, 255, 140))
    p.setPen(_pen("#55607a", 1.4))
    p.drawPath(globe)
    _hopper_kibble(p, globe, st.get("hopper", 0.75), 10, 50, 39, 5)
    p.setBrush(Qt.NoBrush)
    p.setPen(_pen("#55607a", 1.4))
    p.drawPath(globe)
    p.setPen(_pen(QColor(255, 255, 255, 190), 2.2))
    p.drawArc(QRectF(15, 9, 22, 22), 110 * 16, 60 * 16)
    _fill(p, _rrect(16, 38, 28, 5, 2), "#c9cdd6", "#55607a", 1.2)              # 金屬環
    body = QPainterPath()
    body.moveTo(14, 43)
    body.lineTo(46, 43)
    body.lineTo(50, 80)
    body.lineTo(10, 80)
    body.closeSubpath()
    _fill(p, body, "#ef5a5a", line, 1.6)
    p.setPen(_pen(QColor(255, 255, 255, 120), 2))
    p.drawLine(QPointF(17, 46), QPointF(14.5, 76))
    spin = math.radians(st.get("knob", 0.0) + (360 * (1 - st.get("drop", 0.0)) if st.get("drop", 0.0) > 0 else 0))
    _fill(p, _ellipse(30, 50, 6, 6), "#f6d77a", "#8a6420", 1.2)                # 旋鈕
    p.setPen(_pen("#8a6420", 1.8))
    p.drawLine(QPointF(30 - 5 * math.cos(spin), 50 - 5 * math.sin(spin)),
               QPointF(30 + 5 * math.cos(spin), 50 + 5 * math.sin(spin)))
    _fill(p, _rrect(41, 47, 4, 7, 1.5), "#3a3a48", "#1e1e28", 0.8)             # 投幣口
    _fill(p, _rrect(22, 58, 16, 9, 3), "#3c4458", line, 1.2)                    # 出口
    _fill(p, _rrect(23, 63, 14, 3, 1.5), "#55607a", "#3c4458", 0.6)
    _fill(p, _heart(18, 72, 2.6), "#ffffff", line, 0.8)
    _fill(p, _heart(42, 72, 2.6), "#ffffff", line, 0.8)
    _feeder_bottom(p, st, G, "#f6d77a", "#8a6420", ding=(50, 8))


def _heart(cx, cy, r):
    h = QPainterPath()
    h.moveTo(cx, cy + r * 0.9)
    h.cubicTo(cx - r * 1.6, cy - r * 0.2, cx - r * 0.6, cy - r * 1.3, cx, cy - r * 0.4)
    h.cubicTo(cx + r * 0.6, cy - r * 1.3, cx + r * 1.6, cy - r * 0.2, cx, cy + r * 0.9)
    h.closeSubpath()
    return h

def draw_fish(p, st, t, layer):
    G = FOODS["fish"]["ground"]
    n = max(0, round(3 * st.get("left", 1.0)))
    _shadow(p, 22, G, 20)
    # 葉子盤
    leaf = QPainterPath()
    leaf.moveTo(2, G - 3)
    leaf.quadTo(22, G - 12, 42, G - 3)
    leaf.quadTo(22, G + 4, 2, G - 3)
    _fill(p, leaf, "#8fd27a", "#3f7a2e", 1.2)
    p.setPen(_pen(QColor("#3f7a2e"), 0.8))
    p.drawLine(QPointF(5, G - 3), QPointF(39, G - 3))
    for k in range(n):
        p.save()
        p.translate(11 + k * 11, G - 5 - (k % 2) * 1.5)
        p.rotate(-8 + k * 8)
        f = QPainterPath()
        f.moveTo(-6, 0)
        f.quadTo(-1, -3.4, 4, 0)
        f.quadTo(-1, 3.4, -6, 0)
        f.moveTo(3.4, 0)
        f.lineTo(7, -2.8)
        f.lineTo(6, 0)
        f.lineTo(7, 2.8)
        f.closeSubpath()
        _fill(p, f, "#c9ced8", "#4d5566", 1.0)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#2a2f3a"))
        p.drawEllipse(QPointF(-3.8, -0.6), 0.8, 0.8)
        p.setPen(_pen(QColor(255, 255, 255, 170), 0.8))
        p.drawLine(QPointF(-2, -1.2), QPointF(2, -1.2))
        p.restore()


def draw_sushi(p, st, t, layer):
    G = FOODS["sushi"]["ground"]
    n = max(0, round(2 * st.get("left", 1.0)))
    _shadow(p, 25, G, 23)
    _fill(p, _rrect(3, G - 7, 44, 5, 1.5), "#d9b07a", "#7a5a32", 1.2)      # 木頭小盤
    _fill(p, _rrect(7, G - 2.5, 5, 2.5, 0.8), "#b88a52", "#7a5a32", 0.9)
    _fill(p, _rrect(38, G - 2.5, 5, 2.5, 0.8), "#b88a52", "#7a5a32", 0.9)
    for k in range(n):
        cx = 15 + k * 20
        rice = _rrect(cx - 8, G - 14, 16, 8, 4)
        _fill(p, rice, "#fbfaf5", "#8a8a80", 1.1)
        fish = QPainterPath()
        fish.moveTo(cx - 10, G - 12)
        fish.quadTo(cx - 6, G - 19, cx + 1, G - 17)
        fish.quadTo(cx + 9, G - 16, cx + 10, G - 11)
        fish.quadTo(cx, G - 13.5, cx - 10, G - 12)
        _fill(p, fish, "#ff9a6a", "#b5532e", 1.1)
        _clip_lines(p, fish, QColor(255, 230, 210, 200), 0.9,
                    [((cx - 6 + j * 4, G - 20), (cx - 9 + j * 4, G - 11)) for j in range(5)])


def draw_chicken(p, st, t, layer):
    G = FOODS["chicken"]["ground"]
    n = max(0, round(5 * st.get("left", 1.0)))
    _plate(p, 23, G, 42)
    for k in range(n):
        x = 12 + (k % 3) * 10 + (k // 3) * 5
        y = G - 6 - (k // 3) * 3.5
        cube = _rrect(x - 4, y - 3.5, 8, 6, 2)
        _fill(p, cube, "#f6e3c8", "#9a7550", 1.0)
        p.setPen(_pen(QColor("#e8c9a0"), 0.8))
        p.drawLine(QPointF(x - 2.5, y - 1.5), QPointF(x + 2.5, y - 2))
    if n:
        _steam(p, 18, G - 12, t, 3)


def draw_milk(p, st, t, layer):
    G = FOODS["milk"]["ground"]
    left = st.get("left", 1.0)
    # 小瓶子
    _shadow(p, 40, G, 7)
    bottle = QPainterPath()
    bottle.moveTo(35, G)
    bottle.lineTo(35, G - 14)
    bottle.quadTo(35, G - 18, 37.5, G - 19)
    bottle.lineTo(37.5, G - 23)
    bottle.lineTo(42.5, G - 23)
    bottle.lineTo(42.5, G - 19)
    bottle.quadTo(45, G - 18, 45, G - 14)
    bottle.lineTo(45, G)
    bottle.closeSubpath()
    _fill(p, bottle, "#ffffff", "#7a8796", 1.2)
    _fill(p, _rrect(37, G - 27, 6, 4.5, 1.5), "#7fb6e8", "#2f5d8a", 1.0)
    _fill(p, _rrect(35.5, G - 11, 9, 6, 1.5), "#ffd36e", "#a87a1a", 0.9)
    # 小碟子
    _shadow(p, 18, G, 16)
    dish = QPainterPath()
    dish.moveTo(2, G - 5)
    dish.lineTo(34, G - 5)
    dish.quadTo(31, G, 26, G)
    dish.lineTo(10, G)
    dish.quadTo(5, G, 2, G - 5)
    _fill(p, dish, "#ffe3ec", "#b05a75", 1.3)
    if left > 0.03:
        _fill(p, _ellipse(18, G - 5, 14 * (0.6 + 0.4 * left), 1.8), "#fffdf6", "#c9c3b5", 0.9)


def draw_freeze(p, st, t, layer):
    G = FOODS["freeze"]["ground"]
    n = max(0, round(7 * st.get("left", 1.0)))
    _shadow(p, 20, G, 18)
    paper = QPainterPath()
    paper.moveTo(20, G - 1)
    for k in range(12):
        a = math.pi * 2 * k / 12
        r = 17 if k % 2 == 0 else 15
        paper.lineTo(20 + r * math.cos(a), G - 2.5 + r * 0.22 * math.sin(a))
    paper.closeSubpath()
    _fill(p, paper, "#fff6e0", "#c9a86a", 1.0)
    spots = [(13, G - 5), (19, G - 6), (25, G - 5), (16, G - 9), (22, G - 9.5), (28, G - 7), (19, G - 12)]
    for k, (x, y) in enumerate(spots[:n]):
        _fill(p, _rrect(x - 3, y - 2.6, 6, 5.2, 1.6), "#f2d6a2" if k % 2 else "#e9c48a", "#9a7550", 0.9)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 140))
        p.drawEllipse(QPointF(x - 1, y - 1), 0.9, 0.7)


def draw_cake(p, st, t, layer):
    G = FOODS["cake"]["ground"]
    left = st.get("left", 1.0)
    _plate(p, 24, G, 44)
    if left <= 0.03:
        return
    h = 6 + 16 * left
    top = G - 3 - h
    body = _rrect(8, top, 32, h, 4)
    _fill(p, body, "#ffd9a0", "#a8743a")
    _fill(p, _rrect(8, top, 32, 6, 3), "#ffc4d4", "#b05a75", 1.2)          # 粉紅色的肉泥奶油
    p.setPen(Qt.NoPen)
    for k in range(4):
        p.setBrush(QColor("#ffc4d4"))
        p.drawEllipse(QPointF(11 + k * 8.5, top + 6), 2.4, 2.2)
    if left > 0.5:
        # 貓耳朵
        _fill(p, _poly([(11, top + 1), (13, top - 6), (17, top + 0.5)]), "#ffd9a0", "#a8743a", 1.1)
        _fill(p, _poly([(37, top + 1), (35, top - 6), (31, top + 0.5)]), "#ffd9a0", "#a8743a", 1.1)
        # 蠟燭 + 火焰
        _fill(p, _rrect(22.6, top - 9, 2.8, 9, 1), "#7fb6e8", "#2f5d8a", 0.9)
        fl = 1 + 0.15 * math.sin(t * 12)
        flame = QPainterPath()
        flame.moveTo(24, top - 9.5)
        flame.cubicTo(21.5, top - 11.5, 23, top - 14 * fl, 24, top - 15 * fl)
        flame.cubicTo(25, top - 14 * fl, 26.5, top - 11.5, 24, top - 9.5)
        g = QRadialGradient(QPointF(24, top - 11), 4)
        g.setColorAt(0, QColor("#fff3a0"))
        g.setColorAt(1, QColor("#ff9a3c"))
        p.setBrush(g)
        p.setPen(_pen(QColor("#e07020"), 0.6))
        p.drawPath(flame)
    # 小魚裝飾
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 200))
    f = QPainterPath()
    f.moveTo(18, top + h * 0.62)
    f.quadTo(24, top + h * 0.62 - 3, 29, top + h * 0.62)
    f.quadTo(24, top + h * 0.62 + 3, 18, top + h * 0.62)
    f.moveTo(28.5, top + h * 0.62)
    f.lineTo(31.5, top + h * 0.62 - 2.2)
    f.lineTo(31.5, top + h * 0.62 + 2.2)
    f.closeSubpath()
    p.drawPath(f)


FOODS["feeder"]["family"] = "feeder"
FOODS["feeder"]["style"] = "貓耳機器人"
FOODS["feeder_house"] = dict(FOODS["feeder"], style="小木屋", emoji="🏠",
                             desc="紅屋頂的小木屋餵食機，圓窗戶裡看得到飼料：貓咪走到門口就會「叮！」掉出一份到木頭盤子。")
FOODS["feeder_gacha"] = dict(FOODS["feeder"], style="復古扭蛋機", emoji="🔴",
                             desc="紅色復古扭蛋機，玻璃球裡裝滿飼料：貓咪一靠近旋鈕就轉一圈，「叮！」掉出一份。")
FEEDER_STYLES = ["feeder", "feeder_house", "feeder_gacha"]

DRAW = {"can": draw_can, "kibble": draw_kibble, "water": draw_water, "stick": draw_stick, "feeder": draw_feeder, "feeder_house": draw_feeder_house,
        "feeder_gacha": draw_feeder_gacha,
        "fish": draw_fish, "sushi": draw_sushi, "chicken": draw_chicken, "milk": draw_milk,
        "freeze": draw_freeze, "cake": draw_cake}


def paint_food(p: QPainter, kind, scale, flip, st=None, t=0.0, layer="all"):
    sp = FOODS.get(kind, FOODS["kibble"])
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.scale(scale, scale)
    if flip:
        p.translate(sp["w"], 0)
        p.scale(-1, 1)
    if sp.get("custom"):
        from custom_food import draw_custom
        draw_custom(p, sp, st or {}, t)
    else:
        DRAW.get(kind, draw_kibble)(p, st or {}, t, layer)
    p.restore()


def food_pixmap(kind, size=64, t=0.0):
    sp = FOODS[kind]
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    sc = min((size - 6) / sp["w"], (size - 6) / sp["h"], size / 36)
    p.translate((size - sp["w"] * sc) / 2, (size - sp["h"] * sc) / 2)
    paint_food(p, kind, sc, False, {"tray": 2}, t)
    p.end()
    return pm


# ---------------------------------------------------------------- 自動餵食機放進玩具箱
# 餵食機本身還是「食物」（會自己補飼料、貓咪會來吃），只是從玩具箱拿出來：在玩具清單裡登記三款
def _register_feeder_in_toybox():
    from toy_render import TOYS as _T, DRAW as _D
    for k in FEEDER_STYLES:
        f = FOODS[k]
        _T[k] = dict(name=f["name"], emoji=f["emoji"], w=f["w"], h=f["h"], ground=f["ground"], family="feeder",
                     style=f["style"], desc=f["desc"], food=True, no_color=True, acts=[], cap=0, weight=0)
        _D[k] = (lambda kk: (lambda p, st, t, layer: DRAW[kk](p, dict({"tray": 2}, **(st or {})), t, layer)))(k)


_register_feeder_in_toybox()
