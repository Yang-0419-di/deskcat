"""
costume_sprite.py — 造型衣（鯊魚裝、青蛙裝、恐龍裝）照參考圖的畫法

  站著、走路：直接用整張參考圖（costume_art.py 裡的圖），臉的地方開洞，露出這隻貓自己的臉；
              手掌、腳掌換成這隻貓的毛色。
  其他動作（睡覺、吃東西、理毛、打哈欠、玩…）：跟沒穿衣服的時候姿勢完全一樣，
              帽兜用參考圖上剪下來的帽子（套在貓咪的頭上），尾巴用參考圖上剪下來的尾巴，
              身體、袖子、褲管用參考圖的顏色、描邊、斑點畫在貓咪身上。
"""
import math
import colorsys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainterPath, QColor, QPen, QImage, QPainter, QLinearGradient

from cat_render import MIRROR_X, GROUND_Y, tail_shape, paint_cat

# 每一款：臉洞（圖上的中心、半徑）、腳底 y、牙齒那排的高度、顏色、帽子和尾巴在圖上的範圍
INFO = {
    "shark": dict(face=(226, 158, 54, 46), feet=385, top=40, main="#628e9d", belly="#f3f0e8", line="#16232a",
                  spots=False, hood=dict(cx=226, cy=125, rx=96, ry=112, ymax=213),
                  tail=dict(x0=40, y0=288, x1=152, y1=380, bx=150, by=333)),
    "frog": dict(face=(213, 164, 57, 47), feet=367, top=60, main="#8cae66", belly="#cfe2b2", line="#212b15",
                 spots=True, hood=dict(cx=207, cy=140, rx=92, ry=100, ymax=236), tail=None),
    # 長耳兔裝：照使用者給的參考圖剪下來的（白色連身衣、兩隻垂下來的長耳朵、屁股一顆毛球尾巴）
    "bunny": dict(face=(183, 143, 54, 50), feet=367, top=64, main="#f7f1ea", belly="#f6e6e2", line="#3a2e2b",
                  lining="#f9c9be",                  # 帽子裡面的顏色：臉跟帽口中間的縫填這個顏色
                  spots=False, hood=dict(cx=183, cy=140, rx=150, ry=110, ymax=246,
                                         poly=[(10, 0), (335, 0), (335, 246), (256, 246), (248, 204), (222, 190),
                                               (148, 190), (124, 204), (118, 246), (10, 246)]),
                  tail=dict(x0=78, y0=268, x1=112, y1=318, bx=110, by=292)),
    "dino": dict(face=(213, 163, 57, 47), feet=367, top=36, main="#8cae66", belly="#f7e7b1", line="#212b15",
                 spots=True, hood=dict(cx=205, cy=128, rx=108, ry=112, ymax=212),
                 tail=dict(x0=40, y0=284, x1=144, y1=368, bx=142, by=318)),
}

_IMG = {}
_PAWS = {}


def set_images(images):
    """images：{款式: QImage}（完整的圖，臉洞已經是透明的）"""
    _IMG.update(images)


def _load():
    """第一次用到時才把圖解開（costume_art.py 裡的 base64）"""
    if len(_IMG) == len(INFO) and len(_PAWS) == len(INFO):
        return
    import base64
    import sys
    from array import array
    import costume_art
    for k in INFO:
        if k not in _IMG:
            img = QImage.fromData(base64.b64decode(costume_art.IMG[k]), "PNG")
            _IMG[k] = img.convertToFormat(QImage.Format_ARGB32)
        if k not in _PAWS:
            arr = array("H")
            arr.frombytes(base64.b64decode(costume_art.PAWS[k]))
            if sys.byteorder != "little":
                arr.byteswap()
            _PAWS[k] = list(zip(arr[0::2], arr[1::2]))


def strip_tail(rig, look):
    """穿上衣服：原本的尾巴藏起來（換成衣服的尾巴；青蛙裝沒有尾巴）"""
    if not rig.tail:
        return
    ts = tail_shape(look.b(), *rig.tail)
    for name in ("near", "far", "back_parts"):
        lst = getattr(rig, name, None)
        if lst:
            setattr(rig, name, [q for q in lst if q != ts])
    rig.tail = None
    rig.front_tail = False


_CACHE = {}


def _recolor(kind, color, paws=None):
    """手掌、腳掌換成這隻貓的毛色"""
    key = (kind, color)
    if key in _CACHE:
        return _CACHE[key]
    _load()
    paws = _PAWS[kind] if paws is None else paws
    img = QImage(_IMG[kind])
    tr, tg, tb = [c / 255 for c in QColor(color).getRgb()[:3]]
    th, tl, ts = colorsys.rgb_to_hls(tr, tg, tb)
    for (x, y) in paws:
        c = img.pixelColor(x, y)
        if c.alpha() == 0:
            continue
        h, l, s = colorsys.rgb_to_hls(c.redF(), c.greenF(), c.blueF())
        nl = l * tl / 0.6 if l <= 0.6 else tl + (l - 0.6) * (1 - tl) / 0.4
        nr, ng, nb = colorsys.hls_to_rgb(th, max(0.0, min(1.0, nl)), min(1.0, s * ts / 0.7) if ts > 0.05 else s * 0.1)
        img.setPixelColor(x, y, QColor.fromRgbF(nr, ng, nb, c.alphaF()))
    if len(_CACHE) > 40:
        _CACHE.clear()
    _CACHE[key] = img.convertToFormat(QImage.Format_ARGB32_Premultiplied)
    return _CACHE[key]


def _part(kind, which):
    """從圖上剪下帽子或尾巴（只剪一次）"""
    key = (kind, which)
    if key in _CACHE:
        return _CACHE[key]
    _load()
    src = _IMG[kind]
    I = INFO[kind]
    if which == "hood":
        h = I["hood"]
        img = QImage(src.size(), QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        q = QPainter(img)
        # 帽子：圖上脖子以上的全部（不再用橢圓裁，青蛙的眼睛、鯊魚的背、恐龍的脖子才不會被切掉），手拿掉
        clip = QPainterPath()
        if h.get("poly"):                                   # 有指定範圍（兔兔裝：連長耳朵一起，身體不要）
            clip = _qpoly(h["poly"])
        else:
            clip.addRect(QRectF(0, 0, src.width(), h["ymax"]))
        for part in ("arm_far", "arm_near"):
            clip = clip.subtracted(_qpoly(WALK[kind][part]["poly"]))
        q.setClipPath(clip)
        q.drawImage(0, 0, src)
        q.end()
    else:
        t = I["tail"]
        img = src.copy(t["x0"], t["y0"], t["x1"] - t["x0"], t["y1"] - t["y0"])
    _CACHE[key] = img
    return img


def _pen(c, w):
    pe = QPen(QColor(c), w)
    pe.setCapStyle(Qt.RoundCap)
    pe.setJoinStyle(Qt.RoundJoin)
    return pe


def _ell(cx, cy, rx, ry):
    path = QPainterPath()
    path.addEllipse(QPointF(cx, cy), rx, ry)
    return path


def head_scale(kind, rig):
    """圖上 1 像素 = 貓咪畫布幾個單位（讓臉洞剛好套在貓咪的頭上）"""
    return rig.head[2] * 1.06 / INFO[kind]["face"][2]


def _apply_rotate(p, rig):
    """跟 paint_cat 一樣：整隻轉一個角度（打鬧站起來、溜滑梯…）"""
    if rig.rotate:
        px, py, deg = rig.rotate
        p.translate(px, py)
        p.rotate(deg)
        p.translate(-px, -py)


def paint_back(p, kind, rig):
    """貓咪後面那一層：帽子裡面的顏色（在臉的後面）、剪下來的尾巴（接在屁股後面）。畫布已經翻轉好，面向右"""
    I = INFO[kind]
    if I.get("lining") and rig.head:
        hx, hy, r = rig.head
        FX, FY, FRX, FRY = I["face"]
        k = head_scale(kind, rig)
        p.save()
        _apply_rotate(p, rig)
        if getattr(rig, "head_rot", None):
            px, py, ang = rig.head_rot
            p.translate(px, py)
            p.rotate(ang)
            p.translate(-px, -py)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(I["lining"]))
        p.drawEllipse(QPointF(hx, hy + r * 0.1), (FRX + 3) * k, (FRY + 3) * k)
        p.restore()
    if not I["tail"] or not rig.torsos:
        return
    _apply_rotate(p, rig)
    _, cx, cy, rx, ry = rig.torsos[0]
    k = head_scale(kind, rig) * 0.9
    t = I["tail"]
    img = _part(kind, "tail")
    bx, by = cx - rx * 0.8, cy + ry * 0.15
    if rig.no_flip:                                         # 正面站著：尾巴從屁股往旁邊伸
        bx, by = cx - rx * 0.6, cy + ry * 0.75
    p.save()
    p.translate(bx, by)
    p.rotate(-8)
    p.drawImage(QRectF(-(t["bx"] - t["x0"]) * k, -(t["by"] - t["y0"]) * k, img.width() * k, img.height() * k), img)
    p.restore()


def paint_front(p, kind, rig, fur, flip=False):
    """貓咪前面那一層：身體、袖子、褲管（參考圖的顏色、描邊、斑點）＋剪下來的帽子套在頭上"""
    I = INFO[kind]
    main, belly, line = QColor(I["main"]), QColor(I["belly"]), QColor(I["line"])
    fc, fl = fur
    _apply_rotate(p, rig)
    hx, hy, r = rig.head
    face = _ell(hx, hy + r * 0.08, r * 1.0, r * 0.92)
    allp = QPainterPath()
    allp.addRect(QRectF(-60, -60, 300, 300))
    p.save()
    p.setClipPath(allp.subtracted(face), Qt.IntersectClip)
    lw = 1.25
    for hip, foot, w, grp in rig.legs:                     # 褲管（腳掌露出來）
        if grp == "far":
            continue
        hx_, hy_, fx, fy = hip.x(), hip.y(), foot.x(), foot.y()
        L = math.hypot(fx - hx_, fy - hy_)
        if L < 1:
            continue
        u = max(0.0, (L - w * 0.8) / L)
        ex, ey = hx_ + (fx - hx_) * u, hy_ + (fy - hy_) * u
        p.setBrush(QColor(fc))
        p.setPen(_pen(fl, 1.1))
        p.drawEllipse(QPointF(fx, fy - w * 0.15), w * 0.95, w * 0.65)
        p.setPen(_pen(line, w * 1.35 + lw * 2))
        p.drawLine(QPointF(hx_, hy_), QPointF(ex, ey))
        p.setPen(_pen(main, w * 1.35))
        p.drawLine(QPointF(hx_, hy_), QPointF(ex, ey))
    for (px_, py_, prx, pry) in list(getattr(rig, "back_paws", [])) + list(rig.paws):   # 手掌
        p.setBrush(QColor(fc))
        p.setPen(_pen(fl, 1.1))
        p.drawEllipse(QPointF(px_, py_), prx, pry)
    for sh, pw, w, _g in list(getattr(rig, "back_arms", [])) + list(rig.arms):          # 袖子
        sx, sy, ex, ey = sh.x(), sh.y(), pw.x(), pw.y()
        L = math.hypot(ex - sx, ey - sy)
        if L < 1:
            continue
        u = max(0.0, (L - w * 0.3) / L)
        x2, y2 = sx + (ex - sx) * u, sy + (ey - sy) * u
        p.setPen(_pen(line, w * 1.05 + lw * 2))
        p.drawLine(QPointF(sx, sy), QPointF(x2, y2))
        p.setPen(_pen(main, w * 1.05))
        p.drawLine(QPointF(sx, sy), QPointF(x2, y2))
    for kind_, cx, cy, rx, ry in rig.torsos:               # 身體
        if rig.no_flip:                                     # 正面站著：胖胖的西洋梨形連身衣
            top, bot = cy - ry * 1.02, cy + ry * 0.95
            body = QPainterPath()
            body.moveTo(cx - rx * 1.0, top + 3)
            body.cubicTo(cx - rx * 1.15, cy - ry * 0.2, cx - rx * 1.7, cy + ry * 0.45, cx - rx * 1.45, bot - 4)
            body.cubicTo(cx - rx * 1.3, bot + 2, cx - rx * 0.45, bot + 3, cx, bot + 2)
            body.cubicTo(cx + rx * 0.45, bot + 3, cx + rx * 1.3, bot + 2, cx + rx * 1.45, bot - 4)
            body.cubicTo(cx + rx * 1.7, cy + ry * 0.45, cx + rx * 1.15, cy - ry * 0.2, cx + rx * 1.0, top + 3)
            body.cubicTo(cx + rx * 0.6, top - 2, cx - rx * 0.6, top - 2, cx - rx * 1.0, top + 3)
            body.closeSubpath()
        else:
            body = _ell(cx, cy, rx * 1.08, ry * 1.1)
        g = QLinearGradient(0, cy - ry, 0, cy + ry)
        g.setColorAt(0, main.lighter(108))
        g.setColorAt(1, main.darker(106))
        p.setBrush(g)
        p.setPen(Qt.NoPen)
        p.drawPath(body)
        p.save()
        p.setClipPath(body, Qt.IntersectClip)
        if I["spots"]:
            p.setBrush(main.darker(118))
            for (u, v, rr) in ((-0.55, -0.45, 0.16), (-0.2, -0.7, 0.11), (0.35, -0.55, 0.13), (-0.75, 0.05, 0.1)):
                p.drawEllipse(QPointF(cx + u * rx, cy + v * ry), rr * rx, rr * rx * 0.8)
        p.setBrush(belly)
        if rig.no_flip:                                     # 正面站著：肚子在正中間
            p.drawEllipse(QPointF(cx, cy + ry * 0.2), rx * 0.66, ry * 0.86)
        elif getattr(rig, "belly", None):                   # 仰躺：肚子朝上
            bx, by, brx, bry = rig.belly
            p.drawEllipse(QPointF(bx, by), brx * 1.1, bry * 1.1)
        else:
            p.drawEllipse(QPointF(cx + rx * 0.2, cy + ry * 0.95), rx * 0.85, ry * 0.55)
        p.restore()
        p.setBrush(Qt.NoBrush)
        p.setPen(_pen(line, lw))
        p.drawPath(body)
    p.restore()
    # 帽子（從圖上剪下來，臉洞對準貓咪的臉）
    img = _part(kind, "hood")
    FX, FY, FRX, FRY = I["face"]
    k = head_scale(kind, rig)
    p.save()
    if getattr(rig, "head_rot", None):                      # 頭轉了（仰躺）：帽子跟著轉
        px, py, ang = rig.head_rot
        p.translate(px, py)
        p.rotate(ang)
        p.translate(-px, -py)
    p.translate(hx, hy + r * 0.1)
    p.drawImage(QRectF(-FX * k, -FY * k, img.width() * k, img.height() * k), img)
    p.restore()
    for (px_, py_, prx, pry) in rig.paws:                   # 舉到臉旁邊的手（洗臉）：袖口和手掌在帽子前面
        if py_ < hy + r * 0.9:
            for sh, pw, w, _g in rig.arms:
                if abs(pw.x() - px_) < 0.5 and abs(pw.y() - py_) < 0.5:
                    sx, sy = sh.x() + (px_ - sh.x()) * 0.45, sh.y() + (py_ - sh.y()) * 0.45
                    L = math.hypot(px_ - sx, py_ - sy) or 1.0
                    u = max(0.0, (L - w * 0.3) / L)
                    x2, y2 = sx + (px_ - sx) * u, sy + (py_ - sy) * u
                    p.setPen(_pen(line, w * 1.05 + 2.5))
                    p.drawLine(QPointF(sx, sy), QPointF(x2, y2))
                    p.setPen(_pen(main, w * 1.05))
                    p.drawLine(QPointF(sx, sy), QPointF(x2, y2))
            p.setBrush(QColor(fc))
            p.setPen(_pen(fl, 1.1))
            p.drawEllipse(QPointF(px_, py_), prx, pry)


# ---------------------------------------------------------------- 走路：把手腳切開來動
# 每一款：手、腳在圖上的範圍（多邊形）、轉動的軸（肩膀、髖關節），身體側邊的線（手拿開後補上身體）
_FD = dict(
    arm_far=dict(poly=[(122, 247), (140, 232), (165, 236), (172, 246), (158, 272), (147, 294), (108, 296),
                       (98, 266), (112, 258)], pivot=(160, 240),
                 edge=[(134, 230), (144, 244), (147, 262), (144, 284), (141, 306)], side=1),
    arm_near=dict(poly=[(246, 222), (258, 216), (285, 250), (300, 272), (298, 293), (268, 295), (258, 276),
                        (250, 246)], pivot=(252, 236),
                  edge=[(251, 224), (258, 244), (261, 266), (262, 288), (262, 306)], side=-1),
    leg_far=dict(poly=[(141, 340), (209, 340), (206, 402), (126, 402), (128, 362), (139, 357)], pivot=(160, 334)),
    leg_near=dict(poly=[(209, 340), (292, 340), (296, 402), (209, 402)], pivot=(238, 334)),
    cut=340)
WALK = {
    "shark": dict(
        arm_far=dict(poly=[(155, 220), (176, 232), (168, 262), (156, 291), (126, 293), (121, 262), (128, 256)],
                     pivot=(163, 236),
                     edge=[(158, 226), (153, 248), (150, 270), (148, 298)], side=1),
        arm_near=dict(poly=[(252, 218), (266, 218), (300, 256), (302, 290), (268, 292), (258, 270), (252, 240)],
                      pivot=(256, 234),
                      edge=[(253, 224), (261, 248), (266, 272), (269, 298)], side=-1),
        leg_far=dict(poly=[(150, 343), (207, 343), (203, 404), (136, 404), (141, 360)], pivot=(172, 336)),
        leg_near=dict(poly=[(207, 343), (292, 343), (296, 404), (207, 404)], pivot=(242, 337)),
        cut=343),
    "frog": dict(_FD, arm_far=dict(_FD["arm_far"], poly=[(108, 248), (114, 230), (126, 220), (142, 222),
                                                          (165, 236), (172, 246), (158, 272), (147, 294),
                                                          (108, 296), (98, 266)])),
    "dino": _FD,
    "bunny": dict(
        # 袖子的外緣緊貼著耳朵的下緣（中間是背景的小空隙）
        arm_far=dict(poly=[(84, 270), (78, 252), (82, 240), (84, 222), (97, 203), (110, 186), (128, 183),
                           (140, 196), (146, 226), (132, 250), (118, 270)],
                     pivot=(126, 208), edge=[(130, 192), (118, 214), (106, 236), (97, 258), (93, 280),
                                             (94, 296)], side=1),
        arm_near=dict(poly=[(220, 204), (234, 199), (249, 220), (261, 239), (264, 262), (240, 270), (228, 266),
                            (224, 240)],
                      pivot=(228, 214), edge=[(224, 206), (229, 238), (232, 262), (233, 294)], side=-1),
        leg_far=dict(poly=[(102, 322), (190, 322), (186, 382), (98, 382)], pivot=(135, 315)),
        leg_near=dict(poly=[(190, 322), (258, 322), (262, 382), (190, 382)], pivot=(205, 315)),
        cut=322),
}
# 原圖是走路中的姿勢（腳一前一後、手往外張）。手腳的尖端在圖上的位置（腳掌、手掌），
# 和「站好」時要轉到的角度（跟正下方差幾度，正 = 往右）：站著時腳直直的、手自然垂下
for _W, _tips in ((WALK["shark"], dict(leg_far=(165, 378), leg_near=(262, 372), arm_far=(140, 272),
                                         arm_near=(285, 272))),
                  (_FD, dict(leg_far=(155, 376), leg_near=(258, 367), arm_far=(125, 278), arm_near=(280, 277))),
                  (WALK["frog"], dict(arm_far=(125, 278))),
                  (WALK["bunny"], dict(leg_far=(130, 362), leg_near=(225, 352), arm_far=(100, 252),
                                       arm_near=(244, 252)))):
    for _k, _tip in _tips.items():
        _W[_k]["tip"] = _tip
STAND = dict(leg_far=-4.0, leg_near=7.0, arm_far=-14.0, arm_near=13.0)
LEG_SWING, ARM_SWING, LEG_LIFT = 13.0, 14.0, 7.0     # 走路：腳前後擺幾度、手前後擺幾度、往前跨的腳抬多高（圖上像素）


def _qpoly(pts):
    path = QPainterPath()
    path.moveTo(QPointF(*pts[0]))
    for pt in pts[1:]:
        path.lineTo(QPointF(*pt))
    path.closeSubpath()
    return path


def _walk_parts(kind, color):
    """把整張圖切成：身體（手腳挖掉、手底下的身體補起來）、兩隻手、兩隻腳。都跟原圖一樣大，位置不變"""
    key = (kind, color, "walk")
    if key in _CACHE:
        return _CACHE[key]
    src = _recolor(kind, color)
    W = WALK[kind]
    I = INFO[kind]
    size = src.size()

    def piece(clip):
        img = QImage(size, QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        q = QPainter(img)
        q.setRenderHint(QPainter.Antialiasing)
        q.setClipPath(clip)
        q.drawImage(0, 0, src)
        q.end()
        return img

    allp = QPainterPath()
    allp.addRect(QRectF(0, 0, size.width(), size.height()))
    holes = QPainterPath()
    for part in ("arm_far", "arm_near", "leg_far", "leg_near"):
        hole = _qpoly(W[part]["poly"])
        if part.startswith("arm"):                         # 肩膀那一小塊留在身體上（手轉開時肩膀不會缺一角）
            px, py = W[part]["pivot"]
            sh = QPainterPath()
            sh.addEllipse(QPointF(px, py), 14, 14)
            hole = hole.subtracted(sh)
        holes = holes.united(hole)
    base = piece(allp.subtracted(holes))
    q = QPainter(base)                                     # 手拿開以後：手底下的身體補起來（衣服的顏色＋側邊的描邊）
    q.setRenderHint(QPainter.Antialiasing)
    main, line = QColor(I["main"]), QColor(I["line"])
    for part in ("arm_far", "arm_near"):
        A = W[part]
        pts = list(A["edge"])
        sd = A["side"]                                     # 身體在線的哪一邊（+1 右邊、-1 左邊）
        (x1, y1), (x2, y2) = pts[0], pts[-1]
        ext = [(x1, y1 - 60)] + pts + [(x2, y2 + 60)]      # 身體側邊的線往上下延長
        inside = _qpoly(ext + [(x2 + sd * 140, y2 + 60), (x1 + sd * 140, y1 - 60)])
        patch = _qpoly(A["poly"]).intersected(inside)
        g = QLinearGradient(x1, 0, x1 + sd * 30, 0)
        g.setColorAt(0, main.darker(112 if main.lightness() < 200 else 103))   # 白色的衣服：陰影淡一點，不然看起來灰灰一塊
        g.setColorAt(1, main)
        q.save()                                           # 補的那塊稍微放大一點，跟旁邊的身體接起來不會有縫
        q.setClipPath(inside)
        q.setPen(_pen(main, 3.0))
        q.setBrush(g)
        q.drawPath(patch)
        q.restore()
        q.save()
        q.setClipPath(_qpoly(A["poly"]))
        q.setPen(_pen(line, 3.8))
        q.setBrush(Qt.NoBrush)
        edge = QPainterPath()
        edge.moveTo(QPointF(*ext[0]))
        for i in range(1, len(ext) - 1):                   # 圓滑的側邊（跟原圖的描邊一樣粗）
            mx, my = (ext[i][0] + ext[i + 1][0]) / 2, (ext[i][1] + ext[i + 1][1]) / 2
            edge.quadTo(QPointF(*ext[i]), QPointF(mx, my))
        edge.lineTo(QPointF(*ext[-1]))
        q.drawPath(edge)
        q.restore()
        B = A.get("behind")
        if B:
            q.save()
            q.setClipPath(_qpoly(A["poly"]))
            q.setPen(Qt.NoPen)
            q.setBrush(main)
            q.drawPath(_qpoly(B["poly"]).subtracted(inside))
            q.setPen(_pen(line, 3.6))
            bl = QPainterPath()
            bl.moveTo(QPointF(*B["line"][0]))
            for pt in B["line"][1:]:
                bl.lineTo(QPointF(*pt))
            q.drawPath(bl)
            q.restore()
    q.end()
    out = dict(base=base)
    for part in ("arm_far", "arm_near"):
        out[part] = piece(_qpoly(W[part]["poly"]))
    caps = QPainterPath()                                  # 大腿根：不動的一小塊墊在底下，腳轉開時接縫不會露出白縫
    band = QPainterPath()
    band.addRect(QRectF(0, W["cut"] - 2, size.width(), 9))
    for part in ("leg_far", "leg_near"):
        caps = caps.united(band.intersected(_qpoly(W[part]["poly"])))
    out["caps"] = piece(caps)
    for part in ("leg_far", "leg_near"):                   # 腳：往上多切一段（藏在身體後面），轉的時候接縫才不會露出來
        pts = [(x, (y if y > W["cut"] + 1 else y - 16)) for x, y in W[part]["poly"]]
        out[part] = piece(_qpoly(pts))
    _CACHE[key] = out
    return out


def _paint_walk_pieces(p, kind, color, ph, k, layer):
    """layer "back"：兩隻腳（在身體後面）；"body"：身體；"front"：兩隻手"""
    parts = _walk_parts(kind, color)
    W = WALK[kind]
    R = QRectF(0, 0, parts["base"].width() * k, parts["base"].height() * k)

    def draw(name, ang, lift=0.0):
        px, py = W[name]["pivot"]
        p.save()
        p.translate(px * k, py * k - lift * k)
        p.rotate(ang)
        p.translate(-px * k, -py * k)
        p.drawImage(R, parts[name])
        p.restore()

    gy = max(W["leg_far"]["tip"][1], W["leg_near"]["tip"][1])   # 腳掌踩地的高度（原圖裡踩在地上的那隻腳）

    def pose(name, target):
        """轉到 target 度（跟正下方差幾度、正 = 往右）要轉多少；腳的話順便算要抬多少才會剛好踩在地上
        （原圖往前跨的那隻腳是抬起來的，站好時要放下來踩地）"""
        px, py = W[name]["pivot"]
        tx, ty = W[name]["tip"]
        cur = math.degrees(math.atan2(tx - px, ty - py))
        L = math.hypot(tx - px, ty - py)
        rot = cur - target                                 # Qt 的 rotate 正 = 順時針（尖端往左）
        lift = py + L * math.cos(math.radians(target)) - gy
        return rot, lift

    sw = math.sin(ph) if ph is not None else 0.0
    if layer == "back":
        p.drawImage(R, parts["caps"])
        # 站好的時候腳直直的；走路：一前一後跨，往前跨的那隻抬起來
        for name, sg in (("leg_far", 1), ("leg_near", -1)):
            target = STAND[name] + (sg * LEG_SWING * sw)
            rot, lift = pose(name, target)
            step = 0.0
            if ph is not None:
                step = LEG_LIFT * max(0.0, sg * math.cos(ph)) if sg * sw > -0.2 else 0.0
            draw(name, rot, lift + step)
        # 面向那一側的手（畫面右邊、貓咪的左手）：在身體後面，肩膀接身體的地方被身體蓋住
        rot, _ = pose("arm_near", STAND["arm_near"] + ARM_SWING * sw)
        draw("arm_near", rot)
    elif layer == "body":
        p.drawImage(R, parts["base"])
    else:                                                  # 另一隻手（畫面左邊）：在身體前面
        # 兩隻手都自然垂下；走路時跟同一邊的腳反方向擺。貓咪轉向時整張翻過來，前後也跟著對調
        rot, _ = pose("arm_far", STAND["arm_far"] - ARM_SWING * sw)
        draw("arm_far", rot)


# ---------------------------------------------------------------- 站著、走路：整張圖
SPRITE_X = 170                                          # 圖上身體正中間的 x（對準貓咪的中心）


def sprite_scale(kind, face_rig):
    return face_rig.head[2] * 1.06 / INFO[kind]["face"][2]


def paint_sprite(p, kind, look, face_rig, s, flip, ph=None, shadow=True):
    """穿著衣服站著、走路：整張參考圖（手腳換成貓咪的毛色），臉洞裡畫這隻貓自己的臉。
    face_rig：站著（amount=0）的骨架，用來畫臉（眼睛、嘴巴、看的方向）。ph：走路的步伐（None＝站著不動）"""
    FX, FY, FRX, FRY = INFO[kind]["face"]
    feet, top = INFO[kind]["feet"], INFO[kind]["top"]
    hx, hy, r = face_rig.head
    k = sprite_scale(kind, face_rig) * s
    bob = abs(math.sin(ph)) * 12 * k if ph is not None else 0.0
    tilt = math.sin(ph) * 4 if ph is not None else 0.0
    X0, gy = MIRROR_X * s, GROUND_Y * s
    if shadow:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 38))
        p.drawEllipse(QPointF(X0, gy + 1 * s), 62 * k, 8 * k)
    p.save()
    p.translate(X0, gy)
    if flip:
        p.scale(-1, 1)
    p.rotate(tilt)
    p.translate(-SPRITE_X * k, -feet * k - bob)
    cx_s, cy_s = FX * k, FY * k
    p.save()                                            # 臉：只畫在臉洞裡面
    clip = QPainterPath()
    clip.addEllipse(QPointF(cx_s, cy_s), (FRX + 6) * k, (FRY + 8) * k)
    cut = QPainterPath()
    cut.addRect(QRectF(cx_s - 400, cy_s - top * k, 800, 800))
    p.setClipPath(clip.intersected(cut), Qt.IntersectClip)
    if INFO[kind].get("lining"):                        # 帽子裡面：臉和帽口中間的縫不要空白
        p.fillPath(clip, QColor(INFO[kind]["lining"]))
    if flip:                                            # 臉不要左右相反（貓咪自己的臉本來就會跟著翻）
        p.translate(cx_s, 0)
        p.scale(-1, 1)
        p.translate(-cx_s, 0)
    p.translate(cx_s - hx * s, cy_s + 2 * k - hy * s)
    paint_cat(p, look, face_rig, s, flip)
    p.restore()
    col = QColor(look.main_color).name()                # 站好：腳直直、手垂下；走路：腳前後跨、手前後擺
    if True:
        for layer in ("back", "body", "front"):
            _paint_walk_pieces(p, kind, col, ph, k, layer)
    p.restore()


def sprite_head(kind, face_rig, s, flip):
    """整張圖畫的時候，臉在視窗的哪裡（泡泡、愛心用）"""
    FX, FY, FRX, FRY = INFO[kind]["face"]
    k = sprite_scale(kind, face_rig) * s
    x = (FX - SPRITE_X) * k
    return QPointF(MIRROR_X * s + (-x if flip else x), GROUND_Y * s - (INFO[kind]["feet"] - FY) * k)


# ---------------------------------------------------------------- 脫下來放在地上
FLAT_W, FLAT_H, FLAT_G = 120, 74, 70


def _fpath(pts, closed=True):
    """平滑的曲線（每個點當控制點，中點連起來）"""
    path = QPainterPath()
    n = len(pts)
    mid = lambda i: QPointF((pts[i % n][0] + pts[(i + 1) % n][0]) / 2, (pts[i % n][1] + pts[(i + 1) % n][1]) / 2)
    if closed:
        path.moveTo(mid(0))
        for i in range(1, n + 1):
            path.quadTo(QPointF(*pts[i % n]), mid(i))
        path.closeSubpath()
    else:
        path.moveTo(QPointF(*pts[0]))
        for i in range(1, n - 1):
            path.quadTo(QPointF(*pts[i]), mid(i) if i < n - 2 else QPointF(*pts[n - 1]))
    return path


def _ffill(p, path, col, line, w=1.5, shade=True):
    p.setPen(_pen(line, w))
    if shade:
        r = path.boundingRect()
        g = QLinearGradient(0, r.top(), 0, r.bottom())
        g.setColorAt(0, QColor(col).lighter(108))
        g.setColorAt(1, QColor(col).darker(112))
        p.setBrush(g)
    else:
        p.setBrush(QColor(col))
    p.drawPath(path)


def _fold(p, line, pts, w=0.9, a=150):
    c = QColor(line)
    c.setAlpha(a)
    p.setPen(_pen(c, w))
    p.setBrush(Qt.NoBrush)
    p.drawPath(_fpath(pts, False))


def _folded_stack(p, kind, x0, x1, top, G, main, belly, line):
    """摺好的身體和褲子：兩層疊起來、邊角圓圓的，最下面那層前面露出兩隻腳底（粉紅肉球）"""
    lining = QColor("#fbe4dc")
    pink = QColor("#f4a6b4")
    mid = (top + G) / 2
    lo = _rrect(x0, mid - 1, x1 - x0, G - mid + 1, 3.5)            # 下層（褲子摺起來）
    _ffill(p, lo, main.darker(104), line, 1.3)
    cx = (x0 + x1) / 2
    for fx in (cx - 6.5, cx + 6.5):                                    # 摺起來的褲管：腳底朝前，有肉球
        cy = (mid + G) / 2 + 0.5
        p.setPen(_pen(line, 1.1))
        p.setBrush(lining)
        p.drawEllipse(QPointF(fx, cy), 4.2, 3.6)
        p.setPen(Qt.NoPen)
        p.setBrush(pink)
        p.drawEllipse(QPointF(fx, cy + 0.9), 1.8, 1.4)
        for dx in (-2.0, 0.0, 2.0):
            p.drawEllipse(QPointF(fx + dx, cy - 1.6 - (0.4 if dx == 0 else 0)), 0.75, 0.75)
    up = _rrect(x0 + 5, top, x1 - x0 - 10, mid - top + 1, 3.5)    # 上層（身體摺起來）
    _ffill(p, up, main, line, 1.3)
    p.save()
    p.setClipPath(up)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(belly))                                      # 肚子那塊淺色：摺起來露出一角
    p.drawPath(_rrect(x1 - 18, top + 3.5, 10, mid - top + 4, 4))
    if INFO[kind]["spots"]:
        p.setBrush(QColor(main).darker(114))
        for x, y, r in ((x0 + 10, top + 5, 1.5), (x0 + 16, top + 8, 1.1)):
            p.drawEllipse(QPointF(x, y), r, r * 0.8)
    p.restore()
    for sx in (x0 + 5, x1 - 5):                                    # 兩邊摺起來的地方：圓圓的布邊
        _fold(p, line, [(sx + (3 if sx < x1 - 6 else -3), top + 2), (sx + (5 if sx < x1 - 6 else -5), (top + mid) / 2),
                        (sx + (3 if sx < x1 - 6 else -3), mid - 1)], 0.8, 90)


def _rrect(x, y, w, h, r):
    path = QPainterPath()
    path.addRoundedRect(QRectF(x, y, w, h), r, r)
    return path


def paint_flat(p, kind, t=0.0):
    """放在地上的造型衣（外圍加一圈深色的粗描邊；畫一次就存起來）"""
    key = (kind, "flat2")
    img = _CACHE.get(key)
    SC = 4.0
    if img is None:
        from PySide6.QtCore import QSize
        img = QImage(QSize(int(FLAT_W * SC), int(FLAT_H * SC)), QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        q = QPainter(img)
        q.setRenderHint(QPainter.Antialiasing)
        body = QImage(img.size(), QImage.Format_ARGB32_Premultiplied)
        body.fill(0)
        b = QPainter(body)
        b.scale(SC, SC)
        _paint_flat_raw(b, kind, shadow=False)
        b.end()
        q.scale(SC, SC)
        _flat_shadow(q)
        q.resetTransform()
        outlined(q, kind, img.size(), 1.0, QPointF(0, 0), 1.1 * SC,
                 lambda qq: qq.drawImage(0, 0, body))
        q.end()
        _CACHE[key] = img
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawImage(QRectF(0, 0, FLAT_W, FLAT_H), img)
    p.restore()


def _flat_shadow(p):
    x0, x1 = 38, 84
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 0, 0, 30))
    p.drawEllipse(QPointF((x0 + x1) / 2, FLAT_G), (x1 - x0) / 2 + 4, 3.4)


def _paint_flat_raw(p, kind, shadow=True):
    """脫下來的衣服：身體和褲子摺好疊在下面，帽子（原圖剪下來的）擺在上面，帽口露出淺粉色的內裡"""
    _load()
    I = INFO[kind]
    main, belly = QColor(I["main"]), QColor(I["belly"])
    line = QColor(I["line"]).lighter(125)
    G = FLAT_G
    x0, x1, top = 38, 84, G - 22                                   # 疊好的衣服：跟帽子差不多寬
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    if shadow:
        _flat_shadow(p)
    if I["tail"]:                                                  # 尾巴：從疊好的衣服後面露出來一點
        T = I["tail"]
        img = _part(kind, "tail")
        k = 0.2
        p.save()
        p.translate(x0 + 6, G - 10)
        p.rotate(-18)
        p.translate(-(T["bx"] - T["x0"]) * k, -(T["by"] - T["y0"]) * k)
        p.drawImage(QRectF(0, 0, img.width() * k, img.height() * k), img)
        p.restore()
    _folded_stack(p, kind, x0, x1, top, G, main, belly, line)
    # 帽子：原圖剪下來的帽子擺在最上面，微微往後靠
    h = I["hood"]
    FX, FY, FRX, FRY = I["face"]
    img = _part(kind, "hood")
    k = 42.0 / (h["ymax"] - (h["cy"] - h["ry"]))
    p.save()
    p.translate((x0 + x1) / 2 + 2, top + 5)                         # 帽子底部中間：陷進衣服上面一點點
    p.rotate(-6)
    p.translate(-h["cx"] * k, -h["ymax"] * k)
    p.setPen(Qt.NoPen)                                             # 帽口：淺粉色的內裡（裡面空空的、軟軟的）
    g = QLinearGradient(0, (FY - FRY) * k, 0, (FY + FRY) * k)       # 上面暗（帽沿的影子）、下面亮
    g.setColorAt(0, QColor(main).darker(150))
    g.setColorAt(0.45, QColor("#d9b3ab"))
    g.setColorAt(1, QColor("#f6ddd5"))
    p.setBrush(g)
    p.drawEllipse(QPointF(FX * k, FY * k), (FRX + 4) * k, (FRY + 4) * k)
    c = QColor("#c99b92")                                          # 裡面軟軟的布皺摺
    c.setAlpha(150)
    p.setPen(_pen(c, 1.0))
    p.setBrush(Qt.NoBrush)
    p.drawPath(_fpath([((FX - 28) * k, (FY + 10) * k), ((FX - 6) * k, (FY + 2) * k), ((FX + 18) * k, (FY + 14) * k)], False))
    p.drawImage(QRectF(0, 0, img.width() * k, img.height() * k), img)
    p.restore()
    p.restore()


# ---------------------------------------------------------------- 外框：整隻（穿著衣服）外圍一圈加黑加粗的描邊
OUTLINE = {"shark": "#0d1519", "frog": "#141b0c", "dino": "#141b0c", "bunny": "#1e181a"}


def outlined(p, kind, size, dpr, origin, radius, paint):
    """把 paint(q) 畫的東西先畫在一張透明的圖上，外圍加一圈深色的粗描邊，再貼到 p 上。
    size：圖的大小（視窗像素）、origin：圖的左上角在 p 座標裡的位置、radius：描邊多粗（像素）"""
    from PySide6.QtCore import QSize
    w, h = int(size.width() * dpr + 0.5), int(size.height() * dpr + 0.5)
    img = QImage(QSize(w, h), QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    img.setDevicePixelRatio(dpr)
    q = QPainter(img)
    q.setRenderHint(QPainter.Antialiasing)
    q.setRenderHint(QPainter.SmoothPixmapTransform)
    paint(q)
    q.end()
    sil = QImage(img)                                    # 剪影：同樣的形狀，整片塗深色
    q = QPainter(sil)
    q.setCompositionMode(QPainter.CompositionMode_SourceIn)
    q.fillRect(sil.rect(), QColor(OUTLINE[kind]))
    q.end()
    sil.setDevicePixelRatio(dpr)
    p.save()
    if radius is None:                                   # 細外框：剛好一個像素寬、實心、不會斷斷續續
        # 剪影往上下左右各錯開整整 1 個螢幕像素（斜的四個方向淡一點，轉角才圓），不做平滑縮放 → 線是連續的
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        px = 1.0 / dpr
        for dx, dy, op in ((-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0),
                           (-1, -1, 0.55), (1, -1, 0.55), (-1, 1, 0.55), (1, 1, 0.55)):
            p.setOpacity(op)
            p.drawImage(QPointF(origin.x() + dx * px, origin.y() + dy * px), sil)
        p.setOpacity(1.0)
    else:
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        n = 16
        for i in range(n):                               # 剪影往四周錯開一點點畫一圈 → 外框
            a = 2 * math.pi * i / n
            p.drawImage(QPointF(origin.x() + math.cos(a) * radius, origin.y() + math.sin(a) * radius), sil)
    p.drawImage(origin, img)
    p.restore()
