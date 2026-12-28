"""
toys.py — 放在桌面上的貓咪玩具

每個玩具是一個透明視窗（跟貓咪一樣），可以拖來拖去、滾輪縮放、右鍵選單。
紙箱、貓窩、隧道、毯子另外有一個「前景」視窗疊在貓咪上面，貓咪鑽進去（或窩在毯子上）時會被擋住。
玩具箱視窗在 toybox.py。
"""
import math
import random
import time

from PySide6.QtCore import Qt, QPoint, QPointF, QRectF
from PySide6.QtGui import QPainter, QColor, QCursor, QGuiApplication, QPen, QFont
from PySide6.QtWidgets import QWidget

from toy_render import TOYS, TOY_SCALE, paint_toy

GRAVITY = 2200
ANIMATED = {"litter", "cat_tree", "cat_tree_condo", "wheel", "shelf", "box", "tunnel", "yarn", "scratcher", "wand", "water", "grass", "sunbeam", "mouse", "fountain", "hammock", "castle", "bubble", "aquarium", "perch", "skate", "swing", "balloon", "cannon", "robot"}
SIZE_MIN, SIZE_MAX = 0.4, 2.5


def screen_for(pt):
    """這一點在哪個螢幕。不在任何螢幕裡（例如腳站在第二螢幕最上緣、量的點剛好在螢幕外面一點，
    或兩個螢幕中間的縫）：用離它最近的螢幕，不要直接跳回主螢幕"""
    scr = QGuiApplication.screenAt(pt)
    if scr is not None:
        return scr
    best, bd = None, None
    for sc in QGuiApplication.screens():
        g = sc.geometry()
        dx = max(g.left() - pt.x(), 0, pt.x() - g.right())
        dy = max(g.top() - pt.y(), 0, pt.y() - g.bottom())
        d = dx * dx + dy * dy
        if bd is None or d < bd:
            best, bd = sc, d
    return best or QGuiApplication.primaryScreen()


def is_toy_hwnd(h):
    return isinstance(h, tuple) and len(h) == 3 and h[0] == "toy"


class ToyFront(QWidget):
    """疊在貓咪上面、只畫玩具前面那一片的視窗（滑鼠會直接穿過去）"""

    def __init__(self, toy):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.NoDropShadowWindowHint | Qt.WindowTransparentForInput)
        self.toy = toy
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

    def paintEvent(self, _):
        p = QPainter(self)
        self.toy.paint_layer(p, "front")
        p.end()


class ToyWindow(QWidget):
    _next_id = 1
    CATALOG = TOYS
    is_food = False

    def __init__(self, app, kind, x=None, size=1.0, flip=False, color=None):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.NoDropShadowWindowHint)
        self.app = app
        self.room = getattr(app, "_cur_room", None)     # None＝桌面；錄影室（studio.py）＝在錄影室裡
        self.depth = getattr(app, "_cur_depth", 0.0) if self.room is not None else 0.0
        self.line = []                    # 大砲排隊發射：排隊中的貓（照順序）   # 錄影室裡放在地板的哪一排
        self.model = kind if kind in self.CATALOG else next(iter(self.CATALOG))   # 款式（畫圖、尺寸用）
        self.sp = self.CATALOG[self.model]
        self.kind = self.sp.get("family", self.model)       # 哪一種玩具（貓咪怎麼玩用這個）
        self.id = ToyWindow._next_id
        ToyWindow._next_id += 1
        self.size = max(SIZE_MIN, min(SIZE_MAX, float(size or 1.0)))
        self.flip = bool(flip)
        self.color = color or None       # 換的顏色（None = 原色）
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.st = {}                     # 動畫狀態：sway 晃動、angle 滾動角度、fray 麻繩、ripple 水波…
        self.sway_v = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.airborne = False            # 被拖著或正在掉下來
        self.rest = None                 # 放在別的玩具的平台上：(那個玩具, 第幾個平台, 在平台上的位置 0~1)
        self.dragging = False
        self.press_pos = None
        self.grab_offset = QPoint()
        self.resizing = None
        self.aiming = False              # 大砲：正在拖砲管調角度
        self.hover = False
        self.t0 = time.monotonic()
        self.front = ToyFront(self) if self.sp.get("front") else None
        self._apply_size()
        if x is None:
            x = QCursor.pos().x() - self.width() / 2
        self.fx = float(x)
        self.fy = 0.0
        geo = self.screen_geo()
        self.fx = max(geo.left() - self.width() * 0.3, min(geo.right() - self.width() * 0.7, self.fx))
        self.fy = self.ground_y()
        self._place()

    # ---------------------------------------------------------------- 尺寸與位置
    @property
    def sc(self):
        return TOY_SCALE * self.size

    @property
    def name(self):
        return self.sp["name"]

    @property
    def floating(self):
        """懸空的小平台：可以放在任何高度，不會掉到地上"""
        return bool(self.sp.get("float"))

    @property
    def family(self):
        """哪一種玩具（不同款式的貓跳台都是 "cat_tree"）"""
        return self.kind

    def _apply_size(self):
        w, h = int(math.ceil(self.sp["w"] * self.sc)) + 1, int(math.ceil(self.sp["h"] * self.sc)) + 1
        self.setFixedSize(w, h)
        if self.front:
            self.front.setFixedSize(w, h)

    def screen_geo(self):
        if getattr(self, "room", None) is not None:      # 在錄影室裡：錄影室的舞台
            return self.room.stage_geo(self.depth)
        c = QPoint(int(self.fx + self.width() / 2), int(self.fy + self.sp["ground"] * self.sc) - 5)
        return screen_for(c).availableGeometry()

    def ground_y(self):
        return self.screen_geo().bottom() + 1 - self.sp["ground"] * self.sc

    def gx(self, u):
        """玩具畫布的 x（面向右）-> 螢幕 x"""
        return self.fx + ((self.sp["w"] - u) if self.flip else u) * self.sc

    def gy(self, v):
        return self.fy + v * self.sc

    def center_x(self):
        return self.fx + self.sp["w"] * self.sc / 2

    def platforms(self):
        """貓咪可以站上去的平面（格式跟視窗上緣一樣，貓咪原本的跳躍、落地程式都能直接用）"""
        out = []
        for i, (x1, x2, y, kind) in enumerate(self.sp.get("plats", [])):
            wl = self.fx
            if kind == "seat":                          # 鞦韆的座位：跟著盪的角度移動
                from toy_extra import swing_seat, SW_PIVOT
                sx, sy = swing_seat(self.st.get("swing", 0.0))
                dx = sx - SW_PIVOT[0]
                x1, x2, y = x1 + dx, x2 + dx, sy
                wl = self.fx + dx * self.sc * (-1 if self.flip else 1)
            a, b = sorted((self.gx(x1), self.gx(x2)))
            out.append({"hwnd": ("toy", self.id, i), "x1": a, "x2": b, "y": self.gy(y), "wl": wl,
                        "toy": self, "nest": kind == "nest", "hole": kind == "hole",
                        "rim": self.gy(self.sp["rim"]) if "rim" in self.sp else None})
        return out

    SUPPORT = ("cat_tree", "shelf")       # 平台上可以放東西的玩具

    def support_plats(self):
        """可以把這個東西放上去的平台（貓跳台的每一層、懸空小平台；不含貓屋的洞）"""
        if self.floating:
            return []
        out = []
        for t in self.app.toys:
            if t is self or t.family not in self.SUPPORT or t.dragging or not (t.room is self.room if (t.room or self.room) else t.screen_geo() == self.screen_geo()):
                continue
            for i, pl in enumerate(t.platforms()):
                if TOYS[t.model]["plats"][i][3] == "perch":
                    out.append(dict(pl, idx=i))
        return out

    def rest_plat(self):
        """現在放在哪個平台上（那個平台不見了、被拖走了就回傳 None）"""
        if not self.rest:
            return None
        base, i, _ = self.rest
        if base not in self.app.toys:
            return None
        plats = base.platforms()
        return plats[i] if i < len(plats) else None

    def _land_on(self, bottom0, bottom1):
        """往下掉的時候經過平台：落在上面。回傳有沒有落下來"""
        cx = self.center_x()
        hit = [pl for pl in self.support_plats()
               if pl["x1"] + 2 <= cx <= pl["x2"] - 2 and bottom0 - 1.5 <= pl["y"] <= bottom1]
        if not hit:
            return False
        pl = min(hit, key=lambda pl: pl["y"])
        u = (cx - pl["x1"]) / max(1.0, pl["x2"] - pl["x1"])
        self.rest = (pl["toy"], pl["idx"], u)
        self.fy = pl["y"] - self.sp["ground"] * self.sc
        return True

    def _place(self):
        self.move(int(round(self.fx)), int(round(self.fy)))
        if self.front:
            self.front.move(self.pos())

    def show_all(self):
        self.show()
        if self.front:
            self.front.show()

    def raise_front(self):
        if self.front:
            self.front.raise_()

    def set_size(self, v, anchor="center"):
        v = max(SIZE_MIN, min(SIZE_MAX, round(v, 2)))
        cx, left = self.center_x(), self.fx
        bottom = self.fy + self.sp["ground"] * self.sc
        self.size = v
        self._apply_size()
        self.fx = cx - self.sp["w"] * self.sc / 2 if anchor == "center" else left
        if self.floating:                       # 懸空的：平台的高度不變
            self.fy = bottom - self.sp["ground"] * self.sc
        elif not self.airborne and not self.rest:
            self.fy = self.ground_y()
        self._place()
        self.update()
        if self.front:
            self.front.update()
        self.app.save_soon()

    def set_color(self, color):
        self.color = color or None
        self.update()
        if self.front:
            self.front.update()
        self.app.save_soon()

    def set_flip(self, on):
        self.flip = on
        self.update()
        if self.front:
            self.front.update()
        self.app.save_soon()

    def to_dict(self):
        d = {"kind": self.model, "x": int(self.fx), "size": self.size, "flip": self.flip}
        if self.color:
            d["color"] = self.color
        if self.floating or self.rest:
            d["y"] = int(round(self.fy))
        if self.kind == "litter":
            d["poops"] = int(self.st.get("poops", 0))
        if self.kind == "cannon":
            d["ang"] = int(self.st.get("ang", 45))
            d["power"] = int(self.st.get("power", 60))
        return d

    def remove(self):
        if self.front:
            self.front.close()
        self.close()

    # ---------------------------------------------------------------- 被貓咪玩
    def kick(self, direction, strength=1.0):
        """毛線球、老鼠被拍了一下：往 direction（+1 右 / -1 左）滾出去"""
        if self.sp.get("roll"):
            self.vx = direction * strength * 420 * max(0.6, self.sc)
            self.st["hop"] = 1.0
        self.hit(direction)

    def hit(self, direction=1, amount=1.0):
        """羽毛、小球被揮到，晃起來"""
        self.sway_v += direction * 260 * amount
        if self.kind == "scratcher" or self.family == "cat_tree":
            self.st["fray"] = 1.0
        elif self.kind in ("water", "fountain"):
            self.st["ripple"] = 1.0
        elif self.kind in ("tunnel", "box"):
            self.st["rustle"] = 1.0
        elif self.kind == "wheel":                       # 點一下輪子：轉一下
            self.st["spin_v"] = self.st.get("spin_v", 0.0) + direction * 160 * amount
        elif self.kind == "grass":
            self.st["eaten"] = min(1.0, self.st.get("eaten", 0.0) + 0.2 * amount)

    # ---------------------------------------------------------------- 每一格
    def tick(self, dt):
        if self.kind == "plush" and self.st.get("mode") in ("carry", "drag", "tug") and not self.dragging:
            self._place()                        # 被貓咪咬著：位置由貓咪決定
            self.update()
            if self.front:
                self.front.update()
            return
        moved = False
        geo = None
        if self.dragging:
            pos = QCursor.pos() - self.grab_offset
            self.fx, self.fy = float(pos.x()), float(pos.y())
            moved = True
        elif self.floating:
            if self.airborne:                   # 懸空的平台：放開就停在那裡，不會掉下去
                self.airborne = False
                self.vy = 0.0
                self.app.save_soon()
            geo = self.screen_geo()             # 不要跑出螢幕外
            ny = max(geo.top(), min(self.ground_y(), self.fy))
            if abs(ny - self.fy) > 0.5:
                self.fy = ny
                moved = True
        elif self.airborne:
            self.vy += GRAVITY * self.sc * dt
            b0 = self.fy + self.sp["ground"] * self.sc
            self.fy += self.vy * dt
            ground = self.ground_y()
            if self._land_on(b0, self.fy + self.sp["ground"] * self.sc):   # 落在貓跳台、懸空平台上
                self.airborne = False
                self.vy = 0.0
                self.hit(1, 0.4)
                pl = self.rest_plat()
                if pl:
                    pl["toy"].hit(1, 0.3)
                self.app.restack()
                self.app.save_soon()
                self.landed()
            elif self.fy >= ground:
                self.fy = ground
                self.airborne = False
                self.vy = 0.0
                self.hit(1, 0.4)
                self.app.save_soon()
                self.landed()
            moved = True
        elif self.rest:                         # 放在平台上：跟著平台走；平台不見了就掉下去
            pl = self.rest_plat()
            if pl is None:
                self.rest = None
                self.airborne = True
                self.vy = 0.0
            else:
                u = self.rest[2]
                nx = pl["x1"] + u * (pl["x2"] - pl["x1"]) - self.width() / 2
                ny = pl["y"] - self.sp["ground"] * self.sc
                if abs(nx - self.fx) > 0.3 or abs(ny - self.fy) > 0.3:
                    self.fx, self.fy = nx, ny
                    moved = True
        else:
            g = self.ground_y()
            if abs(g - self.fy) > 0.5:          # 換了螢幕、工作列移動
                self.fy = g
                moved = True
        if self.vx and not self.dragging:
            geo = geo or self.screen_geo()
            if self.rest:                       # 在平台上滾：滾出邊緣就掉下去
                pl = self.rest_plat()
                if pl:
                    cx = self.center_x() + self.vx * dt
                    nb = None
                    if not (pl["x1"] <= cx <= pl["x2"]):         # 滾到旁邊靠在一起的平台：滾過去（不會掉下去）
                        nb = next((q for q in self.support_plats() if q["toy"] is not self.rest[0] or q["idx"] != self.rest[1]
                                   if abs(q["y"] - pl["y"]) <= 3 and q["x1"] <= cx <= q["x2"]), None)
                    if pl["x1"] <= cx <= pl["x2"]:
                        self.rest = (self.rest[0], self.rest[1], (cx - pl["x1"]) / max(1.0, pl["x2"] - pl["x1"]))
                    elif nb is not None:
                        self.rest = (nb["toy"], nb["idx"], (cx - nb["x1"]) / max(1.0, nb["x2"] - nb["x1"]))
                    else:
                        self.rest = None
                        self.airborne = True
                        self.vy = 0.0
            self.fx += self.vx * dt
            lo, hi = geo.left() - 4, geo.right() - self.width() + 4
            if self.fx < lo or self.fx > hi:
                self.fx = max(lo, min(hi, self.fx))
                self.vx = -self.vx * 0.6
            r = 10.5 * self.sc
            self.st["angle"] = (self.st.get("angle", 0.0) + math.degrees(self.vx * dt / r)
                                * (-1 if self.flip else 1)) % 360
            self.vx *= math.exp(-1.7 * dt)
            if abs(self.vx) < 10:
                self.vx = 0.0
                self.app.save_soon()
            moved = True
        if self.kind == "box":
            self.box_tick(dt)
        if self.kind == "swing":                         # 鞦韆：振幅往目標靠（貓咪在盪就變大，沒有就慢慢停）
            amp, ph = self.st.get("amp", 0.0), self.st.get("ph", 0.0)
            target = self.st.get("drive", 0.0)
            if target > amp:
                amp += (target - amp) * min(1.0, dt * 0.9)
            else:
                amp *= math.exp(-0.35 * dt)
            ph += dt * 2 * math.pi / 2.1
            self.st["amp"], self.st["ph"] = amp, ph % (2 * math.pi)
            self.st["swing"] = amp * math.sin(ph)
        if self.kind == "robot" and not self.dragging:
            moved = self.robot_tick(dt) or moved
        if self.kind == "skate":
            self.st["speed"] = min(1.0, abs(self.vx) / (280 * max(0.3, self.sc)))
        if self.kind == "perch":                         # 窗台觀景台：偶爾有小鳥飛過去
            now_t = time.monotonic() - self.t0
            b = self.st.get("bird")
            if (b is None or now_t - b > 3.4) and now_t > self.st.get("next_bird", 8.0):
                self.st["bird"] = now_t
                self.st["bird_dir"] = random.choice((-1, 1))
                self.st["next_bird"] = now_t + random.uniform(18, 40)
        if self.kind == "wheel":                         # 輪子：貓在跑就轉，沒貓慢慢停下來
            sv = self.st.get("spin_v", 0.0)
            self.st["spin"] = (self.st.get("spin", 0.0) + sv * dt) % 360
            if not self.st.get("driven"):
                self.st["spin_v"] = sv * math.exp(-1.4 * dt)
            self.st["driven"] = False
        # 會晃的東西：彈簧
        a = self.st.get("sway", 0.0)
        self.sway_v += (-28 * a - 2.6 * self.sway_v) * dt
        a += self.sway_v * dt
        self.st["sway"] = max(-70.0, min(70.0, a))
        for k in ("fray", "ripple", "rustle", "scare"):
            if self.st.get(k):
                self.st[k] = max(0.0, self.st[k] - dt / 1.5)
        if moved:
            self._place()
        if moved or self.kind in ANIMATED or abs(self.sway_v) > 0.5 or self.hover:
            self.update()
            if self.front:
                self.front.update()

    # ---------------------------------------------------------------- 掃地機器人
    ROBOT_SPEED = 62                     # 像素/秒（會乘上大小）

    def robot_poops(self):
        """沒有貓砂盆的時候：同一個螢幕地上的便便"""
        if self.app.litters():
            return []
        geo = self.screen_geo()
        return [pp for pp in self.app.poops if (pp.room is self.room if (pp.room or self.room) else pp.screen_geo() == geo)]

    def robot_tick(self, dt):
        """自己到處跑；地上有便便就改路線先去吸掉；貓咪要跳上來時先停一下等牠"""
        st = self.st
        now_t = time.monotonic() - self.t0
        cats = self.app.cats
        rider = next((c for c in cats if c.surface_toy() is self), None)
        st["rider"] = rider is not None
        waiting = any(c.toy_claim() is self and c.surface_toy() is not self for c in cats)
        st["moving"] = False
        if st.get("suck"):                                   # 正在吸便便
            st["suck"] = max(0.0, st["suck"] - dt / 1.1)
            pp = st.get("eating")
            if pp is not None and st["suck"] < 0.45 and pp in self.app.poops:
                self.app.robot_ate_poop(self, pp)
                st["eating"] = None
            return False
        if st.get("paused") or self.airborne or self.rest or waiting:
            return False
        if now_t < st.get("rest_until", 0.0):
            return False
        cx = self.center_x()
        poops = self.robot_poops()
        target = None
        if poops:                                            # 有便便：最近的那坨優先
            pp = min(poops, key=lambda q: abs(q.center().x() - cx))
            if st.get("chasing") is not pp:
                st["chasing"] = pp
                st["alert_t"] = now_t                        # 頭上冒「！」
            target = pp.center().x()
        else:
            st["chasing"] = None
            if st.get("goal") is None:
                geo = self.screen_geo()
                half = self.sp["w"] * self.sc / 2
                st["goal"] = random.uniform(geo.left() + half, geo.right() - half)
            target = st["goal"]
        front = self.sp["w"] * self.sc * 0.42                 # 機器人的鼻子（前緣）離中心多遠
        d = target - cx
        if st.get("chasing") is not None and abs(d) <= front:   # 鼻子碰到便便：開吸
            st["suck"] = 1.0
            st["eating"] = st["chasing"]
            st["chasing"] = None
            self.flip = d < 0
            return False
        if st.get("chasing") is None and abs(d) < 6:          # 到了亂逛的目的地：停一下再換地方
            st["goal"] = None
            st["rest_until"] = now_t + random.uniform(1.0, 3.5)
            self.app.save_soon()
            return False
        sp = self.ROBOT_SPEED * self.sc * (0.85 if rider else 1.0) * (1.25 if st.get("chasing") else 1.0)
        step = math.copysign(min(abs(d), sp * dt), d)
        self.flip = d < 0                                    # 畫的是面向右；往左走就翻過來
        geo = self.screen_geo()
        nx = max(geo.left() - self.width() * 0.1, min(geo.right() - self.width() * 0.9, self.fx + step))
        if abs(nx - self.fx) < 0.01:                         # 撞到螢幕邊緣：換個方向
            st["goal"] = None
            return False
        self.fx = nx
        st["moving"] = True
        return True

    # ---------------------------------------------------------------- 畫面
    GRIP = 14

    def box_tick(self, dt):
        """紙箱的蓋子：沒貓時打開；貓咪縮進去就蓋起來；要探頭先打開；伸手打滑鼠時只開一條縫"""
        from toy_render import BOX_OPEN
        cat = next((c for c in self.app.cats if c.surface_toy() is self), None)
        if cat is None or cat.state in ("jump", "fall", "drag"):
            target = BOX_OPEN
        else:
            target = cat.box_lid_target()
        ang = self.st.get("lid", BOX_OPEN)
        step = (420 if target > ang else 260) * dt         # 打開快一點，頭才不會撞到蓋子
        new = target if abs(target - ang) <= step else ang + math.copysign(step, target - ang)
        if new != ang:
            if new < 8 <= ang:                              # 啪！蓋上了
                self.hit(1, 0.25)
            self.st["lid"] = new
            self.update()
            if self.front:
                self.front.update()

    def landed(self):
        """掉到地上的那一刻（食物會在這時候叫貓咪來吃）"""

    def paint_layer(self, p, layer):
        paint_toy(p, self.model, self.sc, self.flip, self.st, time.monotonic() - self.t0, layer, self.color)

    def show_menu(self, pos):
        self.app.show_toy_menu(self, pos)

    def grip_rect(self):
        g = self.GRIP
        return QRectF(self.width() - g - 1, 1, g, g)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.hover or self.dragging or self.resizing:
            # 幾乎看不見的底色：滑鼠在玩具範圍內都抓得到（不然只有畫到的地方才點得到）
            p.fillRect(self.rect(), QColor(255, 255, 255, 2))
        self.paint_layer(p, "all")
        if self.hover or self.resizing:
            r = self.grip_rect()
            p.setPen(QPen(QColor(90, 70, 60, 200), 1.2, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 5, 5)
            p.setPen(QPen(QColor("#5b4a44"), 1.2))
            p.setBrush(QColor(255, 255, 255, 235))
            p.drawRoundedRect(r, 3, 3)
            p.setPen(QPen(QColor("#5b4a44"), 1.4))
            c = r.center()
            p.drawLine(QPointF(c.x() - 3.5, c.y() + 3.5), QPointF(c.x() + 3.5, c.y() - 3.5))
            p.drawLine(QPointF(c.x() + 0.5, c.y() - 3.5), QPointF(c.x() + 3.5, c.y() - 3.5))
            p.drawLine(QPointF(c.x() + 3.5, c.y() - 3.5), QPointF(c.x() + 3.5, c.y() - 0.5))
            p.drawLine(QPointF(c.x() - 3.5, c.y() + 0.5), QPointF(c.x() - 3.5, c.y() + 3.5))
            p.drawLine(QPointF(c.x() - 3.5, c.y() + 3.5), QPointF(c.x() - 0.5, c.y() + 3.5))
        if self.kind == "cannon":
            self.paint_cannon_hud(p)
        if self.resizing:
            f = QFont()
            f.setPixelSize(11)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor("#3a2c28"))
            p.drawText(QRectF(0, 2, self.width() - self.GRIP - 4, 16), Qt.AlignRight | Qt.AlignVCenter,
                       f"{int(round(self.size * 100))}%")
        p.end()

    # ---------------------------------------------------------------- 大砲：角度、力度
    HUD_SECS = 1.6

    def canvas_pt(self, pos):
        """視窗座標 -> 玩具畫布座標（面向右）"""
        u, v = pos.x() / self.sc, pos.y() / self.sc
        return (self.sp["w"] - u if self.flip else u), v

    def on_barrel(self, pos):
        from toy_fun import CN_PIV, CN_LEN, CN_BACK, CN_R0, cannon_angle
        u, v = self.canvas_pt(pos)
        a = math.radians(cannon_angle(self.st))
        dx, dy = u - CN_PIV[0], v - CN_PIV[1]
        along = dx * math.cos(a) - dy * math.sin(a)
        across = dx * math.sin(a) + dy * math.cos(a)
        return -CN_BACK - 6 <= along <= CN_LEN + 4 and abs(across) <= CN_R0 + 5

    def aim_to(self, pos):
        from toy_fun import CN_PIV, CN_MIN, CN_MAX
        u, v = self.canvas_pt(pos)
        ang = math.degrees(math.atan2(CN_PIV[1] - v, u - CN_PIV[0]))
        if ang < -90:                                    # 拖到砲管後面下方：當成最低
            ang = CN_MAX if ang < -135 else CN_MIN
        self.st["ang"] = int(round(max(CN_MIN, min(CN_MAX, ang))))
        self.st["hud"] = time.monotonic()
        self.update()

    def paint_cannon_hud(self, p):
        """調角度、力度的時候：左上角顯示角度和力度條"""
        age = time.monotonic() - self.st.get("hud", -99.0)
        if age > self.HUD_SECS and not self.aiming:
            return
        a = 1.0 if self.aiming else max(0.0, min(1.0, (self.HUD_SECS - age) / 0.4))
        power = self.st.get("power", 60)
        w = max(60.0, 46 * self.sc)
        x0, y0 = 3.0, 3.0
        p.save()
        p.setOpacity(a)
        f = QFont()
        f.setPixelSize(max(10, int(9 * self.sc)))
        f.setBold(True)
        p.setFont(f)
        fm = p.fontMetrics()
        th = fm.height()
        bar_h = max(7.0, 5 * self.sc)
        box = QRectF(x0, y0, w + 8, th * 2 + bar_h + 10)
        p.setPen(QPen(QColor("#5b4a44"), 1.2))
        p.setBrush(QColor(255, 255, 255, 235))
        p.drawRoundedRect(box, 6, 6)
        p.setPen(QColor("#3a2c28"))
        p.drawText(QRectF(x0 + 5, y0 + 2, w, th), Qt.AlignLeft | Qt.AlignVCenter,
                   f"角度 {int(self.st.get('ang', 45))}°")
        p.drawText(QRectF(x0 + 5, y0 + 2 + th, w, th), Qt.AlignLeft | Qt.AlignVCenter, f"力度 {power}%")
        bar = QRectF(x0 + 5, y0 + 4 + th * 2, w - 2, bar_h)
        p.setPen(QPen(QColor("#5b4a44"), 1.0))
        p.setBrush(QColor("#efe6dc"))
        p.drawRoundedRect(bar, bar_h / 2, bar_h / 2)
        k = (power - 20) / 80.0
        fill = QRectF(bar.left(), bar.top(), max(bar_h, bar.width() * (0.08 + 0.92 * k)), bar_h)
        col = QColor.fromHsvF(max(0.0, 0.33 - 0.33 * k), 0.75, 0.92)     # 綠 → 黃 → 紅
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawRoundedRect(fill, bar_h / 2, bar_h / 2)
        p.restore()

    # ---------------------------------------------------------------- 滑鼠
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            g = e.globalPosition().toPoint()
            if self.grip_rect().contains(e.position()):
                self.resizing = (g, self.size, self.width(), self.height())
                return
            if self.kind == "cannon" and self.on_barrel(e.position()):     # 點住砲管：拖動調角度
                self.aiming = True
                self.aim_to(e.position())
                return
            self.press_pos = g
            self.grab_offset = g - self.pos()
        elif e.button() == Qt.RightButton:
            self.show_menu(e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        g = e.globalPosition().toPoint()
        if self.aiming:
            self.aim_to(e.position())
            return
        if self.kind == "cannon" and not self.press_pos:
            on = self.on_barrel(e.position())                  # 指標在砲管上：手指游標，提示可以拖
            self.setCursor(Qt.OpenHandCursor if on else Qt.ArrowCursor)
        if self.resizing:
            p0, s0, w0, h0 = self.resizing
            dx, dy = g.x() - p0.x(), g.y() - p0.y()
            f = ((w0 + dx) / w0 + (h0 - dy) / h0) / 2         # 往右上拉 = 變大
            self.set_size(s0 * max(0.1, f), anchor="left")
            return
        if self.press_pos is not None and (e.buttons() & Qt.LeftButton):
            if not self.dragging and (g - self.press_pos).manhattanLength() > 5:
                self.dragging = True
                self.airborne = True
                self.rest = None
                self.vx = 0.0
                self.raise_()
                self.raise_front()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if self.aiming:
            self.aiming = False
            self.st["hud"] = time.monotonic()
            self.app.save_soon()
            return
        if self.resizing:
            self.resizing = None
            self.update()
            self.app.save_soon()
        elif self.dragging:
            self.dragging = False
            self.vy = 0.0
            if hasattr(self.app, "room_drop"):            # 拖進／拖出錄影室
                self.app.room_drop(self, e.globalPosition().toPoint())
            self.app.restack()
            self.app.save_soon()
        elif self.press_pos is not None:
            self.on_click(e.globalPosition().toPoint())
        self.press_pos = None

    def on_click(self, g):
        if self.family == "scoop":                        # 貓砂鏟：點一下拿起來
            self.app.pick_scoop(self)
            return
        d = 1 if g.x() < self.center_x() else -1         # 從左邊點就往右滾
        if self.kind == "skate":                          # 推一把
            self.vx = d * 330 * self.sc
            return
        if self.kind == "swing":
            self.st["amp"] = min(34.0, self.st.get("amp", 0.0) + 12)
            return
        if self.kind == "aquarium":                       # 敲玻璃：魚嚇一跳
            self.st["scare"] = 1.0
            return
        if self.kind == "robot":                          # 點一下：暫停／繼續
            self.st["paused"] = not self.st.get("paused")
            self.st["goal"] = None
            return
        if self.sp.get("roll"):
            self.kick(d, 0.8)
        else:
            self.hit(d, 0.8)

    def wheelEvent(self, e):
        steps = e.angleDelta().y() / 120
        if steps and self.kind == "cannon":                 # 大砲：滾輪調力度（大小用右上角把手或右鍵選單）
            self.st["power"] = int(max(20, min(100, self.st.get("power", 60) + 5 * round(steps))))
            self.st["hud"] = time.monotonic()
            self.update()
            self.app.save_soon()
            return
        if steps:
            self.set_size(self.size + 0.1 * steps)

    def enterEvent(self, _):
        self.hover = True
        self.update()

    def leaveEvent(self, _):
        self.hover = False
        self.update()


# ---------------------------------------------------------------- 玩具箱視窗
