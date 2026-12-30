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
import rag_art_sleep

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
LEG_EXT_FROM = 0.62                    # 腳的圖從髖往下多少比例以後才開始拉長（上面跟身體重疊，不拉）
SLEEP_PART = None                      # 抱著娃娃睡（頭靠在娃娃上）：None＝整隻、"body"＝頭以外、"head"＝只畫頭
LAST_CHIN = None                       # 同上：下巴最下面在哪裡（裝置座標）。抱娃娃睡時下巴靠在娃娃背上，下巴以下（喉嚨、胸毛＝脖子）藏到娃娃後面
LAST_HEAD = None                       # 上一次畫睡覺時頭在哪裡：(畫筆裝置座標的中心點, 半徑)；main 的 paint_lean 用
TAIL_BELOW = 9.0                       # 坐著、睡覺時尾巴最多可以垂到地面下面多少（畫布單位；一般的貓也會蓋過工具列、平台的邊）
CS_EYE_MAX = 0.2                       # 穿造型衣：臉（正面眼睛低於頭中心、側面眼睛偏前）超過頭半徑的幾倍就把臉移回洞的中間（所有品種共用，不用每隻設定）
CS_EYE_TARGET = 0.05
CS_HEAD_W = 2.3                        # 穿造型衣：側面的頭寬不到頭半徑的幾倍就改用正面的臉（其他品種 2.5～2.8，狐狸 1.8）
FAR_EXT = 0                            # 遠側前腳（近側前腳的複製）往上補長幾像素；0＝不補
SLEEP_IMG = None                       # 縮成一團睡覺用整張參考圖：dict(key=零件名, foot=(圖裡底部中間 x, y), k=縮放（側面參考圖像素的幾倍）, dx=往前移)；None＝用零件趴低的睡法
ART_SLEEP = None                       # 放 SLEEP_IMG、BELLY_IMG 那幾張圖的模組（*_art_sleep.py）
STANDUP_IMG = None                     # 站起來舉手用整張正面參考圖：dict(key=正面零件名, foot=(腳底中間 x, y), k=縮放（SF 的幾倍）)；None＝向量身體＋參考圖的頭
BELLY_IMG = None                       # 仰躺用整張參考圖：格式跟 SLEEP_IMG 一樣（foot＝背貼地的最低點）；None＝向量身體＋參考圖的頭
VEC_TAIL = None                        # 向量身體的姿勢（站起來、仰躺）改用參考圖的尾巴：尾巴尖在參考圖的哪裡 (x, y)；None＝用向量尾巴
BFAR_FROM_BACK = None                  # 遠側後腳改用近側後腳（往前移, 腳掌高）；None＝用參考圖的遠側後腳
LEG_EXT = 0.0                          # 長腿品種：站／走／跑…時腳拉長多少（參考圖像素）
F_EYES = ()
F_EYE_R = (1.0, 1.0)
F_MASK = QColor("#000000")
SIT_HEAD_PIV = None                    # 坐著時頭轉動的軸（後頸）；None = NECK
SIT_THIGH = None                       # 坐著時大腿的弧線 (cx, cy, rx, ry, 起始角, 弧長)；None = 不畫
FFAR_FROM_FRONT = None                 # 遠側前腳改用近側前腳（往前移, 腳掌高多少）；None = 用參考圖的遠側前腳
GROOM_SPLIT = 0.5                      # 理毛：前腳從哪裡分成上臂／前臂（從髖往下的比例）
GROOM_UPPER_ANG = 35.0                 # 理毛：上臂往前幾度
GROOM_PAW = (14.0, 22.0)               # 理毛：腳掌尖在嘴巴的哪裡（參考圖 px，往前、往下）
SIT_HIND_UP = 6.0                      # 遠側後腳的腳掌比近側的高多少（參考圖 px，看起來在另一邊）
SIT_GAP_FILL = None                    # 坐著時兩隻後腳中間、肚子下面的縫填毛 (x0, x1, y0, y1, 取花紋的 sx, sy)；None = 不填
SIT_HIND_DX = None                     # 坐著時露出來的後腳腳掌放在屁股前面多遠（參考圖 px）；None = 不畫
SLEEP_LOW = (0.0, 0.0)                 # 不在貓窩睡覺：(整隻繞屁股往前趴低幾度, 頭再繞後頸往下最多幾度)
SLEEP_LOW_TAIL = None                  # 不在貓窩睡覺：尾巴再繞 (px, py) 轉幾度 (角度, px, py)（負的＝往下貼地）；None = 不轉
SLEEP_RUMP = None                      # 尾巴放低時，尾巴根和背的尖角修成圓弧 (背上 bx, by, 尾巴上緣 tx, ty, 控制點 cx, cy)
SLEEP_LOW_EXTRA = 0.0                  # 不在貓窩睡覺：頭放到下巴貼地之後再往下多少（參考圖 px，下巴的長毛埋到地面下）
SLEEP_TAIL_ANG = -78.0                 # 睡覺時尾巴轉幾度放下來
SLEEP_HEAD = (-2.0, 8.0, 6.0)           # 睡覺時頭往前、往下挪多少、低頭幾度
SIT_DROP = 0.0                         # 坐著時身體再往下沉多少（參考圖像素）
SIT_TAIL_ANG = -62.0                   # 坐著時尾巴（跟著身體轉之後）再轉幾度放到地上
SIT_HEAD_UP = -3.0                     # 坐著時頭「擺正」的角度（看起來正、胸口接縫最小）
RECOLOR = None
OUTLINE_W = 0.8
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


_colors = None                         # 這隻貓選的顏色 (毛色, 花紋色, 眼睛顏色)；None = 參考圖原色


def set_colors(colors):
    """畫之前設定這隻貓的顏色（cat_render 傳 look 的顏色進來）"""
    global _colors
    _colors = tuple(colors) if colors else None


def _eff_colors():
    rc = globals().get("RECOLOR")
    if not rc or not _colors:
        return None
    if tuple(QColor(c).name() for c in _colors) == tuple(QColor(c).name() for c in rc["default"]):
        return None
    return tuple(QColor(c).name() for c in _colors)


def _img(key):
    if key.endswith("@dark"):                      # 遠側的腳：原圖暗一點（14%）
        k = (_cur, key, _eff_colors())
        if k not in _imgs:
            x, y, src = _img(key[:-5])
            img = src.convertToFormat(QImage.Format_ARGB32_Premultiplied)
            q = QPainter(img)
            q.setCompositionMode(QPainter.CompositionMode_SourceAtop)
            q.fillRect(img.rect(), QColor(0, 0, 0, 36))
            q.end()
            _imgs[k] = (x, y, img)
        return _imgs[k]
    if "@ext" in key:                              # 腳往上補長 N 像素（每一欄照最上面那一格的顏色往上延伸）：遠側前腳錯開之後跟身體中間的缺口補滿
        base, n = key.split("@ext")
        n = int(float(n))
        k = (_cur, key, _eff_colors())
        if k not in _imgs:
            x, y, src = _img(base)
            src = src.convertToFormat(QImage.Format_ARGB32)
            img = QImage(src.width(), src.height() + n, QImage.Format_ARGB32)
            img.fill(0)
            q = QPainter(img)
            q.drawImage(0, n, src)
            q.end()
            for cx in range(src.width()):
                top = next((r for r in range(min(6, src.height())) if src.pixelColor(cx, r).alpha() > 200), None)
                if top is None:
                    continue
                c = src.pixelColor(cx, top)
                for r in range(n + top):
                    img.setPixelColor(cx, r, c)
            _imgs[k] = (x, y - n, img)
        return _imgs[k]
    cols = _eff_colors()
    k = (_cur, key, cols)
    if k not in _imgs:
        (x, y), data = (ART.IMG.get(key) or (ART_SLEEP.IMG.get(key) if ART_SLEEP else None) or ART_FRONT.IMG[key])
        img = QImage.fromData(base64.b64decode(data), "PNG")
        if not img.isNull() and cols:
            try:
                import sprite_color
                prot = [(x0 - x, y0 - y, x1 - x, y1 - y) for x0, y0, x1, y1 in RECOLOR.get("protect", {}).get(key, ())]
                eyes = [(cx - x, cy - y, rx, ry) for cx, cy, rx, ry in RECOLOR.get("eyes", {}).get(key, ())]
                img = sprite_color.recolor_qimage(img, RECOLOR, *cols, protect=prot, eyes=eyes)
            except Exception:      # noqa: BLE001  沒有 numpy 之類：用原色
                pass
        _imgs[k] = (x, y, img) if not img.isNull() else None
    return _imgs[k]


def _c(qc):
    """補畫用的顏色（臉罩、奶油白）也跟著換色"""
    cols = _eff_colors()
    if not cols:
        return qc
    k = ("color", _cur, QColor(qc).name(), cols)
    if k not in _imgs:
        try:
            import sprite_color
            _imgs[k] = sprite_color.recolor_color(qc, RECOLOR, *cols)
        except Exception:          # noqa: BLE001
            _imgs[k] = qc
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


def _bend(p, key, k, hip_y, tr=None, step=2.0, ext=0.0, dark=False):
    """把腳那塊圖彎過去：第 y 列往旁邊挪 k * (y - 髖) ^ 2 / 跨度（髖關節不動，腳掌挪最多）
    ext：腳拉長多少（參考圖像素）。只拉長腳掌以上那一段（腳掌形狀不變），髖關節不動
    dark：當遠側的腳用（暗一點）"""
    dk = "@dark" if dark else ""
    lines = (getattr(ART, "LINES", None) or {}).get(key)
    if lines and (key + "_nl") in ART.IMG:               # 這隻腳的黑線另外用向量畫（粗細才不會被拉長、彎曲改變）
        x0, y0, img = _img(key)
        y_end = y0 + img.height()
        x0, y0, img = _img(key + "_nl" + dk)
    else:
        lines = None
        x0, y0, img = _img(key + dk)
        y_end = y0 + img.height()
    if tr is not None:
        p.save()
        p.setTransform(tr, True)
    span = y_end - hip_y
    a0, a1 = span * LEG_EXT_FROM, span * 0.88            # 只拉長小腿那一段（肚子下面露出來的腳，腳掌以上）
    gain = (a1 - a0 + ext) / (a1 - a0) if ext else 1.0
    span2 = span + ext

    def ymap(yy):                                         # 參考圖的列 → 拉長後的位置
        d = yy - hip_y
        if d <= a0:
            return yy
        if d <= a1:
            return hip_y + a0 + (d - a0) * gain
        return yy + ext

    y = 0.0
    while y < img.height():
        dd = y0 + y - hip_y
        st = step / gain if a0 <= dd < a1 else step           # 拉長的那段切細一點，邊緣才不會一階一階
        h = min(st, img.height() - y)
        top, bot = ymap(y0 + y), ymap(y0 + y + h)
        d = max(0.0, (top + bot) / 2 - hip_y)
        dx = k * d * d / max(1.0, span2)
        p.drawImage(QRectF(x0 + dx, top, img.width(), bot - top + 0.6 * gain), img, QRectF(0, y, img.width(), h + 0.6))
        y += st
    if lines:
        def mp(x, yy):
            y2 = ymap(yy)
            d = max(0.0, y2 - hip_y)
            return QPointF(x + k * d * d / max(1.0, span2), y2)
        path = QPainterPath()
        for ln in lines:
            pts = []
            for (x, yy), (x2, yy2) in zip(ln, ln[1:]):         # 每段切細，彎曲後才是平順的弧線
                n = max(1, int(abs(yy2 - yy) / 2))
                pts += [(x + (x2 - x) * j / n, yy + (yy2 - yy) * j / n) for j in range(n)]
            pts.append(ln[-1])
            path.moveTo(mp(*pts[0]))
            for q in pts[1:]:
                path.lineTo(mp(*q))
        p.setPen(_pen(LINE_W))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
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
            p.setBrush(_c(MASK))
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
    ext = info.get("ext", LEG_EXT)                        # 長腿品種：腳拉長、身體跟著抬高
    body = QTransform.fromTranslate(0, -ext) * (info.get("body_tr") or QTransform())
    p.save()
    p.setTransform(_rot(*TAIL_PIVOT, -info.get("sway", 0.0) * 2.2) * body, True)
    _draw(p, "tail")
    p.restore()
    _far_back(p, _k(angles[3]), body, ext)
    _far_front(p, _k(angles[1]), body, ext)
    head = info.get("head_tr") or QTransform()
    if info.get("head_tr") is not None:
        _neck(p, head * body)
    _draw(p, "body", body)
    _draw(p, "fill_back", body)
    _draw(p, "fill_front", body)
    _bend(p, "leg_back", _k(angles[2]), HIP_Y, body, ext=ext)
    _bend(p, "leg_front", _k(angles[0], info.get("front_k", 0.8), info.get("front_lim", 0.5)), HIP_Y, body, ext=ext)
    _head(p, rig, head * body)


def _sit(p, rig, info, pose):
    """坐下：身體繞屁股往後轉（前面抬高），前腳拉長撐地，補一塊大腿，頭轉回接近水平"""
    t = info.get("t", 0.0)
    tilt = SIT_TILT
    R = SIT_PIVOT                                 # 屁股著地的那一點
    body = _rot(*R, tilt) * QTransform.fromTranslate(0, SIT_DROP)   # 短腿胖胖的品種：整隻再往下坐一點（屁股貼地）
    ground = AY
    # 尾巴：放到地上、往前繞。尾巴不跟身體一起裁在地面（跟一般的貓一樣可以垂到地面下面一點：
    # 坐在工具列、平台的邊上時尾巴才不會被切掉一半）
    tail = _rot(*TAIL_PIVOT, SIT_TAIL_ANG + 3 * math.sin(t * 1.8)) * body
    p.save()
    p.setClipRect(QRectF(-2000, -2000, 5000, ground + 2000 + TAIL_BELOW / S))
    _draw(p, "tail", tail)
    p.restore()
    p.save()
    p.setClipRect(QRectF(-2000, -2000, 5000, ground + 2000 + 1))
    # 遠側前腳：直直撐地（暗一點，在近側那隻後面一點）
    _sit_leg(p, "leg_front_far", body, LEG_FRONT_HIP_X, SIT_FAR_DX, ground)
    _sit_hind(p, body, ground)                    # 遠側的後腳：在身體最後面、暗一點、腳掌高一點（看起來在另一邊）
    if SIT_GAP_FILL:                              # 兩隻後腳中間肚子下面的縫：用身體側面的毛填滿（蓋在遠側後腳上面）
        _sit_gap_fill(p, _rot(*R, tilt), ground)
    if SIT_DROP:                                  # 往下坐的品種：後腳不跟著往下沉（不然腳掌會被地面切掉），
        _draw_hind(p, _rot(*R, tilt))             # 畫在身體後面，屁股下面露出小腿和踩在地上的腳掌
    _neck(p, info["head_tr"], body)
    _draw(p, "body", body)
    if not SIT_DROP:
        _draw(p, "fill_back", body)
    _draw(p, "fill_front", body)
    if not SIT_DROP:
        _draw(p, "leg_back", body)                # 後腳跟著身體轉：變成往前收在身體下面的大腿和腳掌
    _sit_thigh(p, body)
    # 近側前腳
    if pose == "groom":                           # 理毛：上臂從肩膀往前下，手肘彎起來，前臂和腳掌舉到嘴巴前面（前臂畫在頭的前面）
        _groom_arm(p, body, info["head_tr"], t, "upper")
    else:
        _sit_leg(p, "leg_front", body, LEG_FRONT_HIP_X, 0.0, ground)
    if SIT_FILL_ON_TOP:                           # 墊色（原圖的毛）蓋在腳的最上面：腳和轉過的身體接得比較順
        _draw(p, "fill_front", body)
    p.restore()
    if SIT_DROP:                                  # 往下坐：屁股、後腳被地面切掉的地方補描邊
        _ground_cut(p, ("body",), body, ground)
    _head(p, rig, info["head_tr"])
    if pose == "groom":
        _groom_arm(p, body, info["head_tr"], t, "fore")
        if getattr(rig, "tongue", False):         # 舌頭蓋在腳掌上：看起來在舔手
            _tongue(p, info["head_tr"])


def _far_front(p, k, body, ext):
    """遠側前腳。參考圖的遠側前腳是抬起來彎著的（走路中間的一步），直接拿來用走路會一拐一拐；
    FFAR_FROM_FRONT = (往前移多少, 腳掌高多少)：改用近側前腳（直的）暗一點、往前移一點、腳掌高一點，畫在身體後面"""
    if FFAR_FROM_FRONT:
        dx, up = FFAR_FROM_FRONT
        key = "leg_front@ext%d" % FAR_EXT if FAR_EXT else "leg_front"   # FAR_EXT：錯開的遠側前腳往上補長，跟身體中間不會有缺口
        _bend(p, key, k, HIP_Y, QTransform.fromTranslate(dx, -up) * body, ext=ext, dark=True)
    else:
        _bend(p, "leg_ffar", k, HIP_FAR_Y, body, ext=ext)


def _far_back(p, k, body, ext):
    """遠側後腳。參考圖的遠側後腳只露出肚子下面一小截（短腿的參考圖），拉長成長腿會變形：
    BFAR_FROM_BACK = (往前移多少, 腳掌高多少)：改用近側後腳暗一點、往前移、腳掌高一點，畫在身體後面"""
    if BFAR_FROM_BACK:
        dx, up = BFAR_FROM_BACK
        _bend(p, "leg_back", k, HIP_Y, QTransform.fromTranslate(dx, -up) * body, ext=ext, dark=True)
    else:
        _bend(p, "leg_bfar", k, HIP_FAR_Y, body, ext=ext)


def _rump_round(p, body, tail_tr):
    """SLEEP_RUMP = (背上的點 bx, by, 尾巴上緣的點 tx, ty, 弧線往外凸的控制點 cx, cy)：
    背（身體座標）和尾巴上緣（尾巴圖的座標）之間用一條圓弧接起來，弧線裡面用身體的毛填滿"""
    bx, by, tx, ty, cx, cy = SLEEP_RUMP
    inv = body.inverted()[0]
    t = inv.map(tail_tr.map(QPointF(tx, ty)))           # 尾巴上緣那一點換成身體座標
    a, b, c = QPointF(bx, by), t, QPointF(cx, cy)
    curve = QPainterPath()
    curve.moveTo(a)
    curve.quadTo(c, b)
    region = QPainterPath(curve)
    region.lineTo(QPointF(b.x() + 30, b.y() - 4))       # 往身體裡面收回去（範圍大一點，原本的尖角和線頭都蓋掉）
    region.lineTo(QPointF((a.x() + b.x()) / 2 + 34, (a.y() + b.y()) / 2 + 30))
    region.lineTo(QPointF(a.x() + 6, a.y() + 30))
    region.closeSubpath()
    p.save()
    p.setTransform(body, True)
    p.save()
    p.setClipPath(region, Qt.IntersectClip)
    _draw(p, "body", QTransform.fromTranslate(-46, -6))   # 拿旁邊（往背裡面一點）的毛來填（離切口遠一點，才不會連描邊一起抄過來）
    p.restore()
    p.setPen(_pen(LINE_W))
    p.setBrush(Qt.NoBrush)
    p.drawPath(curve)
    p.restore()


def _bottom_profile(key):
    """這張圖每一欄最下面那個不透明的點（參考圖座標），算「放到地上」要往下移多少用"""
    k = ("bottom", _cur, key)
    if k not in _imgs:
        x0, y0, img = _img(key)
        pts = []
        for x in range(0, img.width(), 3):
            for y in range(img.height() - 1, -1, -1):
                if img.pixelColor(x, y).alpha() > 200:
                    pts.append((x0 + x, y0 + y))
                    break
        _imgs[k] = pts or [(x0, y0 + img.height())]
    return _imgs[k]


def _row_extent(img, row):
    """這張圖第 row 列不透明的左右範圍"""
    row = max(0, min(img.height() - 1, int(row)))
    xs = [x for x in range(0, img.width(), 2) if img.pixelColor(x, row).alpha() > 128]
    return (xs[0], xs[-1] + 1) if xs else (0, img.width())


def _groom_arm(p, body, head_tr, t, part):
    """理毛的手：近側前腳拆成上臂（髖～中間）和前臂（中間～腳掌）兩段，各自繞關節轉。
    上臂：肩膀往前下（GROOM_UPPER_ANG 度），手肘凸出胸口；前臂：從手肘往上，腳掌到嘴巴前面一點（GROOM_PAW）。
    兩段在手肘的那一頭都修成半圓、補描邊，接起來像彎起來的手肘。前臂畫在頭的前面，腳掌才看得到"""
    x0, y0, img = _img("leg_front")
    y_end = y0 + img.height()
    span = y_end - HIP_Y
    y_mid = HIP_Y + span * GROOM_SPLIT
    ex0, ex1 = _row_extent(img, y_mid - y0)
    w = ex1 - ex0
    cx = x0 + (ex0 + ex1) / 2
    shoulder = body.map(QPointF(LEG_FRONT_HIP_X, HIP_Y))
    bob = math.sin(t * 9)
    mouth = head_tr.map(QPointF(*MOUTH))
    target = QPointF(mouth.x() + GROOM_PAW[0], mouth.y() + GROOM_PAW[1] + 4 * bob)
    # 兩節手臂的 IK：肩膀 → 手肘 → 腳掌尖；手肘往前凸（GROOM_UPPER_ANG 只在搆不到時決定往哪個方向伸）
    L1, L2 = y_mid - HIP_Y, y_end - y_mid
    vx, vy = target.x() - shoulder.x(), target.y() - shoulder.y()
    d = max(1.0, math.hypot(vx, vy))
    grow = max(1.0, min(1.35, d / (L1 + L2) * 1.02))     # 搆不到就把兩節都拉長一點（最多 35%）
    L1g, L2g = L1 * grow, L2 * grow
    base = math.atan2(vy, vx)
    c = max(-1.0, min(1.0, (L1g * L1g + d * d - L2g * L2g) / (2 * L1g * d)))
    a1 = base + math.acos(c)                              # 手肘往前凸的那個解（畫面上順時針那邊）
    elbow = QPointF(shoulder.x() + math.cos(a1) * L1g, shoulder.y() + math.sin(a1) * L1g)
    up_ang = math.degrees(math.atan2(elbow.x() - shoulder.x(), elbow.y() - shoulder.y()))
    ink = _pen(LINE_W)
    if part == "upper":
        tr = QTransform()
        tr.translate(shoulder.x(), shoulder.y())
        tr.rotate(-up_ang)
        tr.scale(1.0, grow)
        tr.translate(-LEG_FRONT_HIP_X, -HIP_Y)
        clip = QPainterPath()
        clip.addRect(QRectF(x0 - 50, y0 - 50, img.width() + 100, y_mid - y0 + 50))
        clip.addEllipse(QPointF(cx, y_mid), w / 2, w / 2)
        clip.setFillRule(Qt.WindingFill)          # 長方形和半圓重疊的地方不能變成洞
        p.save()
        p.setTransform(tr, True)
        p.setClipPath(clip, Qt.IntersectClip)
        p.drawImage(QPointF(x0, y0), img)
        p.restore()
        return
    # 前臂：圖的 (cx, y_mid) → 手肘、(cx, y_end) → 腳掌尖
    dx, dy = target.x() - elbow.x(), target.y() - elbow.y()
    dist = max(1.0, math.hypot(dx, dy))
    ang = math.degrees(math.atan2(dx, dy))               # 0 = 正下方
    k = max(0.7, min(1.4, dist / max(1.0, y_end - y_mid)))
    tr = QTransform()
    tr.translate(elbow.x(), elbow.y())
    tr.rotate(-ang)
    tr.scale(1.0, k)
    tr.translate(-cx, -y_mid)
    clip = QPainterPath()
    clip.addRect(QRectF(x0 - 50, y_mid, img.width() + 100, y_end - y_mid + 50))
    clip.addEllipse(QPointF(cx, y_mid), w / 2, w / 2)
    clip.setFillRule(Qt.WindingFill)              # 長方形和半圓重疊的地方不能變成洞（預設的奇偶規則會挖空）
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    p.setTransform(tr, True)
    p.setClipPath(clip, Qt.IntersectClip)
    p.drawImage(QPointF(x0, y0), img)
    p.restore()
    # 手肘外側的輪廓：上臂、前臂兩個方向的反方向那半圈（內側是彎起來的地方，不畫線）
    ux, uy = shoulder.x() - elbow.x(), shoulder.y() - elbow.y()
    fx, fy = dx, dy
    nu, nf = max(1e-6, math.hypot(ux, uy)), max(1e-6, math.hypot(fx, fy))
    ox, oy = -(ux / nu + fx / nf), -(uy / nu + fy / nf)
    if math.hypot(ox, oy) > 1e-3:
        mid = math.degrees(math.atan2(-oy, ox))
        r = w / 2
        p.save()
        p.setPen(ink)
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(elbow.x() - r, elbow.y() - r, 2 * r, 2 * r), int((mid - 80) * 16), int(160 * 16))
        p.restore()


def _tongue(p, head_tr):
    mx, my = MOUTH
    p.save()
    p.setTransform(head_tr, True)
    p.setPen(_pen(2.6))
    p.setBrush(QColor("#ef8a9c"))
    p.drawEllipse(QPointF(mx + 4, my + 9), 5.5, 7)
    p.restore()


def _ground_cut(p, keys, tr, ground):
    """身體被地面切掉的地方（任何角度）：沿著地面找出有毛的那幾段，補上描邊"""
    inv, ok = tr.inverted()
    if not ok:
        return
    imgs = [_img(k) for k in keys]
    x = -200.0
    runs, cur = [], None
    while x < 1400.0:
        q = inv.map(QPointF(x, ground - 2.0))
        hit = False
        for x0, y0, img in imgs:
            ix, iy = int(q.x() - x0), int(q.y() - y0)
            if 0 <= ix < img.width() and 0 <= iy < img.height() and img.pixelColor(ix, iy).alpha() > 160:
                hit = True
                break
        if hit and cur is None:
            cur = [x, x]
        elif hit:
            cur[1] = x
        elif cur is not None:
            runs.append(cur)
            cur = None
        x += 2.0
    if cur is not None:
        runs.append(cur)
    p.setPen(_pen(LINE_W * 1.1))
    for a, b in runs:
        if b - a > 8:
            p.drawLine(QPointF(a + 3, ground - 1.2), QPointF(b - 3, ground - 1.2))


def _sit_thigh(p, body):
    """坐著時屁股上那一圈大腿的弧線（SIT_THIGH：參考圖座標的橢圓 cx, cy, rx, ry, 起始角, 弧長），看起來後腳是收著坐下的"""
    if not SIT_THIGH:
        return
    cx, cy, rx, ry, a0, span = SIT_THIGH
    p.save()
    p.setTransform(body, True)
    p.setPen(_pen(LINE_W))
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(cx - rx, cy - ry, rx * 2, ry * 2), int(a0 * 16), int(span * 16))
    p.restore()


def _sit_gap_fill(p, tr, ground):
    """SIT_GAP_FILL = (x0, x1, y0, y1, sx, sy)：參考圖座標（跟著 tr）兩隻後腳中間、肚子下面那一小塊縫（x0～x1、y0～y1），
    填上身體側面 (sx, sy) 附近的毛；下緣補一條微微往下彎的描邊（兩端藏在兩隻腳後面）"""
    x0, x1, y0, y1, sx, sy = SIT_GAP_FILL
    edge = QPainterPath()
    edge.moveTo(x0, y1)
    edge.quadTo((x0 + x1) / 2, y1 + (y1 - y0) * 0.35, x1, y1)
    region = QPainterPath()
    region.moveTo(x0, y0)
    region.lineTo(x1, y0)
    region.lineTo(x1, y1)
    region.quadTo((x0 + x1) / 2, y1 + (y1 - y0) * 0.35, x0, y1)
    region.closeSubpath()
    p.save()
    p.setTransform(tr, True)
    p.save()
    p.setClipPath(region, Qt.IntersectClip)
    _draw(p, "body", QTransform.fromTranslate((x0 + x1) / 2 - sx, y0 - sy))
    p.restore()
    p.setPen(_pen(LINE_W))
    p.setBrush(Qt.NoBrush)
    p.drawPath(edge)
    p.restore()


def _sit_hind(p, body, ground):
    """坐著時看得到的後腳：近側後腳整隻直立、腳掌踩在地上，放在屁股前面一點（SIT_HIND_DX），
    畫在身體下面，所以只露出肚子下面的小腿和腳掌（腳的上緣切口藏在身體後面）"""
    if SIT_HIND_DX is None:
        return
    x0, y0, img = _img("leg_back")
    hp = body.map(QPointF(LEG_BACK_HIP_X + SIT_HIND_DX, HIP_Y))
    tr = QTransform.fromTranslate(hp.x() - LEG_BACK_HIP_X, ground + 2 - SIT_HIND_UP - (y0 + img.height()))
    _draw_hind(p, tr, dark=True)


def _draw_hind(p, tr, dark=False):
    """畫在身體後面的後腳：腳前緣往肚子斜上去的那段線不要（露在兩隻腳中間會變成一條浮著的短線）。
    dark：遠側的腳，暗一點（跟遠側前腳一樣）"""
    p.save()
    p.setTransform(tr, True)
    p.setClipRect(QRectF(-2000, -2000, LEG_BACK_HIP_X + 40 + 2000, 5000), Qt.IntersectClip)
    p.setTransform(tr.inverted()[0], True)
    _draw(p, "leg_back@dark" if dark else "leg_back", tr)
    p.restore()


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


def _hash01(n, seed):
    """固定的「隨機數」0~1（同一隻貓、同一段時間永遠一樣，畫面才不會跳）"""
    x = math.sin(n * 12.9898 + seed * 78.233) * 43758.5453
    return x - math.floor(x)


def _smooth(k):
    k = max(0.0, min(1.0, k))
    return k * k * (3 - 2 * k)


TILT_CYCLE = 8.0                       # 每 8 秒有一次機會歪頭


def head_tilt(t, seed=0):
    """坐著時歪頭的角度（度）：大部分時間 0；每一段時間有 6 成機會歪一下——
    慢慢歪過去（0.5 秒）、停一下（1.2～2.4 秒）、再慢慢擺正（0.6 秒）。歪多少（8～14 度）、什麼時候歪都不一定"""
    n = math.floor(t / TILT_CYCLE)
    u = t - n * TILT_CYCLE
    if _hash01(n, seed) > 0.6:
        return 0.0
    start = 1.0 + 3.0 * _hash01(n + 0.31, seed)
    hold = 1.2 + 1.2 * _hash01(n + 0.57, seed)
    size = -(8.0 + 6.0 * _hash01(n + 0.77, seed))      # 往上、往後歪（好奇地看）；往下歪會讓後腦勺跟身體分開，不用
    a, b, c = start + 0.5, start + 0.5 + hold, start + 1.1 + hold
    if u < start or u > c:
        return 0.0
    if u < a:
        k = _smooth((u - start) / 0.5)
    elif u < b:
        k = 1.0 + 0.04 * math.sin((u - a) * 5.0)       # 歪著的時候輕輕晃一點點
    else:
        k = 1.0 - _smooth((u - b) / 0.6)
    return size * k


def _sit_head(info, pose, rig):
    """坐著時頭的位置：跟著身體的脖子，角度轉回來（理毛往下看、打哈欠往上仰）"""
    t = info.get("t", 0.0)
    body = _rot(*SIT_PIVOT, SIT_TILT) * QTransform.fromTranslate(0, SIT_DROP)
    n = body.map(QPointF(*NECK))
    ang = SIT_HEAD_UP + head_tilt(t, info.get("seed", 0)) + 0.8 * math.sin(t * 1.3)   # 平常頭擺正（呼吸時微微動），偶爾歪一下頭
    dx = 0.0
    if pose == "groom":
        ang = SIT_TILT * 0.3
    elif pose == "yawn":
        ang = SIT_TILT * 0.55 - 10.0 * getattr(rig, "mouth_amt", 0.0)
    elif pose == "lick":
        ang, dx = SIT_TILT * 0.35, 12.0 + 4 * math.sin(t * 7)
    # 頭轉動的軸：繞後頸（擺正、歪頭時後腦勺那邊才不會跟身體分開）
    piv = SIT_HEAD_PIV or NECK
    pv = body.map(QPointF(*piv))
    tr = QTransform()
    tr.translate(pv.x() + dx, pv.y())
    tr.rotate(ang)
    tr.translate(-piv[0], -piv[1])
    return tr


def _sleep_curl(p, rig, info, spec=None):
    """睡覺（SLEEP_IMG）／仰躺（BELLY_IMG）有設定的品種：直接用使用者給的參考圖整張畫，
    底部貼地、置中在身體下面，呼吸時整隻一起一伏（以地面為準往上稍微脹一點）"""
    spec = spec or SLEEP_IMG
    key, (fx, fy), k, dx = spec["key"], spec["foot"], spec["k"], spec.get("dx", 0.0)
    t = info.get("t", 0.0)
    breath = 1.0 + 0.022 * math.sin(t * 2.0)
    tr = QTransform()
    tr.translate(AX + dx, AY)
    tr.scale(k, k * breath)
    tr.translate(-fx, -fy)
    _draw(p, key, tr)


def _sleep(p, rig, info):
    """睡覺：整隻趴低，腳藏到身體下面，尾巴放下來繞在身體旁邊，頭低一點、閉眼，呼吸時身體一起一伏"""
    if SLEEP_IMG and SLEEP_PART is None and not info.get("nest") and getattr(rig, "eyes", "closed") == "closed":
        # 睡覺用整張參考圖；抱娃娃、在貓窩、餓到趴著（眼睛半開）照舊用零件
        _sleep_curl(p, rig, info)
        return
    t = info.get("t", 0.0)
    breath = 1.0 + 0.025 * math.sin(t * 2.0)
    drop = SLEEP_DROP
    ground = AY
    body = QTransform()
    body.translate(0, ground)
    body.scale(1.0, breath)
    body.translate(0, -ground)
    body.translate(10, drop)
    low_mode = not info.get("nest")
    if low_mode and SLEEP_LOW[0]:                 # 不在貓窩裡：整隻繞屁股往前趴低一點（胸口、頭跟著低下來，身體跟頭還是接在一起）
        rp = body.map(QPointF(TAIL_PIVOT[0], AY - drop))
        body = body * QTransform.fromTranslate(-rp.x(), -rp.y()) * QTransform().rotate(SLEEP_LOW[0]) * QTransform.fromTranslate(rp.x(), rp.y())
    global LAST_HEAD, LAST_CHIN
    draw_body = SLEEP_PART != "head"              # 抱著娃娃睡：身體、頭分兩次畫（中間畫被壓扁的娃娃）
    draw_head = SLEEP_PART != "body"
    p.save()
    p.setClipRect(QRectF(-2000, -2000, 5000, ground + 2000 + TAIL_BELOW / S))   # 尾巴可以蓋過地面一點（跟坐著一樣）
    tail_tr = _rot(*TAIL_PIVOT, SLEEP_TAIL_ANG) * body
    if not draw_body:
        pass
    elif low_mode and SLEEP_LOW_TAIL:               # 不在貓窩：尾巴繞尾巴根的上緣再往下轉，貼到地上（根部上緣不動，才不會從背上翹出一角）
        a, px, py = SLEEP_LOW_TAIL
        tail_tr = _rot(px, py, a) * tail_tr
        keep = QPainterPath()                     # 尾巴根上緣轉了之後會從背上凸出一個尖角：根部上面那一小塊不畫
        keep.addRect(QRectF(-2000, -2000, 5000, 5000))
        cut = QPainterPath()
        cut.addRect(QRectF(px - 70, py - 100, 130, 98))
        p.save()
        p.setTransform(body, True)
        p.setClipPath(keep.subtracted(cut), Qt.IntersectClip)
        p.setTransform(body.inverted()[0], True)
        _draw(p, "tail", tail_tr)
        p.restore()
    else:
        _draw(p, "tail", tail_tr)
    p.setClipRect(QRectF(-2000, -2000, 5000, ground + 2000))     # 身體、頭照樣裁在地面
    head = QTransform()
    n = body.map(QPointF(*NECK))
    head.translate(n.x() + SLEEP_HEAD[0], n.y() + SLEEP_HEAD[1])
    head.rotate(SLEEP_HEAD[2])
    head.translate(-NECK[0], -NECK[1])
    if low_mode and SLEEP_LOW[1]:                 # 再繞後頸（頭的後緣跟背交會的地方）把頭往下低一點，最多 SLEEP_LOW[1] 度，下巴貼地就停
        pv = head.map(QPointF(*(SIT_HEAD_PIV or NECK)))
        prof = _bottom_profile("head")
        goal = ground - 1.0 + SLEEP_LOW_EXTRA

        def turned(a):
            return head * QTransform.fromTranslate(-pv.x(), -pv.y()) * QTransform().rotate(a) * QTransform.fromTranslate(pv.x(), pv.y())

        ang = 0.0
        while ang < SLEEP_LOW[1] and max(turned(ang).map(QPointF(x, y)).y() for x, y in prof) < goal:
            ang += 1.0
        head = turned(ang)
    hx0, hy0, himg = _img("head")                 # 記下頭在哪裡（裝置座標）：抱著娃娃睡時，娃娃的凹陷、頭抬高多少照這個算
    hc = p.transform().map(head.map(QPointF(hx0 + himg.width() / 2, hy0 + himg.height() / 2)))
    ksc = math.hypot(p.transform().m11(), p.transform().m12())
    LAST_HEAD = (hc, 0.5 * min(himg.width(), himg.height()) * ksc)
    ey = sum(e[1] for e in EYES) / 2                # 下巴：嘴巴再往下（眼睛到嘴巴距離的一半）；每個品種照自己的眼睛、嘴巴位置自動算
    LAST_CHIN = p.transform().map(head.map(QPointF(MOUTH[0], MOUTH[1] + 0.5 * (MOUTH[1] - ey))))
    if draw_body:
        _neck(p, head, body)
        _draw(p, "body", body)
        _draw(p, "fill_back", body)
        _draw(p, "fill_front", body)
        _draw(p, "leg_back", body)
        _draw(p, "leg_front", body)
        if low_mode and SLEEP_LOW_TAIL and SLEEP_RUMP:  # 尾巴根跟背交會的尖角修成圓弧
            _rump_round(p, body, tail_tr)
    p.restore()
    if not draw_body:
        pass
    elif low_mode and SLEEP_LOW[0]:
        _ground_cut(p, ("body", "fill_back", "fill_front", "leg_back", "leg_front"), body, ground)
    else:
        _ground_line(p, "body", body, ground - drop, ground)
    if not draw_head:
        return
    if low_mode:  # 頭再往下（下巴的長毛埋到地面下）：頭也裁在地面，補地面描邊
        p.save()
        p.setClipRect(QRectF(-2000, -2000, 5000, ground + 2000))
        _head(p, rig, head)
        p.restore()
        _ground_cut(p, ("head",), head, ground)
    else:
        _head(p, rig, head)


def _stretch(p, rig, info, k):
    """伸懶腰（k 0~1）：繞前腳掌往前壓（胸口低、屁股翹高），後腳拉長撐地，前腳往前伸，頭跟著低下去"""
    t = info.get("t", 0.0)
    tilt = 18.0 * k
    ext = LEG_EXT * (1 - k)                              # 長腿品種：伸到底時身體壓低，腳不用拉長
    body = QTransform.fromTranslate(0, -ext) * _rot(*STRETCH_PIVOT, tilt)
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
        if BFAR_FROM_BACK:                               # 遠側後腳改用近側後腳（暗一點、往前移）
            _sit_leg(p, "leg_back@dark", QTransform.fromTranslate(BFAR_FROM_BACK[0], 0) * body,
                     LEG_BACK_HIP_X, 0.0, ground)
            continue
        _sit_leg(p, key, body, hip_x, 0.0, ground, HIP_FAR_Y)
    head = _rot(*NECK, -tilt * 0.4) * body
    _neck(p, head, body)
    _far_front(p, _k(-40 * k, 1.0, 0.9), body, ext)
    _draw(p, "body", body)
    _draw(p, "fill_back", body)
    _draw(p, "fill_front", body)
    _sit_leg(p, "leg_back", body, LEG_BACK_HIP_X, 0.0, ground)
    _bend(p, "leg_front", _k(-50 * k, 1.0, 1.1), HIP_Y, body, ext=ext)
    p.restore()
    _head(p, rig, head)


def _crouch(p, rig, info):
    """準備撲：身體壓低（腳縮起來）、頭低低的"""
    drop = 14.0
    body = QTransform()
    body.translate(0, drop + LEG_EXT)                   # 長腿品種：身體壓到一樣低，多出來的腳藏在地面下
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
    if getattr(rig, "cs_face", False):          # 穿造型衣：側面的頭比其他品種小很多（狐狸是正側面、嘴巴長），從帽子洞裡只看得到一小塊側臉：
        w = _img("head")[2].width() * S * SIDE_HEAD_K * k / r     # 改用正面的臉（跟其他品種在帽子洞裡的樣子一樣）
        if w < CS_HEAD_W:
            _front_head(p, rig, info)
            return
    tr.translate(hx + r * 0.1, hy + r * 0.25)
    tr.rotate(-14 * fu)
    tr.scale(S * SIDE_HEAD_K * k, S * SIDE_HEAD_K * k)
    tr.translate(-SIDE_HEAD_C[0], -SIDE_HEAD_C[1])
    _head(p, rig, tr)


def paint(p: QPainter, rig, ground_y, colors=None):
    """把布偶貓畫在畫布上（p 已經縮放、翻轉、旋轉好）。這個姿勢做不到就回傳 False（改用向量畫法）"""
    info = getattr(rig, "rag", None)
    if not info or not _use(info.get("breed", "ragdoll")):
        return False
    set_colors(colors)
    if info.get("pose", "stand") not in POSES or not available():
        return False
    pose = info.get("pose", "stand")
    if pose == "belly_side" and BELLY_IMG and not info.get("hug") and not getattr(rig, "cs_face", False):
        # 仰躺用整張參考圖（抱娃娃仰躺照舊：娃娃要抱在手上；穿造型衣照舊：臉要放進帽子洞）
        p.save()
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.translate(CX - AX * S, ground_y - AY * S)
        p.scale(S, S)
        _sleep_curl(p, rig, info, BELLY_IMG)
        p.restore()
        return True
    if pose == "standup" and STANDUP_IMG and info.get("amount", 1.0) >= 0.5 and not getattr(rig, "cs_face", False):
        # 站起來把手舉高：整張用正面參考圖（手放下的時候、穿造型衣照舊用向量身體）；身體輕輕左右晃
        key, (fx, fy), k = STANDUP_IMG["key"], STANDUP_IMG["foot"], STANDUP_IMG["k"]
        t = info.get("t", 0.0)
        p.save()
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.translate(MIRROR_X, ground_y)
        p.rotate(2.0 * math.sin(t * 5.0))
        p.scale(SF * k, SF * k * (1.0 + 0.012 * math.sin(t * 2.0)))
        p.translate(-fx, -fy)
        _draw(p, key)
        p.restore()
        return True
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


def paint_vec_tail(p, breed, colors, root, tip):
    """向量身體的姿勢（站起來、仰躺）：不畫向量尾巴，改畫參考圖的尾巴。
    尾巴根（TAIL_PIVOT）放在向量尾巴根 root，尾巴尖的方向對準向量尾巴尖 tip（往右的話左右翻過來，尾巴上緣還是朝上）。
    這個品種沒有設定 VEC_TAIL 就回傳 False（照舊畫向量尾巴）"""
    if not _use(breed) or not VEC_TAIL or not available():
        return False
    set_colors(colors)
    px, py = TAIL_PIVOT
    rdx, rdy = VEC_TAIL[0] - px, VEC_TAIL[1] - py
    vdx, vdy = tip.x() - root.x(), tip.y() - root.y()
    mirror = vdx > 0
    if mirror:
        rdx = -rdx
    ang = math.degrees(math.atan2(vdy, vdx) - math.atan2(rdy, rdx))
    tr = QTransform()
    tr.translate(root.x(), root.y())
    tr.rotate(ang)
    tr.scale(-S if mirror else S, S)
    tr.translate(-px, -py)
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    _draw(p, "tail", tr)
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
    if getattr(rig, "cs_face", False) or getattr(rig, "cs_head", None) is not None:   # 穿造型衣（站著也算）：眼睛太低的品種（狐狸：額頭、耳朵很大）整張臉往上移，
        eye_dy = (sum(e[1] for e in F_EYES) / 2 - F_HEAD_C[1]) * k / r + 0.05   # 眼睛、嘴巴才會在帽子的洞裡
        if eye_dy > CS_EYE_MAX:
            p.translate(0, -(eye_dy - CS_EYE_TARGET) * r)
    p.scale(k, k * (1.0 - 0.12 * fu))           # 仰頭：臉稍微壓扁
    p.translate(-F_HEAD_C[0], -F_HEAD_C[1])
    _draw(p, "f_head")
    eyes = getattr(rig, "eyes", "open")
    if eyes not in ("open", "wide"):            # 閉眼／眨眼／開心：臉罩的顏色蓋住眼睛，畫彎彎的線
        rx, ry = F_EYE_R
        for ex, ey in F_EYES:
            p.setPen(Qt.NoPen)
            p.setBrush(_c(F_MASK))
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


def paint_overlay(p: QPainter, rig, colors=None):
    """向量身體畫好之後再蓋上去的部分（站起來時的頭）"""
    info = getattr(rig, "rag", None) or {}
    if not _use(info.get("breed", "ragdoll")) or not available():
        return
    set_colors(colors)
    clip = getattr(rig, "cs_face", False) and rig.head
    if clip:                                     # 穿造型衣：頭只露出帽子臉洞裡的部分（臉頰毛、耳朵不要跑到衣服外面）
        hx, hy, r = rig.head
        p.save()
        if getattr(rig, "head_rot", None):
            px, py, ang = rig.head_rot
            p.translate(px, py)
            p.rotate(ang)
            p.translate(-px, -py)
        cp = QPainterPath()
        cp.addEllipse(QPointF(hx, hy + r * 0.08), r * 1.04, r * 0.96)
        p.setClipPath(cp, Qt.IntersectClip)
        if getattr(rig, "head_rot", None):
            p.translate(px, py)
            p.rotate(-ang)
            p.translate(-px, -py)
    if info.get("pose") == "standup_side":
        _side_head(p, rig, info)
    elif info.get("pose") in ("standup", "belly_side"):
        _front_head(p, rig, info)
    if clip:
        p.restore()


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
        MASK=QColor("#7d6c62"), INK=QColor("#282420"), CREAM=QColor("#f9f4ea"), LINE_W=3.5,
        SIT_TILT=-30.0, SIT_PIVOT=(205.0, 322.0),
        LEG_FRONT_HIP_X=335.0, SIT_LEG_SKIP=0.0, SIT_FILL_ON_TOP=False, LEG_EXT=22.0, LEG_BACK_HIP_X=200.0, BFAR_HIP_X=255.0, SIT_FAR_DX=26.0,
        STRETCH_PIVOT=(360.0, 300.0), SLEEP_DROP=52.0,
        SIDE_HEAD_C=(418.0, 168.0), SIDE_HEAD_K=1.05,
        POSE_DX={"sit": 8.0, "groom": 8.0, "yawn": 8.0, "lick": 8.0, "sleep": -4.0},
        SF=0.6 / rag_art_front.UP,
        FRONT={"type": ("f_type", 582.0, 590.0)},
        BOX_RIM=(1755.0, 440.0), F_HEAD_C=(171.0, 300.0), F_HEAD_W=255.0,
        F_EYES=((116.0, 304.0), (226.0, 304.0)), F_EYE_R=(33.0, 36.0), F_MASK=QColor("#7d6c62"),
        # 換顏色：原圖的底色／花紋色（漸層兩端）、品種預設色、眼睛的色相範圍、不換色的地方（鍵盤）
        RECOLOR=dict(src_main="#f8f3e8", src_pat="#7b6c61", default=("#f9f4ea", "#8e7f74", "#4aa6ec"),
                     eye_hue=(0.5, 0.66), sat_max=0.26, keep_light=None,
                     protect={"f_type": [(408, 498, 756, 600)]}),
        OUTLINE_W=0.8,                     # 站起來時向量身體的輪廓粗細（跟頭上的線一樣）
        SIT_HEAD_PIV=(340.0, 200.0), SIT_TAIL_ANG=-62.0, SIT_DROP=0.0, SLEEP_HEAD=(-2.0, 8.0, 6.0), SLEEP_TAIL_ANG=-78.0, SLEEP_LOW_EXTRA=0.0, SLEEP_LOW=(9.0, 5.0), SLEEP_LOW_TAIL=None, SLEEP_RUMP=None, SIT_HIND_DX=100.0, SIT_GAP_FILL=None, SIT_HIND_UP=6.0, GROOM_SPLIT=0.5, GROOM_UPPER_ANG=35.0, GROOM_PAW=(14.0, 22.0), FFAR_FROM_FRONT=(32.0, 5.0), SIT_THIGH=None, BFAR_FROM_BACK=None, VEC_TAIL=None, FAR_EXT=0, SLEEP_IMG=dict(key="sleep_curl", foot=(325.0, 243.0), k=0.765, dx=0.0), ART_SLEEP=rag_art_sleep, BELLY_IMG=dict(key="belly_img", foot=(535.0, 199.0), k=0.510, dx=0.0), STANDUP_IMG=None,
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
try:
    import exotic_sprite_cfg           # noqa: F401
except Exception:                      # noqa: BLE001
    pass
try:
    import milkrag_sprite_cfg          # noqa: F401
except Exception:                      # noqa: BLE001
    pass
try:
    import fox_sprite_cfg              # noqa: F401
except Exception:                      # noqa: BLE001
    pass
