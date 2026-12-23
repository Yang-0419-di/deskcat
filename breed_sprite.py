"""
breed_sprite.py — 用使用者的參考圖零件組出各種動作（布偶貓 rag_art.py、緬因貓 coon_art.py…每個品種一筆 BREED_CONFIG）

參考圖只有一張側面走路的圖，拆成這些零件（參考圖的像素座標）：
  body       身體（不含頭、四隻腳、尾巴）            固定底圖
  head       頭（耳朵、臉罩、眼睛、鼻嘴、鬍鬚、臉頰毛）  跟著身體走，可以單獨轉一點角度
  tail       尾巴                                      繞尾巴根擺動／放下
  leg_back   近側後腳   leg_front  近側前腳              走路：從髖關節往下彎（上面不動、腳掌挪最多）
  leg_bfar   遠側後腳   leg_ffar   遠側前腳              走路：跟近側的反方向擺
  leg_front_far  近側前腳的暗一點版本：坐著時當遠側前腳用
  fill_back / fill_front / neck_fill  腳、頭挪開時露出來的地方墊的奶油白（同色塊，不會看到洞）

圖層順序（Z-index，由下往上）：
  地上影子（cat_render 畫）→ 尾巴 → 遠側後腳 → 遠側前腳 → 身體 → 墊色 → 近側後腳 → 近側前腳
  → 坐姿的大腿 → 脖子墊色 → 頭 → 閉眼／張嘴（畫在頭上）

缺的動作用原圖零件組出來（旋轉、平移、拉長、遮罩），只有被遮住或原圖沒有的地方才補同色塊＋深色描邊：
  站／走／跑／聞／被抓／跳／空翻／爬視窗／打鬧：原圖＋腳彎曲＋尾巴擺
  坐（理毛、打哈欠、舔毛）：身體往後轉坐下、前腳拉長撐地、補一塊圓圓的大腿、頭轉回來；理毛把前腳舉到嘴邊
  睡覺：整隻趴低（腳藏到身體下面）、尾巴放下來、頭低一點、閉眼，地面那條切線補描邊
  伸懶腰／準備撲：身體往前壓低、前腳往前伸
正面的動作用第二張參考圖（rag_art_front.py）：
  打字、仰躺：整張圖；紙箱探頭：只取頭、前腳、尾巴（紙箱用遊戲裡的紙箱）
  站起來（舉手、咬滑鼠、穿造型衣以外的站姿）：身體四肢用 cat_render 的向量畫法，頭換成正面坐姿那張的頭
  側面站著被摸：身體四肢用向量畫法，頭換成側面那張的頭
"""
import base64
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QImage, QPainter, QColor, QPen, QPainterPath, QTransform

import rag_art
import rag_art_front

S = 0.225                              # 參考圖 1 像素 = 畫布 0.225
AX, AY = 290.0, 325.0                  # 參考圖的這一點（身體中間、腳底）對到畫布的 (CX, 地面)
CX = 68.0
HIP_Y = 262.0                          # 近側兩隻腳的髖關節
HIP_FAR_Y = 288.0                      # 遠側兩隻腳露出來的地方的上緣
TAIL_PIVOT = (155.0, 205.0)
NECK = (405.0, 215.0)                  # 頭轉動的軸
EYES = ((382.0, 147.0), (450.0, 147.0))
EYE_R = (21.0, 25.0)
MOUTH = (418.0, 183.0)
MASK = QColor("#7d6c62")               # 眼睛周圍臉罩的顏色
INK = QColor("#25241f")                # 描邊
CREAM = QColor("#f9f4ea")
LINE_W = 4.6                           # 補畫的描邊粗細（跟原圖的線差不多粗）

SIT_TILT = -30.0                       # 坐下時身體往後轉幾度
SIT_PIVOT = (205.0, 322.0)
# 下面這些由 _use() 依品種填入（BREED_CONFIG）
ART = ART_FRONT = None
LEG_FRONT_HIP_X = LEG_BACK_HIP_X = BFAR_HIP_X = SIT_FAR_DX = SLEEP_DROP = SIDE_HEAD_K = 0.0
STRETCH_PIVOT = SIDE_HEAD_C = (0.0, 0.0)
POSE_DX = {}
SIT_LEG_SKIP = 0.0
SIT_FILL_ON_TOP = False
F_EYES = ()
F_EYE_R = (1.0, 1.0)
F_MASK = QColor("#000000")
FILL_KEYS = ("fill_back", "fill_front")

POSES = {"stand", "sit", "groom", "yawn", "lick", "sleep", "stretch", "crouch",
         "type", "boxhead", "standup_side", "standup", "belly_side"}

# ---- 正面動作那張圖（rag_art_front.py，放大 3 倍後的像素座標）
SF = 0.6 / rag_art_front.UP          # 正面圖 1 像素 = 畫布多少
FRONT = {                              # 每個動作：腳底中間那一點（對到畫布的 (MIRROR_X, 地面)）
    "type": ("f_type", 582.0, 590.0),
    "belly": ("f_belly", 1390.0, 630.0),
}
BOX_RIM = (1755.0, 440.0)
F_HEAD_C = (171.0, 300.0)              # 正面的頭（f_head）：臉的中心（放大後座標）
F_HEAD_W = 255.0                       # 正面的頭的寬（不含臉頰的毛）              # 紙箱探頭那張：前腳搭著的箱子邊緣（中間）
MIRROR_X = 70.0

_imgs = {}


def _img(key):
    k = (_cur, key)
    if k not in _imgs:
        (x, y), data = (ART.IMG.get(key) or ART_FRONT.IMG[key])
        img = QImage.fromData(base64.b64decode(data), "PNG")
        _imgs[k] = (x, y, img) if not img.isNull() else None
    return _imgs[k]


def available():
    try:
        return all(_img(k) for k in list(ART.IMG) + list(ART_FRONT.IMG))
    except Exception:      # noqa: BLE001
        return False


def _draw(p, key, tr=None):
    x, y, img = _img(key)
    if tr is not None:
        p.save()
        p.setTransform(tr, True)
    p.drawImage(QPointF(x, y), img)
    if tr is not None:
        p.restore()


def _bend(p, key, k, hip_y, tr=None, step=2.0):
    """把腳那塊圖彎過去：第 y 列往旁邊挪 k * (y - 髖) ^ 2 / 跨度（髖關節不動，腳掌挪最多）"""
    x0, y0, img = _img(key)
    if tr is not None:
        p.save()
        p.setTransform(tr, True)
    span = (y0 + img.height()) - hip_y
    y = 0.0
    while y < img.height():
        h = min(step, img.height() - y)
        d = max(0.0, y0 + y + h / 2 - hip_y)
        dx = k * d * d / max(1.0, span)
        p.drawImage(QRectF(x0 + dx, y0 + y, img.width(), h + 0.6), img, QRectF(0, y, img.width(), h + 0.6))
        y += step
    if tr is not None:
        p.restore()


def _rot(px, py, deg):
    t = QTransform()
    t.translate(px, py)
    t.rotate(deg)
    t.translate(-px, -py)
    return t


def _pen(w=LINE_W, c=INK):
    pen = QPen(c, w)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def _k(ang, scale=0.8, lim=0.5):
    return max(-lim, min(lim, -math.tan(math.radians(ang)) * scale))


# ---------------------------------------------------------------- 頭（含閉眼、張嘴）
def _head(p, rig, tr):
    """頭 → 臉上的變化。tr = 頭的位置／角度（脖子墊色要在畫身體之前先畫，見 _neck）"""
    _draw(p, "head", tr)
    p.save()
    p.setTransform(tr, True)
    eyes = getattr(rig, "eyes", "open")
    if eyes not in ("open", "wide"):
        rx, ry = EYE_R
        for ex, ey in EYES:
            p.setPen(Qt.NoPen)
            p.setBrush(MASK)
            p.drawEllipse(QPointF(ex, ey), rx, ry)
            p.setPen(_pen(4.2))
            p.setBrush(Qt.NoBrush)
            q = QPainterPath()
            if eyes == "happy":
                q.moveTo(ex - rx * 0.8, ey + 4)
                q.quadTo(ex, ey - ry * 0.9, ex + rx * 0.8, ey + 4)
            elif eyes in ("sad", "grumpy"):
                q.moveTo(ex - rx * 0.8, ey)
                q.lineTo(ex + rx * 0.8, ey)
            else:
                q.moveTo(ex - rx * 0.8, ey - 2)
                q.quadTo(ex, ey + ry * 0.7, ex + rx * 0.8, ey - 2)
            p.drawPath(q)
    mouth = getattr(rig, "mouth", "normal")
    amt = getattr(rig, "mouth_amt", 0.0)
    mx, my = MOUTH
    if mouth == "yawn" and amt > 0.05:           # 打哈欠：張大嘴（補畫：深紅色的嘴、粉紅舌頭、小虎牙）
        w, h = 10 + 10 * amt, 6 + 22 * amt
        c = QPointF(mx, my + h * 0.6)
        p.setPen(_pen(3.6))
        p.setBrush(QColor("#6b2430"))
        p.drawEllipse(c, w, h)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ef8a9c"))
        p.drawEllipse(QPointF(mx, c.y() + h * 0.5), w * 0.7, h * 0.38)
        p.setBrush(QColor("#ffffff"))
        for s in (-1, 1):
            x0, y0 = mx + s * w * 0.55, c.y() - h * 0.8
            tooth = QPainterPath()
            tooth.moveTo(x0 - 2.2, y0)
            tooth.lineTo(x0 + 2.2, y0)
            tooth.lineTo(x0, y0 + 5 + 3 * amt)
            tooth.closeSubpath()
            p.drawPath(tooth)
    elif mouth == "open":
        p.setPen(_pen(3.2))
        p.setBrush(QColor("#c95668"))
        p.drawEllipse(QPointF(mx, my + 6), 7, 8)
    if getattr(rig, "tongue", False):            # 舔：小舌頭
        p.setPen(_pen(2.6))
        p.setBrush(QColor("#ef8a9c"))
        p.drawEllipse(QPointF(mx + 4, my + 9), 5.5, 7)
    p.restore()


def _lerp_tr(a, b, k):
    return QTransform(a.m11() + (b.m11() - a.m11()) * k, a.m12() + (b.m12() - a.m12()) * k,
                      a.m21() + (b.m21() - a.m21()) * k, a.m22() + (b.m22() - a.m22()) * k,
                      a.dx() + (b.dx() - a.dx()) * k, a.dy() + (b.dy() - a.dy()) * k)


def _neck(p, tr, body=None):
    """脖子墊色（頭周圍的原圖毛色）：畫在身體下面。坐著、睡覺時頭和身體轉的角度不一樣，
    就從「跟著身體」到「跟著頭」之間一層一層掃過去，把後頸、下巴下面裂開的地方整塊填滿"""
    steps = [_lerp_tr(body, tr, k / 8.0) for k in range(8)] + [tr] if body is not None else [tr]
    if body is not None:
        for t_ in steps:                       # 先整塊深色（外圍一圈粗黑描邊）
            _draw(p, "neck_sil", t_)
    for t_ in steps:                           # 再蓋上毛色
        _draw(p, "neck_fill", t_)


def _ground_line(p, key, tr, cut_y, ground):
    """身體被地面切掉的地方：沿著地面補一條描邊（只在那一列有身體的範圍）"""
    x0, y0, img = _img(key)
    row = int(cut_y - y0)
    if row < 0 or row >= img.height():
        return
    xs = [x for x in range(0, img.width(), 2) if img.pixelColor(x, row).alpha() > 160]
    if not xs:
        return
    a = tr.map(QPointF(x0 + xs[0], cut_y))
    b = tr.map(QPointF(x0 + xs[-1], cut_y))
    p.setPen(_pen(LINE_W * 1.1))
    p.drawLine(QPointF(a.x() + 3, ground - 1.2), QPointF(b.x() - 3, ground - 1.2))


# ---------------------------------------------------------------- 各種動作
def _stand(p, rig, info):
    angles = info.get("angles") or (0, 0, 0, 0)
    body = info.get("body_tr") or QTransform()
    p.save()
    p.setTransform(_rot(*TAIL_PIVOT, -info.get("sway", 0.0) * 2.2) * body, True)
    _draw(p, "tail")
    p.restore()
    _bend(p, "leg_bfar", _k(angles[3]), HIP_FAR_Y, body)
    _bend(p, "leg_ffar", _k(angles[1]), HIP_FAR_Y, body)
    head = info.get("head_tr") or QTransform()
    if info.get("head_tr") is not None:
        _neck(p, head * body)
    _draw(p, "body", body)
    _draw(p, "fill_back", body)
    _draw(p, "fill_front", body)
    _bend(p, "leg_back", _k(angles[2]), HIP_Y, body)
    _bend(p, "leg_front", _k(angles[0], info.get("front_k", 0.8), info.get("front_lim", 0.5)), HIP_Y, body)
    _head(p, rig, head * body)


def _sit(p, rig, info, pose):
    """坐下：身體繞屁股往後轉（前面抬高），前腳拉長撐地，補一塊大腿，頭轉回接近水平"""
    t = info.get("t", 0.0)
    tilt = SIT_TILT
    R = SIT_PIVOT                                 # 屁股著地的那一點
    body = _rot(*R, tilt)
    ground = AY
    p.save()
    p.setClipRect(QRectF(-2000, -2000, 5000, ground + 2000 + 1))
    # 尾巴：放到地上、往前繞
    tail = _rot(*TAIL_PIVOT, -62 + 3 * math.sin(t * 1.8)) * body
    _draw(p, "tail", tail)
    # 遠側前腳：直直撐地（暗一點，在近側那隻後面一點）
    _sit_leg(p, "leg_front_far", body, LEG_FRONT_HIP_X, SIT_FAR_DX, ground)
    _neck(p, info["head_tr"], body)
    _draw(p, "body", body)
    _draw(p, "fill_back", body)
    _draw(p, "fill_front", body)
    _draw(p, "leg_back", body)                    # 後腳跟著身體轉：變成往前收在身體下面的大腿和腳掌
    # 近側前腳
    if pose == "groom":                           # 理毛：前腳舉到嘴邊
        hip = body.map(QPointF(LEG_FRONT_HIP_X, HIP_Y))
        mouth = info["head_tr"].map(QPointF(*MOUTH)) if info.get("head_tr") else hip
        ang = math.degrees(math.atan2(mouth.y() + 12 - hip.y(), mouth.x() - 10 - hip.x())) - 90
        lt = QTransform()
        lt.translate(hip.x(), hip.y())
        lt.rotate(ang + 4 * math.sin(t * 9))
        lt.scale(1.0, 0.9)
        lt.translate(-LEG_FRONT_HIP_X, -HIP_Y)
        _draw(p, "leg_front", lt)
    else:
        _sit_leg(p, "leg_front", body, LEG_FRONT_HIP_X, 0.0, ground)
    if SIT_FILL_ON_TOP:                           # 墊色（原圖的毛）蓋在腳的最上面：腳和轉過的身體接得比較順
        _draw(p, "fill_front", body)
    p.restore()
    _head(p, rig, info["head_tr"])


def _sit_leg(p, key, body, hip_x, dx, ground, hip_y=None, skip=None):
    """直直撐地的腳：髖關節跟著身體，腳直直往下拉長（或縮短）到地面。
    skip：腳的最上面幾像素不畫（讓那裡露出跟著身體轉的墊色，接縫比較不明顯）"""
    hip_y = HIP_Y if hip_y is None else hip_y
    skip = SIT_LEG_SKIP if skip is None else skip
    x0, y0, img = _img(key)
    hip = body.map(QPointF(hip_x, hip_y))
    length = (y0 + img.height()) - hip_y
    need = ground + 3 - hip.y()
    tr = QTransform()
    tr.translate(hip.x() + dx, hip.y())
    tr.scale(1.0, max(0.6, need / length))
    tr.translate(-hip_x, -hip_y)
    if skip > 0:
        p.save()
        p.setTransform(tr, True)
        top = max(0.0, hip_y + skip - y0)
        p.drawImage(QRectF(x0, y0 + top, img.width(), img.height() - top), img,
                    QRectF(0, top, img.width(), img.height() - top))
        p.restore()
        return
    _draw(p, key, tr)


def _sit_head(info, pose, rig):
    """坐著時頭的位置：跟著身體的脖子，角度轉回來（理毛往下看、打哈欠往上仰）"""
    t = info.get("t", 0.0)
    body = _rot(*SIT_PIVOT, SIT_TILT)
    n = body.map(QPointF(*NECK))
    ang = SIT_TILT * 0.55 + 4.0 * math.sin(t * 0.8)     # 頭只轉回來一半多（脖子的接縫比較小），微微往上看
    dx = 0.0
    if pose == "groom":
        ang = SIT_TILT * 0.3
    elif pose == "yawn":
        ang = SIT_TILT * 0.55 - 10.0 * getattr(rig, "mouth_amt", 0.0)
    elif pose == "lick":
        ang, dx = SIT_TILT * 0.35, 12.0 + 4 * math.sin(t * 7)
    tr = QTransform()
    tr.translate(n.x() + dx, n.y())
    tr.rotate(ang)
    tr.translate(-NECK[0], -NECK[1])
    return tr


def _sleep(p, rig, info):
    """睡覺：整隻趴低，腳藏到身體下面，尾巴放下來繞在身體旁邊，頭低一點、閉眼，呼吸時身體一起一伏"""
    t = info.get("t", 0.0)
    breath = 1.0 + 0.025 * math.sin(t * 2.0)
    drop = SLEEP_DROP
    ground = AY
    body = QTransform()
    body.translate(0, ground)
    body.scale(1.0, breath)
    body.translate(0, -ground)
    body.translate(10, drop)
    p.save()
    p.setClipRect(QRectF(-2000, -2000, 5000, ground + 2000))
    _draw(p, "tail", _rot(*TAIL_PIVOT, -78) * body)
    head = QTransform()
    n = body.map(QPointF(*NECK))
    head.translate(n.x() - 2, n.y() + 8)
    head.rotate(6)
    head.translate(-NECK[0], -NECK[1])
    _neck(p, head, body)
    _draw(p, "body", body)
    _draw(p, "fill_back", body)
    _draw(p, "fill_front", body)
    _draw(p, "leg_back", body)
    _draw(p, "leg_front", body)
    p.restore()
    _ground_line(p, "body", body, ground - drop, ground)
    _head(p, rig, head)


def _stretch(p, rig, info, k):
    """伸懶腰（k 0~1）：繞前腳掌往前壓（胸口低、屁股翹高），後腳拉長撐地，前腳往前伸，頭跟著低下去"""
    t = info.get("t", 0.0)
    tilt = 18.0 * k
    body = _rot(*STRETCH_PIVOT, tilt)
    ground = AY
    p.save()
    p.setClipRect(QRectF(-2000, -2000, 5000, ground + 2000 + 2))
    p.save()
    p.setTransform(_rot(*TAIL_PIVOT, -10 * k + 2 * math.sin(t * 3)) * body, True)
    _draw(p, "tail")
    p.restore()
    for key, hip_x in (("leg_bfar", BFAR_HIP_X), ("leg_back", LEG_BACK_HIP_X)):
        if key == "leg_back":
            continue
        _sit_leg(p, key, body, hip_x, 0.0, ground, HIP_FAR_Y)
    head = _rot(*NECK, -tilt * 0.4) * body
    _neck(p, head, body)
    _bend(p, "leg_ffar", _k(-40 * k, 1.0, 0.9), HIP_FAR_Y, body)
    _draw(p, "body", body)
    _draw(p, "fill_back", body)
    _draw(p, "fill_front", body)
    _sit_leg(p, "leg_back", body, LEG_BACK_HIP_X, 0.0, ground)
    _bend(p, "leg_front", _k(-50 * k, 1.0, 1.1), HIP_Y, body)
    p.restore()
    _head(p, rig, head)


def _crouch(p, rig, info):
    """準備撲：身體壓低（腳縮起來）、頭低低的"""
    drop = 14.0
    body = QTransform()
    body.translate(0, drop)
    info2 = dict(info)
    info2["body_tr"] = body
    info2["angles"] = (0, 0, 0, 0)
    info2["head_tr"] = _rot(*NECK, 6)
    p.save()
    p.setClipRect(QRectF(-2000, -2000, 5000, AY + 2000))
    _stand(p, rig, info2)
    p.restore()
    _ground_line(p, "body", body, AY - drop, AY)


def _front(p, rig, info, pose, ground_y):
    """正面的動作：整張圖當底，舉手的手臂可以放下來；紙箱探頭只畫頭和前腳"""
    t = info.get("t", 0.0)
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    if pose == "boxhead":
        rx, ry = BOX_RIM
        p.translate(info["cx"], info["rim_y"] + info.get("sink", 0.0) * info.get("depth", 30.0))
        p.scale(SF, SF)
        p.translate(-rx, -ry)
        _draw(p, "f_box_cat")
        p.restore()
        return
    key, fx, fy = FRONT[pose]
    breath = 1.0 + 0.012 * math.sin(t * 2.0)
    p.translate(MIRROR_X, ground_y)
    p.scale(SF, SF * breath)
    p.translate(-fx, -fy)
    _draw(p, key)
    p.restore()


def _side_head(p, rig, info):
    """側面站起來（被摸毛）：身體四肢用向量畫好了，這裡把參考圖的頭蓋上去"""
    hx, hy, r = rig.head
    k = r / 18.5
    fu = info.get("face_up", 0.0)
    tr = QTransform()
    tr.translate(hx + r * 0.1, hy + r * 0.25)
    tr.rotate(-14 * fu)
    tr.scale(S * SIDE_HEAD_K * k, S * SIDE_HEAD_K * k)
    tr.translate(-SIDE_HEAD_C[0], -SIDE_HEAD_C[1])
    _head(p, rig, tr)


def paint(p: QPainter, rig, ground_y):
    """把布偶貓畫在畫布上（p 已經縮放、翻轉、旋轉好）。這個姿勢做不到就回傳 False（改用向量畫法）"""
    info = getattr(rig, "rag", None)
    if not info or not _use(info.get("breed", "ragdoll")):
        return False
    if info.get("pose", "stand") not in POSES or not available():
        return False
    pose = info.get("pose", "stand")
    if pose in ("standup_side", "standup", "belly_side"):
        return "overlay"                 # 先畫向量的身體，再呼叫 paint_overlay 蓋上頭
    if pose in FRONT or pose == "boxhead":
        _front(p, rig, info, pose, ground_y)
        return True
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    p.setRenderHint(QPainter.Antialiasing, True)
    dx = info.get("dx", 0.0) + POSE_DX.get(pose, 0.0)
    p.translate(CX + dx - AX * S, ground_y + info.get("dy", 0.0) - AY * S)
    p.scale(S, S)
    if pose == "stand":
        _stand(p, rig, info)
    elif pose in ("sit", "groom", "yawn", "lick"):
        info = dict(info)
        info["head_tr"] = _sit_head(info, pose, rig)
        _sit(p, rig, info, pose)
    elif pose == "sleep":
        _sleep(p, rig, info)
    elif pose == "stretch":
        _stretch(p, rig, info, max(0.0, min(1.0, info.get("amount", 1.0))))
    elif pose == "crouch":
        _crouch(p, rig, info)
    p.restore()
    return True


def _front_head(p, rig, info):
    """正面站起來（舉手、咬滑鼠）：身體四肢用向量畫好了，這裡把正面坐姿那張的頭蓋上去"""
    hx, hy, r = rig.head
    fu = info.get("face_up", 0.0)
    k = (r * 2.55) / F_HEAD_W                   # 頭的寬 ≈ 向量頭寬（含臉頰毛）
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    if getattr(rig, "head_rot", None):          # 仰躺：頭轉 90 度（後腦勺貼地、臉朝上）
        px, py, ang = rig.head_rot
        p.translate(px, py)
        p.rotate(ang)
        p.translate(-px, -py)
        fu = 0.0
    p.translate(hx, hy + r * 0.05)
    p.scale(k, k * (1.0 - 0.12 * fu))           # 仰頭：臉稍微壓扁
    p.translate(-F_HEAD_C[0], -F_HEAD_C[1])
    _draw(p, "f_head")
    eyes = getattr(rig, "eyes", "open")
    if eyes not in ("open", "wide"):            # 閉眼／眨眼／開心：臉罩的顏色蓋住眼睛，畫彎彎的線
        rx, ry = F_EYE_R
        for ex, ey in F_EYES:
            p.setPen(Qt.NoPen)
            p.setBrush(F_MASK)
            p.drawEllipse(QPointF(ex, ey), rx, ry)
            p.setPen(_pen(rx * 0.28))
            p.setBrush(Qt.NoBrush)
            q = QPainterPath()
            if eyes == "happy":
                q.moveTo(ex - rx * 0.8, ey + ry * 0.15)
                q.quadTo(ex, ey - ry * 0.9, ex + rx * 0.8, ey + ry * 0.15)
            else:
                q.moveTo(ex - rx * 0.8, ey - ry * 0.05)
                q.quadTo(ex, ey + ry * 0.7, ex + rx * 0.8, ey - ry * 0.05)
            p.drawPath(q)
    p.restore()


def paint_overlay(p: QPainter, rig):
    """向量身體畫好之後再蓋上去的部分（站起來時的頭）"""
    info = getattr(rig, "rag", None) or {}
    if not _use(info.get("breed", "ragdoll")) or not available():
        return
    if info.get("pose") == "standup_side":
        _side_head(p, rig, info)
    elif info.get("pose") in ("standup", "belly_side"):
        _front_head(p, rig, info)


# ---------------------------------------------------------------- 每個品種的設定（零件圖、座標）
# 上面的函式都直接用模組裡的這些名字；畫之前 _use() 會換成那個品種的值。新增品種：照 SOP 做零件圖，
# 再在 BREED_CONFIG 加一筆（座標都是那個品種參考圖的像素座標）。
_cur = None
BREED_CONFIG = {
    "ragdoll": dict(
        ART=rag_art, ART_FRONT=rag_art_front,
        S=0.225, AX=290.0, AY=325.0, CX=68.0, HIP_Y=262.0, HIP_FAR_Y=288.0,
        TAIL_PIVOT=(155.0, 205.0), NECK=(405.0, 215.0),
        EYES=((382.0, 147.0), (450.0, 147.0)), EYE_R=(21.0, 25.0), MOUTH=(418.0, 183.0),
        MASK=QColor("#7d6c62"), INK=QColor("#25241f"), CREAM=QColor("#f9f4ea"), LINE_W=4.6,
        SIT_TILT=-30.0, SIT_PIVOT=(205.0, 322.0),
        LEG_FRONT_HIP_X=335.0, SIT_LEG_SKIP=0.0, SIT_FILL_ON_TOP=False, LEG_BACK_HIP_X=200.0, BFAR_HIP_X=255.0, SIT_FAR_DX=26.0,
        STRETCH_PIVOT=(360.0, 300.0), SLEEP_DROP=52.0,
        SIDE_HEAD_C=(418.0, 168.0), SIDE_HEAD_K=1.05,
        POSE_DX={"sit": 8.0, "groom": 8.0, "yawn": 8.0, "lick": 8.0, "sleep": -4.0},
        SF=0.6 / rag_art_front.UP,
        FRONT={"type": ("f_type", 582.0, 590.0)},
        BOX_RIM=(1755.0, 440.0), F_HEAD_C=(171.0, 300.0), F_HEAD_W=255.0,
        F_EYES=((116.0, 304.0), (226.0, 304.0)), F_EYE_R=(33.0, 36.0), F_MASK=QColor("#7d6c62"),
    ),
}


def _use(breed):
    """切換到這個品種的零件圖和座標。沒有這個品種回傳 False"""
    global _cur
    cfg = BREED_CONFIG.get(breed)
    if cfg is None:
        return False
    if _cur != breed:
        globals().update(cfg)
        _cur = breed
    return True


def has(breed):
    return breed in BREED_CONFIG


try:                                   # 其他品種的設定（有零件圖才載入）
    import coon_sprite_cfg             # noqa: F401
except Exception:                      # noqa: BLE001
    pass
