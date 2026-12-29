"""
桌面貓咪 DeskCat
在 Windows 桌面上走來走去的小貓：會追滑鼠、被摸會呼嚕、可以抓起來丟、你離開電腦牠就睡覺。

執行：  pythonw main.py      （或雙擊 run_cat.bat）
"""
import json
import math
import os
import random
import sys
import time

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF, QPoint, QRect
from PySide6.QtGui import (QPainter, QColor, QFont, QCursor, QGuiApplication, QPixmap, QIcon, QImage,
                           QPainterPath, QPen, QAction, QRegion, QTransform)
from PySide6.QtWidgets import QApplication, QWidget, QMenu, QSystemTrayIcon, QMessageBox

from window_tops import get_platforms
from cat_render import (CatLook, build_rig, costume_face_only, paint_cat, head_anchor, CANVAS_W, CANVAS_H, GROUND_Y,
                        MIRROR_X, BREEDS, random_look, climb_anchor, face_reach, head_front, rig_boxhead)
from toy_render import (TOYS, TOY_ORDER, TOY_SCALE, toy_pixmap, BOX_PEEK, BOX_PAW, BOX_RIM_Y, BOX_MOUTH_Y,
                        den_path, den_center, den_rim, family, styles, TOY_COLORS)
from toys import ToyWindow, is_toy_hwnd, screen_for
from toybox import ToyBoxDialog
from poop import PoopWindow, ScoopOverlay, scoop_pixmap, poop_pixmap, MAX_POOPS
from cute_menu import MENU_QSS, cutify, menu_header
from food import FoodWindow, FoodMenuDialog
from place import PlaceOverlay, item_cursor
from food_render import FOODS, FOOD_ORDER, food_pixmap, menu_kinds
import custom_food
from mood_icons import paint_mood_icon
import costume_sprite as CS
from toy_costume import COSTUME_KIND, WEAR_MIN

APP_NAME = "DeskCat"
from version import VERSION  # noqa: E402  版本號（線上更新用）
TW_PLUSH = 120                   # 魚魚娃娃的玩具畫布寬（toy_plush.TW）
FPS = 30


# ---------------------------------------------------------------- 設定檔
def app_folder():
    """程式所在的資料夾（exe 所在的資料夾；用 Python 執行時是 main.py 所在的資料夾）"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def legacy_config_path():
    """舊版放設定的位置：%APPDATA%\\DeskCat\\config.json"""
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, APP_NAME, "config.json")


def _writable(folder):
    try:
        test = os.path.join(folder, ".deskcat_write_test")
        with open(test, "w") as f:
            f.write("ok")
        os.remove(test)
        return True
    except Exception:
        return False


_CONFIG_PATH = None


def config_path():
    """設定檔放在程式旁邊的 DeskCat_設定 資料夾；那裡不能寫入（例如放在 Program Files）才改用 %APPDATA%"""
    global _CONFIG_PATH
    if _CONFIG_PATH is None:
        folder = os.path.join(app_folder(), "DeskCat_設定")
        try:
            os.makedirs(folder, exist_ok=True)
            ok = _writable(folder)
        except Exception:
            ok = False
        if ok:
            _CONFIG_PATH = os.path.join(folder, "config.json")
        else:
            legacy = legacy_config_path()
            os.makedirs(os.path.dirname(legacy), exist_ok=True)
            _CONFIG_PATH = legacy
    return _CONFIG_PATH


def migrate_legacy_config():
    """第一次用新版：把舊位置（%APPDATA%）的設定搬過來，貓咪和設定都會沿用"""
    path, legacy = config_path(), legacy_config_path()
    if path == legacy or os.path.exists(path) or not os.path.exists(legacy):
        return
    for src in (legacy, legacy + ".bak"):
        try:
            with open(src, encoding="utf-8") as f:
                json.load(f)
            import shutil
            shutil.copyfile(src, path)
            return
        except Exception:
            continue


DEFAULT_CONFIG = {
    "cats": [CatLook(name="咪咪").to_dict()],
    "sleep_after": 90,       # 幾秒沒碰電腦就睡覺
    "wander": True,          # 會不會自己到處走
    "climb": True,           # 會不會跳到視窗上
    "type_along": True,      # 你打字時跟著打字
    "remind_move": True,     # 提醒起來動一動
    "remind_water": True,    # 提醒喝水
    "remind_minutes": 30,    # 提醒間隔（分鐘）
    "remind_toast": True,    # 同時跳出 Windows 通知
    "activity": 3,           # 活潑程度 1 安靜 ~ 4 超活潑
    "social": True,          # 兩隻以上時，貓咪之間會互動
    "toys": [],              # 放在桌面上的玩具：{"kind", "x", "size", "flip"}
    "toy_play": True,        # 貓咪會自己去玩玩具
    "poop": True,            # 貓咪會便便
    "poops": [],             # 還沒鏟掉的便便：{"x", "size"}
    "hunger": True,          # 貓咪會肚子餓
    "foods": [],             # 放在桌面上的食物：{"kind", "x", "size", "flip", "left", "tray"}
}

HUNGER_RATE = 100 / (120 * 60)   # 飽足度每秒少多少（醒著時大約 2 小時從 100 掉到 0）
THIRST_RATE = 100 / (100 * 60)   # 水分每秒少多少（醒著時大約 100 分鐘從 100 掉到 0）
DRINK_SPEED = 14.0               # 喝水時每秒補多少水分

# 口渴的階段：(最低水分, 名稱, 顏色, 會說的話, 多久說一次)
THIRST_STAGES = [
    (60, "水分充足", "#6cc3f0", None, None),
    (35, "有點渴", "#8fb8de", ["有點渴…", "想喝水", "口乾乾的"], (50, 90)),
    (15, "好渴", "#5b8fd0", ["好渴喔…", "水…想喝水", "嘴巴好乾"], (30, 55)),
    (0, "渴壞了", "#3d5fb3", ["渴、渴壞了…", "誰給我水…", "（舌頭乾乾）"], (18, 30)),
]

# 飢餓的階段：(最低飽足度, 名稱, 顏色, 會說的話, 圖案, 多久說一次)
HUNGER_STAGES = [
    (60, "飽飽的", "#8fd27a", None, None, None),
    (40, "餓了", "#f2c14e", ["餓了", "餓了…", "有點餓了喵"], "hungry", (45, 90)),
    (25, "好餓", "#f2a65a", ["好餓", "好餓喔…", "好餓…"], "sad", (30, 55)),
    (10, "肚肚空了", "#ef7f7f", ["肚肚空了！", "肚肚空了啦！", "快點餵我！"], "angry", (22, 40)),
    (0, "餓到動不了了", "#c9546f", ["餓到動不了了…", "餓到動不了了", "（咕嚕嚕…）"], "starving", (14, 24)),
]


def load_config():
    # 設定檔壞掉的話，改用上一次的備份
    for path in (config_path(), config_path() + ".bak"):
        try:
            with open(path, encoding="utf-8") as f:
                cfg = json.load(f)
            for k, v in DEFAULT_CONFIG.items():
                cfg.setdefault(k, v)
            if not cfg["cats"]:
                cfg["cats"] = DEFAULT_CONFIG["cats"]
            return cfg
        except Exception:
            continue
    return json.loads(json.dumps(DEFAULT_CONFIG))


def save_config(cfg):
    """先寫到暫存檔再換掉，寫到一半被中斷也不會把設定檔弄壞"""
    path = config_path()
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as f:
                    json.load(f)
                os.replace(path, path + ".bak")        # 好的舊檔留一份備份
            except Exception:
                pass
        os.replace(tmp, path)
    except Exception as e:
        print("無法存檔：", e)


# ---------------------------------------------------------------- 滑鼠按鍵有沒有按著
_GAKS = []


def mouse_down():
    """滑鼠按鍵現在真的有按著嗎？
    Windows 直接問系統（GetAsyncKeyState）。不用 Qt 的 mouseButtons()：按下去時那個視窗剛好關掉
    （例如放玩具、放食物時點一下，蓋在上面的視窗就收起來了），Qt 收不到放開，會一直以為按鍵還按著，
    摸摸、咬指標就全部失效。"""
    if sys.platform == "win32":
        try:
            if not _GAKS:
                import ctypes
                _GAKS.append(ctypes.windll.user32.GetAsyncKeyState)
            f = _GAKS[0]
            return any(f(vk) & 0x8000 for vk in (0x01, 0x02, 0x04))
        except Exception:
            pass
    return QGuiApplication.mouseButtons() != Qt.NoButton


# ---------------------------------------------------------------- 使用者閒置時間
_last_cursor = [None, time.monotonic()]


def user_idle_seconds():
    """Windows 用 GetLastInputInfo（鍵盤滑鼠都算）；其他系統只看滑鼠有沒有動。"""
    if sys.platform == "win32":
        try:
            import ctypes

            class LASTINPUTINFO(ctypes.Structure):
                _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

            lii = LASTINPUTINFO()
            lii.cbSize = ctypes.sizeof(lii)
            if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
                ms = (ctypes.windll.kernel32.GetTickCount() - lii.dwTime) & 0xFFFFFFFF
                return ms / 1000.0
        except Exception:
            pass
    pos = QCursor.pos()
    if pos != _last_cursor[0]:
        _last_cursor[0] = pos
        _last_cursor[1] = time.monotonic()
    return time.monotonic() - _last_cursor[1]


class KeyWatcher:
    """偵測鍵盤有沒有被按下（只看「有按鍵」這件事，不記錄按了什麼）"""
    KEYS = ([0x08, 0x0D, 0x20] + list(range(0x30, 0x3A)) + list(range(0x41, 0x5B))
            + [0xBA, 0xBB, 0xBC, 0xBD, 0xBE, 0xBF, 0xC0, 0xDB, 0xDC, 0xDD, 0xDE])

    def __init__(self):
        self.down = set()
        self.fn = None
        if sys.platform == "win32":
            try:
                import ctypes
                self.fn = ctypes.windll.user32.GetAsyncKeyState
                self.fn.restype = ctypes.c_short
            except Exception:
                self.fn = None

    def poll(self):
        """回傳這次新按下的鍵數（按著 Ctrl 的快捷鍵不算打字）"""
        if not self.fn:
            return 0
        now_down = {k for k in self.KEYS if self.fn(k) & 0x8000}
        new = len(now_down - self.down)
        self.down = now_down
        if self.fn(0x11) & 0x8000:                # Ctrl 按著：是快捷鍵（Ctrl+C、Ctrl+Shift+L…），貓咪不用跟著打字
            return 0
        return new

    HIDE_KEYS = (0x11, 0x10, 0x4C)                # Ctrl + Shift + L

    def hotkey(self):
        """Ctrl+Shift+L 剛按下去的那一下回傳 True（按著不放不會一直觸發）"""
        if not self.fn:
            return False
        down = all(self.fn(k) & 0x8000 for k in self.HIDE_KEYS)
        hit = down and not getattr(self, "_hot_down", False)
        self._hot_down = down
        return hit


def ui_font(px):
    f = QFont()
    f.setFamilies(["Microsoft JhengHei UI", "Microsoft JhengHei", "Noto Sans CJK TC", "PingFang TC"])
    f.setPixelSize(max(9, int(px)))
    f.setBold(True)
    return f


# ---------------------------------------------------------------- 一隻貓 = 一個透明視窗
def same_place(a, b):
    """兩個東西在同一個地方嗎（同一個螢幕；或都在錄影室裡——錄影室裡每一排地板的範圍不一樣，所以看房間）"""
    ra, rb = getattr(a, "room", None), getattr(b, "room", None)
    if ra is not None or rb is not None:
        return ra is rb
    return a.screen_geo() == b.screen_geo()


class CatWindow(QWidget):
    def __init__(self, app, look: CatLook, start_x=None):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.NoDropShadowWindowHint)
        self.app = app
        self.room = getattr(app, "_cur_room", None)     # 在哪裡：None＝桌面；錄影室＝在錄影室裡（見 studio.py）
        self.depth = 0.0                 # 錄影室裡站在地板的哪一排（從牆角往前幾像素）；depth_target：要走到哪一排
        self.depth_target = 0.0
        self.look = look
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setMouseTracking(True)

        self.state = "sit"
        self.state_start = time.monotonic()
        self.state_until = time.monotonic() + 2
        self.queue = []                  # 接下來要做的動作，例如醒來後 ["stretch"]
        self.sleep_reason = None
        self.facing_right = random.random() < 0.5
        self.target_x = None
        self.after_walk = None           # 走到定點後要做的事（例如跳上視窗）
        self.pending_chase = False
        self.surface = None              # None = 地面；否則是站著的視窗 hwnd
        self.surface_wl = 0.0
        self.ignore_plat = None
        self.jump = None
        self.climb = None
        self.phase = 0.0
        self.vx = self.vy = 0.0
        self.fx = self.fy = 0.0
        self.swing = 0.0
        self.emote = None
        self.mouth_until = 0
        self.happy_until = 0
        self.blink_at = time.monotonic() + 3
        self.particles = []
        self.next_particle = 0
        self.pet_dist = 0.0
        self.pet_last = None
        self.pet_window_start = 0
        self.stroke = None               # 正在摸的這一下：{"dir": +1/-1, "len": 走了多遠}
        self.pet_good = 0                # 順毛摸了幾下（摸夠了會站起來讓你摸）
        self.pet_bad = []                # 最近逆毛摸的時間（太多次會咬住指標）
        self.pet_no_until = 0.0          # 不爽的表情顯示到什麼時候
        self.pet_seen = 0.0              # 上一次有人在摸（摸的時候不會突然跳起來咬）
        self.pet_good_at = 0.0           # 上一次順毛摸完的時間
        self.pet_last_dir = (0, -9.0, 0.0)   # 上一下算數的方向、最後一次動手的時間（緊接著往反方向滑 = 手收回來，不算）
        self.pet_hover = None            # 指標從什麼時候開始停在貓咪身上
        self.pet_off = None              # 指標離開身上的時間（短暫離開不重新計時）
        self.pet_armed = False           # 停滿 3 秒了：開始算摸摸
        self.purr_n = 0                  # 睡覺時被碰到、呼嚕了幾次（3 次就翻肚子）
        self.purr_at = -99.0
        self.purr_in = False
        self.belly_sleep = None          # 翻肚子前在睡覺（睡的原因、睡到什麼時候），摸完繼續睡
        self.sleep_belly = False         # 摸完肚子：繼續仰躺著睡，直到做下一個動作
        self.swat_rear = -9.0            # 打滑鼠指標：上一次揮手的時間
        self.in_cannon = False           # 躲在大砲裡（等點火）：不畫出來
        self.plush_sleep = None          # 抱著娃娃睡：(娃娃, "lean" 頭靠在娃娃上 / "hug" 仰躺抱在肚子上)
        self.shot = None                 # 被大砲射出去：{"x", "y", "vx", "vy"}（身體中心，螢幕座標）
        self.edge = None                 # 撞到螢幕邊緣，抓著往下爬：{"x", "side", "y"}
        self.swat_next = 0.0
        self.press_pos = None
        self.grab_offset = QPoint()
        self.drag_hist = []
        self.chase_cooldown = 0
        self.last_cursor = QCursor.pos()
        self.cursor_speed = 0.0
        self.bite = None                 # 跳起來咬住滑鼠指標：{"phase": "leap"/"hang", ...}
        self.bite_cooldown = time.monotonic() + 20
        self._cur_in = False             # 滑鼠指標現在是不是在貓身上（剛經過的那一下才擲骰子）
        self.was_dragged = False
        self._inside = None              # 現在在哪個城堡裡（進出時重新排前後）
        self._bird_seen = None           # 看過的那隻小鳥（窗台觀景台）
        self.climb_dn = None             # 小貓熊頭朝下沿著視窗側邊爬下來
        self.press = {"L": -9.0, "R": -9.0}   # 左右爪最後一次敲鍵的時間
        self.keys = {"L": 12, "R": 17}
        self.next_side = "L"
        self.last_strike = 0.0
        self.remind_kind = None
        self.soc = None                  # 正在跟別的貓互動：{"kind", "partner", "role", ...}
        self.ox = 0.0                    # 只影響畫面位置的水平偏移（打鬧時往前撲）
        self.toy_act = None              # 正在玩玩具：{"toy", "act", "until", ...}
        self.costume = None              # 穿著造型衣：{"toy", "kind", "since", "until"}
        self.pending_toy = None          # 先從視窗跳下來，落地後再去玩的玩具
        self.pending_sleep = None        # 平台上堆了東西不能睡：先跳下來，落地後再睡
        self.sleep_retry = False         # 走去睡覺的地方逾時：再找一次（第二次還到不了才睡地板）
        self.hop_route = []              # 太高跳不上去時，一層一層跳上去的路線（平台的 hwnd）
        self.last_toy = (None, 0.0)      # 上一個玩過的玩具（避免一直玩同一個）
        self.awake_since = time.monotonic()   # 什麼時候醒來的（剛開程式也算剛醒）
        self.next_poop = time.monotonic() + random.uniform(5, 15) * 60   # 下一次便便的時間
        self.poop_done = False
        self.want_poop = False           # 正要去貓砂盆便便
        self.want_sleep = None           # 正要去貓窩睡覺：(原因, 放棄的時間)
        self.box_sink = 0.0              # 縮進紙箱裡的程度（0 = 頭露在外面，1 = 整隻縮進去、蓋子蓋上）
        self.box_want = "hide"           # 在紙箱裡想做什麼："hide" 躲著、"head" 探頭、"paw" 伸手打滑鼠
        self.box_paw = 0.0               # 手伸出來的程度 0~1
        self.paw_next_hit = 0.0
        self.hunger = 85.0               # 飽足度 0~100
        self.thirst = 80.0               # 水分 0~100（100 = 完全不渴）
        self.drink_boost_until = 0.0     # 剛吃完乾乾：這段時間特別想喝水
        self.next_thirst_say = time.monotonic() + random.uniform(20, 60)
        self.next_hunger_say = time.monotonic() + random.uniform(10, 40)
        self.emote_icon = None           # 對話框旁邊的小圖案（難過、生氣、餓扁）
        self.t0 = time.monotonic()
        self.last_tick = time.monotonic()

        self.apply_look(look)
        geo = self.screen_geo()
        x = start_x if start_x is not None else random.randint(geo.left() + 50, max(geo.left() + 60, geo.right() - 200))
        self.fx, self.fy = float(x), float(self.ground_y())
        self.place(self.fx, self.fy)

    # ---------------------------------------------------------------- 尺寸與位置
    @property
    def s(self):
        return 0.9 * max(0.4, min(3.0, self.look.size))

    # 視窗比畫布大一圈（上面、左右多留一點）：造型衣的帽子、抱著的娃娃、放大的貓咪才不會被切掉。
    # 位置（fx, fy）和畫圖的座標都還是畫布的左上角；視窗本身往左上多開 PAD。
    PAD_X, PAD_T = 30, 44

    def pad(self):
        return self.PAD_X * self.s, self.PAD_T * self.s

    def place(self, x, y):
        px, pt = self.pad()
        self.move(int(round(x - px)), int(round(y - pt)))

    def cx0(self):
        """畫布左上角在螢幕上的 x"""
        return self.x() + self.PAD_X * self.s

    def cy0(self):
        return self.y() + self.PAD_T * self.s

    def local(self, g):
        """螢幕座標 → 畫布座標（像素）"""
        q = self.mapFromGlobal(g)
        px, pt = self.pad()
        return QPointF(q.x() - px, q.y() - pt)

    def apply_look(self, look):
        self.look = look
        self.setFixedSize(int((CANVAS_W + 2 * self.PAD_X) * self.s), int((CANVAS_H + self.PAD_T) * self.s))
        if self.state not in ("drag", "bite", "fall", "jump"):
            self.fy = float(self.floor_y())
            self.place(self.fx, self.fy)
        self.update()

    def screen_geo(self):
        if self.room is not None:                       # 在錄影室裡：錄影室的舞台就是整個世界（地面＝自己那一排）
            return self.room.stage_geo(self.depth)
        center = QPoint(int(self.fx + MIRROR_X * self.s), int(self.fy + GROUND_Y * self.s) - 5)
        return screen_for(center).availableGeometry()    # 腳下的點不在任何螢幕裡：用最近的螢幕（不要跑回主螢幕）

    def ground_y(self):
        return self.screen_geo().bottom() + 1 - GROUND_Y * self.s

    def floor_y(self):
        """目前站的平面（地面或視窗上緣）對應的視窗 y"""
        plat = self.app.platform(self.surface) if self.surface else None
        if plat:
            return plat["y"] - GROUND_Y * self.s
        return self.ground_y()

    def center_x(self):
        return self.fx + MIRROR_X * self.s

    def x_bounds(self):
        plat = self.app.platform(self.surface) if self.surface else None
        m = MIRROR_X * self.s
        if plat:                                        # 平台：整塊（靠在一起的平台連在一起）都可以走
            return plat.get("gx1", plat["x1"]) - m + 14 * self.s, plat.get("gx2", plat["x2"]) - m - 14 * self.s
        geo = self.screen_geo()
        return geo.left() - 20 * self.s, geo.right() - CANVAS_W * self.s + 20 * self.s

    def plat_ok(self, plat):
        """這個視窗上緣站得下貓咪嗎？（上面要有空間、寬度夠）"""
        if plat.get("toy"):              # 玩具上的平台（貓跳台、紙箱、貓窩…）
            if plat["toy"].kind == "robot":   # 掃地機器人：只坐正中間那一點，多大的貓都坐得上去
                return True
            g = self.app.platform(plat["hwnd"]) or plat      # 靠在一起的平台：看整塊的寬度
            return g.get("gx2", plat["x2"]) - g.get("gx1", plat["x1"]) > 26 * self.s
        geo = self.screen_geo()
        scr = QGuiApplication.screenAt(QPoint(int((plat["x1"] + plat["x2"]) / 2), int(plat["y"]) + 2))
        top = scr.availableGeometry().top() if scr else geo.top()
        if self.room is not None:                       # 錄影室：上面要留空間的是舞台的上緣
            top = geo.top()
        return (plat["y"] - top > (GROUND_Y - 30) * self.s and plat["x2"] - plat["x1"] > 70 * self.s
                and plat["y"] < self.ground_y() + GROUND_Y * self.s - 30 * self.s)

    # ---------------------------------------------------------------- 狀態切換
    def say(self, text, secs=1.8, mouth=True, icon=None):
        now = time.monotonic()
        self.emote = (text, now + secs)
        self.emote_icon = icon
        if mouth:
            self.mouth_until = now + 0.6

    def set_state(self, st, secs=None):
        if self.plush_sleep and st != "sleep":              # 醒來（或被抱走）：放開娃娃
            self.release_plush_sleep()
        ta = getattr(self, "toy_act", None)
        if st != "toy" and ta and ta.get("act") == "plush" and ta["toy"].st.get("holder") is self:
            self.plush_drop(ta["toy"])                     # 叼著娃娃的時候被打斷：放下來
        if getattr(self, "state", None) == "bite" and st != "bite":   # 咬著的時候被別的事打斷（叫牠過來、提醒…）：鬆口
            self.bite = None
            if getattr(self.app, "biter", None) is self:
                self.app.biter = None
        if getattr(self, "state", None) in ("sleep", "belly") and st not in ("sleep", "belly"):
            self.awake_since = time.monotonic()            # 睡醒了：接下來 3 分鐘不睏
        if st == "sleep" and self.state != "belly":
            self.sleep_belly = False                       # 新睡一覺：姿勢重新決定（go_sleep 會擲骰子）
        if st == "sleep":
            self.roll_at = time.monotonic() + random.uniform(15, 40)   # 睡一陣子可能會自己翻成仰躺
        self.state = st
        self.state_start = time.monotonic()
        if secs is not None:
            self.state_until = self.state_start + secs
        if st != "sleep":
            self.sleep_reason = None
        if st not in ("sleep", "belly"):
            self.sleep_belly = False
        if st != "social":
            self.soc = None
            self.ox = 0.0
        if st != "toy":
            if self.toy_act and self.toy_act.get("act") == "cannon":
                self.toy_act["toy"].st["lit"] = False
            self.toy_act = None
            self.in_cannon = False
        if st not in ("walk", "run"):
            if st != "jump":
                self.after_walk = None

    def go_to(self, x, run=False, after=None):
        lo, hi = self.x_bounds()
        self.target_x = max(lo, min(hi, x - MIRROR_X * self.s))
        self.facing_right = self.target_x > self.fx
        self.set_state("run" if run else "walk", 6 if run else 30)
        self.after_walk = after
        if self.room is not None:                        # 錄影室：一邊走一邊往前後移，走到要去的那一排
            self.depth_target = self.app.depth_for(after, self)

    def surface_cluttered(self):
        """站的這個平台（貓跳台的一層、懸空平台）上面堆了別的東西嗎？（堆了東西就不能在上面睡）"""
        return bool(is_toy_hwnd(self.surface) and self.app.items_on(self.surface))

    def go_sleep(self, reason="nap"):
        if self.state in ("drag", "bite", "fall", "jump", "flip", "flip_prep", "climb", "climb_down", "shot", "edge_down"):
            return
        if self.surface_cluttered():                 # 平台上堆了東西：跳下來再睡
            self.pending_sleep = reason
            self.want_sleep = None
            self.hop_off(toward=self.center_x() + random.choice((-1, 1)) * 200)
            if random.random() < 0.5:
                self.say(random.choice(["這裡好擠…", "換個地方睡", "（擠不下）"]), 1.4)
            return
        nap = random.uniform(25, 70) * (0.5 if self.app.cfg.get("activity", 3) >= 3 else 1)
        self.set_state("sleep", nap if reason == "nap" else 10 ** 9)
        self.sleep_reason = reason
        nb = getattr(self, "next_belly", None)
        self.next_belly = None
        self.sleep_belly = (random.random() < self.BELLY_CHANCE if nb is None else nb) and self.can_sleep_belly()   # 40% 的機率仰躺著睡

    # 想睡覺時先去能睡的玩具（貓窩 > 紙箱 > 毯子 > 坐墊 > 陽光 > 貓跳台），都沒有才原地睡
    # 能睡覺的地方：(怎麼玩, 喜歡的程度)。魚魚娃娃另外算（try_plush_sleep，有機會去抱著睡）
    SLEEP_SPOTS = {"bed": ("nest", 6), "hammock": ("nest", 5), "perch": ("nest", 5), "blanket": ("knead", 4),
                   "shelf": ("perch", 4), "cushion": ("nest", 3), "sunbeam": ("bask", 2), "cat_tree": ("perch", 1),
                   "robot": ("robot", 1)}

    BELLY_CHANCE = 0.4               # 睡覺時仰躺著睡的機率（在哪裡睡都一樣）
    SLEEP_COOLDOWN = 180.0           # 剛睡醒幾秒內完全不睏（自己打盹、在貓窩／毯子／陽光上睡著、一起睡都不會發生）
    SLEEP_RAMP = 600.0               # 之後再過幾秒慢慢變到最睏
    COSTUME_COOL = 300.0             # 用右鍵脫掉造型衣後，幾秒內不會自己再去穿（叫牠去穿還是可以）
    AIR_STATES = ("drag", "bite", "fall", "jump", "flip", "flip_prep", "climb", "climb_down", "shot", "edge_down")

    def drowsy(self):
        """想睡的程度 0～1：剛睡醒 3 分鐘是 0，之後 10 分鐘慢慢變到 1。
        自己打盹、玩可以睡覺的玩具時睡著、跑去跟別隻一起睡，機率都乘上這個（離開電腦、你叫牠睡不受影響）"""
        awake = time.monotonic() - getattr(self, "awake_since", 0.0)
        return max(0.0, min(1.0, (awake - self.SLEEP_COOLDOWN) / self.SLEEP_RAMP))

    def sleepy(self, reason="nap"):
        self.next_belly = random.random() < self.BELLY_CHANCE   # 這一覺要不要仰躺著睡
        if self.state in ("drag", "bite", "fall", "jump", "flip", "flip_prep", "climb", "climb_down", "shot", "edge_down", "starve"):
            return
        tk = self.surface_toy()
        if tk is not None and tk.kind == "robot":           # 坐在掃地機器人上：就在上面睡
            self.toy_act = None
            self.robot_nap(reason)
            return
        if self.try_plush_sleep(reason):                    # 有娃娃：有機會去抱著娃娃睡
            return
        if not self.go_bed(reason):
            self.go_sleep(reason)

    def sleep_spot_ok(self, t):
        if t.family not in self.SLEEP_SPOTS or t.airborne or not same_place(t, self):
            return False
        if not self.app.toy_free(t, self):
            return False
        if self.SLEEP_SPOTS[t.family][0] in ("nest", "perch"):
            feet = self.fy + GROUND_Y * self.s
            if self.surface and not is_toy_hwnd(self.surface):
                feet = self.ground_y() + GROUND_Y * self.s           # 會先從視窗跳下來
            free = [p for p in t.platforms() if not p["hole"] and not self.toy_plat_taken(p["hwnd"])
                    and not self.app.items_on(p["hwnd"]) and self.plat_ok(p)]
            if not free:
                return False
            if any(feet - p["y"] < self.MAX_JUMP * 1.3 * self.s for p in free):
                return True
            # 太高跳不上去：懸空的平台、吊床、窗台、貓跳台上層可以借別的平台一層一層跳上去（跟平常玩的時候一樣）
            high = t.kind in ("shelf", "cat_tree") or t.floating or getattr(t, "rest", None)
            return bool(high and self.plan_route(t))
        return True

    def go_bed(self, reason="nap"):
        """走去最舒服的睡覺玩具，回傳 False 表示附近沒有能睡的地方"""
        here = self.surface_toy()
        if here is not None and here.family in self.SLEEP_SPOTS and not self.surface_cluttered():   # 已經在貓窩裡了：直接睡
            self.want_sleep = None
            self.go_sleep(reason)
            self.state_until = time.monotonic() + (self.state_until - time.monotonic()) * 1.6
            return True
        spots = [t for t in self.app.toys if self.sleep_spot_ok(t)]
        if not spots:
            return False
        best = max(spots, key=lambda t: (self.SLEEP_SPOTS[t.family][1], -abs(t.center_x() - self.center_x())))
        act = self.SLEEP_SPOTS[best.family][0]
        self.want_sleep = (reason, time.monotonic() + 60)          # 走過去、一層一層跳上去，最多給 60 秒
        was_asleep = self.state == "sleep"
        if not self.play_with(best, act, manual=True):
            self.want_sleep = None
            return False
        if not was_asleep:
            self.say(random.choice(["想睡覺了…", "哈啊～睏了", "去睡覺囉", "（揉眼睛）"]), 1.8)
        return True

    def sleep_now(self, longer=1.0):
        """到睡覺的地方了"""
        reason = self.want_sleep[0] if self.want_sleep else "nap"
        self.want_sleep = None
        if reason == "idle" and self.app.idle < self.app.cfg["sleep_after"]:
            reason = "nap"                     # 走過去的路上你回來了
        self.toy_act = None
        self.go_sleep(reason)
        self.state_until = time.monotonic() + (self.state_until - time.monotonic()) * longer
        if random.random() < 0.5:
            self.say(random.choice(["（呼嚕…）", "好舒服…", "晚安喵"]), 1.8, mouth=False)

    def wake(self, text="喵？", stretch=True):
        if self.state == "sleep":
            self.say(text)
            self.set_state("yawn", 1.7)
            self.queue = ["stretch"] if stretch else []

    def call_over(self):
        if self.state == "starve":
            self.say("動不了…", 1.8, icon="starving")
            return
        if self.state == "sleep":
            self.say("喵！")
        if self.surface:                 # 先從視窗上跳下來
            self.hop_off(toward=QCursor.pos().x())
            self.pending_chase = True
            return
        self.queue = []
        self.go_to(QCursor.pos().x(), run=True)

    def start_fall(self, vx=0.0, vy=0.0, ignore=None):
        self.hop_route = []
        self.ignore_plat = ignore   # 從這個視窗跳下來，不要又落回去
        self.surface = None
        self.vx, self.vy = vx, vy
        self.queue = []
        self.set_state("fall")

    def hop_off(self, toward=None):
        if self.is_rp() and self.try_climb_down(toward):     # 小貓熊從視窗上下來：頭朝下沿著側邊爬下來
            return
        if toward is None:
            d = 1 if self.facing_right else -1
        else:
            d = 1 if toward > self.center_x() else -1
        self.facing_right = d > 0
        self.start_fall(d * 240 * self.s, -380 * self.s, ignore=self.surface)

    def try_climb_down(self, toward=None):
        """小貓熊在視窗標題列上：走到比較近（或朝向 toward）的那一邊，再頭朝下沿著視窗側邊爬下來"""
        if not self.surface or is_toy_hwnd(self.surface) or self.state == "walk":
            return False
        plat = self.app.platform(self.surface)
        if not plat or "wr" not in plat:
            return False
        if self.ground_y() - self.fy < 120 * self.s:          # 不高：直接跳就好
            return False
        geo = self.screen_geo()
        sides = []
        if plat["wl"] - 60 * self.s > geo.left():
            sides.append(("left", plat["wl"]))
        if plat["wr"] + 60 * self.s < geo.right():
            sides.append(("right", plat["wr"]))
        if not sides:
            return False
        ref = toward if toward is not None else self.center_x()
        side, edge = min(sides, key=lambda se: abs(se[1] - ref))
        x = edge + (30 if side == "left" else -30) * self.s
        self.queue = []
        self.go_to(x, after=("climb_down", plat["hwnd"], side))
        return True

    def start_climb_down(self, hwnd, side):
        plat = self.app.platform(hwnd)
        if not plat or "wr" not in plat or self.surface != hwnd:
            self.hop_off_plain()
            return
        edge = plat["wl"] if side == "left" else plat["wr"]
        self.climb_dn = dict(hwnd=hwnd, side=side, y=plat["y"] + 20 * self.s, top=plat["y"])
        self.facing_right = side == "right"           # 頭朝下：肚子貼著視窗
        self.surface = None
        self.fx, self.fy = self.climb_pos(edge, side, self.climb_dn["y"])
        self.set_state("climb_down")
        if random.random() < 0.3:
            self.say(random.choice(["慢慢下去…", "（頭朝下）", "嘿咻"]), 1.6)

    def hop_off_plain(self, toward=None):
        d = (1 if toward > self.center_x() else -1) if toward is not None else (1 if self.facing_right else -1)
        self.facing_right = d > 0
        self.start_fall(d * 240 * self.s, -380 * self.s, ignore=self.surface)

    def start_jump(self, plat, land_cx):
        x1 = land_cx - MIRROR_X * self.s
        y1 = plat["y"] - GROUND_Y * self.s
        dx, dy = x1 - self.fx, y1 - self.fy
        self.facing_right = dx > 0 if abs(dx) > 2 else self.facing_right
        T = 0.45 + min(0.45, math.hypot(dx, dy) / 1400)
        H = 30 * self.s + abs(dy) * 0.55 if dy < 0 else 30 * self.s
        if plat.get("rim") is not None:  # 跳進紙箱、貓窩：要越過邊緣
            feet0 = self.fy + GROUND_Y * self.s
            H = max(H, (feet0 + plat["y"]) / 2 - plat["rim"] + 14 * self.s)
            T = max(T, 0.55)
        self.jump = dict(x0=self.fx, y0=self.fy, x1=x1, y1=y1, hwnd=plat["hwnd"], T=T,
                         H=H, t0=time.monotonic())
        self.surface = None
        self.set_state("jump")

    MAX_JUMP = 260        # 直接跳得上去的最大高度（像素，會乘上大小）

    def try_climb(self):
        """找一個附近的視窗上緣上去；不高就直接跳，太高就沿著視窗側邊爬上去。找不到回傳 False"""
        feet = self.fy + GROUND_Y * self.s
        geo = self.screen_geo()
        cands = []
        for p in self.app.win_platforms:
            if p["hwnd"] == self.surface or not self.plat_ok(p):
                continue
            if feet - p["y"] < 40 * self.s:
                continue
            if feet - p["y"] <= self.MAX_JUMP * self.s:
                cx = min(max(self.center_x(), p["x1"] + 50 * self.s), p["x2"] - 50 * self.s)
                if abs(cx - self.center_x()) < 900 * self.s:
                    cands.append(("jump", p, cx))
            elif not self.surface and "wr" in p:
                # 太高：要從視窗左邊或右邊爬，那一側外面要有地方站
                sides = []
                if p["wl"] - 60 * self.s > geo.left():
                    sides.append(("left", p["wl"] - 45 * self.s))
                if p["wr"] + 60 * self.s < geo.right():
                    sides.append(("right", p["wr"] + 45 * self.s))
                if sides:   # 走最近的那一側
                    side, ax = min(sides, key=lambda sa: abs(sa[1] - self.center_x()))
                    if abs(ax - self.center_x()) < 1200 * self.s:
                        cands.append(("climb", p, (side, ax)))
        if not cands:
            return False
        kind, p, info = random.choice(cands)
        if kind == "climb":
            side, ax = info
            if abs(ax - self.center_x()) > 8 * self.s:
                self.go_to(ax, after=("climb", p["hwnd"], side))
            else:
                self.start_cling(p["hwnd"], side)
            return True
        land = min(max(info + random.uniform(-60, 60) * self.s, p["x1"] + 40 * self.s), p["x2"] - 40 * self.s)
        # 先走到起跳點（水平距離 ≤ 130），再跳
        d = land - self.center_x()
        if abs(d) > 130 * self.s:
            take_off = land - math.copysign(110 * self.s, d)
            self.go_to(take_off, after=("jump", p["hwnd"], land))
        else:
            self.start_jump(p, land)
        return True

    def climb_pos(self, edge_x, side, center_y):
        """爬牆時，讓腳貼著 edge_x、身體中心在 center_y 的視窗位置"""
        contact, cy = climb_anchor(self.look)
        if side == "right":                    # 面向左（畫面翻轉）
            contact = 2 * MIRROR_X - contact
        return edge_x - contact * self.s, center_y - cy * self.s

    def start_cling(self, hwnd, side):
        """跳到視窗下緣的側邊抓住"""
        plat = self.app.platform(hwnd)
        if not plat or "wr" not in plat:
            return
        feet = self.fy + GROUND_Y * self.s
        cy = min(plat["wb"] - 22 * self.s, feet - 45 * self.s)
        cy = max(cy, plat["y"] + 50 * self.s)
        edge = plat["wl"] if side == "left" else plat["wr"]
        x1, y1 = self.climb_pos(edge, side, cy)
        self.facing_right = side == "left"
        dx, dy = x1 - self.fx, y1 - self.fy
        T = 0.4 + min(0.5, math.hypot(dx, dy) / 1400)
        self.jump = dict(x0=self.fx, y0=self.fy, x1=x1, y1=y1, hwnd=hwnd, T=T, mode="cling",
                         H=20 * self.s + (abs(dy) * 0.3 if dy < 0 else 0), t0=time.monotonic(),
                         side=side, cy=cy)
        self.surface = None
        self.set_state("jump")
        self.say(random.choice(["嘿咻！", "衝呀！", "喵！"]), 1.0)

    def finish_climb(self, plat):
        """爬到頂了，翻上標題列"""
        side = self.climb["side"]
        segs = [p for p in self.app.platforms if p["hwnd"] == plat["hwnd"]] or [plat]
        corner = plat["wl"] if side == "left" else plat["wr"]
        seg = min(segs, key=lambda p: min(abs(p["x1"] - corner), abs(p["x2"] - corner)))
        inward = 45 * self.s if side == "left" else -45 * self.s
        land = min(max(corner + inward, seg["x1"] + 30 * self.s), seg["x2"] - 30 * self.s)
        # 換回站姿的位置：身體在視窗邊緣外側、稍低於上緣
        out = -20 * self.s if side == "left" else 20 * self.s
        self.fx = corner + out - MIRROR_X * self.s
        self.fy = plat["y"] + 12 * self.s - GROUND_Y * self.s
        self.facing_right = side == "left"
        self.climb = None
        self.start_jump(seg, land)

    FLIP_LIFT = 30        # 空翻時把貓畫高一點，轉到倒立時才不會被切掉

    # ------------------------------------------------------------ 跳起來咬住滑鼠指標
    BITE_SHAKES = 5                  # 指標要左右晃幾次才甩得掉

    def bite_anchor(self, angry=False):
        """站起來咬東西時，嘴巴在畫布上的位置（angry：被逆毛摸到生氣，沒有仰頭）"""
        fu = 0.0 if angry else 1.0
        rig = build_rig(self.look, "standup", 0.0, amount=0.0, extra={"face_up": fu})
        hx, hy, r = rig.head
        from cat_render import FACE_UP_SHIFT
        return hx, hy + r * (0.55 - FACE_UP_SHIFT * fu)

    def bite_check(self, now, cur):
        """滑鼠指標剛好從貓咪身上經過：有機會跳起來咬住"""
        d = 1 if self.facing_right else -1
        cx = self.center_x()
        feet = self.fy + GROUND_Y * self.s
        inside = (abs(cur.x() - (cx + d * 6 * self.s)) < 34 * self.s
                  and feet - 64 * self.s < cur.y() < feet - 4 * self.s)
        entered = inside and not self._cur_in
        self._cur_in = inside
        if not entered or now < self.bite_cooldown or self.app.biter is not None:
            return
        if self.state not in ("sit", "walk", "groom", "yawn", "stretch") or self.underMouse() and self.press_pos:
            return
        if mouse_down() or not self.PET_MAX_SPEED * self.s < self.cursor_speed < 4000:
            return
        if now < self.happy_until or now - self.pet_seen < 4:   # 剛被摸摸、或正在摸：不咬
            return
        if random.random() > 0.14:
            self.bite_cooldown = now + 3
            return
        self.start_bite(now, cur)

    def start_bite(self, now, cur, angry=False):
        mx, my = self.bite_anchor(angry)
        self.app.biter = self
        self.queue = []
        self.after_walk = None
        self.toy_act = None
        self.surface = None
        self.bite = dict(phase="leap", t0=now, x0=self.fx, y0=self.fy, mx=mx, my=my, ang=0.0, av=0.0,
                         hist=[], shakes=0, dir=0, turn_x=cur.x(), last_shake=now, vx=0.0, angry=angry)
        self.facing_right = cur.x() > self.center_x()
        self.set_state("bite")
        self.app.restack()
        self.say(random.choice(["嘎嗚！", "叫你不要逆著摸！", "咬！"]) if angry else
                 random.choice(["喵！", "抓到了！", "（撲）", "咬！"]), 0.9)

    def bite_target(self, cur):
        b = self.bite
        # 嘴巴咬住指標箭頭的尖端（箭頭的身體往右下蓋在下巴、胸口上，眼睛不會被擋住）
        return cur.x() + 1 * self.s - b["mx"] * self.s, cur.y() + 1.5 * self.s - b["my"] * self.s

    def bite_tick(self, now, dt, cur):
        b = self.bite
        if b is None:
            self.start_fall()
            return
        tx, ty = self.bite_target(cur)
        if b["phase"] == "leap":                           # 跳上去（拋物線）
            u = min(1.0, (now - b["t0"]) / 0.32)
            e = 1 - (1 - u) ** 2
            self.fx = b["x0"] + (tx - b["x0"]) * e
            self.fy = b["y0"] + (ty - b["y0"]) * e - math.sin(math.pi * u) * 24 * self.s
            if u >= 1:
                b.update(phase="hang", hs=now)
                self.say(random.choice(["（咬住）", "嗚嗚嗚！", "不放！", "是我的！"]), 1.4, mouth=False)
            return
        self.fx, self.fy = tx, ty
        # 指標的速度、加速度 -> 鐘擺一樣晃
        b["hist"] = [h for h in b["hist"] if now - h[0] < 0.08] + [(now, cur.x())]
        vx = 0.0
        if len(b["hist"]) > 1:
            (t1, x1), (t2, x2) = b["hist"][0], b["hist"][-1]
            vx = (x2 - x1) / max(t2 - t1, 1e-3)
        ax = (vx - b["vx"]) / max(dt, 1e-3)
        b["vx"] = vx
        ax = max(-30000.0, min(30000.0, ax))
        b["av"] += (-28.0 * b["ang"] - 4.5 * b["av"] + ax * 0.32 / self.s) * dt
        b["ang"] = max(-55.0, min(55.0, b["ang"] + b["av"] * dt))
        # 數左右晃了幾次：往一個方向夠快、夠遠，再換方向，就算一次
        sgn = 1 if vx > 450 * self.s else (-1 if vx < -450 * self.s else 0)
        if sgn and sgn != b["dir"]:
            if b["dir"] != 0 and abs(cur.x() - b["turn_x"]) > 25 * self.s:
                b["shakes"] += 1
                b["last_shake"] = now
                n = b["shakes"]
                if n >= self.BITE_SHAKES:
                    self.end_bite(vx)
                    return
                self.say(["咬緊！", "不放！", "嗚嗚…", "快…快掉了…"][min(n - 1, 3)], 0.9, mouth=False)
                if random.random() < 0.5:
                    self.spawn("💦", QColor("#7fc4ff"))
            b["dir"] = sgn
            b["turn_x"] = cur.x()
        elif sgn == b["dir"] and sgn:
            pass
        if now - b["hs"] > 60:                             # 掛太久了，自己放開
            self.end_bite(0.0, bored=True)

    def end_bite(self, vx, bored=False):
        now = time.monotonic()
        self.bite = None
        self.app.biter = None
        self.bite_cooldown = now + random.uniform(40, 90)
        vx = max(-1200.0, min(1200.0, vx * 0.5))
        if abs(vx) > 50:
            self.facing_right = vx > 0
        self.start_fall(vx, -260 * self.s)
        self.app.restack()
        self.say("不好玩…" if bored else random.choice(["哇啊～！", "嗚哇～", "被甩掉了！", "喵嗚～！"]), 1.4)

    CHASE_BITE = 0.5                 # 追到滑鼠指標時咬住的機率

    def caught_cursor(self, now, cur, arrived):
        """追滑鼠指標追到了：有一半機率跳起來咬住（指標要在跳得到的高度）"""
        feet = self.fy + GROUND_Y * self.s
        near = (arrived and abs(cur.x() - self.center_x()) < 70 * self.s
                and feet - 260 * self.s < cur.y() < feet + 20 * self.s)
        if (not near or self.app.biter is not None or mouse_down()
                or random.random() >= self.CHASE_BITE):
            return False
        self.start_bite(now, cur)
        return True

    def is_rp(self):
        return bool(self.look.b().get("redpanda"))

    def start_standup(self, lines=None):
        """用後腳站起來、兩手高高舉起（小貓熊的招牌動作：讓自己看起來很大隻）"""
        if self.state in ("drag", "bite", "fall", "jump", "flip", "flip_prep", "type", "climb", "climb_down", "shot", "edge_down", "starve"):
            return
        self.queue = []
        self.after_walk = None
        self.set_state("standup", random.uniform(2.4, 3.6))
        if lines:
            pass
        elif self.is_rp():
            lines = ["你看我多大！", "呼！嘎！", "不要過來喔！", "投降？才不是！"]
        else:
            lines = ["喵！", "（站起來）", "看我！", "抱抱？"]
        if random.random() < 0.8:
            self.say(random.choice(lines), 1.8)

    def start_flip(self, kind=None):
        if self.state in ("drag", "bite", "fall", "jump", "flip", "flip_prep", "type", "climb", "climb_down", "shot", "edge_down"):
            return
        self.flip_kind = kind or random.choice(("front", "back"))
        self.queue = []
        self.set_state("flip_prep", 0.3)

    def launch_flip(self):
        g = 2200 * self.s
        self.flip_vy0 = -560 * self.s
        self.flip_T = 2 * -self.flip_vy0 / g
        self.flip_y0 = self.fy
        direction = 1 if self.facing_right else -1
        if self.flip_kind == "back":
            direction = -direction
        self.vx = direction * 70 * self.s / self.flip_T
        self.set_state("flip")
        if random.random() < 0.4:
            self.say("嘿！", 0.6, mouth=True)

    def flip_angle(self):
        u = min(1.0, (time.monotonic() - self.state_start) / self.flip_T)
        a = 360 * u * u * (3 - 2 * u)
        return a if self.flip_kind == "front" else -a

    def stage_amount(self, up, hold, down):
        """動作進度：慢慢變大 -> 停住 -> 慢慢變小，回傳 0~1"""
        e = time.monotonic() - self.state_start
        if e < up:
            k = e / up
        elif e < up + hold:
            k = 1.0
        else:
            k = max(0.0, 1 - (e - up - hold) / down)
        return k * k * (3 - 2 * k)

    # 活潑程度：(坐著休息幾秒, 特殊動作的倍率, 散步的倍率, 打盹的倍率)
    ACTIVITY = {
        1: ((5.0, 12.0), 0.6, 1.0, 2.0),   # 安靜
        2: ((3.0, 7.0), 1.0, 1.0, 1.0),    # 普通
        3: ((1.5, 4.0), 1.8, 0.8, 0.6),    # 活潑（預設）
        4: ((0.6, 2.0), 3.0, 0.6, 0.2),    # 超活潑
    }

    def activity(self):
        return self.ACTIVITY.get(self.app.cfg.get("activity", 3), self.ACTIVITY[3])

    def rest(self):
        lo, hi = self.activity()[0]
        return random.uniform(lo, hi)

    def perform(self, action):
        """直接做某個動作（右鍵選單「表演」用）"""
        if self.state == "starve":
            self.say("餓到動不了了…", 2.0, icon="starving")
            return
        if self.state in ("drag", "bite", "fall", "jump", "flip", "flip_prep", "climb", "climb_down", "shot", "edge_down"):
            return
        if self.state == "sleep" and action != "sleep":
            self.set_state("sit", 0.5)
        self.queue = []
        self.after_walk = None
        if action == "groom":
            self.set_state("groom", random.uniform(3, 5))
            self.say("（舔舔）", 1.6, mouth=False)
        elif action == "yawn":
            self.set_state("yawn", 1.7)
        elif action == "stretch":
            self.set_state("stretch", 2.8)
        elif action in ("front", "back"):
            self.set_state("sit", 0)
            self.start_flip(action)
        elif action == "climb":
            if not self.try_climb():
                self.say("附近沒有視窗可以爬耶", 2)
        elif action == "sleep":
            self.sleepy("nap")
        elif action == "talk":
            self.say(random.choice(["喵～", "喵", "嗯？", "肚子餓了…", "好無聊喔"]), 2.2)
        elif action == "standup":
            self.start_standup()
        elif action == "poop":
            if self.app.litters():
                if not self.go_litter():
                    self.say("貓砂盆有人在用啦", 1.8)
            elif self.surface:
                self.say("在這裡不行啦，要去地上", 2.0)
            elif len(self.app.poops) >= MAX_POOPS:
                self.say("太多便便了，先鏟一鏟啦！", 2.2)
            else:
                self.start_poop()
        elif action.startswith("social:"):
            self.perform_social(action.split(":", 1)[1])

    def choose_next(self, now):
        """坐著發呆時間到了，決定下一步（依活潑程度調整機率）"""
        if self.queue:
            nxt = self.queue.pop(0)
            if nxt == "stretch":
                self.set_state("stretch", 2.8)
                return
        if is_toy_hwnd(self.surface):     # 在貓跳台、紙箱、貓窩裡
            self.toy_choose(now)
            return
        if self.costume and not self.surface and now >= self.costume["until"]:   # 穿夠久了：脫下來
            self.take_off_costume()
            self.state_until = now + self.rest()
            return
        if self.want_poop and not self.toy_claim():
            self.want_poop = False
        if now > self.next_poop and self.app.cfg.get("poop", True):    # 該便便了
            self.next_poop = now + random.uniform(8, 20) * 60
            if self.app.litters():
                if self.go_litter():           # 有貓砂盆：去貓砂盆便便，不亂大
                    return
                self.next_poop = now + 30          # 貓砂盆現在有人在用，等一下再去
            elif not self.surface and len(self.app.poops) < MAX_POOPS:
                self.start_poop()
                return
        _, special, walk_k, nap_k = self.activity()
        wander = self.app.cfg["wander"]
        can_climb = wander and self.app.cfg.get("climb", True) and bool(self.app.win_platforms)
        social = self.app.social_options(self) if wander and self.app.cfg.get("social", True) else {}
        toys = self.app.toy_options(self) if wander and self.app.cfg.get("toy_play", True) else []
        stage = self.hunger_stage()
        special *= (1.0, 1.0, 0.7, 0.4, 0.2)[stage]      # 越餓越沒力氣玩
        tstage = self.thirst_stage()
        special *= (1.0, 1.0, 0.8, 0.5)[tstage]          # 渴的時候也比較懶得玩
        foods = self.app.food_options(self)
        drinks = self.app.drink_options(self)
        eat_w = 0
        if foods:
            eat_w = (8 if self.hunger < 85 else 0, 35, 90, 260, 400)[stage]
            if drinks and tstage >= 2 and stage < 4:      # 好渴的時候吃不下，先喝水
                eat_w *= 0.3
        drink_w = self.drink_wanted(now) if drinks else 0
        weights = {
            "eat": eat_w,
            "drink": drink_w,
            "toy": (24 if stage < 2 else 10) * special if toys else 0,
            "social": 20 * special if social else 0,
            "walk": 30 * walk_k if wander else 0,
            "climb": 12 * special if can_climb else 0,
            "groom": 10 * special,
            "yawn": 5 * special,
            "stretch": 6 * special,
            "flip": 7 * special if stage < 2 else 0,
            "standup": 2 * special if stage < 3 else 0,
            "nap": 5 * nap_k * self.drowsy(),
            "talk": 5,
            "turn": 6,
        }
        action = random.choices(list(weights), weights=list(weights.values()))[0]
        if action == "eat":
            food = random.choices([t for t, _ in foods], weights=[w for _, w in foods])[0]
            if not self.play_with(food, "feed"):
                self.state_until = now + self.rest()
        elif action == "drink":
            src = random.choices([t for t, _ in drinks], weights=[w for _, w in drinks])[0]
            if not self.play_with(src, "feed" if src.is_food else "drink"):
                self.state_until = now + self.rest()
            elif random.random() < 0.4:
                self.say(random.choice(["喝口水～", "口渴了", "（咕嚕咕嚕）"]), 1.4)
        elif action == "toy":
            toy = random.choices([t for t, _ in toys], weights=[w for _, w in toys])[0]
            if not self.play_with(toy):
                self.state_until = now + self.rest()
        elif action == "social":
            kind = random.choices(list(social), weights=[w for w, _ in social.values()])[0]
            if not self.start_social(kind, social[kind][1]):
                self.state_until = now + self.rest()
        elif action == "walk":
            lo, hi = self.x_bounds()
            span = random.uniform(120, 600) * self.s * random.choice((-1, 1))
            self.go_to(min(max(self.center_x() + span, lo + MIRROR_X * self.s), hi + MIRROR_X * self.s))
        elif action == "climb":
            if self.surface and random.random() < 0.55:
                self.hop_off()
                self.say(random.choice(["嘿咻", "喵！"]), 1.2)
            elif not self.try_climb():
                self.state_until = now + self.rest()
        elif action == "groom":
            self.set_state("groom", random.uniform(3, 6))
            if random.random() < 0.4:
                self.say("（舔舔）", 1.6, mouth=False)
        elif action == "yawn":
            self.set_state("yawn", 1.7)
        elif action == "stretch":
            self.set_state("stretch", 2.8)
        elif action == "flip":
            self.start_flip()
        elif action == "standup":
            self.start_standup()
        elif action == "nap":
            self.sleepy("nap")
        elif action == "talk":
            self.say(random.choice(["喵～", "喵", "嗯？", "肚子餓了…", "好無聊喔"]), 2.2)
            self.state_until = now + self.rest() + 1
        else:
            self.facing_right = not self.facing_right
            self.state_until = now + self.rest()

    # ---------------------------------------------------------------- 貓咪之間的互動
    SOCIAL_NAMES = {"sniff": "聞聞", "groom": "互相舔毛", "chase": "追逐", "fight": "打鬧",
                    "pounce": "偷襲", "cuddle": "一起睡"}

    def available(self):
        """閒著、可以被別的貓找去玩嗎？"""
        return (self.state in ("sit", "walk", "groom", "yawn", "stretch") and self.soc is None
                and not self.after_walk and not self.queue and self.isVisible())

    def social_gap(self, kind, o):
        """互動時兩隻貓的中心要隔多遠（像素）"""
        s1, s2 = self.s, o.s
        if kind == "sniff":       # 鼻子碰鼻子
            return face_reach(self.look, "sniff") * s1 + face_reach(o.look, "sniff") * s2 - 1.5 * (s1 + s2)
        if kind == "groom":       # 舔到對方的額頭
            return face_reach(self.look, "lick") * s1 + head_front(o.look) * s2
        if kind == "fight":
            return (face_reach(self.look, "stand") * s1 + face_reach(o.look, "stand") * s2) * 0.8
        if kind == "pounce":      # 先在遠一點的地方埋伏
            return self.social_gap("sniff", o) + 150 * s1
        return 58 * (s1 + s2) / 2  # cuddle：貼著睡

    def start_social(self, kind, o):
        """找 o 互動：走到旁邊再開始。回傳 False 表示沒辦法（例如被牆擋住）"""
        now = time.monotonic()
        if kind == "chase":
            self.pair_start("chase", self, o)
            return True
        gap = self.social_gap(kind, o)
        m = MIRROR_X * self.s
        lo, hi = self.x_bounds()
        side = 1 if self.center_x() >= o.center_x() else -1
        if kind == "cuddle":
            side = -1 if o.facing_right else 1          # 躺在牠背後
        tx = None
        for sd in (side, -side):
            x = o.center_x() + sd * gap
            if lo + m <= x <= hi + m:
                tx = x
                break
        if tx is None:
            return False
        self.queue = []
        if kind != "cuddle":
            # 先把對方留住，讓牠坐著等
            o.queue = []
            o.after_walk = None
            o.set_state("social")
            o.soc = dict(kind=kind, partner=self, role="b", phase="wait", t0=now, until=now + 40)
            if kind != "pounce":                          # 偷襲的時候對方不知道
                o.facing_right = tx > o.center_x()
        if abs(tx - self.center_x()) > 6 * self.s:
            far = abs(tx - self.center_x()) > 260 * self.s and kind != "pounce"   # 遠的話用跑的；偷襲要偷偷走
            self.go_to(tx, run=far, after=("social", kind, o))
            self.state_until = now + 25
            self.soc = dict(kind=kind, partner=o, role="a", phase="approach", t0=now)
        else:
            self.begin_social(kind, o)
        return True

    def begin_social(self, kind, o):
        """走到對方旁邊了，開始互動"""
        now = time.monotonic()
        if kind == "cuddle":
            if o.state == "sleep" and abs(o.center_x() - self.center_x()) < 120 * self.s:
                self.facing_right = o.facing_right
                self.set_state("sleep", max(8.0, o.state_until - now + random.uniform(-3, 3)))
                self.sleep_reason = "nap"
                self.say(random.choice(["一起睡～", "（擠一擠）", "晚安喵"]), 1.8, mouth=False)
                self.happy_until = now + 1.5
            return
        if not (o.state == "social" and o.soc and o.soc.get("partner") is self):
            return
        if abs(abs(o.center_x() - self.center_x()) - self.social_gap(kind, o)) > 40 * self.s:
            o.end_social()                                 # 沒走到（被擋住了），算了
            return
        self.pair_start(kind, self, o)

    @staticmethod
    def pair_start(kind, a, b, swaps=0, wait=0.6, swapped=False):
        """兩隻貓一起開始某個互動。a 是主動的那隻（舔毛的、追的、偷襲的）"""
        now = time.monotonic()
        dur = {"sniff": random.uniform(2.2, 3.2), "groom": random.uniform(4.0, 6.5),
               "fight": random.uniform(3.5, 5.5), "chase": random.uniform(6.0, 9.0), "pounce": 30}[kind]
        for c, role, other in ((a, "a", b), (b, "b", a)):
            c.queue = []
            c.after_walk = None
            c.set_state("social")
            c.soc = dict(kind=kind, partner=other, role=role, phase="go", t0=now, until=now + dur,
                         swaps=swaps, swapped=swapped)
        a.raise_()
        a.app.raise_fronts()
        if kind in ("sniff", "groom", "fight"):
            a.facing_right = b.center_x() > a.center_x()
            b.facing_right = not a.facing_right
        if kind == "sniff":
            a.say(random.choice(["嗅嗅…", "（聞聞）", "你是誰？"]), 1.1, mouth=False)
        elif kind == "groom":
            a.say("（舔舔）", 1.4, mouth=False)
            b.happy_until = now + dur
        elif kind == "fight":
            for c in (a, b):
                c.soc["next"] = now + random.uniform(0.0, 0.6)
            a.say(random.choice(["看招！", "喵嗚！", "來打一架！"]), 1.0)
        elif kind == "chase":
            a.soc["phase"] = "crouch"
            a.soc["go"] = now + wait
            b.soc["phase"] = "run"
            a.facing_right = b.center_x() > a.center_x()
            a.say(random.choice(["站住～！", "抓到你囉！", "別跑！"]), 1.4)
            b.say(random.choice(["逃啊～", "抓不到～", "喵哈哈～"]), 1.4)
        elif kind == "pounce":
            a.soc["leap_at"] = now + random.uniform(1.2, 2.0)
            a.facing_right = b.center_x() > a.center_x()
            b.soc["phase"] = "unaware"

    def end_social(self):
        self.soc = None
        self.ox = 0.0
        if self.state == "social":
            self.set_state("sit", self.rest())

    @staticmethod
    def end_pair(a, b):
        a.end_social()
        b.end_social()

    def social_tick(self, now, dt):
        s = self.soc
        o = s.get("partner") if s else None
        if o is None or o.soc is None or o.soc.get("partner") is not self:
            self.end_social()                              # 對方被抓走、睡著或去打字了
            return
        self.fy = self.floor_y()
        kind, role, phase = s["kind"], s["role"], s.get("phase")
        if phase == "wait":
            if now > s["until"]:
                self.end_social()
            return
        if kind in ("sniff", "groom"):
            self.facing_right = o.center_x() > self.center_x()
        if kind == "sniff":
            if role == "b" and not s.get("said") and now - s["t0"] > 1.2:
                s["said"] = True
                self.say(random.choice(["嗅嗅", "（聞聞）", "喵？"]), 1.2, mouth=False)
            if role == "a" and now > s["until"]:
                self.finish_sniff(o)
        elif kind == "groom":
            if role == "b":
                self.happy_until = max(self.happy_until, now + 0.6)
                if not s.get("said") and now - s["t0"] > 1.6:
                    s["said"] = True
                    self.say(random.choice(["呼嚕呼嚕♪", "好舒服～", "嗯～♪"]), 2.0, mouth=False)
            elif now > s["until"]:
                if not s.get("swapped") and random.random() < 0.4:
                    self.pair_start("groom", o, self, swapped=True)   # 換對方幫我舔
                else:
                    self.end_pair(self, o)
                    o.say(random.choice(["謝謝喵♪", "好乾淨～", "喵♪"]), 1.8)
        elif kind == "fight":
            self.fight_tick(now, o)
        elif kind == "chase":
            self.chase_tick(now, dt, o)
        elif kind == "pounce":
            self.pounce_tick(now, o)

    def finish_sniff(self, o):
        now = time.monotonic()
        r = random.random()
        self.end_pair(self, o)
        if r < 0.5:                                        # 是朋友
            self.say(random.choice(["是朋友！", "喵♪", "你好呀～"]), 1.8)
            o.say(random.choice(["喵～♪", "嗨～", "（蹭蹭）"]), 1.8)
            self.happy_until = o.happy_until = now + 2.2
        elif r < 0.72:                                     # 聞一聞就幫對方舔毛
            self.start_social("groom", o)
        elif r < 0.86:                                     # 被哈氣，嚇一跳往後跳
            o.say("哈～！", 1.2)
            d = 1 if self.center_x() > o.center_x() else -1
            self.facing_right = d < 0
            self.say(random.choice(["喵！？", "好兇…"]), 1.4)
            self.start_fall(d * 170 * self.s, -420 * self.s)
        else:                                              # 聞一聞就打起來
            self.start_social("fight", o)

    def fight_tick(self, now, o):
        s = self.soc
        self.facing_right = o.center_x() > self.center_x()
        if now > s["next"]:
            s["rear"] = now
            s["next"] = now + random.uniform(0.85, 1.5)
            if random.random() < 0.4:
                self.say(random.choice(["喵嗚！", "哈！", "看招！", "喵喵喵！", "嘿！"]), 0.7)
            self.spawn("✦", QColor("#f2b134"))
        e = now - s.get("rear", -9.0)
        amt = math.sin(math.pi * e / 0.8) if 0 <= e < 0.8 else 0.0
        s["amt"] = amt
        self.ox = (1 if self.facing_right else -1) * amt * 6 * self.s
        if s["role"] == "a" and now > s["until"]:
            r = random.random()
            if r < 0.3:                                    # 輸的那隻逃跑，贏的追上去
                self.pair_start("chase", self, o)
                o.say("逃啊～", 1.2)
            elif r < 0.65:
                winner, loser = (self, o) if random.random() < 0.5 else (o, self)
                self.end_pair(self, o)
                loser.say(random.choice(["認輸了啦～", "不玩了啦！", "喵嗚…"]), 1.8)
                winner.say(random.choice(["哼哼～ 我贏了！", "喵哈！", "勝利！"]), 1.8)
                winner.happy_until = now + 2.0
            else:
                self.end_pair(self, o)
                self.say("呼…呼…", 1.5, mouth=False)
                o.say("好好玩♪", 1.5)

    def chase_tick(self, now, dt, o):
        s = self.soc
        m = MIRROR_X * self.s
        lo, hi = self.x_bounds()
        if s["phase"] == "crouch":
            self.facing_right = o.center_x() > self.center_x()
            if now > s["go"]:
                s["phase"] = "run"
            return
        if s["role"] == "a":                               # 鬼：追著對方跑
            speed = 205 * self.s
            dx = o.center_x() - self.center_x()
            if abs(dx) < 32 * (self.s + o.s) / 2:
                self.caught(o)
                return
            if now > s["until"]:
                self.end_pair(self, o)
                self.say(random.choice(["跑不動了…", "呼…呼…"]), 1.8, mouth=False)
                o.say(random.choice(["耶～逃掉了！", "抓不到吧～"]), 1.8)
                return
        else:                                              # 被追：往遠離鬼的方向跑
            speed = 165 * self.s
            tx = s.get("tx")
            if tx is None or abs(tx - self.center_x()) < 8 * self.s:
                away = 1 if self.center_x() >= o.center_x() else -1
                tx = min(max(self.center_x() + away * random.uniform(250, 500) * self.s, lo + m), hi + m)
                if abs(tx - self.center_x()) < 60 * self.s:   # 被逼到牆邊：從旁邊鑽過去
                    tx = min(max(self.center_x() - away * random.uniform(300, 500) * self.s, lo + m), hi + m)
                s["tx"] = tx
            dx = tx - self.center_x()
        step = math.copysign(min(abs(dx), speed * min(dt, 0.05)), dx)
        self.fx = max(lo, min(hi, self.fx + step))
        if abs(dx) > 1:
            self.facing_right = dx > 0
        self.phase += abs(step) / (self.s * 12)

    def caught(self, o):
        now = time.monotonic()
        swaps = self.soc.get("swaps", 0)
        if swaps < 2 and random.random() < 0.6:           # 換人當鬼
            self.say(random.choice(["抓到了！換你當鬼～", "抓到了！換你！"]), 1.6)
            self.pair_start("chase", o, self, swaps=swaps + 1, wait=0.9)
        else:
            self.end_pair(self, o)
            self.say(random.choice(["抓到了！", "喵哈！抓到你了", "嘿嘿～"]), 1.8)
            o.say(random.choice(["被抓到了～", "喵嗚…", "好啦好啦"]), 1.8)
            self.happy_until = now + 2.0

    def pounce_tick(self, now, o):
        s = self.soc
        if s["role"] == "b":
            return                                         # 被偷襲的那隻還沒發現
        if s["phase"] == "go":                             # 埋伏：壓低身體、屁股扭扭
            self.facing_right = o.center_x() > self.center_x()
            if now > s["leap_at"]:
                d = 1 if self.facing_right else -1
                lo, hi = self.x_bounds()
                x1 = o.center_x() - d * self.social_gap("sniff", o) * 0.9 - MIRROR_X * self.s
                s.update(phase="leap", x0=self.fx, x1=max(lo, min(hi, x1)), lt=now, T=0.45)
                self.say("喵！", 0.6)
            return
        u = (now - s["lt"]) / s["T"]
        if u < 1:
            self.fx = s["x0"] + (s["x1"] - s["x0"]) * u
            self.fy = self.floor_y() - 4 * 45 * self.s * u * (1 - u)
            return
        self.fx = s["x1"]
        r = random.random()
        d = 1 if self.facing_right else -1
        if r < 0.45:                                       # 對方嚇一跳，原地跳起來
            self.end_pair(self, o)
            o.facing_right = d < 0
            o.say(random.choice(["喵！？", "嚇死我了！", "！！"]), 1.5)
            o.start_fall(d * 120 * o.s, -620 * o.s)
            self.say(random.choice(["嘿嘿～", "嚇到了吧", "喵哈！"]), 1.6)
            self.happy_until = now + 1.8
        elif r < 0.75:                                     # 直接打起來
            self.pair_start("fight", self, o)
        else:                                              # 對方生氣追過來
            self.pair_start("chase", o, self, wait=0.5)
            o.say(random.choice(["給我站住！", "你完蛋了！"]), 1.4)
            self.say("逃啊～", 1.2)

    def social_pose(self, t):
        """互動中要用哪個姿勢：回傳 (pose, amount, extra, 眼睛看的方向, 眼睛)"""
        s = self.soc
        kind, role, phase = s["kind"], s["role"], s.get("phase")
        forward = (0.95, 0.25)
        if phase == "wait":
            return "sit", 1.0, None, None, None
        if kind == "sniff":
            return "sniff", 1.0, None, (0.95, 0.4), None
        if kind == "groom":
            if role == "a":
                return "lick", 1.0, None, forward, None
            return "sit", 1.0, None, forward, "happy"
        if kind == "fight":
            if self.is_rp():                                    # 小貓熊打架：站起來舉手
                return "standup", max(0.4, s.get("amt", 0.0)), None, forward, "wide"
            return "box", s.get("amt", 0.0), {"swipe": math.sin(t * 18)}, forward, "wide"
        if kind == "chase":
            return ("crouch" if phase == "crouch" else "run"), 1.0, None, forward, None
        if kind == "pounce" and role == "a":
            return ("leap" if phase == "leap" else "crouch"), 1.0, None, forward, None
        if kind == "pounce" and self.is_rp():                   # 被偷襲的小貓熊：站起來嚇回去
            return "standup", 1.0, None, forward, "wide"
        return "sit", 1.0, None, None, None

    def perform_social(self, kind):
        """右鍵選單「找朋友玩」"""
        if len(self.app.cats) < 2:
            self.say("再新增一隻貓才能一起玩喔", 2.2)
            return
        if self.state != "sit":
            self.set_state("sit", 1)
        opts = self.app.social_options(self, manual=True)
        if kind == "cuddle" and "cuddle" not in opts and "sniff" in opts:
            o = opts["sniff"][1]                           # 先讓對方睡，再過去一起睡
            o.go_sleep("nap")
            o.state_until = max(o.state_until, time.monotonic() + 25)
            opts["cuddle"] = (1, o)
        if kind not in opts:
            self.say("在視窗上不能玩這個啦" if kind in ("chase", "pounce") and self.surface
                     else "大家都在忙耶", 2.0)
            return
        if not self.start_social(kind, opts[kind][1]):
            self.say("那邊過不去耶", 1.8)

    # ---------------------------------------------------------------- 玩玩具
    TOY_LAND = {
        "box": ["如果合適，我就坐進去", "剛剛好～♪", "（窩進紙箱）", "這是我的箱子！"],
        "bed": ["我的床～", "軟綿綿♪", "（轉三圈）"],
        "cushion": ["軟綿綿～", "這個位子是我的", "喵♪"],
        "hammock": ["晃呀晃～", "吊床好舒服♪", "（躺好）", "看風景～"],
        "cat_tree": ["登頂！", "這裡視野真好", "喵♪", "我最高！"],
        "castle": ["軟綿綿的！", "城堡是我的！", "喵♪"],
        "perch": ["看風景～", "這裡視野好好", "（趴好）", "外面有什麼呢？"],
        "skate": ["出發！", "坐好了～", "（準備）"],
        "swing": ["盪鞦韆！", "推我推我～", "（坐好）"],
    }

    def surface_toy(self):
        if is_toy_hwnd(self.surface):
            return self.app.toy_by_id(self.surface[1])
        return None

    def inside_toy(self):
        """在城堡這種「最底層的大玩具」裡面（站在它的平台上、正在往它的平台跳、正在溜滑梯）就回傳那個玩具"""
        t = self.surface_toy()
        if t is None and self.toy_act and self.toy_act["act"] == "slide" and self.toy_act.get("phase") != "out":
            t = self.toy_act["toy"]
        if t is None and self.state == "jump" and self.jump and is_toy_hwnd(self.jump.get("hwnd")):
            t = self.app.toy_by_id(self.jump["hwnd"][1])
        if t is not None and t.kind in DeskCatApp.BOTTOM_TOYS:
            return t
        return None

    # ---------------------------------------------------------------- 造型衣
    def put_on_costume(self, toy):
        """穿上造型衣：衣服從地上消失（穿在身上），至少穿 2 分鐘"""
        now = time.monotonic()
        toy.st["worn"] = self
        toy.hide()
        if getattr(toy, "front", None):
            toy.front.hide()
        self.costume = dict(toy=toy, kind=COSTUME_KIND.get(toy.model, "shark"), since=now,
                            until=now + WEAR_MIN + random.uniform(0, 60))
        self.update()

    def take_off_costume(self, say=True):
        """脫下造型衣：衣服攤回地上（貓咪腳邊），下一隻貓也可以穿"""
        c = self.costume
        self.costume = None
        if not c:
            return
        toy = c["toy"]
        toy.st.pop("worn", None)
        toy.depth = self.depth                           # 錄影室：衣服放在貓咪站的那一排
        if self.app.has_item(toy):
            self.app.drop_costume(toy, self.center_x(), self.screen_geo())
        if say:
            self.say(random.choice(["脫掉了～", "好熱喔", "換下來了", "（甩甩毛）"]), 1.6)
            self.happy_until = time.monotonic() + 1.5
        self.update()

    def manual_take_off(self):
        """右鍵「脫掉造型衣」：馬上脫下來（在高處、被拎著時衣服掉回地上），5 分鐘內不會自己再去穿"""
        if not self.costume:
            return
        quiet = self.state in ("sleep", "belly") or self.state in self.AIR_STATES
        self.take_off_costume(say=not quiet)
        self.costume_cool = time.monotonic() + self.COSTUME_COOL

    def toy_claim(self):
        """這隻貓現在佔用了哪個玩具（正在玩、正走過去、正跳上去或待在上面）"""
        if self.toy_act:
            return self.toy_act["toy"]
        if self.plush_sleep:
            return self.plush_sleep[0]
        a = self.after_walk
        if a and a[0] in ("toy", "plush_sleep", "tug"):
            return a[1] if a[0] != "tug" else a[2]
        if a and a[0] in ("jump", "jump_now") and is_toy_hwnd(a[1]):
            return self.app.toy_by_id(a[1][1])
        if self.state == "jump" and self.jump and is_toy_hwnd(self.jump.get("hwnd")):
            return self.app.toy_by_id(self.jump["hwnd"][1])
        if self.pending_toy:
            return self.pending_toy[0]
        return self.surface_toy()

    PLAT_ACTS = ("feed", "eat", "drink", "nibble", "bat", "swat", "scratch", "bubble", "watch", "knead", "bask")
    STAND_ACTS = ("swat", "scratch", "bubble")          # 要用後腳站起來的玩法：上面要有空間

    def item_plat(self, toy, act):
        """放在平台上的東西：貓咪可以跳上去玩的話，回傳那塊平台（app.platform 的，有整塊的範圍）；不行回傳 None"""
        if act not in self.PLAT_ACTS:
            return None
        pl = toy.rest_plat() if hasattr(toy, "rest_plat") else None
        pl = self.app.platform(pl["hwnd"]) if pl else None
        if pl is None or not self.plat_ok(pl):
            return None
        x1, x2 = pl.get("gx1", pl["x1"]), pl.get("gx2", pl["x2"])
        if x2 - x1 < 60 * self.s:                        # 太窄：貓站不下（靠在一起的平台看整塊）
            return None
        if act in self.STAND_ACTS:                       # 站起來的玩法：上面不能有別的平台擋著
            ax, bx = toy.center_x() - 40 * self.s, toy.center_x() + 40 * self.s
            for q in self.app.platforms:
                if q.get("toy") is None or q["hwnd"] in pl.get("group", (pl["hwnd"],)):
                    continue
                if q["x1"] < bx and q["x2"] > ax and pl["y"] - 105 * self.s < q["y"] < pl["y"] - 4:
                    return None
        if self.on_group(pl):
            return pl
        if self.toy_plat_taken(pl["hwnd"]):
            return None
        return pl

    def on_group(self, pl):
        """貓咪現在站在這塊平台（或跟它靠在一起的平台）上嗎"""
        return bool(self.surface) and self.surface in pl.get("group", (pl["hwnd"],))

    def jump_up_to(self, pl):
        """跳上某一塊平台（太高就借別的平台一層一層跳上去）。跳不上去回傳 False"""
        if self.surface and not is_toy_hwnd(self.surface):
            return False
        self.hop_route = []
        feet = self.fy + GROUND_Y * self.s
        here = self.app.platform(self.surface) if self.surface else None
        if (here is not None and self.can_hop(here, pl)) or (here is None and feet - pl["y"] < self.MAX_JUMP * 1.3 * self.s):
            self.jump_to_plat(pl)
            return True

        class _One:                                     # plan_route 用：只有這一塊平台的「玩具」
            def platforms(_self):
                return [pl]
        route = self.plan_route(_One())
        if not route:
            return False
        self.hop_route = [p["hwnd"] for p in route[1:]]
        self.jump_to_plat(route[0])
        return True

    def toy_plat_taken(self, hwnd):
        for c in self.app.cats:
            if c is self:
                continue
            a = c.after_walk
            if (c.surface == hwnd or (a and a[0] in ("jump", "jump_now") and a[1] == hwnd)
                    or (c.state == "jump" and c.jump and c.jump.get("hwnd") == hwnd)):
                return True
        return False

    def play_with(self, toy, act=None, manual=False):
        """去玩某個玩具。回傳 False 表示現在沒辦法"""
        if not self.app.has_item(toy):
            return False
        if getattr(toy, "room", None) is not self.room:          # 一隻在錄影室、一個在桌面：碰不到
            if manual:
                self.say("那個不在這裡啦" if self.room is None else "錄影室裡沒有那個耶", 1.6)
            return False
        if self.state in ("drag", "bite", "fall", "jump", "flip", "flip_prep", "climb", "climb_down", "shot", "edge_down"):
            return False
        if act == "line":                                             # 大砲排隊（跳下平台後接著去排）
            return self.go_line(toy)
        sp = toy.sp
        if not act and not toy.is_food and not sp.get("acts"):        # 氣球：不能玩，只能用大砲撞破
            if manual:
                self.say("這個要用大砲撞破啦！", 1.8)
            return False
        act = act or ("feed" if toy.is_food else random.choice(sp["acts"]))
        if act == "wear" and not manual and time.monotonic() < getattr(self, "costume_cool", 0.0):   # 剛被脫掉：一陣子內不會自己再去穿
            return False
        if act == "wear" and (self.costume or toy.st.get("worn") or toy.airborne):   # 已經穿著了／被別的貓穿走了
            if manual:
                self.say("已經穿著衣服了啦" if self.costume else "衣服被穿走了", 1.6)
            return False
        if toy.kind == "plush" and (toy.st.get("mode") or toy.airborne):     # 娃娃正被別的貓咬著、抱著
            if manual:
                self.say("娃娃被拿走了啦", 1.6)
            return False
        up_plat = None
        if getattr(toy, "rest", None) and act not in ("perch", "nest", "litter", "wheel", "bounce", "slide", "ride", "seat", "robot"):
            up_plat = self.item_plat(toy, act)            # 放在平台上的東西：跳上去玩（站得下、跳得上去、要站起來的上面沒擋到）
            if up_plat is None:
                if manual:
                    self.say(random.choice(["放太高了，搆不到～", "在上面耶…拿不到"]), 1.8)
                return False
        if act == "drink" or (act == "feed" and self.app.is_drink(toy)):
            if self.thirst >= (95 if manual else 88) and not (act == "feed" and self.hunger < 90):
                if manual:
                    self.say(random.choice(["現在不渴～", "剛剛喝過了", "肚子都是水了"]), 1.8)
                return False
        if act == "feed":
            if self.hunger >= 97:
                if manual:
                    self.say(random.choice(["好飽喔，等一下再吃～", "吃不下了…", "肚子圓滾滾了"]), 2.0)
                return False
            if not toy.available():
                if manual:
                    self.say("已經吃光光了", 1.8)
                return False
        if self.surface and not is_toy_hwnd(self.surface):          # 在視窗上：先跳下來
            if not manual:
                return False
            self.hop_off(toward=toy.center_x())
            self.pending_toy = (toy, act)
            return True
        if not same_place(toy, self):
            if manual:
                self.say("那個玩具在別的螢幕耶", 2.0)
            return False
        if not self.app.toy_free(toy, self):
            if manual:
                self.say("有別的貓在玩了啦", 2.0)
            return False
        if self.state == "sleep":
            self.say("喵？")
        self.queue = []
        self.after_walk = None
        self.set_state("sit", 0.5)
        if not toy.is_food:
            self.last_toy = (toy, time.monotonic())
        if up_plat is not None and not self.on_group(up_plat):   # 東西在平台上、貓不在那塊平台上：先跳上去，落地後再玩
            if not self.jump_up_to(up_plat):
                if manual:
                    self.say("太高了，跳不上去…", 1.8)
                return False
            self.pending_toy = (toy, act)
            return True
        if act in ("perch", "nest", "litter", "wheel", "bounce", "slide", "ride", "seat", "robot"):
            ok = self.toy_jump(toy, act)
            if not ok and manual:
                high = toy.floating or getattr(toy, "rest", None)
                self.say("太高了，跳不上去…" if high else "上面沒位子了", 1.8)
            return ok
        if self.surface and up_plat is None:                         # 在別的玩具上：先跳下來
            self.hop_off(toward=toy.center_x())
            self.pending_toy = (toy, act)
            return True
        if act == "tunnel" and toy.sc * 70 < 52 * self.s:
            if manual:
                self.say("隧道太小了，鑽不進去…", 2.0)
            return False
        tx = self.toy_spot(toy, act)
        lo, hi = self.x_bounds()
        m = MIRROR_X * self.s
        if not (lo + m - 30 * self.s <= tx <= hi + m + 30 * self.s):
            if manual:
                self.say("那邊過不去耶", 1.8)
            return False
        tx = max(lo + m, min(hi + m, tx))
        if manual:
            if act == "feed":
                self.say(random.choice(["開飯了！", "有吃的！", "喵喵喵！"]), 1.4)
            else:
                self.say(random.choice(["喵！", "好耶！", "我來了～"]), 1.2)
        if abs(tx - self.center_x()) > 6 * self.s or (self.room is not None and abs(toy.depth - self.depth) > 6):
            far = abs(tx - self.center_x()) > 300 * self.s and act != "bat"
            self.go_to(tx, run=far, after=("toy", toy, act, tx))
            self.state_until = time.monotonic() + 25
        else:
            self.begin_toy(toy, act, tx)
        return True

    RP_REACH = {"eat": 24, "nibble": 24, "drink": 26, "lick": 26}   # 小貓熊坐著伸手拿得到的距離（畫布單位）

    def toy_spot(self, toy, act):
        """玩這個玩具時，貓咪的中心要站在哪裡（螢幕 x）"""
        cx = self.center_x()
        if self.is_rp() and act in ("feed", "eat", "nibble", "drink"):
            if act == "feed":
                bx = toy.eat_x()
                k = "lick" if toy.sp["act"] == "lick" else "eat"
            else:
                bx = toy.gx({"nibble": 22, "drink": toy.sp.get("drink_u", 23)}.get(act, 23))
                k = act
            side = 1 if cx >= bx else -1
            if act == "feed" and toy.permanent:
                side = -1 if toy.flip else 1
            if act == "drink":
                others = [c.center_x() for c in self.app.cats if c is not self and c.toy_claim() is toy]
                if others:
                    side = -1 if others[0] > bx else 1
            return bx + side * self.RP_REACH[k] * self.s
        if act == "feed":
            bx = toy.eat_x()
            side = 1 if cx >= bx else -1
            if toy.permanent:                               # 餵食機：站在盤子前面，不要擋到機器
                side = -1 if toy.flip else 1
                return bx + side * (face_reach(self.look, "sniff") - 2) * self.s
            if toy.sp["act"] == "lick":
                return bx + side * (face_reach(self.look, "lick") - 3) * self.s
            return bx + side * (face_reach(self.look, "sniff") - 6) * self.s
        if act == "scratch":
            u, half, only = toy.sp.get("scratch", (26, 8, None))
            px = toy.gx(u)
            side = 1 if cx >= px else -1
            if only == "right":                         # 貓跳台只能從右邊抓（左邊是貓屋）
                side = -1 if toy.flip else 1
            return px + side * (half * toy.sc + 19 * self.s)
        if act == "bubble":                                  # 站在泡泡出口旁邊
            from toy_extra import BB_OUT
            bx = toy.gx(BB_OUT[0])
            side = 1 if cx >= bx else -1
            return bx + side * 30 * self.s
        if act == "watch":                                   # 坐在魚缸旁邊，鼻子靠近玻璃
            side = 1 if cx >= toy.center_x() else -1
            edge = toy.gx(104) if (side > 0) != toy.flip else toy.gx(8)
            return edge + side * 26 * self.s
        if act == "plush":                                   # 站在娃娃旁邊，嘴巴對著娃娃的一端
            side = 1 if cx >= toy.center_x() else -1
            return toy.center_x() + side * (40 * toy.sc + 22 * self.s)
        if act == "cannon":                                  # 站在大砲後面（砲尾那邊），準備跳進砲口
            back = 1 if toy.flip else -1
            return toy.gx(0) + back * 16 * self.s
        if act == "swat":
            fx = toy.gx(72)
            side = -1 if toy.flip else 1               # 站在羽毛外側（不要撞到桿子）
            return fx + side * 20 * self.s
        if act == "drink":
            bx = toy.gx(toy.sp.get("drink_u", 23))
            others = [c.center_x() for c in self.app.cats if c is not self and c.toy_claim() is toy]
            side = 1 if cx >= bx else -1
            if others:                                  # 已經有一隻在喝：到另一邊
                side = -1 if others[0] > bx else 1
            reach = face_reach(self.look, "sniff") - 6
            return bx + side * reach * self.s
        if act in ("eat", "nibble"):
            bx = toy.gx(22 if act == "nibble" else 23)
            side = 1 if cx >= bx else -1
            reach = face_reach(self.look, "sniff") - (10 if act == "nibble" else 6)
            return bx + side * reach * self.s
        if act in ("knead", "bask"):
            w = toy.sp["w"]
            others = [c.center_x() for c in self.app.cats if c is not self and c.toy_claim() is toy]
            u = random.uniform(0.35, 0.65) * w
            x = toy.gx(u)
            if others:                                  # 已經有一隻：躺另一邊
                x = toy.gx(0.25 * w) if others[0] > toy.center_x() else toy.gx(0.75 * w)
                if toy.flip:
                    x = 2 * toy.center_x() - x
            return x
        if act == "bat":
            bx = toy.gx(toy.sp["w"] / 2)
            side = 1 if cx >= bx else -1
            return bx + side * 62 * self.s
        if act == "tunnel":
            e1, e2 = toy.gx(14), toy.gx(146)
            if abs(e2 - cx) < abs(e1 - cx):
                e1, e2 = e2, e1
            out = 1 if e1 > e2 else -1
            return e1 + out * 40 * self.s
        return toy.center_x()

    CASTLE_PLAT = {"bounce": "bounce", "slide": "slidetop"}

    def toy_jump(self, toy, act=None):
        """跳上貓跳台的某一層 / 跳進紙箱、貓窩、坐墊 / 跳上懸空的小平台（太高就借別的平台一層一層跳上去）"""
        self.hop_route = []
        plats = [p for p in toy.platforms() if p["hwnd"] != self.surface and not self.toy_plat_taken(p["hwnd"])]
        if toy.kind == "castle" and act in self.CASTLE_PLAT:     # 充氣城堡：彈跳區 or 溜滑梯塔頂
            want = self.CASTLE_PLAT[act]
            plats = [p for p in plats if self.plat_kind(p) == want]
        if self.want_sleep:                               # 要去睡覺：不要選堆了東西的那層
            plats = [p for p in plats if not self.app.items_on(p["hwnd"])]
        feet = self.fy + GROUND_Y * self.s
        ok = [p for p in plats if feet - p["y"] < self.MAX_JUMP * 1.3 * self.s and self.plat_ok(p)]
        if not ok:
            high = toy.kind in ("shelf", "cat_tree") or toy.floating or getattr(toy, "rest", None)
            route = self.plan_route(toy) if high else None
            if not route:
                return False
            self.hop_route = [p["hwnd"] for p in route[1:]]
            ok = [route[0]]
        self.jump_to_plat(random.choice(ok))
        return True

    @staticmethod
    def plat_kind(plat):
        toy = plat.get("toy")
        if toy is None:
            return None
        return TOYS[toy.model]["plats"][plat["hwnd"][2]][3]

    @staticmethod
    def is_robot_plat(plat):
        t = plat.get("toy") if plat else None
        return t is not None and t.kind == "robot"

    def land_x(self, plat, x, pad=40):
        """跳上平台時落在哪裡（掃地機器人永遠是正中間；平台太窄也是正中間）"""
        mid = (plat["x1"] + plat["x2"]) / 2
        lo, hi = plat["x1"] + pad * self.s, plat["x2"] - pad * self.s
        if self.is_robot_plat(plat) or lo > hi:
            return mid
        return min(max(x, lo), hi)

    def jump_to_plat(self, plat):
        """走過去（需要的話）再跳上某個平台"""
        span = plat["x2"] - plat["x1"]
        pad = min(28 * self.s, span / 2 - 1)
        land = random.uniform(plat["x1"] + pad, plat["x2"] - pad)
        if self.is_robot_plat(plat):                    # 掃地機器人：瞄準正中間跳上去
            land = (plat["x1"] + plat["x2"]) / 2
        if self.surface:                                # 在同一個貓跳台上換一層 / 從平台跳到平台
            self.start_jump(plat, land)
            return
        d = land - self.center_x()
        if abs(d) > 130 * self.s:
            take_off = land - math.copysign(110 * self.s, d)
            self.go_to(take_off, after=("jump", plat["hwnd"], land))
        else:
            self.facing_right = d > 0 if abs(d) > 2 else self.facing_right
            self.set_state("sit", 0.35)
            self.after_walk = ("jump_now", plat["hwnd"], land)

    HOP_DX = 380          # 從一個平台跳到另一個平台，水平最遠幾像素（會乘上大小）

    def hop_plats(self, exclude=None):
        """所有可以拿來踩的平台（貓跳台的每一層、懸空平台、坐墊…，不含窩和洞）"""
        out = []
        geo = self.screen_geo()
        for t in self.app.toys:
            if t.airborne or t.dragging or t is exclude or not same_place(t, self):
                continue
            for p in t.platforms():
                if p["nest"] or p["hole"] or p["hwnd"] == self.surface or self.toy_plat_taken(p["hwnd"]):
                    continue
                if TOYS[t.model]["plats"][p["hwnd"][2]][3] != "perch" or not self.plat_ok(p):
                    continue
                out.append(p)
        return out

    def can_hop(self, a, b):
        """從平台 a 跳得到平台 b 嗎？（往上有高度限制，往下都可以；水平不能太遠）"""
        if a["y"] - b["y"] > self.MAX_JUMP * 1.2 * self.s:
            return False
        gap = max(0.0, b["x1"] - a["x2"], a["x1"] - b["x2"])
        return gap < self.HOP_DX * self.s

    def plan_route(self, toy):
        """跳不上去的時候，找一條借別的平台一層一層跳上去的路（最少跳幾次），回傳 [平台, ...]"""
        from collections import deque
        targets = [p for p in toy.platforms() if not p["hole"] and self.plat_ok(p)
                   and not self.toy_plat_taken(p["hwnd"])]
        if not targets:
            return None
        nodes = {p["hwnd"]: p for p in self.hop_plats() + targets}
        tgt = {p["hwnd"] for p in targets}
        feet = self.ground_y() + GROUND_Y * self.s if not self.surface else self.fy + GROUND_Y * self.s
        here = self.app.platform(self.surface) if self.surface else None
        start = []
        for h, p in nodes.items():                      # 第一跳：從地上（走過去就好）或現在站的平台
            if here is not None:
                if self.can_hop(here, p):
                    start.append(h)
            elif feet - p["y"] < self.MAX_JUMP * 1.2 * self.s:
                start.append(h)
        prev = {h: None for h in start}
        q = deque(start)
        while q:
            h = q.popleft()
            if h in tgt:
                path = []
                while h is not None:
                    path.append(nodes[h])
                    h = prev[h]
                return path[::-1]
            for h2, p2 in nodes.items():
                if h2 not in prev and self.can_hop(nodes[h], p2):
                    prev[h2] = h
                    q.append(h2)
        return None

    def hop_nearby(self):
        """在平台上：跳到附近另一個平台"""
        here = self.app.platform(self.surface) if self.surface else None
        if here is None:
            return False
        cands = [p for p in self.hop_plats() if self.can_hop(here, p)
                 and abs((p["x1"] + p["x2"]) / 2 - self.center_x()) < self.HOP_DX * self.s]
        if not cands:
            return False
        p = random.choice(cands)
        self.start_jump(p, (p["x1"] + p["x2"]) / 2)
        return True

    def litter_ok(self, t):
        return (t.kind == "litter" and same_place(t, self) and not t.airborne
                and self.app.toy_free(t, self))

    def go_litter(self):
        """去最近的貓砂盆便便"""
        boxes = [t for t in self.app.litters() if self.litter_ok(t)]
        if not boxes or self.state in ("drag", "bite", "fall", "jump", "flip", "flip_prep", "climb", "climb_down", "shot", "edge_down", "starve"):
            return False
        box = min(boxes, key=lambda t: abs(t.center_x() - self.center_x()))
        if self.surface_toy() is box:
            self.start_poop()
            return True
        self.want_poop = True
        if self.play_with(box, "litter", manual=True):
            self.say(random.choice(["想上廁所…", "（急急急）", "廁所廁所～"]), 1.6)
            return True
        self.want_poop = False
        return False

    ROBOT_MIN_STAY = 15              # 跳上掃地機器人後至少待幾秒
    ROBOT_SLEEP = 0.5                # 跳上去就直接睡著的機率
    ROBOT_MIN_NAP = 15               # 在掃地機器人上至少睡幾秒

    def robot_nap(self, reason="nap"):
        """在掃地機器人上睡覺（至少睡 15 秒）"""
        self.go_sleep(reason)
        if self.state == "sleep" and reason == "nap":
            self.state_until = max(self.state_until, time.monotonic() + self.ROBOT_MIN_NAP + random.uniform(0, 20))

    def snap_robot(self):
        """坐在掃地機器人上：永遠在正中間"""
        toy = self.surface_toy()
        if toy is None or toy.kind != "robot":
            return
        plat = self.app.platform(self.surface)
        if plat:
            self.fx = (plat["x1"] + plat["x2"]) / 2 - MIRROR_X * self.s

    def landed_on_toy(self, plat):
        toy = plat["toy"]
        self.app.restack()
        while self.hop_route:                           # 還在往上跳的路上：喘口氣，繼續跳下一層
            nxt = self.app.platform(self.hop_route.pop(0))
            if nxt is None or self.toy_plat_taken(nxt["hwnd"]) or not self.plat_ok(nxt):
                self.hop_route = []
                break
            land = (nxt["x1"] + nxt["x2"]) / 2
            self.facing_right = land > self.center_x() if abs(land - self.center_x()) > 2 else self.facing_right
            self.set_state("sit", random.uniform(0.35, 0.6))
            self.after_walk = ("jump_now", nxt["hwnd"], land)
            return
        if self.pending_toy and getattr(self.pending_toy[0], "rest", None):   # 跳上來玩放在平台上的東西
            item, act = self.pending_toy
            self.pending_toy = None
            if self.app.has_item(item):
                self.set_state("sit", 0.3)
                self.play_with(item, act, manual=True)
            return
        if toy.kind == "litter":
            if self.want_poop:
                self.want_poop = False
                self.start_poop()
            return
        if self.want_sleep and toy.family in self.SLEEP_SPOTS:
            if toy.kind in ("bed", "cushion", "hammock", "perch"):      # 先踩踩再睡
                self.start_toy_act(toy, "knead", random.uniform(2.0, 3.0))
            else:
                self.sleep_now(1.8 if toy.kind in ("box", "bed") else 1.2)
            return
        if toy.kind == "wheel":                         # 跳進跑步機：開跑！
            self.start_wheel(toy)
            return
        if toy.kind == "robot":                              # 坐上掃地機器人：兜風（一半的機率直接睡著）
            self.snap_robot()
            self.robot_board = time.monotonic()
            if random.random() < self.ROBOT_SLEEP * self.drowsy() and not self.want_sleep:
                self.robot_nap()
                self.say(random.choice(["（坐上去就睏了…）", "晃呀晃…好睏", "呼嚕…"]), 1.6, mouth=False)
                return
            if self.want_sleep:
                self.want_sleep = None
                self.robot_nap()
                return
            self.start_toy_act(toy, "robotride", random.uniform(self.ROBOT_MIN_STAY, 30))
            if random.random() < 0.7:
                self.say(random.choice(["出發～", "載我去兜風！", "（坐好）", "司機，走吧！"]), 1.6)
            return
        if toy.kind == "skate" and not self.want_sleep:      # 坐上滑板：準備出發
            self.start_ride(toy)
            return
        if toy.kind == "swing" and not self.want_sleep:      # 坐上鞦韆：開始盪
            self.start_swing(toy)
            return
        if toy.kind == "castle":                        # 充氣城堡：彈跳區就開始彈、塔頂就準備溜下去
            if self.want_sleep:
                self.want_sleep = False
                self.hop_off()
                return
            if self.plat_kind(plat) == "slidetop":
                self.start_slide(toy)
            else:
                self.start_bounce(toy)
            return
        lines = self.TOY_LAND.get(toy.family)
        if toy.kind != "box" and plat.get("hole"):
            lines = ["（鑽進去）", "我的秘密基地♪", "躲好了～"]
        if lines and random.random() < 0.6:
            self.say(random.choice(lines), 1.8)
        if toy.kind == "hammock":
            toy.hit(1 if self.facing_right else -1, 0.6)    # 跳上去晃一下
        if toy.kind in ("bed", "cushion", "hammock", "perch") and random.random() < 0.6:
            self.start_toy_act(toy, "knead", random.uniform(2.5, 4))

    def toy_choose(self, now):
        """待在貓跳台、紙箱、貓窩、坐墊上時，決定下一步"""
        toy = self.surface_toy()
        if toy is None:
            self.hop_off()
            return
        if toy.kind == "litter":                # 貓砂盆不是睡覺的地方，上完就出來
            self.hop_off(toward=self.center_x() + random.choice((-1, 1)) * 200)
            return
        if toy.kind != "box" and self.den() is not None:     # 躲在貓跳台的貓屋裡
            self.den_choose(toy, now)
            return
        if toy.kind == "castle":
            self.castle_choose(toy, now)
            return
        if toy.kind in ("skate", "swing"):
            self.ride_choose(toy, now)
            return
        if toy.kind == "robot":                              # 在掃地機器人上醒來／坐著：再兜一下風或下車
            left = getattr(self, "robot_board", 0.0) + self.ROBOT_MIN_STAY - now
            if left > 0 or random.random() < 0.45:
                self.start_toy_act(toy, "robotride", max(left, random.uniform(8, 16)))
            else:
                self.hop_off(toward=self.center_x() + random.choice((-1, 1)) * 200)
                if random.random() < 0.5:
                    self.say(random.choice(["到站了～", "下車！", "喵！"]), 1.2)
            return
        if toy.kind == "wheel":                              # 在跑步機裡休息：再跑一次、理毛、或跳出來
            wander = self.app.cfg["wander"]
            w = {"run": 30, "groom": 6, "rest": 10, "leave": 16 if wander else 0}
            a = random.choices(list(w), weights=list(w.values()))[0]
            if a == "run":
                self.start_wheel(toy)
            elif a == "groom":
                self.set_state("groom", random.uniform(2.5, 4.5))
            elif a == "rest":
                self.state_until = now + random.uniform(2, 5)
            else:
                self.hop_off(toward=self.center_x() + random.choice((-1, 1)) * 200)
                if random.random() < 0.4:
                    self.say(random.choice(["跑夠了～", "呼～", "喵！"]), 1.2)
            return
        nest = toy.kind in ("box", "bed", "hammock", "perch")
        wander = self.app.cfg["wander"]
        weights = {
            "nap": (0 if toy.kind == "box" else (30 if nest else (16 if toy.kind == "cushion" else 9))) * self.drowsy(),
            "groom": 0 if toy.kind == "box" else 10,
            "knead": 9 if toy.kind in ("bed", "cushion", "hammock", "perch") else 0,
            "peek": 26 if toy.kind == "box" else 0,
            "hide": 16 if toy.kind == "box" else 0,
            "level": 14 if toy.family == "cat_tree" and wander else 0,
            "hop": (14 if toy.kind == "shelf" else (6 if toy.floating else 4)) if wander else 0,
            "leave": (9 if nest else 14) if wander else 0,
            "turn": 8,
            "talk": 4,
        }
        if self.surface_cluttered():                  # 平台上堆了東西：不在這裡睡
            weights["nap"] = 0
            weights["knead"] = 0
        action = random.choices(list(weights), weights=list(weights.values()))[0]
        if action == "nap":
            self.go_sleep("nap")
            self.state_until = now + (self.state_until - now) * (1.8 if nest else 1.2)
            if random.random() < 0.4:
                self.say(random.choice(["（呼嚕…）", "好舒服…", "晚安喵"]), 1.8, mouth=False)
        elif action == "groom":
            self.set_state("groom", random.uniform(3, 6))
        elif action == "knead":
            self.start_toy_act(toy, "knead", random.uniform(2.5, 4.5))
        elif action == "peek":
            self.start_toy_act(toy, "peek", random.uniform(2.5, 4.5))
            if random.random() < 0.45:
                self.say(random.choice(["（探頭）", "喵？", "有人嗎～", "（偷看）"]), 1.6)
        elif action == "level":
            if not self.toy_jump(toy):
                self.hop_off()
        elif action == "hop":                      # 跳到附近別的平台
            if not self.hop_nearby():
                self.state_until = now + self.rest()
        elif action == "hide":                    # 繼續躲著，過一陣子再說
            self.state_until = now + random.uniform(2.5, 6.0)
        elif action == "leave" and toy.kind == "box":   # 先開蓋探頭，再跳出來
            self.start_toy_act(toy, "peek", random.uniform(0.9, 1.3))
            self.toy_act["then"] = "leave"
        elif action == "leave":
            self.hop_off(toward=self.center_x() + random.choice((-1, 1)) * 200)
            if random.random() < 0.4:
                self.say(random.choice(["嘿咻", "喵！", "玩夠了～"]), 1.2)
        elif action == "talk":
            self.say(random.choice(["喵～", "這裡好舒服", "嗯？", "不想下去了"]), 2.2)
            self.state_until = now + self.rest() + 1
        else:
            self.facing_right = not self.facing_right
            self.state_until = now + self.rest()
            if toy.kind == "box":
                toy.hit(1, 0.3)                       # 在箱子裡翻身：沙沙

    # ------------------------------------------------------------ 充氣城堡：彈跳、溜滑梯
    def castle_choose(self, toy, now):
        """待在充氣城堡上：再彈一次、去溜滑梯、溜下去、或離開"""
        wander = self.app.cfg["wander"]
        top = self.plat_kind(self.app.platform(self.surface) or {}) == "slidetop"
        if top:                                              # 在塔頂：幾乎都會溜下去
            w = {"slide": 30, "look": 6, "leave": 3 if wander else 0}
        else:
            w = {"bounce": 30, "slide": 14, "groom": 3, "rest": 6, "leave": 10 if wander else 0}
        a = random.choices(list(w), weights=list(w.values()))[0]
        if a == "bounce":
            self.start_bounce(toy)
        elif a == "slide":
            if top:
                self.start_slide(toy)
            elif not self.toy_jump(toy, "slide"):
                self.start_bounce(toy)
        elif a == "look":
            self.facing_right = not self.facing_right
            self.state_until = now + self.rest()
            if random.random() < 0.4:
                self.say(random.choice(["好高喔～", "要溜了喔！", "（往下看）"]), 1.4)
        elif a == "groom":
            self.set_state("groom", random.uniform(2.5, 4))
        elif a == "rest":
            self.state_until = now + random.uniform(1.5, 3.5)
        else:
            self.hop_off(toward=self.center_x() + random.choice((-1, 1)) * 200)
            if random.random() < 0.4:
                self.say(random.choice(["玩夠了～", "呼…好好玩", "喵！"]), 1.2)

    def start_bounce(self, toy):
        """在彈跳墊上彈彈彈"""
        self.start_toy_act(toy, "bounce", random.uniform(4, 7.5))
        a = self.toy_act
        a.update(per=random.uniform(0.95, 1.1), h=random.uniform(55, 75), n=-1, tx=self.center_x(), g=0.0)
        if random.random() < 0.6:
            self.say(random.choice(["彈彈彈～", "我飛起來了！", "嘿！嘿！", "軟綿綿♪"]), 1.4)

    def bounce_tick(self, now, dt, a, toy):
        e = now - a["t0"]
        per = a["per"]
        n, f = int(e / per), (e / per) % 1.0
        squat = 0.14
        if n != a["n"]:                                       # 每落地一次：換個地方、偶爾轉身
            a["n"] = n
            plat = self.app.platform(self.surface)
            if plat:
                pad = 30 * self.s
                a["tx"] = random.uniform(plat["x1"] + pad, max(plat["x1"] + pad, plat["x2"] - pad))
                if random.random() < 0.3:
                    self.facing_right = not self.facing_right
            a["h"] = random.uniform(55, 80)
            if random.random() < 0.25:
                self.spawn(random.choice(["♪", "✦"]), QColor("#ff8fb1"))
        if f < squat:                                         # 蹲下去（墊子凹下去）
            g, height = 0.0, 0.0
            toy.st["dip"] = math.sin(f / squat * math.pi)
        else:
            g = (f - squat) / (1 - squat)
            height = 4 * a["h"] * g * (1 - g)
            toy.st["dip"] = 0.0
            self.fx += (a["tx"] - self.center_x()) * min(1.0, dt * 2.2)
        toy.st["dip_u"] = (toy.sp["w"] - (self.center_x() - toy.fx) / toy.sc) if toy.flip \
            else (self.center_x() - toy.fx) / toy.sc
        a["g"] = g
        self.fy -= height * self.s
        if now > a["until"] and f < squat * 0.5:
            toy.st["dip"] = 0.0
            self.toy_act = None
            self.set_state("sit", random.uniform(1.5, 3))
            self.happy_until = now + 1.5
            if random.random() < 0.5:
                self.say(random.choice(["呼…好好玩！", "再彈一下～", "頭暈暈～"]), 1.6)

    def start_slide(self, toy):
        """站在溜滑梯塔頂：走到滑道口、準備一下，然後咻～地溜下去"""
        now = time.monotonic()
        self.start_toy_act(toy, "slide", 30)
        self.facing_right = not toy.flip
        self.toy_act.update(phase="ready", go=now + random.uniform(0.7, 1.4))
        if random.random() < 0.6:
            self.say(random.choice(["要溜囉！", "預備～", "（深呼吸）", "衝啊！"]), 1.2)

    def slide_tick(self, now, dt, a, toy):
        from toy_styles import castle_slide_pt, CS_SLIDE
        ph = a["phase"]
        if ph == "ready":                                     # 在塔頂走到滑道口
            self.fy = self.floor_y()
            target = toy.gx(CS_SLIDE[0][0] - 8) - MIRROR_X * self.s
            self.fx += (target - self.fx) * min(1.0, dt * 4)
            self.phase += dt * 6
            if now > a["go"]:
                a.update(phase="slide", ts=now)
                self.surface = None                           # 離開平台，沿著滑道溜下去
                self.app.restack()
            return
        if ph == "slide":
            e = now - a["ts"]
            u = min(1.0, (e / 1.25) ** 1.5)                   # 越溜越快
            x, y, ang = castle_slide_pt(u)
            self.fx = toy.gx(x) - MIRROR_X * self.s
            self.fy = toy.gy(y + 1.5) - GROUND_Y * self.s
            a["ang"] = ang * 0.6
            if u >= 1.0:
                a.update(phase="out", ts=now, vx=(1 if self.facing_right else -1) * 260 * self.s)
            return
        # 溜到底：往前滑一小段，落到地上
        e = now - a["ts"]
        a["ang"] = max(0.0, a.get("ang", 0.0) - dt * 120)
        floor = self.floor_y()
        self.fy += (floor - self.fy) * min(1.0, dt * 12)
        self.fx += a["vx"] * dt * max(0.0, 1 - e / 0.45)
        lo, hi = self.x_bounds()
        self.fx = max(lo, min(hi, self.fx))
        if e > 0.45:
            self.fy = floor
            self.toy_act = None
            self.set_state("sit", random.uniform(1.0, 2.0))
            self.happy_until = now + 2.0
            self.say(random.choice(["咻～！", "好好玩！", "再一次！", "喵哈哈～"]), 1.6)
            if random.random() < 0.55:                       # 再玩一次
                QTimer.singleShot(int(random.uniform(1.2, 2.2) * 1000),
                                  lambda: self.state == "sit" and not self.surface and self.play_with(toy, "slide"))

    # ------------------------------------------------------------ 滑板／小車車、鞦韆
    def ride_choose(self, toy, now):
        """坐在滑板或鞦韆上：再玩一次、休息一下、或下來"""
        if toy.kind == "swing" and toy.st.get("amp", 0.0) > 5:      # 還在盪：等它停一點再說
            self.state_until = now + 0.6
            return
        if toy.kind == "skate" and abs(toy.vx) > 15:
            self.state_until = now + 0.5
            return
        wander = self.app.cfg["wander"]
        w = {"again": 26, "rest": 8, "groom": 3, "leave": 12 if wander else 0}
        a = random.choices(list(w), weights=list(w.values()))[0]
        if a == "again":
            self.start_ride(toy) if toy.kind == "skate" else self.start_swing(toy)
        elif a == "rest":
            self.state_until = now + random.uniform(1.5, 3.5)
        elif a == "groom":
            self.set_state("groom", random.uniform(2.5, 4))
        else:
            self.hop_off(toward=self.center_x() + random.choice((-1, 1)) * 200)
            if random.random() < 0.4:
                self.say(random.choice(["玩夠了～", "好好玩！", "喵！"]), 1.2)

    def start_ride(self, toy):
        """坐在滑板上：準備一下，用後腳蹬出去，滑一段，再蹬…"""
        now = time.monotonic()
        self.start_toy_act(toy, "ride", 40)
        self.toy_act.update(phase="ready", go=now + random.uniform(0.6, 1.2), left=random.randint(2, 4))
        if random.random() < 0.5:
            self.say(random.choice(["出發囉！", "噗噗～", "衝呀！"]), 1.2)

    def ride_tick(self, now, dt, a, toy):
        ph = a["phase"]
        if ph == "ready" and now > a["go"]:                     # 蹬一下
            geo = self.screen_geo()
            room_r = geo.right() - toy.center_x()
            room_l = toy.center_x() - geo.left()
            d = 1 if (room_r > room_l if random.random() < 0.7 else random.random() < 0.5) else -1
            self.facing_right = d > 0
            toy.vx = d * random.uniform(260, 360) * toy.sc
            a.update(phase="kick", ks=now)
            if random.random() < 0.3:
                self.spawn("💨", QColor("#9aa0a8"))
        elif ph == "kick" and now - a["ks"] > 0.35:
            a["phase"] = "glide"
        elif ph == "glide":
            if toy.vx:
                self.facing_right = toy.vx > 0 if not toy.flip else toy.vx > 0
            if abs(toy.vx) < 15:
                a["left"] -= 1
                if a["left"] <= 0:
                    self.toy_act = None
                    self.set_state("sit", random.uniform(1.5, 3))
                    self.happy_until = now + 1.5
                    self.say(random.choice(["好好玩！", "再一次～", "咻～", "（滿足）"]), 1.6)
                else:
                    a.update(phase="ready", go=now + random.uniform(0.5, 1.2))

    def start_swing(self, toy):
        """坐上鞦韆，開始盪"""
        self.start_toy_act(toy, "swing", random.uniform(8, 14))
        toy.st["drive"] = random.uniform(22, 30)
        plat = self.app.platform(self.surface)
        if plat:                                                # 坐到座位正中間
            self.fx = (plat["x1"] + plat["x2"]) / 2 - MIRROR_X * self.s
        if random.random() < 0.5:
            self.say(random.choice(["盪高高～", "咻～咻～", "好好玩！"]), 1.4)

    def swing_tick(self, now, dt, a, toy):
        if now > a["until"]:                                    # 不再出力，慢慢停下來
            toy.st["drive"] = 0.0
            self.toy_act = None
            self.set_state("sit", random.uniform(2, 4))
            self.happy_until = now + 1.2

    def swing_tilt(self):
        """坐在鞦韆上時，貓咪跟著座位傾斜幾度（給 rig.rotate 用）"""
        toy = self.surface_toy()
        if toy is None or toy.kind != "swing":
            return None
        vis = -toy.st.get("swing", 0.0) * (-1 if toy.flip else 1)
        return vis if self.facing_right else -vis

    # ------------------------------------------------------------ 魚魚娃娃：抱著睡、叼著跑、拖著走、搶娃娃
    PLUSH_SLEEP = 0.35               # 想睡覺時去抱娃娃睡的機率
    _MOUTH = {}

    def mouth_pt(self, pose):
        """嘴巴在螢幕上的位置（正面的臉：嘴巴在頭的正下方一點）"""
        key = (self.look.breed, pose)
        if key not in CatWindow._MOUTH:
            hx, hy, r = build_rig(self.look, pose, 0.0).head
            CatWindow._MOUTH[key] = (hx, hy + r * 0.62)
        mx, my = CatWindow._MOUTH[key]
        if not self.facing_right:
            mx = 2 * MIRROR_X - mx
        return self.fx + self.ox + mx * self.s, self.fy + my * self.s

    def plush_pose(self, a):
        ph = a.get("phase")
        if ph == "grab":
            return "sniff"
        if ph == "tug":
            return "crouch"
        if ph == "wait":
            return "sit"
        return "run" if a.get("mode") == "carry" else "walk"

    def free_plushes(self):
        geo = self.screen_geo()
        return [t for t in self.app.toys if t.kind == "plush" and not t.st.get("mode") and not t.airborne
                and not t.rest and not t.dragging and same_place(t, self) and self.app.toy_free(t, self)]

    def try_plush_sleep(self, reason):
        if self.surface or self.costume or random.random() >= self.PLUSH_SLEEP:
            return False
        cands = [t for t in self.free_plushes() if abs(t.center_x() - self.center_x()) < 1400 * self.s]
        if not cands:
            return False
        toy = min(cands, key=lambda t: abs(t.center_x() - self.center_x()))
        mode = "lean" if random.random() < 0.6 else "hug"
        right = self.center_x() < toy.center_x()                 # 從哪一邊過去，頭就朝娃娃那邊
        x = self.plush_sleep_x(toy, mode, right)
        lo, hi = self.x_bounds()
        if not (lo - 2 <= x - MIRROR_X * self.s <= hi + 2):
            return False
        self.queue = []
        self.want_sleep = (reason, time.monotonic() + 30)
        if abs(x - self.center_x()) < 4 * self.s:
            self.begin_plush_sleep(toy, mode, reason, right)
        else:
            self.go_to(x, run=abs(x - self.center_x()) > 500 * self.s, after=("plush_sleep", toy, mode, reason, right))
            if random.random() < 0.6:
                self.say(random.choice(["想抱著魚魚睡…", "（抱枕呢？）", "睏了～找娃娃"]), 1.6)
        return True

    _SLEEP_HEAD = {}

    def plush_sleep_x(self, toy, mode, right):
        """抱著睡的時候，貓咪的中心要在哪裡（螢幕 x）"""
        d = 1 if right else -1
        if mode == "hug":                                    # 仰躺：肚子在娃娃上面
            return toy.center_x() + d * 8 * self.s
        key = self.look.breed
        if key not in CatWindow._SLEEP_HEAD:
            CatWindow._SLEEP_HEAD[key] = self.sleep_head_dx()
        return toy.center_x() - d * (CatWindow._SLEEP_HEAD[key] - 4) * self.s     # 頭在娃娃的中間

    def sleep_head_dx(self):
        """睡覺時頭的中心在畫布上離中線多遠（畫布單位）。參考圖畫的品種：照真正畫出來的頭量（不是向量骨架的頭）"""
        rig = build_rig(self.look, "sleep", 0.0)
        if not self.look.b().get("sprite"):
            return rig.head[0] - MIRROR_X
        import breed_sprite as BS
        img = QImage(4, 4, QImage.Format_ARGB32)
        q = QPainter(img)
        try:
            BS.LAST_HEAD = None
            BS.SLEEP_PART = "body"                     # 量抱娃娃睡時的頭（縮成一團睡整張圖的品種，抱娃娃時用零件睡法）
            paint_cat(q, self.look, rig, 1.0, False)
            head = BS.LAST_HEAD
        finally:
            BS.SLEEP_PART = None
            q.end()
        return (head[0].x() if head else rig.head[0]) - MIRROR_X

    def begin_plush_sleep(self, toy, mode, reason, right):
        if (not self.app.has_item(toy) or toy.st.get("mode") or toy.airborne or self.surface
                or not self.app.toy_free(toy, self)):
            self.want_sleep = None
            self.go_sleep(reason)
            return
        self.facing_right = right
        x = self.plush_sleep_x(toy, mode, right)
        lo, hi = self.x_bounds()
        self.fx = max(lo, min(hi, x - MIRROR_X * self.s))
        self.want_sleep = None
        self.go_sleep(reason)
        if self.state != "sleep":
            return
        self.sleep_belly = False
        self.plush_sleep = (toy, mode)
        toy.st.update(mode="sleep", holder=self)
        toy.update()
        if random.random() < 0.6:
            self.say(random.choice(["（抱緊）", "魚魚晚安…", "（呼嚕…）"]), 1.6, mouth=False)

    def release_plush_sleep(self):
        toy = self.plush_sleep[0]
        self.plush_sleep = None
        if toy.st.get("holder") is self:
            toy.st.update(mode=None, holder=None)
            toy.update()

    def paint_lean_sprite(self, p, rig, toy):
        """參考圖畫的品種（布偶貓、緬因貓…）頭靠在娃娃中間睡：參考圖的頭不在向量骨架的頭那裡，
        所以分兩次畫：頭以外 → 被壓扁的娃娃（凹陷對準真正的頭）→ 只畫頭，抬到娃娃背上"""
        import toy_plush
        import breed_sprite as BS
        s = self.s
        try:
            BS.SLEEP_PART, BS.LAST_HEAD = "body", None
            paint_cat(p, self.look, rig, s, not self.facing_right)
            head = BS.LAST_HEAD
            if head is None:                                  # 沒畫到參考圖的睡姿（不應該發生）：整隻照畫
                BS.SLEEP_PART = None
                paint_cat(p, self.look, rig, s, not self.facing_right)
                return
            dc, dr = head
            inv, _ = p.transform().inverted()
            lc = inv.map(dc)
            lr = dr / max(1e-6, math.hypot(p.transform().m11(), p.transform().m12()))
            dent_x = (self.cx0() + lc.x() - toy.x()) / toy.sc
            img, SS = toy_plush.dented(toy.model, toy.color, toy.sc, toy.flip, dent_x)
            p.save()
            p.translate(toy.x() - self.cx0(), toy.y() - self.cy0())
            p.scale(1 / SS, 1 / SS)
            p.drawImage(0, 0, img)
            p.restore()
            top = toy.y() + (toy_plush.PY + toy.sp["grips"]["back"] + toy_plush.DENT_DEPTH) * toy.sc
            chin = BS.LAST_CHIN
            if chin is not None:                              # 下巴靠在娃娃背上（凹陷的底），每個品種的頭身比例不同也一樣
                lchin = inv.map(chin)
                dy = (top + 1.5 * toy.sc) - (self.cy0() + lchin.y())
            else:
                dy = (top - lr * 0.55) - (self.cy0() + lc.y())     # 頭的下半部靠在娃娃背上
            p.save()
            p.translate(0, dy)
            BS.SLEEP_PART = "head"
            paint_cat(p, self.look, rig, s, not self.facing_right)
            p.restore()
            if chin is not None:                              # 下巴以下（喉嚨、胸毛）不要露出來：娃娃凹陷底以下再蓋一次娃娃
                p.save()
                p.setClipRect(QRectF(-10, top - self.cy0() + 1.5 * toy.sc, self.width() + 20, self.height() + 20))
                p.translate(toy.x() - self.cx0(), toy.y() - self.cy0())
                p.scale(1 / SS, 1 / SS)
                p.drawImage(0, 0, img)
                p.restore()
        finally:
            BS.SLEEP_PART = None

    def paint_lean(self, p, rig, toy):
        """頭靠在娃娃中間睡：身體 → 被壓扁的娃娃 → 抬到娃娃背上的頭"""
        from PySide6.QtGui import QPolygonF
        import toy_plush
        if self.look.b().get("sprite"):
            self.paint_lean_sprite(p, rig, toy)
            return
        s = self.s
        flip = not self.facing_right and not rig.no_flip
        X = (lambda x: 2 * MIRROR_X - x) if flip else (lambda x: x)
        hx, hy, r = rig.head
        hp = QPainterPath()
        hp.addEllipse(QPointF(X(hx) * s, hy * s), r * 1.12 * s, r * 1.08 * s)
        for e in rig.ears:
            ex = sum(x for x, _ in e) / 3
            ey = sum(y for _, y in e) / 3
            ep = QPainterPath()
            ep.addPolygon(QPolygonF([QPointF(X(ex + (x - ex) * 1.5) * s, (ey + (y - ey) * 1.5) * s) for x, y in e]))
            ep.closeSubpath()
            hp = hp.united(ep)
        full = QPainterPath()
        full.addRect(QRectF(-10, -10, self.width() + 20, self.height() + 20))
        p.save()
        p.setClipPath(full.subtracted(hp))
        paint_cat(p, self.look, rig, s, not self.facing_right)
        p.restore()
        head_sx = self.cx0() + X(hx) * s
        dent_x = (head_sx - toy.x()) / toy.sc
        img, SS = toy_plush.dented(toy.model, toy.color, toy.sc, toy.flip, dent_x)
        p.save()
        p.translate(toy.x() - self.cx0(), toy.y() - self.cy0())
        p.scale(1 / SS, 1 / SS)
        p.drawImage(0, 0, img)
        p.restore()
        top = toy.y() + (toy_plush.PY + toy.sp["grips"]["back"] + toy_plush.DENT_DEPTH) * toy.sc
        dy = (top - r * 0.5 * s) - (self.cy0() + hy * s)
        p.save()
        p.translate(0, dy)
        p.setClipPath(hp)
        paint_cat(p, self.look, rig, s, not self.facing_right)
        p.restore()

    def paint_hug(self, p, toy):
        """仰躺把娃娃抱在肚子上（兩隻前腳搭在娃娃上）"""
        import toy_plush
        s = self.s
        flip = not self.facing_right
        X = (lambda x: 2 * MIRROR_X - x) if flip else (lambda x: x)
        p.save()
        p.translate(X(56) * s, 95 * s)
        p.rotate(3 if flip else -3)
        k = 0.56 * s
        p.scale(-k if flip else k, k)
        p.translate(-50, -30)
        toy_plush.paint_local(p, toy.model, toy.color, time.monotonic() - toy.t0)
        p.restore()
        fur = QColor(self.look.main_color)
        line = fur.darker(260)
        p.setPen(QPen(line, 1.2 * s))
        p.setBrush(fur.lighter(106))
        for ax, ay in ((66, 91.5), (74, 92.5)):
            p.drawEllipse(QPointF(X(ax) * s, ay * s), 3.6 * s, 2.8 * s)

    def plush_hold(self, toy, a, now):
        """把娃娃放在嘴巴的位置（叼著：咬背上、整隻垂下來；拖著：咬尾巴、頭拖在地上）"""
        g = toy.sp["grips"]
        sc = toy.sc
        mx, my = self.mouth_pt(self.plush_pose(a))
        d = 1 if self.facing_right else -1
        mode = toy.st.get("mode")
        if mode == "carry":
            px, py = g["top"]
            k = 0.55 * self.s / sc
            sway = math.sin(now * 9) * 5 if a.get("phase") == "move" else 0.0
            h = dict(ax=60, ay=8, px=px, py=py, k=k, sx=d, rot=d * 8 + sway)
        else:                                                 # 拖著：往前（面向的那邊）躺在地上
            px, py = g["tail"]
            k = 0.62 * self.s / sc
            L = (96 - px) * k
            drop = (self.ground_y() + GROUND_Y * self.s - my) / sc - 4 * k
            ang = math.degrees(math.asin(max(0.0, min(0.95, drop / max(1.0, L)))))
            h = dict(ax=6 if d > 0 else TW_PLUSH - 6, ay=12, px=px, py=py, k=k, sx=d, rot=d * ang)
        toy.flip = False
        toy.st["hold"] = h
        toy.fx = mx - h["ax"] * sc
        toy.fy = my - h["ay"] * sc

    def plush_drop(self, toy):
        """放下娃娃：躺回地上"""
        h = toy.st.get("hold") or {}
        mode = toy.st.get("mode")
        toy.st.update(mode=None, holder=None, hold=None)
        if not self.app.has_item(toy) or toy.dragging:
            return
        d = 1 if self.facing_right else -1
        mx, _ = self.mouth_pt("walk")
        if mode == "drag":
            cx = mx + d * 46 * toy.sc * h.get("k", 0.6)
            toy.flip = d < 0                                  # 頭朝拖過來的那個方向
        else:
            cx = mx + d * 8 * self.s
            toy.flip = random.random() < 0.5
        geo = toy.screen_geo()
        w = toy.width()
        toy.fx = max(geo.left() - w * 0.2, min(geo.right() - w * 0.8, cx - w / 2))
        toy.fy = toy.ground_y()
        toy.airborne = False
        toy.vy = 0.0
        toy._place()
        toy.update()
        if toy.front:
            toy.front.update()
        self.app.save_soon()

    def plush_target(self, a, away_from=None):
        """叼著跑 / 拖著走要去哪裡"""
        lo, hi = self.x_bounds()
        m = MIRROR_X * self.s
        cx = self.center_x()
        if a["mode"] == "drag":                              # 倒退著走：往背後的方向
            d = -1 if self.facing_right else 1
            dist = random.uniform(120, 300) * self.s
        else:
            if away_from is not None:
                d = 1 if cx >= away_from else -1
            else:
                d = random.choice((-1, 1))
            dist = random.uniform(220, 520) * self.s
        tx = max(lo + m, min(hi + m, cx + d * dist))
        if abs(tx - cx) < 60 * self.s:                       # 前面是牆：換個方向
            d = -d
            tx = max(lo + m, min(hi + m, cx + d * dist))
        a["tx"] = tx

    def plush_tick(self, now, dt, a, toy):
        ph = a["phase"]
        if toy.dragging or (ph != "grab" and toy.st.get("holder") is not self and ph != "tug"):
            if toy.st.get("holder") is self:
                toy.st.update(mode=None, holder=None, hold=None)
            self.ox = 0.0
            self.end_toy("…娃娃被拿走了" if toy.dragging else None)
            return
        self.fy = self.floor_y()
        if ph == "grab":                                     # 低頭咬住
            if now > a["go"]:
                toy.st.update(mode=a["mode"], holder=self)
                a["phase"] = "move"
                if a["mode"] == "carry" and random.random() < 0.5:
                    self.facing_right = not self.facing_right
                self.plush_target(a)
                if not self.invite_tug(now, a, toy):
                    self.say(random.choice(["我的娃娃！", "（叼起來）", "嘿咻～"] if a["mode"] == "carry"
                                           else ["嘿咻…嘿咻…", "（拖～）", "好重喔"]), 1.4, mouth=False)
                self.plush_hold(toy, a, now)
            return
        if ph == "wait":                                     # 等另一隻貓跑過來搶
            o = a.get("partner")
            if o is not None:
                self.facing_right = o.center_x() > self.center_x()
            if now > a["wait_until"] or o is None or not (o.after_walk and o.after_walk[0] == "tug"):
                a["phase"] = "move"
                a["mode"] = "carry"
                toy.st["mode"] = "carry"
                self.plush_target(a, away_from=o.center_x() if o is not None else None)
            self.plush_hold(toy, a, now)
            return
        if ph == "tug":
            self.tug_tick(now, dt, a, toy)
            return
        # move：叼著跑（往前）或拖著走（倒退，面向娃娃）
        carry = a["mode"] == "carry"
        speed = (150 if carry else 42) * self.s
        lo, hi = self.x_bounds()
        dx = a["tx"] - self.center_x()
        if abs(dx) < max(4, speed * dt) or now > a["until"]:
            self.plush_hold(toy, a, now)
            self.plush_drop(toy)
            self.end_toy(random.choice(["放這裡～", "（放下）", "我的寶貝♪"]), happy=True)
            return
        step = math.copysign(speed * dt, dx)
        nx = max(lo, min(hi, self.fx + step))
        if abs(nx - self.fx) < 0.01:                         # 撞到牆
            a["until"] = now
        self.fx = nx
        if carry:
            self.facing_right = dx > 0
            self.phase += abs(step) / (self.s * 12)
        else:                                                # 倒退著走：腳往反方向動
            self.facing_right = dx < 0
            self.phase -= abs(step) / (self.s * 9)
        self.plush_hold(toy, a, now)

    TUG_CHANCE = 0.45                # 咬起娃娃時，旁邊的貓跑過來搶的機率

    def invite_tug(self, now, a, toy):
        if not self.app.cfg.get("social", True) or self.surface:
            return False
        cands = [o for o in self.app.cats if o is not self and o.available() and not o.surface
                 and same_place(o, self) and abs(o.center_x() - self.center_x()) < 600 * self.s]
        if not cands or random.random() >= self.TUG_CHANCE:
            return False
        o = min(cands, key=lambda o: abs(o.center_x() - self.center_x()))
        side = 1 if o.center_x() >= self.center_x() else -1
        gap = 70 * toy.sc + 22 * (self.s + o.s)
        lo, hi = o.x_bounds()
        tx = self.center_x() + side * gap
        if not (lo + MIRROR_X * o.s <= tx <= hi + MIRROR_X * o.s):
            return False
        a.update(phase="wait", wait_until=now + 7, partner=o, mode="carry")
        toy.st["mode"] = "carry"
        self.facing_right = side > 0
        o.queue = []
        o.go_to(tx, run=True, after=("tug", self, toy))
        o.say(random.choice(["那是我的！", "我也要玩！", "給我！"]), 1.4)
        return True

    def begin_tug(self, o, toy):
        """跑到了：咬住娃娃的另一端，開始搶"""
        now = time.monotonic()
        oa = o.toy_act
        if not (oa and oa.get("act") == "plush" and oa.get("phase") == "wait" and oa.get("partner") is self
                and toy.st.get("holder") is o):
            return
        side = 1 if self.center_x() >= o.center_x() else -1   # 站好：兩張嘴之間剛好是一隻娃娃的長度
        reach = (CatWindow._MOUTH.get((self.look.breed, "crouch"), (91.6,))[0] - MIRROR_X)
        lo, hi = self.x_bounds()
        cx = o.center_x() + side * (70 * toy.sc + reach * (self.s + o.s))
        self.fx = max(lo, min(hi, cx - MIRROR_X * self.s))
        dur = random.uniform(3.5, 6.0)
        oa.update(phase="tug", role="a", t0=now, until=now + dur)
        self.start_toy_act(toy, "plush", dur + 2)
        self.toy_act.update(phase="tug", role="b", partner=o, mode="tug")
        toy.st["mode"] = "tug"
        self.facing_right = o.center_x() > self.center_x()
        o.facing_right = not self.facing_right
        self.say(random.choice(["是我的！", "放開啦！", "嗚嗚嗚！"]), 1.4)
        o.say(random.choice(["我先拿到的！", "不給你！", "嘎嗚！"]), 1.4)

    def tug_tick(self, now, dt, a, toy):
        o = a.get("partner")
        oa = o.toy_act if o is not None else None
        if not (oa and oa.get("act") == "plush" and oa.get("phase") == "tug" and o.toy_act["toy"] is toy):
            self.ox = 0.0
            if a.get("role") == "a" and toy.st.get("holder") is self:      # 對方跑掉了：自己叼走
                a.update(phase="move", mode="carry")
                toy.st["mode"] = "carry"
                self.plush_target(a)
                return
            self.end_toy()
            return
        if a.get("role") == "b":                             # 被動的那隻：由主動的那隻算位置
            return
        e = now - a["t0"]
        osc = math.sin(e * 5.5) + 0.35 * math.sin(e * 13)
        for c in (self, o):
            c.ox = osc * 7 * self.s                          # 兩隻一起被拉過來、拉過去
            c.fy = c.floor_y()
        if random.random() < dt * 0.6:
            random.choice((self, o)).say(random.choice(["嗚嗚！", "放開！", "是我的！", "（拉～）", "嘎嗚！"]), 1.0)
        ma = self.mouth_pt("crouch")
        mb = o.mouth_pt("crouch")
        sc = toy.sc
        dist = abs(mb[0] - ma[0]) / sc
        stretch = 0.5 + 0.5 * abs(math.sin(e * 5.5))
        k = max(0.45, min(1.1, dist / 88.0 / (1 + 0.12 * stretch)))
        sx = 1 if mb[0] > ma[0] else -1
        midx, midy = (ma[0] + mb[0]) / 2, (ma[1] + mb[1]) / 2
        toy.flip = False
        toy.st["hold"] = dict(ax=60, ay=30, px=52, py=27, k=k, sx=sx, rot=0.0, stretch=stretch)
        toy.fx = midx - 60 * sc
        toy.fy = midy + 4 * self.s - 30 * sc
        if now > a["until"]:                                 # 分出勝負
            win, lose = (self, o) if random.random() < 0.5 else (o, self)
            for c in (self, o):
                c.ox = 0.0
            lose.toy_act = None
            lose.set_state("sit", random.uniform(2, 4))
            lose.say(random.choice(["哼！", "…好啦給你", "下次換我！", "嗚…"]), 1.8)
            wa = win.toy_act
            wa.update(phase="move", mode="carry", role=None, partner=None, until=now + 20)
            toy.st.update(mode="carry", holder=win)
            win.plush_target(wa, away_from=lose.center_x())
            win.facing_right = wa["tx"] > win.center_x()
            win.say(random.choice(["搶到了！", "是我的♪", "耶～"]), 1.6)
            win.happy_until = now + 2

    # ------------------------------------------------------------ 大砲：跳進砲口 → 點火 → 射出去（畫弧線）→ 撞破氣球 → 撞到螢幕邊緣爬下來
    SHOT_G = 760          # 飛行時的重力（像素/秒²，會乘上大小）

    def body_cy(self):
        """站姿（兩手舉高）身體中心在畫布上的 y"""
        if not hasattr(self, "_body_cy"):
            self._body_cy = build_rig(self.look, "standup", 0.0).torsos[0][2]
        return self._body_cy

    # ---------------------------------------------------------------- 大砲排隊發射
    LINE_BUSY = ("drag", "bite", "shot", "edge_down")

    def join_line(self, toy):
        """排隊發射：停下正在做的事，走到大砲後面排隊（在平台、視窗上的先跳下來）"""
        if self.state in self.LINE_BUSY or self.in_cannon:
            return False
        self.plush_sleep = None
        self.after_walk = None
        self.hop_route = []
        if self.surface:
            self.set_state("sit", 0.5)
            self.hop_off(toward=toy.center_x())
            self.pending_toy = (toy, "line")
            return True
        return self.go_line(toy)

    def go_line(self, toy):
        if self not in getattr(toy, "line", []) or not self.app.has_item(toy):
            return False
        self.surface = None
        self.start_toy_act(toy, "line", 900)
        self.toy_act.update(moving=True, fast=True)
        self.say(random.choice(["排隊排隊～", "我也要飛！", "等我～", "輪到我了嗎？"]), 1.4)
        return True

    def in_line(self, toy):
        """還在 toy 的隊伍裡嗎（正在排、正要跳進砲口、或正從平台跳下來要去排）"""
        if self not in self.app.cats:
            return False
        a = self.toy_act
        if a and a["toy"] is toy and a["act"] in ("line", "cannon"):
            return True
        return bool(self.pending_toy and self.pending_toy[0] is toy and self.pending_toy[1] == "line"
                    and self.state in ("sit", "jump", "fall", "walk", "run"))

    def line_slot(self, toy, idx):
        """隊伍第 idx 個（0＝最前面，在砲尾）站的位置（身體中心的 x）"""
        x = self.toy_spot(toy, "cannon")
        back = 1 if toy.flip else -1
        line = toy.line
        for i in range(1, idx + 1):
            x += back * 72 * (line[i - 1].s + line[i].s) / 2
        lo, hi = self.x_bounds()
        m = MIRROR_X * self.s
        return max(lo + m, min(hi + m, x))

    def line_tick(self, now, dt, a, toy):
        toy.line = [c for c in toy.line if c.in_line(toy)]
        if self not in toy.line:
            self.end_toy()
            return
        idx = toy.line.index(self)
        self.fy = self.floor_y()
        tx = self.line_slot(toy, idx)
        d = tx - self.center_x()
        a["first"] = idx == 0
        if abs(d) > 3 * self.s:
            fast = abs(d) > 160 * self.s
            v = (180 if fast else 55) * self.s
            step = math.copysign(min(abs(d), v * dt), d)
            self.fx += step
            self.facing_right = d > 0
            self.phase += v * dt / (self.s * (12 if fast else 9))
            a.update(moving=True, fast=fast)
            return
        a.update(moving=False, fast=False)
        self.facing_right = not toy.flip                      # 面向大砲
        if idx != 0:
            return
        busy = any(c is not self and c.toy_act and c.toy_act["toy"] is toy and c.toy_act["act"] == "cannon"
                   for c in self.app.cats)
        last = toy.st.get("shot_t")
        if busy or toy.st.get("lit") or (last is not None and now - toy.t0 - last < 1.0):
            return
        self.start_toy_act(toy, "cannon", 30)                 # 輪到我了：跳進砲口
        self.toy_act.update(phase="ready", go=now + random.uniform(0.3, 0.6))
        self.say(random.choice(["換我！", "發射準備！", "衝啊～"]), 1.2)

    def cannon_tick(self, now, dt, a, toy):
        from toy_fun import cannon_mouth, cannon_angle
        (mu, mv), _ = cannon_mouth(cannon_angle(toy.st))
        mx, my = toy.gx(mu), toy.gy(mv)
        ph = a["phase"]
        if ph == "ready":
            self.fy = self.floor_y()
            if now > a["go"]:
                a.update(phase="hop", t=now, x0=self.fx, y0=self.fy)
            return
        tx, ty = mx - MIRROR_X * self.s, my - self.body_cy() * self.s
        if ph == "hop":                                       # 跳進砲口
            u = min(1.0, (now - a["t"]) / 0.55)
            self.fx = a["x0"] + (tx - a["x0"]) * u
            self.fy = a["y0"] + (ty - a["y0"]) * u - math.sin(math.pi * u) * 40 * self.s
            if u >= 1:
                a.update(phase="in", go=now + random.uniform(1.1, 1.6))
                self.in_cannon = True
                toy.st["lit"] = True
                toy.hit(1, 0.3)
            return
        self.fx, self.fy = tx, ty                             # 在砲管裡，等引信燒完
        if now > a["go"]:
            self.fire_from(toy, mx, my)

    def fire_from(self, toy, mx, my):
        from toy_fun import cannon_angle
        ang = math.radians(cannon_angle(toy.st))
        power = toy.st.get("power", 60)
        d = -1 if toy.flip else 1
        v = (420 + 11.0 * power) * self.s                      # 力度 20% ≈ 640、100% ≈ 1520（像素/秒）
        toy.st["lit"] = False
        toy.st["shot_t"] = time.monotonic() - toy.t0
        self.toy_act = None
        self.set_state("shot")
        self.in_cannon = False
        self.surface = None
        self.facing_right = d > 0
        self.shot = dict(x=mx, y=my, vx=d * v * math.cos(ang), vy=-v * math.sin(ang))
        self.app.restack()
        self.say(random.choice(["喵～～～！", "飛呀～！", "我是砲彈貓！", "咻～！"]), 1.6)

    def shot_tick(self, now, dt):
        sh = self.shot
        if sh is None:
            self.start_fall()
            return
        sh["vy"] += self.SHOT_G * self.s * dt
        sh["x"] += sh["vx"] * dt
        sh["y"] += sh["vy"] * dt
        geo = self.screen_geo()
        half = 20 * self.s
        if sh["y"] < geo.top() + 30 * self.s:                 # 撞到螢幕上緣：彈回來一點
            sh["y"] = geo.top() + 30 * self.s
            sh["vy"] = abs(sh["vy"]) * 0.2
        for t in list(self.app.toys):                          # 撞到氣球：砰！
            if t.kind != "balloon" or t.st.get("pop") is not None or t.dragging:
                continue
            from toy_fun import BL_C, BL_R
            bx, by = t.gx(BL_C[0]), t.gy(BL_C[1])
            if math.hypot(bx - sh["x"], by - sh["y"]) < BL_R * t.sc + 24 * self.s:
                self.pop_balloon(t)
        prev_feet = self.fy + GROUND_Y * self.s
        self.fx = sh["x"] - MIRROR_X * self.s
        self.fy = sh["y"] - self.body_cy() * self.s
        if sh["vy"] > 0:                                      # 往下掉的時候經過可以站的地方（小平台、貓跳台、視窗上緣…）：停下來
            new_feet = self.fy + GROUND_Y * self.s
            cx = self.center_x()
            for pl in self.app.platforms:
                if self.toy_plat_taken(pl["hwnd"]) or not self.plat_ok(pl) or pl.get("hole"):
                    continue
                m = (18 if pl.get("nest") else 8) * self.s                  # 窩、觀景台的碗比站的地方寬一點
                if not (pl["x1"] - m <= cx <= pl["x2"] + m):
                    continue
                crossed = prev_feet - 2 <= pl["y"] <= new_feet + 2          # 腳剛好掉過平台的高度
                top = min(pl["y"], pl["rim"]) if pl.get("rim") is not None else pl["y"]
                below = (22 if pl.get("nest") else 8) * self.s
                caught = top - 48 * self.s <= sh["y"] <= pl["y"] + below          # 身體碰到平台（掉進窩、碗裡）就接住
                if crossed or caught:
                    self.land_from_shot(pl, now)
                    return
        if sh["vx"] > 0 and sh["x"] + half >= geo.right():     # 撞到螢幕邊緣：抓住、爬下來
            self.start_edge(geo.right(), "left", sh["y"])
            return
        if sh["vx"] < 0 and sh["x"] - half <= geo.left():
            self.start_edge(geo.left(), "right", sh["y"])
            return
        if self.fy >= self.ground_y() and sh["vy"] > 0:       # 還沒到邊緣就掉到地上了
            vx = sh["vx"] * 0.3
            self.shot = None
            self.fy = self.ground_y() - 1
            self.start_fall(vx, -120 * self.s)
            self.say(random.choice(["落地！", "（滾滾滾）", "再一次！"]), 1.4)
            self.happy_until = now + 1.5

    def land_from_shot(self, pl, now):
        """飛到一半落在平台上：穩穩站好"""
        self.shot = None
        pad = min(22 * self.s, (pl["x2"] - pl["x1"]) / 2 - 1)
        cx = min(max(self.center_x(), pl["x1"] + pad), pl["x2"] - pad)    # 落在平台裡面（不要卡在邊邊外面）
        self.fx = cx - MIRROR_X * self.s
        self.fy = pl["y"] - GROUND_Y * self.s
        self.surface = pl["hwnd"]
        self.surface_wl = pl["wl"]
        self.set_state("sit", random.uniform(2.5, 4.5))
        self.happy_until = now + 1.5
        self.say(random.choice(["降落成功！", "（站穩）", "10 分！", "喵哈～到了！"]), 1.6)
        if pl.get("toy"):
            pl["toy"].hit(1 if self.facing_right else -1, 0.6)
            self.landed_on_toy(pl)
        self.app.restack()

    def pop_balloon(self, t):
        t.st["pop"] = time.monotonic() - t.t0
        self.spawn("✦", QColor("#f2b134"))
        self.say(random.choice(["砰！", "撞破了！", "喵哈！"]), 1.0)
        self.happy_until = time.monotonic() + 2.0


    def start_edge(self, edge_x, side, center_y):
        self.shot = None
        self.edge = dict(x=edge_x, side=side, y=center_y)
        self.facing_right = side == "left"
        self.fx, self.fy = self.climb_pos(edge_x, side, center_y)
        self.set_state("edge_down")
        self.say(random.choice(["抓住了！", "（巴住）", "好險…"]), 1.4)

    def edge_tick(self, now, dt):
        e = self.edge
        if e is None:
            self.start_fall()
            return
        step = 80 * self.s * dt
        e["y"] += step
        self.phase += step / (self.s * 7)
        self.fx, self.fy = self.climb_pos(e["x"], e["side"], e["y"])
        if e["y"] + 45 * self.s >= self.ground_y() + GROUND_Y * self.s:   # 快到地面：翻下來
            self.edge = None
            self.facing_right = e["side"] == "right"              # 面向離開邊緣的方向
            self.start_fall(0, 0)

    # ------------------------------------------------------------ 泡泡機、魚缸、窗台看小鳥
    def bubble_tick(self, now, dt, a, toy):
        from toy_extra import bubble_pts
        tt = now - toy.t0
        if a.get("phase") == "look":
            if now > a["go"]:
                a.update(phase="swat", next=now + 0.2)
            return
        d = 1 if self.facing_right else -1
        paw_x, paw_y = self.center_x() + d * 24 * self.s, self.fy + (GROUND_Y - 64) * self.s
        pts = [(k, c, toy.gx(x), toy.gy(y), r, al) for k, c, x, y, r, al in bubble_pts(tt)
               if al > 0.3 and (k, c) not in toy.st.setdefault("popped", {})]
        near = [b for b in pts if abs(b[3] - paw_y) < 45 * self.s]
        if near:                                                # 跟著泡泡移動一點點
            b = min(near, key=lambda b: abs(b[2] - paw_x))
            lo, hi = self.x_bounds()
            tx = max(lo, min(hi, self.fx + (b[2] - paw_x) * 0.6))
            self.fx += (tx - self.fx) * min(1.0, dt * 1.5)
        if now > a["next"]:
            a["rear"] = now
            a["next"] = now + random.uniform(0.7, 1.2)
            a["hit_at"] = now + 0.26
        if a.get("hit_at") and now > a["hit_at"]:              # 爪子揮到最高：打到泡泡了嗎
            a["hit_at"] = None
            hit = [b for b in pts if math.hypot(b[2] - paw_x, b[3] - paw_y) < (b[4] * toy.sc + 26 * self.s)]
            if hit:
                b = min(hit, key=lambda b: math.hypot(b[2] - paw_x, b[3] - paw_y))
                toy.st["popped"][(b[0], b[1])] = tt
                a["pops"] = a.get("pops", 0) + 1
                self.spawn("✦", QColor("#9fc4ff"))
                if random.random() < 0.35:
                    self.say(random.choice(["啵！", "抓到了！", "破掉了！", "嘿！"]), 0.9)
        toy.st["popped"] = {k: v for k, v in toy.st["popped"].items() if tt - v < 6}
        e = now - a.get("rear", -9.0)
        a["amt"] = math.sin(math.pi * e / 0.8) if 0 <= e < 0.8 else 0.0
        if now > a["until"]:
            pops = a.get("pops", 0)
            self.end_toy(random.choice(["呼…好好玩", "泡泡好多～"]) if pops < 3 else
                         random.choice(["我是泡泡殺手！", "全部打破！", "（得意）"]), happy=pops >= 3)

    def watch_tick(self, now, dt, a, toy):
        if now > a["next"]:                                     # 伸手撥一下玻璃
            a["rear"] = now
            a["next"] = now + random.uniform(3, 6)
            a["tap_at"] = now + 0.26
            if random.random() < 0.4:
                self.say(random.choice(["（撥撥）", "魚！", "出來嘛～", "嘿！"]), 1.0)
        if a.get("tap_at") and now > a["tap_at"]:              # 爪子碰到玻璃：魚嚇一跳
            a["tap_at"] = None
            toy.st["scare"] = 1.0
            toy.hit(1, 0.2)
        e = now - a.get("rear", -9.0)
        a["amt"] = math.sin(math.pi * e / 0.7) * 0.55 if 0 <= e < 0.7 else 0.0
        if now > a["until"]:
            self.end_toy(random.choice(["魚好好看…", "（看到入迷）", "下次一定抓到", None]))

    def fish_look(self, toy):
        """眼睛看著最近的那隻魚"""
        from toy_extra import fish_pts
        n = 3 if toy.model == "aquarium_tank" else 2
        fs = fish_pts(time.monotonic() - toy.t0, toy.st.get("scare", 0.0), n)
        hx = self.center_x() + (1 if self.facing_right else -1) * 20 * self.s
        hy = self.fy + (GROUND_Y - 58) * self.s
        x, y, _, _ = min(fs, key=lambda f: abs(toy.gx(f[0]) - hx))
        dx, dy = toy.gx(x) - hx, toy.gy(y) - hy
        dd = max(1.0, math.hypot(dx, dy))
        lx, ly = dx / dd, dy / dd
        return (lx if self.facing_right else -lx), ly

    def bird_watch(self, now):
        """在窗台觀景台上：小鳥飛過去就盯著看、咔咔咔"""
        toy = self.surface_toy()
        if toy is None or toy.kind != "perch":
            return
        b = toy.st.get("bird")
        if b is None or b == self._bird_seen:
            return
        self._bird_seen = b
        if self.state in ("sleep", "sit", "groom", "yawn") or (self.state == "toy" and self.toy_act
                                                               and self.toy_act["act"] == "knead"):
            self.toy_act = None
            self.start_toy_act(toy, "chatter", 3.2)
            self.say(random.choice(["咔咔咔…", "（盯）", "小鳥！", "咔咔咔咔！"]), 1.8, mouth=False)

    def start_wheel(self, toy):
        """在跑步機裡開跑：慢慢加速、全速衝刺、再慢慢停下來"""
        self.facing_right = random.random() < 0.5
        self.start_toy_act(toy, "wheel", random.uniform(6, 12))
        if random.random() < 0.6:
            self.say(random.choice(["衝呀！", "跑跑跑～", "（噠噠噠）", "我是最快的貓！"]), 1.4)

    def wheel_tick(self, now, dt, a, toy):
        e, left = now - a["t0"], a["until"] - now
        k = max(0.0, min(1.0, e / 1.2, left / 1.4))              # 0 → 1 → 0：起跑、衝刺、停下來
        a["k"] = k
        target = toy.gx(66) - MIRROR_X * self.s                   # 跑到輪子正中間
        self.fx += (target - self.fx) * min(1.0, dt * 6)
        self.phase += dt * 15 * k
        d = -1 if self.facing_right else 1                        # 往右跑 → 腳下的跑道往左轉
        if toy.flip:
            d = -d
        toy.st["spin_v"] = d * 230 * k / max(0.4, toy.size)       # 腳和跑道一樣快（輪子越大轉越慢）
        toy.st["driven"] = True
        if left <= 0:
            self.toy_act = None
            self.set_state("sit", random.uniform(2, 4))
            self.say(random.choice(["呼…呼…", "好累～", "破紀錄了！", "喵哈～"]), 1.6)
            self.happy_until = now + 1.5

    def den_choose(self, toy, now):
        """躲在貓屋的洞裡：繼續躲、探頭、換到別層、或探個頭再跳出來"""
        wander = self.app.cfg["wander"]
        weights = {"peek": 26, "hide": 18, "level": 8 if wander else 0, "leave": 10 if wander else 0, "talk": 3}
        action = random.choices(list(weights), weights=list(weights.values()))[0]
        if action == "peek":
            self.start_toy_act(toy, "peek", random.uniform(2.5, 4.5))
            if random.random() < 0.4:
                self.say(random.choice(["（探頭）", "喵？", "有人嗎～", "（偷看）"]), 1.6)
        elif action == "hide":
            self.state_until = now + random.uniform(2.5, 6.0)
        elif action == "level":
            if not self.toy_jump(toy):
                self.state_until = now + self.rest()
        elif action == "leave":                              # 先探頭，再從洞口跳出來
            self.start_toy_act(toy, "peek", random.uniform(0.9, 1.3))
            self.toy_act["then"] = "leave"
        else:
            self.say(random.choice(["喵～", "這裡好舒服", "不想出來了"]), 2.2)
            self.state_until = now + self.rest() + 1

    def start_toy_act(self, toy, act, dur):
        now = time.monotonic()
        self.set_state("toy", dur)
        self.toy_act = dict(toy=toy, act=act, t0=now, until=now + dur, next=now + random.uniform(0.1, 0.5))

    def begin_toy(self, toy, act, tx):
        """走到玩具旁邊了，開始玩"""
        now = time.monotonic()
        if not self.app.has_item(toy):
            return
        if abs(tx - self.center_x()) > 50 * self.s:      # 沒走到（被擋住了）
            return
        if act == "feed":
            self.facing_right = toy.eat_x() > self.center_x()
            self.start_toy_act(toy, "feed", 60)
            self.toy_act.update(next=now + toy.sp["bite_secs"], phase="eat" if toy.has_food_now() else "wait")
            if toy.permanent and not toy.has_food_now():
                toy.cooldown = 0
                toy.dispense()
            if toy.has_food_now():
                self.say(random.choice(toy.sp["say"]), 1.6, mouth=False)
            return
        if act == "plush":                                  # 魚魚娃娃：先低頭咬住
            self.facing_right = toy.center_x() > self.center_x()
            self.start_toy_act(toy, "plush", 60)
            self.toy_act.update(phase="grab", go=now + 0.45,
                                mode="carry" if random.random() < 0.55 else "drag")
            return
        if act == "wear":                                   # 造型衣：低頭鑽進去，再站起來穿好
            if self.costume or toy.st.get("worn"):
                return
            self.facing_right = toy.center_x() > self.center_x()
            self.start_toy_act(toy, "wear", 2.2)
            self.toy_act.update(on=now + 0.9)
            return
        if act == "cannon":
            self.facing_right = not toy.flip
            self.start_toy_act(toy, "cannon", 30)
            self.toy_act.update(phase="ready", go=now + random.uniform(0.5, 0.9))
            self.say(random.choice(["發射準備！", "我要飛！", "（盯著砲口）"]), 1.4)
            return
        if act in ("scratch", "eat", "drink", "nibble"):
            u = {"scratch": toy.sp.get("scratch", (26,))[0], "nibble": 22,
                 "drink": toy.sp.get("drink_u", 23)}.get(act, 23)
            self.facing_right = toy.gx(u) > self.center_x()
        elif act == "swat":
            self.facing_right = toy.gx(72) > self.center_x()
        elif act == "bubble":
            from toy_extra import BB_OUT
            self.facing_right = toy.gx(BB_OUT[0]) > self.center_x()
        elif act == "watch":
            self.facing_right = toy.center_x() > self.center_x()
        elif act == "bat":
            self.facing_right = toy.center_x() > self.center_x()
        dur = {"scratch": random.uniform(3, 5), "swat": random.uniform(5, 8), "eat": random.uniform(4, 6),
               "drink": max(3.0, min(9.0, (100 - self.thirst) / DRINK_SPEED + 1)), "nibble": random.uniform(2.5, 3.5), "knead": random.uniform(2.5, 4),
               "bask": 2.8, "bat": 18, "tunnel": 20, "bubble": random.uniform(7, 11),
               "watch": random.uniform(9, 15)}.get(act, 4)
        self.start_toy_act(toy, act, dur)
        a = self.toy_act
        if act == "scratch":
            self.say(random.choice(["抓抓抓～", "（磨爪中）", "喵嗚～♪"]), 1.6, mouth=False)
        elif act == "swat":
            self.say(random.choice(["！", "看我的！", "喵！"]), 1.0)
        elif act == "eat":
            self.say(random.choice(["喀滋喀滋", "（吃吃吃）", "好好吃～"]), 2.0, mouth=False)
        elif act == "drink":
            self.say(random.choice(["（啪搭啪搭）", "（咕嚕咕嚕）", "水好清涼～"]), 2.0, mouth=False)
            toy.hit(1, 1.0)
        elif act == "nibble":
            self.say(random.choice(["嗅嗅…", "（嚼嚼）"]), 1.6, mouth=False)
        elif act == "knead":
            self.say("（踩踩）", 1.6, mouth=False)
        elif act == "bask":
            self.say(random.choice(["暖呼呼～", "太陽好舒服"]), 1.8)
        elif act == "bubble":
            a.update(phase="look", go=now + random.uniform(0.9, 1.6), next=now)
            if random.random() < 0.5:
                self.say(random.choice(["泡泡！", "（抬頭看）", "喵？"]), 1.2)
        elif act == "watch":
            a.update(next=now + random.uniform(2.5, 4.5))
            if random.random() < 0.5:
                self.say(random.choice(["有魚！", "（盯）", "魚魚～"]), 1.4)
        elif act == "bat":
            a.update(phase="crouch", go=now + random.uniform(0.6, 1.4), left=random.randint(2, 4))
        elif act == "tunnel":
            e1, e2 = toy.gx(14), toy.gx(146)
            if abs(e2 - self.center_x()) < abs(e1 - self.center_x()):
                e1, e2 = e2, e1
            d = 1 if e2 > e1 else -1
            a.update(phase="in", exit=e2 + d * 45 * self.s, mid=(e1 + e2) / 2,
                     hide=random.random() < 0.35)
            self.facing_right = d > 0
            self.app.restack()

    def end_toy(self, text=None, happy=False):
        self.toy_act = None
        if self.state == "toy":
            self.set_state("sit", self.rest())
        if text:
            self.say(text, 1.8)
        if happy:
            self.happy_until = time.monotonic() + 2.0

    def toy_tick(self, now, dt):
        a = self.toy_act
        toy = a["toy"] if a else None
        if toy is None or not self.app.has_item(toy):
            self.end_toy()
            return
        if a["act"] == "slide":                             # 溜滑梯自己算位置（不在平台上）
            self.slide_tick(now, dt, a, toy)
            return
        if a["act"] == "cannon":
            self.cannon_tick(now, dt, a, toy)
            return
        if a["act"] == "line":
            self.line_tick(now, dt, a, toy)
            return
        if a["act"] == "plush":
            self.plush_tick(now, dt, a, toy)
            return
        if a["act"] == "wear":
            self.fy = self.floor_y()
            if a.get("on") and now >= a["on"]:
                a["on"] = None
                if toy.st.get("worn") or self.costume:
                    self.end_toy()
                    return
                self.put_on_costume(toy)
            if now > a["until"]:
                self.end_toy(random.choice(["穿好了！", "好看嗎？", "（轉一圈）", None]), happy=True)
            return
        self.fy = self.floor_y()
        act = a["act"]
        if act == "feed":
            self.feed_tick(now, a, toy)
        elif act == "scratch":
            if now > a["next"]:
                a["next"] = now + random.uniform(0.35, 0.7)
                toy.hit(1 if self.facing_right else -1, 0.25)
                if random.random() < 0.35:
                    self.spawn("✧", QColor("#c6a265"))
            if now > a["until"]:
                self.end_toy(random.choice(["爪子變亮了♪", "舒服～", None, None]))
        elif act == "swat":
            if now > a["next"]:
                a["rear"] = now
                a["next"] = now + random.uniform(0.7, 1.3)
                QTimer.singleShot(260, lambda: toy.hit(1 if self.facing_right else -1, random.uniform(0.6, 1.2)))
                if random.random() < 0.3:
                    self.say(random.choice(["喵！", "嘿！", "抓到了…？", "看招！"]), 0.8)
            e = now - a.get("rear", -9.0)
            a["amt"] = math.sin(math.pi * e / 0.8) if 0 <= e < 0.8 else 0.0
            self.ox = (1 if self.facing_right else -1) * a["amt"] * 3 * self.s
            if now > a["until"]:
                self.ox = 0.0
                self.end_toy(random.choice(["好好玩♪", "呼…呼…", "下次一定抓到！"]), happy=True)
        elif act in ("eat", "drink", "nibble"):
            if act == "drink":
                self.thirst = min(100.0, self.thirst + DRINK_SPEED * dt)
                if self.thirst >= 99.5 and now < a["until"] - 0.3:
                    a["until"] = now + 0.3                   # 喝飽了
            if act == "drink" and now > a["next"]:
                a["next"] = now + 0.6
                toy.hit(1, 0.5)
            if act == "eat":
                toy.st["level"] = max(0.15, toy.st.get("level", 1.0) - dt * 0.03)
            if act == "nibble" and now > a["next"]:
                a["next"] = now + 0.8
                toy.hit(1, 0.4)
            if now > a["until"]:
                if act == "nibble":
                    self.toy_act = None
                    self.happy_until = now + 3.0
                    self.say(random.choice(["好嗨～♪", "喵哈哈～", "貓草好香♥"]), 2.0)
                    if random.random() < 0.4 and not self.surface:
                        self.set_state("sit", 0)
                        self.start_flip()
                    else:
                        self.set_state("sit", random.uniform(2, 4))
                else:
                    self.end_toy(random.choice(["吃飽了～", "好好吃♪", "（舔嘴巴）"]) if act == "eat"
                                 else random.choice(["呼～", "（舔舔）", None]), happy=act == "eat")
        elif act == "knead":
            self.phase += dt * 7
            if now > a["until"] and self.want_sleep:
                self.sleep_now(1.6)
            elif now > a["until"]:
                self.toy_act = None
                if random.random() < (1.0 if toy.kind == "blanket" else (0.7 if self.surface else 0.0)) * self.drowsy():
                    self.go_sleep("nap")
                    self.state_until = time.monotonic() + random.uniform(25, 60)
                    self.say("（呼嚕…）", 1.6, mouth=False)
                else:
                    self.set_state("sit", self.rest())
        elif act == "bask":
            if now > a["until"] and self.want_sleep:
                self.sleep_now(1.4)
            elif now > a["until"]:
                self.toy_act = None
                if random.random() < self.drowsy():         # 曬完：睏了才睡，不睏就起來
                    self.go_sleep("nap")
                    self.state_until = time.monotonic() + random.uniform(30, 70)
                else:
                    self.set_state("sit", self.rest())
        elif act == "peek":
            if now > a["until"]:
                then = a.get("then")
                self.end_toy()
                if then == "leave":                     # 探出頭了，跳出箱子
                    self.hop_off(toward=self.center_x() + random.choice((-1, 1)) * 200)
                    if random.random() < 0.4:
                        self.say(random.choice(["嘿咻", "喵！", "玩夠了～"]), 1.2)
        elif act == "wheel":
            self.wheel_tick(now, dt, a, toy)
        elif act == "bounce":
            self.bounce_tick(now, dt, a, toy)
        elif act == "ride":
            self.ride_tick(now, dt, a, toy)
        elif act == "swing":
            self.swing_tick(now, dt, a, toy)
        elif act == "bubble":
            self.bubble_tick(now, dt, a, toy)
        elif act == "watch":
            self.watch_tick(now, dt, a, toy)
        elif act == "robotride":                             # 坐在掃地機器人上兜風
            if toy.st.get("moving") and random.random() < dt * 0.08:
                self.say(random.choice(["咻～", "好舒服～", "（左看右看）", "往那邊！"]), 1.4, mouth=False)
            if toy.st.get("suck") and not a.get("saw_suck"):
                a["saw_suck"] = True
                self.say(random.choice(["吸掉了！", "好乾淨♪", "（看）"]), 1.4)
            if now > a["until"]:
                self.toy_act = None
                self.set_state("sit", 0.3)
                self.hop_off(toward=self.center_x() + random.choice((-1, 1)) * 200)
                if random.random() < 0.5:
                    self.say(random.choice(["到站了～", "下車！", "喵！"]), 1.2)
        elif act == "chatter":
            if now > a["until"]:
                self.end_toy(random.choice(["飛走了…", "下次抓到你！", None]))
        elif act == "bat":
            self.bat_tick(now, dt, a, toy)
        elif act == "tunnel":
            self.tunnel_tick(now, dt, a, toy)

    def feed_tick(self, now, a, toy):
        sp = toy.sp
        if a["phase"] == "wait":                       # 等餵食機掉飼料
            if toy.has_food_now():
                a.update(phase="eat", next=now + sp["bite_secs"])
                self.say(random.choice(["哇！掉下來了", "叮！", "開動！"]), 1.4)
            elif now - a["t0"] > 4:
                self.end_toy("沒有飼料…", happy=False)
            return
        if sp["act"] == "lick":
            self.happy_until = max(self.happy_until, now + 0.5)
        if now > a["next"]:
            a["next"] = now + sp["bite_secs"]
            gain = toy.take_bite()
            self.hunger = min(100.0, self.hunger + gain)
            moist = sp.get("moist", 0) / max(1, 1 if toy.permanent else sp["bites"])
            if gain > 0 and self.app.cfg.get("hunger", True):
                self.thirst = max(0.0, min(100.0, self.thirst + moist))
                if moist < 0:
                    self.drink_boost_until = now + 120
                if (self.thirst < 12 and moist <= 0 and self.hunger > 25
                        and self.app.drink_options(self)):
                    self.end_toy(random.choice(["好渴…先喝口水", "口好乾，水水…"]))
                    self.go_drink()
                    return
            if toy.kind == "cake" and random.random() < 0.6:
                self.spawn("✦", QColor("#f2b134"))
            if gain <= 0 or self.hunger >= 99 or not toy.has_food_now():
                self.end_toy(random.choice(sp["done"]), happy=True)
                self.hunger_said_stage = None
                return
            if random.random() < 0.45:
                self.say(random.choice(sp["say"]), 1.4, mouth=False)

    # ---------------------------------------------------------------- 肚子餓
    def hunger_stage(self):
        if not self.app.cfg.get("hunger", True):
            return 0
        for i, row in enumerate(HUNGER_STAGES):
            if self.hunger >= row[0]:
                return i
        return len(HUNGER_STAGES) - 1

    def hunger_label(self):
        st = HUNGER_STAGES[self.hunger_stage()]
        name = "超飽！" if self.hunger >= 90 and self.hunger_stage() == 0 else st[1]
        return f"{name} {int(round(self.hunger))}%", st[2]

    def heading_to_food(self):
        c = self.toy_claim()
        return c is not None and c.is_food

    def hunger_tick(self, now, dt):
        if not self.app.cfg.get("hunger", True):
            self.hunger = 100.0
            if self.state == "starve":
                self.set_state("sit", 1)
            return
        rate = HUNGER_RATE * (0.4 if self.state == "sleep" else 1.0)
        self.hunger = max(0.0, self.hunger - rate * dt)
        stage = self.hunger_stage()
        st = self.state
        if st == "starve":
            if stage < 4:
                self.set_state("sit", 2)
                self.say(random.choice(["活過來了！", "有力氣了♪", "得救了～"]), 2.0)
                return
            if now > self.next_hunger_say:
                self.next_hunger_say = now + random.uniform(*HUNGER_STAGES[4][5])
                self.say(random.choice(HUNGER_STAGES[4][3]), 2.6, mouth=False, icon="starving")
            if int(now * 2) % 6 == 0 and not self.heading_to_food():   # 有食物就努力爬過去
                foods = self.app.food_options(self)
                if foods:
                    food = min(foods, key=lambda fw: abs(fw[0].eat_x() - self.center_x()))[0]
                    self.state = "sit"
                    if not self.play_with(food, "feed"):
                        self.state = "starve"
                    else:
                        self.say("有…吃的…", 1.6, icon="starving")
            return
        if stage == 4 and not self.heading_to_food() and st in ("sit", "walk", "groom", "yawn", "stretch",
                                                                   "toy", "type", "social"):
            if st == "social":
                self.end_social()
            self.after_walk = None
            self.queue = []
            self.set_state("starve")
            self.next_hunger_say = now + 1.0
            self.say(random.choice(HUNGER_STAGES[4][3]), 2.6, mouth=False, icon="starving")
            return
        if stage >= 1 and now > self.next_hunger_say and st in ("sit", "walk"):
            _, _, _, lines, icon, (lo, hi) = HUNGER_STAGES[stage]
            self.next_hunger_say = now + random.uniform(lo, hi)
            if self.heading_to_food():
                return
            if stage == 3 and not self.surface and random.random() < 0.35:   # 跑到你旁邊抗議
                self.call_over()
            self.say(random.choice(lines), 2.4, mouth=stage != 2, icon=icon)

    # ---------------------------------------------------------------- 口渴
    def thirst_stage(self):
        if not self.app.cfg.get("hunger", True):
            return 0
        for i, row in enumerate(THIRST_STAGES):
            if self.thirst >= row[0]:
                return i
        return len(THIRST_STAGES) - 1

    def thirst_label(self):
        st = THIRST_STAGES[self.thirst_stage()]
        return f"{st[1]} {int(round(self.thirst))}%", st[2]

    def balance_label(self):
        """飲食平衡：吃和喝差太多就提醒"""
        if self.hunger >= 60 and self.thirst >= 60:
            return "飲食均衡♥"
        if self.thirst + 25 < self.hunger:
            return "要多喝水"
        if self.hunger + 25 < self.thirst:
            return "要多吃飯"
        return "吃喝都要補"

    def heading_to_water(self):
        c = self.toy_claim()
        return c is not None and self.app.is_drink(c)

    def drink_wanted(self, now):
        """想喝水的程度（choose_next 的權重）"""
        w = (4 if self.thirst < 85 else 0, 45, 140, 320)[self.thirst_stage()]
        if now < self.drink_boost_until and self.thirst < 92:
            w += 70                          # 剛吃完乾乾：口乾乾，想喝水
        return w

    def go_drink(self, manual=False):
        """去最近的水（喝水機、水碗、一碗水）喝水"""
        srcs = self.app.drink_options(self)
        if not srcs:
            return False
        src = min(srcs, key=lambda sw: abs(self.app.drink_x(sw[0]) - self.center_x()))[0]
        return self.play_with(src, "feed" if src.is_food else "drink", manual=manual)

    def thirst_tick(self, now, dt):
        if not self.app.cfg.get("hunger", True):
            self.thirst = 100.0
            return
        rate = THIRST_RATE * (0.4 if self.state == "sleep" else 1.0)
        self.thirst = max(0.0, self.thirst - rate * dt)
        stage = self.thirst_stage()
        if stage == 0 or now < self.next_thirst_say or self.state not in ("sit", "walk"):
            return
        _, _, _, lines, (lo, hi) = THIRST_STAGES[stage]
        self.next_thirst_say = now + random.uniform(lo, hi)
        if self.heading_to_water() or self.heading_to_food() or (self.emote and now < self.emote[1]):
            return
        if stage >= 2 and self.app.cfg["wander"] and not self.surface and random.random() < 0.6:
            if self.go_drink():                   # 好渴：自己去喝水
                self.say(random.choice(["去喝水～", "水水！", "（咕嚕）"]), 1.6)
                return
        self.say(random.choice(lines), 2.4, mouth=stage < 3, icon="thirsty")

    def bat_tick(self, now, dt, a, toy):
        bx = toy.center_x()
        d = 1 if bx > self.center_x() else -1
        lo, hi = self.x_bounds()
        if now > a["until"]:
            self.end_toy(random.choice(["好好玩♪", "累了…", "抓到了！"]), happy=True)
            return
        if a["phase"] == "crouch":
            self.facing_right = d > 0
            if now > a["go"]:
                a.update(phase="leap", x0=self.fx, lt=now, T=0.4,
                         x1=max(lo, min(hi, bx - d * 34 * self.s - MIRROR_X * self.s)))
                if random.random() < 0.5:
                    self.say(random.choice(["喵！", "嘿！", "看招！"]), 0.7)
        elif a["phase"] == "leap":
            u = (now - a["lt"]) / a["T"]
            if u < 1:
                self.fx = a["x0"] + (a["x1"] - a["x0"]) * u
                self.fy = self.floor_y() - 4 * 26 * self.s * u * (1 - u)
            else:
                self.fx = a["x1"]
                toy.kick(1 if self.facing_right else -1, random.uniform(0.7, 1.3))
                a["left"] -= 1
                a["phase"] = "watch" if a["left"] > 0 else "done"
                a["go"] = now + random.uniform(0.3, 0.6)
        elif a["phase"] == "done":
            if now > a["go"]:
                self.end_toy(random.choice(["好好玩♪", "喵哈！", "嘿嘿～"]), happy=True)
        elif a["phase"] == "watch":                      # 看球滾走，再追上去
            self.facing_right = d > 0
            if now > a["go"]:
                a["phase"] = "chase"
        elif a["phase"] == "chase":
            target = bx - d * 62 * self.s
            dx = target - self.center_x()
            if abs(dx) < 8 * self.s and abs(toy.vx) < 40:
                a.update(phase="crouch", go=now + random.uniform(0.5, 1.1))
                return
            speed = 190 * self.s
            step = math.copysign(min(abs(dx), speed * dt), dx)
            self.fx = max(lo, min(hi, self.fx + step))
            if abs(dx) > 1:
                self.facing_right = dx > 0
            self.phase += abs(step) / (self.s * 12)
            if abs(step) < 0.01 and abs(dx) > 8 * self.s:     # 被牆擋住
                self.end_toy("搆不到…", happy=False)

    def tunnel_tick(self, now, dt, a, toy):
        lo, hi = self.x_bounds()
        if a["phase"] == "hide":
            toy.st["rustle"] = 0.6
            if now > a["go"]:
                a["phase"] = "out"
                self.say(random.choice(["噗哈！", "找到我了嗎？"]), 1.4)
            return
        target = a["mid"] if (a["phase"] == "in" and a["hide"]) else a["exit"]
        dx = target - self.center_x()
        speed = 175 * self.s
        step = math.copysign(min(abs(dx), speed * dt), dx)
        self.fx = max(lo, min(hi, self.fx + step))
        self.facing_right = dx > 0 if abs(dx) > 1 else self.facing_right
        self.phase += abs(step) / (self.s * 12)
        toy.st["rustle"] = 1.0
        if abs(dx) < 3 or (abs(step) < 0.01):
            if a["phase"] == "in" and a["hide"]:
                a.update(phase="hide", go=now + random.uniform(2.5, 5))
            else:
                self.end_toy(random.choice(["咻～！", "再一次！", "喵哈！"]), happy=random.random() < 0.5)
                self.app.restack()
        elif now > a["until"]:
            self.end_toy()

    def in_box(self):
        toy = self.surface_toy()
        return toy if toy is not None and toy.kind == "box" else None

    def den(self):
        """躲在哪裡：(玩具, 洞的形狀)。紙箱的形狀是 None；貓跳台貓屋的洞有自己的形狀；沒躲著回傳 None"""
        toy = self.surface_toy()
        if toy is None:
            return None
        if toy.kind == "box":
            return toy, None
        shape = toy.sp.get("dens", {}).get(self.surface[2])
        return (toy, shape) if shape else None

    BOX_BUSY = ("jump", "fall", "drag", "bite", "flip", "flip_prep", "climb", "climb_down", "shot", "edge_down")

    def box_tick(self, dt):
        """躲在紙箱或貓屋裡：平常縮著；探頭時把頭伸出來（紙箱要先開蓋）；
        滑鼠靠近時伸手出來打（紙箱的蓋子只開一條縫，手從縫裡伸出來）"""
        d = self.den()
        if d is None or self.state in self.BOX_BUSY:
            self.box_sink = 0.0
            self.box_paw = 0.0
            self.box_want = "hide"
            return
        toy, shape = d
        now = time.monotonic()
        self.fx = self.den_screen_x(toy, shape) - MIRROR_X * self.s     # 在箱子、洞口永遠置中
        peeking = self.state == "toy" and self.toy_act and self.toy_act["act"] == "peek"
        leaving = self.after_walk and self.after_walk[0] in ("jump", "jump_now")
        want_head = bool(peeking or leaving or self.emote_wants_head())
        want_paw = (not want_head and self.state == "sit" and self.box_sink > 0.95
                    and self.cursor_near_den(toy, shape))
        lid = toy.st.get("lid", BOX_PEEK) if shape is None else None
        lid_ok_paw = shape is not None or abs(lid - BOX_PAW) <= 8      # 紙箱：蓋子剛好開一條縫時才伸手
        lid_ok_head = shape is not None or lid >= BOX_PEEK - 8         # 紙箱：蓋子打開了才探頭
        if want_paw and lid_ok_paw:
            self.box_paw = min(1.0, self.box_paw + dt * 4.0)
        else:
            self.box_paw = max(0.0, self.box_paw - dt * 5.0)
        if self.box_paw > 0:
            self.state_until = max(self.state_until, now + 1.5)     # 打得正開心，先不要換別的事
            self.paw_hit_check(toy, shape, now)
        if want_head:
            if self.box_paw <= 0 and lid_ok_head:
                self.box_sink = max(0.0, self.box_sink - dt * 2.6)
        else:
            self.box_sink = min(1.0, self.box_sink + dt * 1.8)
        self.box_want = "head" if want_head else ("paw" if want_paw else "hide")

    def box_lid_target(self):
        """紙箱蓋子現在該開多大（toys.py 每一格會問）"""
        if self.box_want == "head":
            return BOX_PEEK
        if self.box_want == "paw" or self.box_paw > 0.02:
            return BOX_PAW if self.box_sink > 0.95 else BOX_PEEK
        return 0.0 if self.box_sink >= 0.97 else BOX_PEEK          # 頭縮進去了才蓋上

    PAW_LEN = 50          # 手最長伸多長（畫布單位，從箱子前緣 / 洞口下緣一點開始算）

    def den_screen_x(self, toy, shape):
        if shape is None:
            return toy.center_x()
        return toy.gx(den_center(shape)[0])

    def cursor_near_den(self, toy, shape):
        """滑鼠指標在紙箱開口上方 / 洞口旁邊、手搆得到的地方嗎？"""
        if self.app.scoop_overlays or self.app.place_overlays:
            return False
        cur = QCursor.pos()
        reach = self.PAW_LEN * self.s
        if shape is None:
            dx = cur.x() - toy.center_x()
            dy = toy.gy(BOX_MOUTH_Y) - cur.y()
            return abs(dx) < reach * 0.9 and -6 * toy.sc < dy < reach * 1.1
        cx, cy = den_center(shape)
        dx, dy = cur.x() - toy.gx(cx), cur.y() - toy.gy(cy)
        return math.hypot(dx, dy) < reach and cur.y() < toy.gy(den_rim(shape)) + reach * 0.35

    def den_geom(self, toy, shape):
        """躲的地方在這隻貓的畫布座標裡的位置：(臉的中心 x, 下巴靠著的 y, 洞口形狀或 None)"""
        s = self.s
        if shape is None:
            return (toy.center_x() - self.cx0()) / s, (toy.gy(BOX_RIM_Y) - self.cy0()) / s, None
        cx, _ = den_center(shape)
        k = toy.sc / s
        dx = (toy.fx + (toy.sp["w"] * toy.sc if toy.flip else 0) - self.cx0()) / s
        clip = QTransform(-k if toy.flip else k, 0, 0, k, dx, (toy.fy - self.cy0()) / s).map(den_path(shape))
        return (toy.gx(cx) - self.cx0()) / s, (toy.gy(den_rim(shape)) - self.cy0()) / s, clip

    def den_paw_geom(self, toy, shape, t):
        """伸出來的手：(肩膀, 爪子尖, 揮的力道)，畫布座標。往滑鼠的方向一下一下地揮"""
        cx, rim_y, clip = self.den_geom(toy, shape)
        cur = self.local(QCursor.pos())
        mx, my = cur.x() / self.s, cur.y() / self.s
        if shape is None:                         # 紙箱：從蓋子中間的縫往上伸
            sx, sy, lim = cx, rim_y + 6, 38.0
        else:                                     # 貓屋：從洞口往外伸，往旁邊、往下一點都可以
            sx, sy, lim = cx, rim_y - 5, 115.0
        ang = math.degrees(math.atan2(mx - sx, sy - my))           # 0 = 正上方，往右是正的
        ang = max(-lim, min(lim, ang))
        swat = max(0.0, math.sin(t * 9.0)) ** 0.6                  # 一下一下往外揮
        ang += 12 * math.sin(t * 9.0 - 0.9)
        dist = math.hypot(mx - sx, my - sy)
        full = min(self.PAW_LEN, dist + 8)
        L = 6 + max(0.0, full - 6) * self.box_paw * (0.45 + 0.55 * swat)
        a = math.radians(ang)
        return (sx, sy), (sx + L * math.sin(a), sy - L * math.cos(a)), swat

    def paw_hit_check(self, toy, shape, now):
        """爪子揮到滑鼠指標了：冒星星、玩具晃一下"""
        if self.box_paw < 0.9 or now < self.paw_next_hit:
            return
        _, (tx, ty), swat = self.den_paw_geom(toy, shape, now - self.t0)
        cur = self.local(QCursor.pos())
        if swat > 0.85 and math.hypot(cur.x() / self.s - tx, cur.y() / self.s - ty) < 12:
            self.paw_next_hit = now + 0.55
            toy.hit(1, 0.35)
            self.particles.append([tx * self.s + random.uniform(-6, 6) * self.s, ty * self.s, 18 * self.s,
                                   now + 0.9, "✦", QColor("#f2b134")])
            if random.random() < 0.25:
                self.say(random.choice(["喵！", "抓到了！", "（啪）", "嘿！"]), 0.9)

    def den_rig(self, toy, shape, t, eyes, mouth):
        """躲著的時候：只畫正面的頭（水平置中在箱子 / 洞口），滑鼠靠近時加一隻伸出來的手"""
        cx, rim_y, clip = self.den_geom(toy, shape)
        paw = None
        if self.box_paw > 0.01:
            sh, tip, _ = self.den_paw_geom(toy, shape, t)
            paw = (sh, tip)
        rig = rig_boxhead(self.look, t, cx, rim_y, self.box_sink, paw, clip)
        if self.state == "sleep":
            eyes, mouth = "closed", "normal"
            rig.look = (0.0, 0.0)
        elif self.state == "toy" and self.toy_act and self.toy_act["act"] == "peek":
            rig.look = (math.sin(t * 1.3), 0.1)                     # 探頭：左看右看
            if eyes not in ("blink", "happy"):
                eyes = "wide"
        else:
            cur = self.local(QCursor.pos())
            hx, hy, r = rig.head
            dx, dy = cur.x() / self.s - hx, cur.y() / self.s - hy
            dd = math.hypot(dx, dy)
            rig.look = (dx / dd, dy / dd) if dd > 1 else (0.0, 0.0)
        if eyes:
            rig.eyes = eyes
        rig.mouth = mouth
        return rig

    def emote_wants_head(self):
        """剛跳進箱子說話時，先讓頭露出來把話說完"""
        return bool(self.emote) and time.monotonic() - self.state_start < 1.2 and self.state == "sit"

    def toy_pose(self, t):
        """玩玩具時用哪個姿勢：回傳 (pose, amount, extra, 眼睛看的方向, 眼睛)"""
        a = self.toy_act
        act = a["act"]
        forward = (0.95, 0.25)
        if act == "feed":
            if a.get("phase") == "wait":
                return "sit", 1.0, None, (0.6, 0.6), "wide"
            kind = a["toy"].sp["act"]
            if self.is_rp():                                   # 小貓熊：坐著用手抓來吃／沾水舔
                return ("rp_drink" if kind == "lick" else "rp_eat"), 1.0, None, forward, None
            if kind == "lick":
                return "lick", 1.0, None, forward, None
            return "sniff", 1.0, None, (0.9, 0.7), "closed" if kind == "eat" else None
        if act == "wear":
            if a.get("on"):                                   # 低頭鑽進衣服裡
                return "sniff", 1.0, None, (0.9, 0.8), "closed"
            e = time.monotonic() - a["t0"]
            return "standup", max(0.0, 1.0 - (e - 0.9) * 1.2), {"slim": 0.8, "arm": 0.62}, forward, "happy"
        if act == "plush":
            pose = self.plush_pose(a)
            ph = a.get("phase")
            eyes = "grumpy" if ph == "tug" and a.get("role") == "b" else ("wide" if ph in ("grab", "tug") else None)
            return pose, 1.0, None, forward, eyes
        if act == "line":                                     # 大砲排隊：走過去／往前補位時走路，到了坐著等
            if a.get("moving"):
                return ("run" if a.get("fast") else "walk"), 1.0, None, forward, None
            return "sit", 1.0, None, (0.9, -0.3), "wide" if a.get("first") else None
        if act == "cannon":
            if a.get("phase") == "hop":
                return "leap", 1.0, None, (0.9, -0.5), "wide"
            return "crouch", 1.0, None, (0.9, -0.6), "wide"
        if act == "scratch":
            return "box", 0.85, {"swipe": math.sin(t * 16)}, (0.9, -0.2), "happy"
        if act == "swat":
            return "box", a.get("amt", 0.0) * 0.9, {"swipe": math.sin(t * 18)}, (0.7, -0.7), "wide"
        if act in ("eat", "drink", "nibble"):
            if self.is_rp():
                return ("rp_drink" if act == "drink" else "rp_eat"), 1.0, None, forward, None
            return "sniff", 1.0, None, (0.9, 0.7), "closed" if act == "eat" else None
        if act == "knead":
            return "walk", 1.0, None, forward, "happy"
        if act == "bubble":
            if a.get("phase") == "look":
                return "sit", 1.0, None, (0.4, -0.95), "wide"
            return "box", a.get("amt", 0.0) * 0.9, {"swipe": math.sin(t * 18)}, (0.6, -0.8), "wide"
        if act == "watch":
            lv = self.fish_look(a["toy"])
            if a.get("amt", 0.0) > 0.05:
                return "box", a["amt"], {"swipe": math.sin(t * 14)}, lv, "wide"
            return "sit", 1.0, None, lv, ("wide" if a["toy"].st.get("scare", 0) > 0.3 else None)
        if act == "chatter":                                     # 盯著小鳥、下巴抖抖抖
            toy = a["toy"]
            b, d = toy.st.get("bird"), toy.st.get("bird_dir", 1)
            u = ((time.monotonic() - toy.t0) - b) / 3.2 if b is not None else 0.5
            bx = toy.gx(-12 + u * 152 if d > 0 else 140 - u * 152)
            lx = 1.0 if bx > self.center_x() else -1.0
            return "sit", 1.0, None, ((lx if self.facing_right else -lx) * 0.8, -0.6), "wide"
        if act == "robotride":
            return "sit", 1.0, None, forward, ("happy" if a["toy"].st.get("moving") else None)
        if act == "ride":
            if a.get("phase") == "kick":
                return "walk", 1.0, None, forward, "happy"
            return "sit", 1.0, None, forward, ("happy" if a.get("phase") == "glide" else "wide")
        if act == "swing":
            return "sit", 1.0, None, forward, "happy"
        if act == "bounce":                                      # 站在墊子上 → 彈上去腳張開 → 落下來（姿勢平順變化）
            g = a.get("g", 0.0)
            return "bounce", math.sin(math.pi * g) ** 0.7, None, forward, "happy"
        if act == "slide":
            if a.get("phase") == "ready":
                return ("walk" if abs(self.fx - (a["toy"].gx(160) - MIRROR_X * self.s)) > 3 * self.s else "sit"), \
                    1.0, None, (0.8, 0.6), "wide"
            return "sit", 1.0, None, forward, ("wide" if a.get("phase") == "slide" else "happy")
        if act == "wheel":                                       # 原地狂奔（快的時候用跑步、慢的時候用走路）
            return ("run" if a.get("k", 0) > 0.45 else "walk"), 1.0, None, forward, \
                ("happy" if a.get("k", 0) > 0.9 else None)
        if act == "bask":
            k = self.stage_amount(0.8, 1.1, 0.8)
            return "stretch", k, None, forward, None
        if act == "peek":
            return "sit", 1.0, None, (math.sin(t * 1.3), -0.2), "wide"
        if act == "bat":
            ph = a.get("phase")
            if ph == "crouch":
                return "crouch", 1.0, None, (0.95, 0.5), None
            if ph == "leap":
                return "leap", 1.0, None, (0.95, 0.5), "wide"
            if ph == "chase":
                return "run", 1.0, None, forward, None
            return "sit", 1.0, None, (0.95, 0.5), "wide"
        if act == "tunnel":
            if a.get("phase") == "hide":
                return "crouch", 1.0, None, forward, None
            return "run", 1.0, None, forward, None
        return "sit", 1.0, None, None, None

    # ---------------------------------------------------------------- 便便
    def start_poop(self):
        self.queue = []
        self.after_walk = None
        self.set_state("poop", 5.2)
        self.poop_done = False
        self.say(random.choice(["嗯…", "嗯嗯…", "（用力）"]), 2.0, mouth=False)

    def poop_tick(self, now):
        self.fy = self.floor_y()
        e = now - self.state_start
        if e < 2.4:                                   # 蹲著用力，身體抖抖
            self.ox = math.sin(e * 45) * 0.7 * self.s
        elif not self.poop_done:
            self.poop_done = True
            self.ox = 0.0
            box = self.surface_toy()
            if box is not None and box.kind == "litter":    # 大在貓砂盆裡
                box.st["poops"] = box.st.get("poops", 0) + 1
                self.app.save_soon()
                self.say("（撥撥沙）", 1.0, mouth=False)
                if box.st["poops"] > 5:
                    self.poop_done = "said"
                    self.say(random.choice(["好臭喔…快鏟啦！", "貓砂盆滿了啦！"]), 2.2, icon="angry")
            else:
                back = -1 if self.facing_right else 1
                self.app.add_poop(self.center_x() + back * 30 * self.s, self.look.size)
                self.say("噗～", 1.0, mouth=False)
            self.facing_right = not self.facing_right      # 轉過去聞一聞
        elif e > 3.6 and self.poop_done != "said":
            self.poop_done = "said"
            self.facing_right = not self.facing_right
            self.say(random.choice(["舒暢～♪", "好輕鬆喵", "鏟屎官～交給你了！"]), 2.0)
            self.happy_until = now + 1.5
        if now > self.state_until:
            self.ox = 0.0
            self.set_state("sit", self.rest())

    # ---------------------------------------------------------------- 主迴圈
    def tick(self):
        now = time.monotonic()
        dt = min(0.1, now - self.last_tick)
        self.last_tick = now
        self.box_tick(dt)
        cur = QCursor.pos()
        d = math.hypot(cur.x() - self.last_cursor.x(), cur.y() - self.last_cursor.y())
        self.cursor_speed = 0.7 * self.cursor_speed + 0.3 * (d / max(dt, 1e-3))
        self.last_cursor = cur
        idle = self.app.idle

        self.bird_watch(now)
        self.pet_track(now, cur)
        self.bite_check(now, cur)
        ins = self.inside_toy()                     # 進出城堡：重新排前後
        if ins is not self._inside:
            self._inside = ins
            self.app.restack()
        # 站在視窗上：視窗移動就跟著移動，視窗不見或被蓋住就掉下來
        if self.surface and self.state not in ("drag", "bite", "fall", "jump", "flip", "flip_prep", "climb", "climb_down", "shot", "edge_down"):
            plat = self.app.platform(self.surface)
            if plat is None:
                was_sleeping = self.state == "sleep"
                self.start_fall()
                self.say("喵！？" if was_sleeping else random.choice(["哇！", "喵嗚！"]), 1.2)
            else:
                if plat["wl"] != self.surface_wl:
                    delta = plat["wl"] - self.surface_wl
                    self.fx += delta
                    if self.target_x is not None:
                        self.target_x += delta
                    self.surface_wl = plat["wl"]
                cx = self.center_x()
                if not (plat["x1"] - 4 <= cx <= plat["x2"] + 4) and len(plat.get("group", ())) > 1:
                    nb = [self.app.platform(h) for h in plat["group"] if h != plat["hwnd"]]
                    nb = [q for q in nb if q and q["x1"] - 4 <= cx <= q["x2"] + 4]
                    if nb:                                       # 走到旁邊靠在一起的平台上：改站那一塊
                        plat = nb[0]
                        self.surface = plat["hwnd"]
                        self.surface_wl = plat["wl"]
                if self.is_robot_plat(plat):                  # 坐在掃地機器人上：永遠在正中間
                    self.fx = (plat["x1"] + plat["x2"]) / 2 - MIRROR_X * self.s
                elif not (plat["x1"] - 4 <= self.center_x() <= plat["x2"] + 4):
                    self.start_fall(vx=(1 if self.facing_right else -1) * 60 * self.s)

        # 你離開電腦 -> 睡覺；回來 -> 醒來
        if self.state in ("sit", "walk", "groom", "social", "toy", "run") and idle > self.app.cfg["sleep_after"]:
            if self.want_sleep and now > self.want_sleep[1]:          # 走了很久還沒到：再找一次，真的到不了才原地睡
                self.want_sleep = None
                if self.sleep_retry or not self.go_bed("idle"):
                    self.sleep_retry = False
                    self.go_sleep("idle")
                else:
                    self.sleep_retry = True
            elif not self.want_sleep:
                if self.state == "toy" and self.toy_act and self.toy_act["act"] in ("knead", "bask"):
                    pass                                              # 已經在毯子、陽光上，踩完就睡
                else:
                    self.sleepy("idle")
        if self.state == "sleep" and self.surface_cluttered():    # 睡覺的平台被放了東西：醒來換地方睡
            reason = self.sleep_reason or "nap"
            self.say("喵？！", 1.0)
            self.set_state("sit", 0.4)
            self.sleepy(reason)                                   # 換一個能睡的地方（都沒有才睡地板）
        if (self.state == "sleep" and not self.sleep_belly and not self.plush_sleep
                and now > getattr(self, "roll_at", now + 1)):
            self.roll_at = now + random.uniform(20, 45)
            if random.random() < 0.35 and self.can_sleep_belly():      # 睡著睡著翻成仰躺
                self.sleep_belly = True
                if random.random() < 0.6:
                    self.say(random.choice(["（翻身）", "（翻肚子）", "呼嚕…"]), 1.4, mouth=False)
        if self.state == "sleep":
            if self.sleep_reason == "idle" and idle < 1.0:
                self.wake(random.choice(["喵～", "喵？", "哈啊～"]))
            elif self.sleep_reason == "nap" and now > self.state_until:
                self.wake("喵～")

        # 你在打字 -> 跟著一起打字
        if self.app.cfg.get("type_along", True):
            # 正在玩玩具（去玩的路上、待在貓跳台/紙箱/貓窩裡也算）的貓不會被打斷，其他的貓才跟著打字
            if (self.app.typing and self.state in ("sit", "walk", "groom", "yawn", "stretch", "social")
                    and self.toy_claim() is None):
                self.after_walk = None
                self.queue = []
                self.set_state("type")
            if self.state == "type":
                for _ in range(self.app.key_strikes):
                    self.strike(now)
                if now - self.app.last_key_time > 2.5:
                    self.set_state("sit", random.uniform(2, 5))
        elif self.state == "type":
            self.set_state("sit", 2)

        self.hunger_tick(now, dt)
        self.thirst_tick(now, dt)

        # 滑鼠在附近快速晃動 -> 追過去
        feet = self.fy + GROUND_Y * self.s
        near = abs(cur.x() - self.center_x()) < 260 * self.s and feet - 220 * self.s < cur.y() < feet + 40 * self.s
        if (near and self.cursor_speed > 900 and self.state in ("sit", "walk", "groom") and now > self.chase_cooldown
                and not self.underMouse() and self.den() is None
                and now - self.pet_seen > 3):                          # 正在被摸：不追滑鼠
            self.chase_cooldown = now + 4
            if self.is_rp():                                   # 小貓熊：嚇一跳，站起來舉手嚇回去
                if random.random() < 0.7:
                    self.facing_right = cur.x() > self.center_x()
                    self.start_standup(["呼！嘎！", "嘎！", "（嚇一跳）", "不要過來！"])
            elif random.random() < 0.6:
                self.go_to(cur.x(), run=True, after=("chase",))   # 追滑鼠指標（追到了有一半機率咬住）
                self.say("！", 0.8, mouth=False)

        st = self.state
        floor = self.floor_y()
        if st in ("walk", "run"):
            speed = (180 if st == "run" else (42 if self.is_rp() else 55)) * self.s
            lo, hi = self.x_bounds()
            if st == "run" and not (self.after_walk and self.after_walk[0] in ("social", "toy", "tug", "plush_sleep")):
                self.target_x = max(lo, min(hi, cur.x() - MIRROR_X * self.s))
            dx = self.target_x - self.fx
            behind = self.room is not None and abs(self.depth_target - self.depth) > 1.5   # 錄影室：左右到了、前後還沒到那一排
            if behind and abs(dx) < max(4, speed * dt) and now <= self.state_until:
                self.phase += speed * 0.8 * dt / (self.s * (9 if st == "walk" else 12))   # 往前／往後走（depth_step 在移）
                self.fy = floor
            elif abs(dx) < max(4, speed * dt) or now > self.state_until:
                after = self.after_walk
                self.after_walk = None
                self.set_state("sit", self.rest())
                if after and after[0] == "jump":
                    plat = self.app.platform(after[1])
                    if plat and self.plat_ok(plat):
                        land = self.land_x(plat, after[2])
                        self.state_until = now + 0.35      # 蹲一下再跳
                        self.after_walk = ("jump_now", plat["hwnd"], land)
                        self.facing_right = land > self.center_x()
                elif after and after[0] == "climb":
                    self.start_cling(after[1], after[2])
                elif after and after[0] == "climb_down":
                    self.start_climb_down(after[1], after[2])
                elif after and after[0] == "remind":
                    self.start_remind(after[1])
                elif after and after[0] == "social":
                    self.begin_social(after[1], after[2])
                elif after and after[0] == "toy":
                    self.begin_toy(after[1], after[2], after[3])
                elif after and after[0] == "plush_sleep":
                    self.begin_plush_sleep(after[1], after[2], after[3], after[4])
                elif after and after[0] == "tug":
                    self.begin_tug(after[1], after[2])
                elif after and after[0] == "chase" and self.caught_cursor(now, cur, abs(dx) < max(4, speed * dt)):
                    pass
                elif st == "run":
                    self.say(random.choice(["喵！", "喵嗚～", "抓到了！"]))
            else:
                self.facing_right = dx > 0
                step = math.copysign(speed * dt, dx)
                self.fx = max(lo, min(hi, self.fx + step))
                self.phase += abs(step) / (self.s * (9 if st == "walk" else 12))
            self.fy = floor
        elif st == "social":
            self.social_tick(now, dt)
        elif st == "toy":
            self.toy_tick(now, dt)
        elif st == "poop":
            self.poop_tick(now)
        elif st == "flip_prep":
            self.fy = floor
            if now > self.state_until:
                self.launch_flip()
        elif st == "flip":
            e = now - self.state_start
            lo, hi = self.x_bounds()
            self.fx = max(lo, min(hi, self.fx + self.vx * dt))
            if e >= self.flip_T:
                self.fy = self.floor_y()
                self.set_state("sit", random.uniform(2.5, 5))
                if random.random() < 0.5:
                    self.say(random.choice(["噠啦～！", "10 分！", "帥吧？", "喵哈！"]), 1.8)
            else:
                g = 2200 * self.s
                self.fy = self.flip_y0 + self.flip_vy0 * e + 0.5 * g * e * e
        elif st == "starve":
            self.fy = floor
        elif st in ("sit", "groom", "yawn", "stretch", "sleep", "type", "remind", "standup", "pet", "belly", "swatcur"):
            self.fy = floor
            if st == "swatcur":
                self.swatcur_tick(now, cur)
            if st == "sit" and self.after_walk and self.after_walk[0] == "jump_now" and now > self.state_until:
                _, hwnd, land = self.after_walk
                self.after_walk = None
                plat = self.app.platform(hwnd)
                if plat and self.plat_ok(plat):
                    self.start_jump(plat, self.land_x(plat, land))
            elif st not in ("sleep", "type") and now > self.state_until:
                if st == "sit":
                    self.choose_next(now)
                elif st == "remind":
                    self.end_remind(praised=False)
                elif st == "belly":
                    self.end_belly(now)
                elif st == "swatcur":
                    self.set_state("sit", random.uniform(3, 5))
                    self.say(random.choice(["哼！", "知道厲害了吧", "（甩甩手）"]), 1.4)
                else:
                    self.set_state("sit", self.rest() if not self.queue else 0.2)
        elif st == "bite":
            self.bite_tick(now, dt, cur)
        elif st == "shot":
            self.shot_tick(now, dt)
        elif st == "edge_down":
            self.edge_tick(now, dt)
        elif st == "drag":
            pos = cur - self.grab_offset
            self.fx, self.fy = float(pos.x()), float(pos.y())
            self.drag_hist = [h for h in self.drag_hist if now - h[0] < 0.12] + [(now, cur.x(), cur.y())]
            vx = 0
            if len(self.drag_hist) > 1:
                (t1, x1, _), (t2, x2, _) = self.drag_hist[0], self.drag_hist[-1]
                vx = (x2 - x1) / max(t2 - t1, 1e-3)
            self.swing += (max(-28, min(28, -vx * 0.03)) - self.swing) * 0.25
        elif st == "jump":
            j = self.jump
            u = (now - j["t0"]) / j["T"]
            plat = self.app.platform(j["hwnd"])
            if plat is None:                      # 目標視窗跑掉了
                self.start_fall(vx=(j["x1"] - j["x0"]) / j["T"], vy=0)
            elif j.get("mode") == "cling":
                if u >= 1:
                    self.climb = dict(hwnd=j["hwnd"], side=j["side"], y=j["cy"], top=plat["y"])
                    self.set_state("climb")
                else:
                    self.fx = j["x0"] + (j["x1"] - j["x0"]) * u
                    self.fy = j["y0"] + (j["y1"] - j["y0"]) * u - 4 * j["H"] * u * (1 - u)
            elif u >= 1:
                self.fx = j["x1"]
                self.fy = plat["y"] - GROUND_Y * self.s
                self.surface = plat["hwnd"]
                self.surface_wl = plat["wl"]
                self.set_state("sit", random.uniform(2, 5))
                if plat.get("toy"):
                    self.landed_on_toy(plat)
                elif random.random() < 0.35:
                    self.say(random.choice(["登頂！", "這裡視野真好", "喵♪"]), 1.8)
            else:
                y1 = plat["y"] - GROUND_Y * self.s
                self.fx = j["x0"] + (j["x1"] - j["x0"]) * u
                self.fy = j["y0"] + (y1 - j["y0"]) * u - 4 * j["H"] * u * (1 - u)
        elif st == "climb":
            c = self.climb
            plat = self.app.platform(c["hwnd"]) if c else None
            if plat is None:
                self.climb = None
                self.start_fall(vx=(-1 if self.facing_right else 1) * 80 * self.s)
                self.say("哇啊！", 1.2)
            else:
                if plat["y"] != c["top"]:          # 視窗上下移動，跟著移動
                    c["y"] += plat["y"] - c["top"]
                    c["top"] = plat["y"]
                step = 75 * self.s * dt
                c["y"] -= step
                self.phase += step / (self.s * 7)
                edge = plat["wl"] if c["side"] == "left" else plat["wr"]
                self.fx, self.fy = self.climb_pos(edge, c["side"], c["y"])
                if c["y"] <= plat["y"] + 14 * self.s:
                    self.finish_climb(plat)
        elif st == "climb_down":
            c = self.climb_dn
            plat = self.app.platform(c["hwnd"]) if c else None
            if plat is not None and plat["y"] != c["top"]:     # 視窗上下移動，跟著移動
                c["y"] += plat["y"] - c["top"]
                c["top"] = plat["y"]
            ground_feet = self.ground_y() + GROUND_Y * self.s
            if plat is None:
                self.climb_dn = None
                self.start_fall()
            else:
                step = 60 * self.s * dt
                c["y"] += step
                self.phase += step / (self.s * 7)
                edge = plat["wl"] if c["side"] == "left" else plat["wr"]
                self.fx, self.fy = self.climb_pos(edge, c["side"], c["y"])
                if c["y"] + 45 * self.s >= ground_feet or c["y"] >= plat["wb"] - 10 * self.s:
                    self.climb_dn = None                    # 快到地面（或爬到視窗底）：翻過來落地
                    self.facing_right = c["side"] == "right"     # 面向離開視窗的方向
                    self.start_fall(0, 0, ignore=c["hwnd"])
        elif st == "fall":
            prev_feet = self.fy + GROUND_Y * self.s
            self.vy += 2200 * self.s * dt
            self.fx += self.vx * dt
            self.vx *= 0.985
            self.fy += self.vy * dt
            geo = self.screen_geo()
            lo, hi = geo.left() - 20 * self.s, geo.right() - CANVAS_W * self.s + 20 * self.s
            if self.fx < lo or self.fx > hi:
                self.fx = max(lo, min(hi, self.fx))
                self.vx = -self.vx * 0.5
                self.facing_right = self.vx > 0
            new_feet = self.fy + GROUND_Y * self.s
            landed = None
            if self.vy > 0:
                for p in self.app.platforms:
                    if p["hwnd"] == self.ignore_plat:
                        continue
                    if (prev_feet - 1 <= p["y"] <= new_feet and p["x1"] + 10 <= self.center_x() <= p["x2"] - 10
                            and self.plat_ok(p)):
                        landed = p
                        break
            ground = self.ground_y()
            if landed or self.fy >= ground:
                if landed:
                    self.fy = landed["y"] - GROUND_Y * self.s
                    self.surface = landed["hwnd"]
                    self.surface_wl = landed["wl"]
                    if landed.get("toy"):
                        self.app.restack()
                else:
                    self.fy = ground
                    self.surface = None
                if self.vy > 900 * self.s:
                    self.say(random.choice(["喵嗚！", "！", "好險…"]))
                self.vy = 0
                self.set_state("sit", random.uniform(3, 6))
                dragged, self.was_dragged = self.was_dragged, False
                if dragged and self.is_rp() and not self.pending_toy and not self.pending_sleep \
                        and random.random() < 0.6:            # 小貓熊被抓起來放下：站起來抗議
                    self.start_standup(["呼！嘎！", "不要抓我！", "（生氣）", "嘎！"])
                elif self.pending_chase:
                    self.pending_chase = False
                    if not self.surface:
                        self.go_to(cur.x(), run=True)
                elif self.pending_toy:
                    toy, act = self.pending_toy
                    self.pending_toy = None
                    if not self.surface:
                        self.play_with(toy, act, manual=True)
                elif self.pending_sleep:                  # 從堆了東西的平台跳下來：找別的地方睡
                    reason = self.pending_sleep
                    self.pending_sleep = None
                    if not self.surface_cluttered():
                        self.sleepy(reason)

        # 粒子（愛心、Zzz）
        if self.state == "sleep" and now > self.next_particle:
            self.spawn("z", QColor("#7f8fb5"))
            self.next_particle = now + 1.1
        if now < self.happy_until and now > self.next_particle:
            self.spawn("♥", QColor("#ff6f91"))
            self.next_particle = now + 0.35
        self.particles = [pt for pt in self.particles if pt[3] > now]
        for pt in self.particles:
            pt[1] -= pt[2] * dt
            pt[0] += math.sin((now + pt[1]) * 3) * 6 * dt

        if self.emote and now > self.emote[1]:
            self.emote = None
        if now > self.blink_at + 0.14:
            self.blink_at = now + random.uniform(2.5, 6)

        oy = self.FLIP_LIFT * self.s if self.state == "flip" else 0
        self.place(self.fx + self.ox, self.fy + oy)
        self.update()

    def spawn(self, text, color):
        rig = self.current_rig()
        a = head_anchor(rig, self.s, not self.facing_right)
        x = a.x() + random.uniform(-8, 14) * self.s
        self.particles.append([x, a.y() + 10 * self.s, 16 * self.s, time.monotonic() + 1.6, text, color])

    # ---------------------------------------------------------------- 畫面
    def current_rig(self):
        now = time.monotonic()
        t = now - self.t0
        cur = QCursor.pos()
        local = self.local(cur)
        dx, dy = local.x() - CANVAS_W * self.s * 0.6, local.y() - CANVAS_H * self.s * 0.45
        dist = math.hypot(dx, dy)
        look = (0.0, 0.0)
        if 1 < dist < 900 * self.s:
            look = (dx / dist, dy / dist)
            if not self.facing_right:
                look = (-look[0], look[1])

        happy = now < self.happy_until
        eyes = None
        if happy:
            eyes = "happy"
        elif self.blink_at <= now <= self.blink_at + 0.14:
            eyes = "blink"
        mouth = "open" if now < self.mouth_until else ("happy" if happy else "normal")

        st = self.state
        amount = 1.0
        pose = {"sit": "sit", "walk": "walk", "run": "run", "sleep": "sleep", "drag": "hang",
                "fall": "leap", "jump": "leap", "groom": "groom", "yawn": "yawn", "stretch": "stretch",
                "type": "type", "remind": "sit", "flip": "flip", "flip_prep": "stretch",
                "climb": "climb", "social": "sit", "toy": "sit", "poop": "sit",
                "starve": "sleep", "standup": "standup", "climb_down": "climb_down", "bite": "standup", "pet": "standup",
                "belly": "belly_up", "swatcur": "box", "shot": "standup", "edge_down": "climb"}[st]
        if st == "flip_prep":
            amount = 0.3
        elif st == "flip":
            amount = self.flip_angle()
        extra = None
        if st == "type":
            extra = {"L": max(0.0, 1 - (now - self.press["L"]) / 0.16),
                     "R": max(0.0, 1 - (now - self.press["R"]) / 0.16),
                     "kL": self.keys["L"], "kR": self.keys["R"], "look": (0.0, 0.9)}
        elif st == "remind" and self.remind_kind == "move":
            pose = "stretch"
            amount = 0.5 - 0.5 * math.cos((now - self.state_start) * 2.4)
        if (st == "social" and self.soc) or (st == "toy" and self.toy_act):
            pose, amount, extra, look2, eyes2 = (self.social_pose(t) if st == "social" else self.toy_pose(t))
            if look2 is not None:
                look = look2
            if eyes2 and eyes != "blink":
                eyes = eyes2
        if st == "sleep" and self.plush_sleep:                  # 抱著娃娃睡
            pose = "belly_up" if self.plush_sleep[1] == "hug" else "sleep"
            if pose == "belly_up":                               # 抱著娃娃仰躺：參考圖品種用向量身體（手才抱得到娃娃）
                extra = dict(extra or {}, hug=True)
        elif st == "sleep" and self.sleep_belly:                # 摸完肚子：仰躺著繼續睡
            pose = "belly_up"
        elif st == "sleep" and self.is_rp() and self.surface:     # 小貓熊在高處：整隻趴平納涼（貓窩、吊床裡還是縮成一團）
            tk = self.surface_toy()
            if tk is None or tk.kind not in ("box", "bed", "hammock", "cushion", "perch"):
                pose = "rp_sprawl"
        if st == "poop":
            e = now - self.state_start
            if e < 2.4:
                eyes = "closed" if eyes != "blink" else eyes
            elif e < 3.6:
                pose, look = "sniff", (0.9, 0.6)
            else:
                eyes = "happy"
        if st == "yawn":
            amount = self.stage_amount(0.45, 0.7, 0.5)
        elif st == "stretch":
            amount = self.stage_amount(0.8, 1.1, 0.8)
        elif st == "standup":
            amount = self.stage_amount(0.35, max(0.2, self.state_until - self.state_start - 0.8), 0.45)
        elif st == "pet":                                # 被摸摸：站起來讓你摸（舒服就仰頭陶醉，逆毛就不爽）
            if self.pet_no_until > now:
                amount = 0.3
                eyes, mouth = "grumpy", "open"
                extra = {"face_up": 0.0}
            else:
                amount = 0.0
                eyes, mouth = ("closed" if int(now * 0.7) % 5 else "happy"), "happy"
                extra = {"face_up": 1.0}
        elif st == "belly":                              # 仰躺讓你摸肚子（逆毛就不爽）
            if self.pet_no_until > now:
                eyes, mouth = "grumpy", "open"
            else:
                eyes, mouth = ("closed" if int(now * 0.7) % 5 else "happy"), "happy"
        elif st == "swatcur":                            # 坐起來打滑鼠指標
            e = now - self.swat_rear
            amt = math.sin(math.pi * e / 0.45) if 0 <= e < 0.45 else 0.0
            amount = 0.2 + 0.75 * amt
            extra = {"swipe": math.sin(t * 18)}
            eyes, mouth = "grumpy", ("open" if amt > 0.3 else "normal")
        elif st == "shot":                               # 被射出去：兩手舉高
            amount = 1.0
            eyes, mouth = ("happy" if now < self.happy_until else "wide"), "open"
        elif st == "bite" and self.bite:                 # 咬住指標：手垂著、眼睛睜大、嘴巴咬著
            b = self.bite
            amount = 0.0
            extra = {"slim": 0.72, "arm": 0.62, "face_up": 0.0 if b.get("angry") else 1.0}
            eyes = "grumpy" if b.get("angry") else "wide"  # 生氣咬：不爽的眼神；一般：眼睛睜得大大的
            mouth = "open"
        elif st == "sit" and self.after_walk and self.after_walk[0] == "jump_now":
            pose = "stretch"           # 起跳前壓低身體
            amount = 0.25
        if pose in ("sleep", "lick") or (st == "sleep" and pose == "belly_up"):
            eyes, mouth = "closed", "normal"
        if st == "starve":                 # 趴著、眼睛半開、可憐兮兮
            eyes = "blink" if (t % 5) < 0.2 else "sad"
            mouth = "normal"
        d = self.den()
        if d is not None and st not in self.BOX_BUSY:
            return self.den_rig(d[0], d[1], t, eyes, mouth)
        cs = self.costume
        if cs:                                                    # 穿著造型衣：不坐下（站著）、站起來走路
            if pose in ("walk", "run", "sit"):
                rig = build_rig(self.look, "standup", t, look_vec=look, eyes=eyes, mouth=mouth, amount=0.0,
                                extra={"slim": 0.8, "arm": 0.62})
                rig.cs_sprite = self.phase * (1.6 if pose == "run" else 1.0) if pose != "sit" else None
                rig.cs_head = rig.head
                k = CS.sprite_scale(cs["kind"], rig)              # 泡泡、愛心對準衣服上的臉
                I = CS.INFO[cs["kind"]]
                rig.head = (MIRROR_X + (I["face"][0] - CS.SPRITE_X) * k,
                            GROUND_Y - (I["feet"] - I["face"][1]) * k - 4, rig.head[2] * 1.3)
                rig.no_flip = False
                return rig
            if pose == "groom":                                   # 理毛：站著用兩手洗臉
                pose, amount, extra = "standup", 1.0, {"slim": 0.8, "arm": 0.62}
                eyes = eyes if eyes in ("blink", "happy") else "closed"
            elif pose == "yawn":                                  # 打哈欠：站著仰頭
                amount = self.stage_amount(0.45, 0.7, 0.5) if st == "yawn" else amount
                pose, extra = "standup", {"slim": 0.8, "arm": 0.62, "face_up": amount}
                eyes, mouth = "closed", ("open" if amount > 0.25 else "normal")
                amount = 0.0
        if pose == "sleep" and self.surface:                    # 縮成一團睡覺：在貓窩裡頭維持原本的高度（剛好從窩邊露出來），其他地方頭低到跟身體差不多高
            tk = self.surface_toy()
            if tk is not None and tk.kind == "bed":
                extra = dict(extra or {}, nest=True)
        blook = self.look
        if cs and self.look.b().get("sprite"):            # 參考圖品種穿造型衣：骨架用短毛貓的（長毛的胸毛、蓬尾巴不會從衣服跑出來）
            blook = CatLook(name=self.look.name, breed="shorthair", main_color=self.look.main_color,
                            pattern_color=self.look.pattern_color, eye_color=self.look.eye_color, seed=self.look.seed)
        rig = build_rig(blook, pose, t, phase=self.phase, look_vec=look, eyes=eyes,
                        mouth=mouth, swing=self.swing, amount=amount, extra=extra)
        if cs:
            CS.strip_tail(rig, blook)
            costume_face_only(self.look, rig, t)          # 參考圖品種：衣服就是身體，只露出參考圖的臉
        if st == "toy" and self.toy_act and self.toy_act["act"] == "slide" and self.toy_act.get("ang"):
            rig.rotate = (MIRROR_X, GROUND_Y, self.toy_act["ang"])       # 順著滑道傾斜
        if st == "shot" and self.shot:                                     # 順著飛的方向轉（頭朝前）
            sh = self.shot
            heading = math.degrees(math.atan2(-sh["vy"], abs(sh["vx"])))
            _, bx, by, _, _ = rig.torsos[0]
            rig.rotate = (bx, by, (90 - heading) * (1 if sh["vx"] >= 0 else -1))
            rig.shadow = (MIRROR_X, 0)
        if st == "bite" and self.bite and self.bite["phase"] == "hang":
            rig.rotate = (self.bite["mx"], self.bite["my"], self.bite["ang"])   # 以嘴巴為軸，整隻晃來晃去
        tilt = self.swing_tilt() if self.state not in ("jump", "fall", "drag", "bite") else None
        if tilt:
            rig.rotate = (MIRROR_X, GROUND_Y, tilt)                        # 跟著鞦韆座位傾斜
        if st == "toy" and self.toy_act and self.toy_act["act"] == "chatter" and int(t * 9) % 2 == 0:
            rig.mouth = "open"                                             # 咔咔咔：下巴一直抖
        if st == "toy" and self.toy_act and self.toy_act["act"] == "bounce" and self.toy_act.get("g", 0) > 0:
            rig.shadow = None                                              # 彈在半空中：影子不要跟著飛
        return rig

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.translate(*self.pad())                      # 之後都用畫布座標（視窗比畫布大一圈）
        rig = self.current_rig()
        under = self.under_blanket_rects()
        box = self.in_box() if rig.boxhead else None
        if box is not None:
            # 縮進紙箱裡的頭不要從箱子底下穿出來
            bottom = int(math.floor(box.gy(TOYS["box"]["ground"]) - self.cy0()))
            under.append(QRect(-int(self.pad()[0]) - 1, bottom, self.width() + 2, self.height() - bottom + 1))
        if under:
            # 躺在毯子上時，貓咪低於地面的部分（睡覺時捲在前面的尾巴、影子）不要從毯子下緣漏出來
            px, pt = self.pad()
            clip = QRegion(self.rect().translated(-int(px) - 1, -int(pt) - 1).adjusted(0, 0, 2, 2))
            for r in under:
                clip = clip.subtracted(QRegion(r))
            p.save()
            p.setClipRegion(clip)
        ps = self.plush_sleep if (self.state == "sleep" and self.plush_sleep
                                  and self.app.has_item(self.plush_sleep[0])) else None
        if ps and ps[1] == "lean":
            self.paint_lean(p, rig, ps[0])
        elif self.costume and not self.in_cannon and self.den() is None:
            self.paint_costume(p, rig)
        elif not self.in_cannon:
            paint_cat(p, self.look, rig, self.s, not self.facing_right)
            if ps:
                self.paint_hug(p, ps[0])
        if under:
            p.restore()
        if self.state == "remind" and self.remind_kind == "water":
            self.paint_cup(p)

        now = time.monotonic()
        for x, y, _, until, text, color in self.particles:
            c = QColor(color)
            c.setAlphaF(max(0.0, min(1.0, (until - now) / 0.6)))
            p.setPen(c)
            p.setFont(ui_font((13 if text == "♥" else 12) * self.s))
            p.drawText(QPointF(x, y), text)

        if self.emote:
            self.paint_bubble(p, self.emote[0], head_anchor(rig, self.s, not self.facing_right), self.emote_icon)
        p.end()

    def paint_costume(self, p, rig):
        """穿著造型衣：站著、走路用整張圖；其他動作照原本的姿勢，套上帽子、衣服、尾巴"""
        kind = self.costume["kind"]
        px, pt = self.pad()                               # 先畫在一張透明的圖上，再整隻加一圈黑黑粗粗的外框
        CS.outlined(p, kind, self.size(), p.device().devicePixelRatioF(), QPointF(-px, -pt), None,
                    lambda q: (q.translate(px, pt), self.paint_costume_raw(q, rig)))

    def paint_costume_raw(self, p, rig):
        kind = self.costume["kind"]
        flip = not self.facing_right
        if hasattr(rig, "cs_head"):
            face = rig
            face.head = rig.cs_head
            CS.paint_sprite(p, kind, self.look, face, self.s, flip, rig.cs_sprite)
            return
        fc = QColor(self.look.main_color)
        fur = (fc, fc.darker(160))
        if self.state in ("sleep", "stretch") and not self.surface_toy_is_nest():
            # 躺著的時候：兔兔裝的長耳朵這類垂到地上的東西，平平地貼在地上（不要穿到地板下面）
            p.setClipRect(QRectF(-500, -500, 2000, 500 + (GROUND_Y + 2) * self.s), Qt.IntersectClip)
        for layer in ("back", None, "front"):
            if layer is None:
                paint_cat(p, self.look, rig, self.s, flip)
                continue
            p.save()
            p.scale(self.s, self.s)
            if flip and not rig.no_flip:
                p.translate(2 * MIRROR_X, 0)
                p.scale(-1, 1)
            if layer == "back":
                CS.paint_back(p, kind, rig)
            else:
                CS.paint_front(p, kind, rig, fur)
            p.restore()

    def surface_toy_is_nest(self):
        """躺在貓窩、紙箱這類會被前面那片擋住的地方（那裡本來就會被遮住，不用另外裁）"""
        t = self.surface_toy() if self.surface else None
        return t is not None and t.kind in ("box", "bed", "hammock")

    def under_blanket_rects(self):
        """毯子下緣以下、跟這隻貓重疊的範圍（視窗座標）。貓咪不在地上時回傳空的"""
        if self.surface is not None or self.state in ("drag", "bite", "fall", "jump", "flip", "flip_prep", "climb", "climb_down", "shot", "edge_down"):
            return []
        wx, wy = self.cx0(), self.cy0()
        feet = wy + GROUND_Y * self.s
        out = []
        for t in self.app.toys:
            if t.kind != "blanket" or t.airborne or t.dragging:
                continue
            g = t.y() + t.sp["ground"] * t.sc
            if abs(feet - g) > 3 + 2 * self.s:
                continue
            x1, x2 = t.x() - wx, t.x() + t.width() - wx
            if x2 <= -self.pad()[0] or x1 >= self.width():
                continue
            top = int(math.floor(g - wy + 0.5))
            out.append(QRect(int(math.floor(x1)), top, int(math.ceil(x2 - x1)) + 1, self.height() - top + 1))
        return out

    def paint_bubble(self, p, text, anchor, icon=None):
        p.setFont(ui_font(11 * self.s))
        fm = p.fontMetrics()
        isz = fm.height() * 1.25 if icon else 0
        w = fm.horizontalAdvance(text) + 12 * self.s + (isz + 3 * self.s if icon else 0)
        h = fm.height() + 6 * self.s
        px, pt = self.pad()
        x = max(2 - px, min(self.width() - px - w - 2, anchor.x() - w / 2))
        y = max(2 - pt, anchor.y() - h - 4 * self.s)
        path = QPainterPath()
        path.addRoundedRect(QRectF(x, y, w, h), h / 2, h / 2)
        tail = QPainterPath()
        tx = max(x + 8, min(x + w - 8, anchor.x()))
        tail.moveTo(tx - 4 * self.s, y + h - 1)
        tail.lineTo(tx, y + h + 5 * self.s)
        tail.lineTo(tx + 4 * self.s, y + h - 1)
        path = path.united(tail)
        p.setPen(QPen(QColor("#5b4a44"), 1.2))
        p.setBrush(QColor(255, 255, 255, 240))
        p.drawPath(path)
        p.setPen(QColor("#3a2c28"))
        if icon:
            paint_mood_icon(p, icon, QRectF(x + 6 * self.s, y + (h - isz) / 2, isz, isz),
                            time.monotonic() - self.t0)
            p.setPen(QColor("#3a2c28"))
            p.drawText(QRectF(x + isz + 6 * self.s, y, w - isz - 6 * self.s, h), Qt.AlignCenter, text)
        else:
            p.drawText(QRectF(x, y, w, h), Qt.AlignCenter, text)

    # ---------------------------------------------------------------- 滑鼠互動
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.press_pos = e.globalPosition().toPoint()
            self.grab_offset = self.press_pos - QPoint(int(round(self.fx)), int(round(self.fy)))   # 抓住的點對準畫布（視窗有多開的邊，不能用視窗的位置）
        elif e.button() == Qt.RightButton:
            self.app.show_cat_menu(self, e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        g = e.globalPosition().toPoint()
        if self.press_pos is not None and (e.buttons() & Qt.LeftButton):
            if self.state != "drag" and (g - self.press_pos).manhattanLength() > 6:
                if self.state == "bite":                       # 咬著的時候被抓走：放開
                    self.bite = None
                    self.app.biter = None
                    self.bite_cooldown = time.monotonic() + 40
                self.surface = None
                self.queue = []
                self.set_state("drag")
                self.swing = 0
                self.drag_hist = []
                self.say(random.choice(["喵？！", "放我下來～", "喵嗚"]), 1.5)
            return
        # 沒按鍵在貓身上滑過去 = 摸摸：改在 tick 裡用游標位置判斷（pet_track），滑鼠在貓咪透明的地方也算

    # ------------------------------------------------------------ 順毛／逆毛
    PET_STAND_AFTER = 2              # 順毛摸幾下就站起來讓你摸
    PET_MAX_SPEED = 1100             # 滑鼠比這個快（像素/秒）就是「掃過去」，不算摸
    PET_HOVER_SECS = 3.0             # 指標要在貓咪身上停幾秒，才開始算摸摸
    PET_BITE_AFTER = 3               # 逆毛摸幾下（10 秒內）就咬住指標

    PET_BUSY = ("drag", "bite", "fall", "jump", "flip", "flip_prep", "climb", "climb_down", "shot", "edge_down", "toy", "social",
                "starve", "remind", "swatcur")
    PET_STAND_OK = ("sit", "walk", "groom", "stretch", "yawn", "standup")   # 停滿 3 秒可以直接站起來讓你摸的狀態
    PURR_TO_BELLY = 3                # 睡覺時被碰到、呼嚕幾次就翻肚子
    BELLY_SWAT_AFTER = 3             # 翻肚子時逆毛幾下就坐起來打指標
    SWAT_SECS = 3.0                  # 打滑鼠指標幾秒

    def pet_track(self, now, cur):
        """每一格看游標：沒按鍵、在貓咪身上移動就是在摸"""
        last, self.pet_last = self.pet_last, cur
        last_t, self.pet_last_t = getattr(self, "pet_last_t", now), now
        self.pet_speed = math.hypot(cur.x() - last.x(), cur.y() - last.y()) / max(now - last_t, 1e-3) \
            if last is not None else 0.0
        if (last is None or self.state in self.PET_BUSY or self.app.biter is not None
                or mouse_down() or self.hidden_now()):
            self.stroke = None
            self.pet_hover = None
            self.pet_armed = False
            return
        if self.state == "sleep":                          # 睡覺：不算停 3 秒，碰到就呼嚕
            self.pet_hover = None
            self.pet_armed = False
            self.stroke = None
            self.sleep_touch(now, cur, last)
            return
        if self.state in ("belly", "pet"):                 # 翻肚子、站著讓你摸：手在身上就直接算（不用再停 3 秒）
            self.pet_armed = self.state == "pet"
            if self.on_pet_body(cur):
                self.pet_seen = now
                self.pet_off = None
                if self.state == "pet":
                    self.state_until = max(self.state_until, now + 2.5)   # 手還在身上：繼續站著讓你摸
                if cur != last:
                    self.pet_move(now, cur, last)
            else:
                self.stroke = None
            return
        # 指標要先在貓咪身上停 3 秒，才開始算摸摸（離開身上超過半秒就重新計時）
        if self.on_pet_body(cur):
            self.pet_off = None
            if self.pet_hover is None:
                self.pet_hover = now
            if now - self.pet_hover >= self.PET_HOVER_SECS and not self.pet_armed:
                self.pet_armed = True
                self.spawn("♡", QColor("#ff8fab"))             # 小提示：可以摸了
                if self.state in self.PET_STAND_OK and not self.surface_toy():   # 停滿 3 秒：直接站起來讓你順毛
                    self.after_walk = None
                    self.queue = []
                    self.pet_good = 0
                    self.set_state("pet", 4.5)
                    self.say(random.choice(["Yes♪", "摸我♪", "呼嚕呼嚕♪"]), 1.4, mouth=False)
                elif self.state in ("walk", "groom", "stretch", "yawn"):
                    self.after_walk = None
                    self.set_state("sit", random.uniform(4, 8))
        else:
            if self.pet_off is None:
                self.pet_off = now
            if now - self.pet_off > 0.5:
                self.pet_hover = None
                self.pet_armed = False
        if self.pet_armed or (self.pet_hover is not None and now - self.pet_hover > 1.0):
            self.pet_seen = now                               # 停在身上（在摸）的時候：不會跳起來咬、不會追滑鼠
        if self.pet_armed and cur != last:
            self.pet_move(now, cur, last)

    def on_pet_body(self, q):
        """指標在不在貓咪身上（可以摸的範圍）"""
        feet = self.fy + GROUND_Y * self.s
        cx = self.center_x()
        if self.state in ("pet", "standup"):
            return abs(q.x() - cx) < 60 * self.s and feet - 112 * self.s < q.y() < feet + 8 * self.s
        if self.state == "belly" or (self.state == "sleep" and self.sleep_belly):
            return abs(q.x() - cx) < 64 * self.s and feet - 42 * self.s < q.y() < feet + 4 * self.s
        if self.state == "sleep":
            return abs(q.x() - cx) < 50 * self.s and feet - 50 * self.s < q.y() < feet + 4 * self.s
        return abs(q.x() - cx) < 58 * self.s and feet - 78 * self.s < q.y() < feet + 4 * self.s

    def hidden_now(self):
        return not self.isVisible()

    def pet_move(self, now, g, last):
        """滑鼠在貓身上移動：沿著身體方向累積，滑夠長就算摸了一下（小小的抖動不會打斷）"""
        standing = self.state == "pet"
        body = self.on_pet_body
        if standing:                                         # 正面站著：由上往下 = 順毛（頭 → 肚子）
            on_body = body(g)
            along = g.y() - last.y()
            side = g.x() - last.x()
            need = 18 * self.s
        else:                                                # 側面：從頭滑向尾巴 = 順毛
            on_body = body(g)
            d = 1 if self.facing_right else -1               # 頭在這一邊
            along = -(g.x() - last.x()) * d
            side = g.y() - last.y()
            need = 26 * self.s
        if not on_body:
            self.stroke = None
            return
        relaxed = self.state in ("pet", "belly")              # 已經在讓你摸了：快一點、大力一點也算
        vmax = (2600 if relaxed else self.PET_MAX_SPEED) * self.s
        if self.pet_speed > vmax:                             # 很快地掃過去：不是在摸（可能會被跳起來咬）
            self.stroke = None
            return
        self.pet_seen = now
        if not body(last) or abs(along) > (110 if relaxed else 45) * self.s:      # 從外面跳進來、一下移太遠：只當起點，不算距離
            return
        if abs(along) < 0.5 or abs(side) > abs(along) * (4 if relaxed else 3) + 4:  # 幾乎是橫著（直著）走：不算，也不打斷
            return
        sgn = 1 if along > 0 else -1
        st = self.stroke
        if st is None or now - st["t"] > 1.2:
            st = self.stroke = {"dir": sgn, "len": 0.0, "back": 0.0, "t": now, "v": 0.0, "done": False}
        if sgn != st["dir"]:                                 # 往反方向：累積夠多才算換方向（抖一下不算）
            st["back"] += abs(along)
            st["t"] = now
            if st["back"] < 9 * self.s:
                return
            st = self.stroke = {"dir": sgn, "len": st["back"], "back": 0.0, "t": now, "v": self.pet_speed,
                                "done": False}
        else:
            st["back"] = max(0.0, st["back"] - abs(along) * 0.5)
            st["len"] += abs(along)
            st["t"] = now
            st["v"] = self.pet_speed if not st["v"] else 0.5 * st["v"] + 0.5 * self.pet_speed   # 這一下滑多快
        if self.pet_last_dir[0] and st["done"]:
            self.pet_last_dir = (self.pet_last_dir[0], now, self.pet_last_dir[2])  # 手還在動：「剛摸完」從手停下來才開始算
        if not st["done"] and st["len"] >= need:
            st["done"] = True                                # 這一下算數（同一下不會重複算）
            if self.state == "pet" and now - self.state_start < 1.0:   # 剛站起來：手在找位置（移到頭那邊），先不算
                self.pet_last_dir = (0, -9.0, 0.0)
                return
            # 來回搓的時候分不出哪一下是真的在摸、哪一下是手收回來：
            #   剛摸完一下（0.5 秒內）馬上往反方向，慢慢的才算數（真的在摸），快快的就是手收回來（不算）
            speed = st["v"]
            ld, lt, lsp = self.pet_last_dir
            if ld and sgn != ld and now - lt < 0.5 and speed > lsp * 0.75:
                self.pet_last_dir = (ld, now, lsp)
                return
            self.pet_last_dir = (sgn, now, speed)
            if sgn > 0:
                self.pet_good_at = now
                self.pet_stroke_good(now)
            else:
                self.pet_stroke_bad(now)

    def pet_stroke_good(self, now):
        """順著毛摸了一下"""
        was_no = self.pet_no_until > now or self.pet_bad
        self.pet_bad = []
        self.pet_no_until = 0.0
        self.happy_until = now + 3
        if self.state == "sleep":                            # 睡覺中：呼嚕呼嚕，不吵醒
            if random.random() < 0.5:
                self.say("（呼嚕…）", 1.4, mouth=False)
            return
        if self.state == "belly":                            # 翻肚子被順毛：好舒服
            self.state_until = max(self.state_until, now + 5)
            if was_no:
                self.say(random.choice(["…好吧♪", "這樣才對♪"]), 1.4, mouth=False)
            elif random.random() < 0.7:
                self.say(random.choice(["呼嚕呼嚕♪", "肚肚♪", "嗯～♪", "Yes♪"]), 1.2, mouth=False)
            if random.random() < 0.6:
                self.spawn("♥", QColor("#ff6f91"))
            return
        if self.state in ("walk", "groom", "stretch", "yawn", "standup"):
            self.after_walk = None
            self.set_state("sit", random.uniform(4, 8))
        if self.state == "sit":
            self.pet_good += 1
            self.state_until = max(self.state_until, now + 4)
            if self.pet_good >= self.PET_STAND_AFTER and not self.surface_toy():
                self.pet_good = 0
                self.set_state("pet", 4.5)                   # 站起來讓你摸肚子
                self.say(random.choice(["Yes♪", "再來♪", "呼嚕呼嚕♪"]), 1.4, mouth=False)
            elif random.random() < 0.6:
                self.say(random.choice(["呼嚕♪", "嗯～♪", "呼嚕呼嚕♪"]), 1.4, mouth=False)
        elif self.state == "pet":
            self.state_until = max(self.state_until, now + 4)
            if was_no:
                self.say(random.choice(["…好吧♪", "這樣才對♪", "（消氣）"]), 1.6, mouth=False)
            elif random.random() < 0.7:
                self.say(random.choice(["Yes♪", "Yes♪ Yes♪", "呼嚕呼嚕♪", "那邊那邊♪"]), 1.2, mouth=False)
            if random.random() < 0.5:
                self.spawn("♥", QColor("#ff6f91"))

    def pet_stroke_bad(self, now):
        """逆著毛摸了一下：不爽！太多次就咬住指標"""
        self.pet_bad = [t for t in self.pet_bad if now - t < 10] + [now]
        self.pet_good = 0
        self.happy_until = 0.0
        if self.state == "sleep":
            self.wake("NO!", stretch=False)
            self.pet_no_until = now + 1.6
            return
        if self.state == "belly":                            # 翻肚子被逆毛：不爽，3 下就坐起來打指標
            if len(self.pet_bad) >= self.BELLY_SWAT_AFTER:
                self.pet_bad = []
                self.pet_no_until = 0.0
                self.start_swatcur(now)
                return
            self.pet_no_until = now + 1.4
            self.state_until = max(self.state_until, now + 3)
            self.say(random.choice(["嗯？！", "NO!", "不要逆著摸！", "嘶～"]), 1.2)
            return
        if len(self.pet_bad) >= self.PET_BITE_AFTER and self.app.biter is None:
            self.pet_bad = []
            self.pet_no_until = 0.0
            self.start_bite(now, QCursor.pos(), angry=True)
            return
        self.pet_no_until = now + 1.6
        if self.state in ("sit", "walk", "groom", "stretch", "yawn", "pet", "standup"):
            self.after_walk = None
            if self.state != "pet":
                self.set_state("pet", 3.0)
            else:
                self.state_until = max(self.state_until, now + 3.0)
        self.say(random.choice(["NO!", "NO!", "不要逆著摸！", "嘶～"]), 1.2)

    # ------------------------------------------------------------ 睡覺呼嚕 → 翻肚子 → 打指標
    def sleep_touch(self, now, cur, last):
        """睡覺時指標碰到貓咪：呼嚕呼嚕（碰到一下算一次），呼嚕 3 次就翻肚子"""
        if not self.on_pet_body(cur) or mouse_down():
            if not self.on_pet_body(cur):
                self.purr_in = False
            return
        self.pet_seen = now
        moved = last is not None and cur != last
        fresh = not self.purr_in                          # 剛碰到
        self.purr_in = True
        if not (fresh or (moved and now - self.purr_at > 1.3)) or now - self.purr_at < 0.9:
            return
        if now - self.purr_at > 8:
            self.purr_n = 0
        self.purr_at = now
        self.purr_n += 1
        self.say(random.choice(["呼嚕呼嚕…", "（呼嚕呼嚕）", "呼嚕…呼嚕…"]), 1.3, mouth=False)
        if (self.purr_n >= self.PURR_TO_BELLY or self.sleep_belly) and self.can_belly():
            self.purr_n = 0
            self.start_belly(now)

    def can_sleep_belly(self):
        """自己睡覺時可以仰躺嗎？任何睡覺的地方都可以（貓窩、吊床、坐墊、平台、地上…）。
        只有整隻躲進去、外面只看得到頭的地方（紙箱、貓屋的洞、隧道、城堡裡）畫不出仰躺，所以不行"""
        if self.den() is not None:
            return False
        tk = self.surface_toy()
        return tk is None or tk.family not in ("box", "tunnel", "castle")

    def can_belly(self):
        tk = self.surface_toy()
        return (self.surface_toy() is None or tk.family not in ("box", "tunnel", "castle")) and self.den() is None

    def start_belly(self, now):
        """翻過來仰躺、肚子朝上讓你摸"""
        self.belly_sleep = (self.sleep_reason, self.state_until)
        self.pet_bad = []
        self.pet_no_until = 0.0
        self.stroke = None
        self.set_state("belly", 7)
        self.happy_until = now + 3
        self.say(random.choice(["（翻肚子）", "呼嚕呼嚕♪", "摸肚肚♪"]), 1.5, mouth=False)
        self.spawn("♡", QColor("#ff8fab"))

    def end_belly(self, now):
        """摸完（沒人摸了）：翻回去繼續睡"""
        reason, until = self.belly_sleep or ("nap", now + 30)
        self.belly_sleep = None
        self.set_state("sleep", max(8.0, until - now))
        self.sleep_reason = reason
        self.sleep_belly = True                               # 繼續仰躺著睡（不翻回去）

    def start_swatcur(self, now):
        """逆毛太多次：坐起來打滑鼠指標 3 秒"""
        self.belly_sleep = None
        self.stroke = None
        self.happy_until = 0.0
        self.set_state("swatcur", self.SWAT_SECS)
        self.facing_right = QCursor.pos().x() > self.center_x()
        self.swat_rear = -9.0
        self.swat_next = now + 0.15
        self.say(random.choice(["NO!!", "看招！", "嘶～！"]), 1.2)

    def swatcur_tick(self, now, cur):
        self.facing_right = cur.x() > self.center_x()        # 一直面向指標
        if now >= self.swat_next:
            self.swat_rear = now
            self.swat_next = now + random.uniform(0.45, 0.65)
        e = now - self.swat_rear
        amt = math.sin(math.pi * e / 0.45) if 0 <= e < 0.45 else 0.0
        self.ox = (1 if self.facing_right else -1) * amt * 3 * self.s

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if self.state == "drag":
            vx = vy = 0.0
            if len(self.drag_hist) > 1:
                (t1, x1, y1), (t2, x2, y2) = self.drag_hist[0], self.drag_hist[-1]
                vx = (x2 - x1) / max(t2 - t1, 1e-3)
                vy = (y2 - y1) / max(t2 - t1, 1e-3)
            vx = max(-2500, min(2500, vx))
            if abs(vx) > 50:
                self.facing_right = vx > 0
            self.app.room_drop(self, e.globalPosition().toPoint())     # 拖進／拖出錄影室
            self.start_fall(vx, max(-2000, min(1500, vy)))
            self.was_dragged = True
        elif self.press_pos is not None:
            # 點一下：叫一聲並跳一下（提醒中點一下 = 知道了）
            if self.state == "remind":
                self.end_remind(praised=True)
            elif self.state == "sleep":
                self.wake("喵…？", stretch=False)
            elif self.state == "belly":
                self.belly_sleep = None
                self.set_state("sit", random.uniform(3, 5))
                self.say("喵…？", 1.2)
            elif self.state == "starve":
                self.say("（沒力氣…）", 1.6, mouth=False, icon="starving")
            elif self.state not in ("fall", "jump", "flip", "flip_prep"):
                self.say(random.choice(["喵！", "喵～", "幹嘛啦", "喵喵？"]))
                self.start_fall(0, -520 * self.s)
        self.press_pos = None

    def leaveEvent(self, _):
        self.pet_last = None

    # ---------------------------------------------------------------- 大小
    def set_size(self, v):
        v = max(0.5, min(2.2, round(v, 2)))
        c = self.center_x()
        self.look.size = v
        self.fx = c - MIRROR_X * self.s
        self.apply_look(self.look)
        self.app.save_soon()

    def wheelEvent(self, e):
        steps = e.angleDelta().y() / 120
        if steps:
            self.set_size(self.look.size + 0.1 * steps)
            self.say(f"{int(round(self.look.size * 100))}%", 0.8, mouth=False)

    # ---------------------------------------------------------------- 打字
    def strike(self, now):
        if now - self.last_strike < 0.06:
            return
        self.last_strike = now
        side = self.next_side
        self.press[side] = now
        row = random.choice((0, 1, 1, 2))
        col = random.randrange(0, 5) if side == "L" else random.randrange(5, 10)
        self.keys[side] = row * 10 + col
        if random.random() < 0.8:
            self.next_side = "R" if side == "L" else "L"

    # ---------------------------------------------------------------- 提醒
    REMIND_TEXT = {
        "move": ["起來動一動吧！", "坐太久了喵～", "站起來伸懶腰！", "走一走再回來～"],
        "water": ["喝口水吧～", "喝水時間到！", "記得補充水分喵", "來，喝口水"],
    }

    def begin_remind(self, kind):
        if self.state in ("drag", "bite", "fall", "jump", "flip", "flip_prep", "climb", "climb_down", "shot", "edge_down"):
            return False
        self.queue = []
        self.after_walk = None
        cur = QCursor.pos()
        d = cur.x() - self.center_x()
        if not self.surface and abs(d) > 220 * self.s:
            self.go_to(cur.x() - math.copysign(90 * self.s, d), run=True, after=("remind", kind))
            self.say("喵！", 1.0)
        else:
            self.start_remind(kind)
        return True

    def start_remind(self, kind):
        self.remind_kind = kind
        self.set_state("remind", 25)
        self.facing_right = QCursor.pos().x() > self.center_x()
        self.say(random.choice(self.REMIND_TEXT[kind]), 25)

    def end_remind(self, praised):
        self.emote = None
        self.set_state("sit", random.uniform(3, 6))
        if praised:
            self.say(random.choice(["好乖～♪", "很棒喵！", "嗯嗯♪"]), 2.0)
            self.happy_until = time.monotonic() + 2.5
        self.remind_kind = None

    def paint_cup(self, p):
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(self.s, self.s)
        if not self.facing_right:
            p.translate(2 * MIRROR_X, 0)
            p.scale(-1, 1)
        t = time.monotonic() - self.state_start
        bob = abs(math.sin(t * 3.5)) * 1.5
        x0, yb, w, h = 104.0, GROUND_Y - bob, 13.0, 17.0
        top = yb - h
        glass = QPainterPath()
        glass.moveTo(x0 - w / 2, top)
        glass.lineTo(x0 + w / 2, top)
        glass.lineTo(x0 + w * 0.4, yb)
        glass.lineTo(x0 - w * 0.4, yb)
        glass.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 30))
        p.drawEllipse(QPointF(x0, GROUND_Y + 1.2), 7, 1.8)
        p.setBrush(QColor(225, 242, 255, 170))
        p.drawPath(glass)
        wl = top + h * 0.35
        hw = w / 2 - w * 0.1 * 0.35
        water = QPainterPath()
        water.moveTo(x0 - hw, wl)
        water.lineTo(x0 + hw, wl)
        water.lineTo(x0 + w * 0.4, yb)
        water.lineTo(x0 - w * 0.4, yb)
        water.closeSubpath()
        p.setBrush(QColor("#5fb4f0"))
        p.drawPath(water)
        p.setPen(QPen(QColor(255, 255, 255, 200), 1.2))
        p.drawLine(QPointF(x0 - w * 0.28, top + 3), QPointF(x0 - w * 0.22, yb - 3))
        p.setPen(QPen(QColor("#4d6f93"), 1.2))
        p.setBrush(Qt.NoBrush)
        p.drawPath(glass)
        dy = (t * 14) % 12          # 上方跳動的小水滴
        drop = QPainterPath()
        dx_, dy_ = x0 + 8, top - 10 + dy * 0.3
        drop.moveTo(dx_, dy_ - 4)
        drop.quadTo(dx_ + 3.2, dy_ + 0.5, dx_, dy_ + 1.8)
        drop.quadTo(dx_ - 3.2, dy_ + 0.5, dx_, dy_ - 4)
        p.setPen(QPen(QColor("#4d6f93"), 0.9))
        p.setBrush(QColor("#8fd0ff"))
        p.drawPath(drop)
        p.restore()


# ---------------------------------------------------------------- 整個程式
class DeskCatApp:
    def __init__(self, qapp):
        self.qapp = qapp
        self.cfg = load_config()
        self.idle = 0.0
        self.hidden = False              # Ctrl+Shift+L：所有東西都先藏起來
        self.biter = None                # 正在咬著滑鼠指標的那隻貓（一次只有一隻）
        if sys.platform == "win32":
            if not self.cfg.get("autostart_initialized"):
                # 第一次執行：預設開機自動啟動（之後在選單關掉就會記住）
                self.cfg["autostart_initialized"] = True
                set_autostart(True, quiet=True)
            elif autostart_enabled():
                # 已開啟：更新成目前的位置（exe 被搬到別的資料夾也沒關係）
                set_autostart(True, quiet=True)
        self.platforms = []              # 視窗上緣 + 玩具上的平台
        self.win_platforms = []          # 只有視窗上緣
        self._plat_map = {}
        self._plat_time = 0.0
        self.platform_provider = get_platforms
        self.keys = KeyWatcher()
        self.key_strikes = 0
        self.key_times = []
        self.last_key_time = -99.0
        self.typing = False
        now = time.monotonic()
        iv = self.cfg["remind_minutes"] * 60
        self.next_move = now + iv
        self.next_water = now + iv / 2          # 和動一動錯開，大約每 15 分鐘會有一個提醒
        self._save_pending = False
        self.cats = []
        self.toys = []
        self.poops = []
        self.foods = []
        self.studio = None               # 開著的錄影室（studio.py）
        self._cur_room = None            # 現在在處理哪個地方的東西（新做出來的便便、玩具放在這裡）
        self._cur_depth = 0.0            # 錄影室：現在在處理的貓站在哪一排（牠便便就在那一排）
        self.dying_poops = []            # 鏟起來、正在播消失動畫的便便
        self.scoop_overlays = []
        self.held_scoop = None           # 手上拿著的貓砂鏟道具
        self.place_overlays = []
        self.placing = None                  # ("food"/"toy", 種類, 選項)
        self.toybox_dlg = None               # 開著的玩具箱、喵喵食堂（放東西時不會關掉）
        self.food_dlg = None
        self.last_tick = time.monotonic()
        for d in self.cfg.get("toys") or []:          # 玩具先放，貓咪的視窗才會在玩具前面
            try:
                if d.get("kind") in TOYS:
                    t = self.add_toy(d["kind"], d.get("size", 1.0), d.get("flip", False), x=d.get("x"), save=False,
                                     color=d.get("color"))
                    if d.get("y") is not None:                     # 懸空的平台 / 放在平台上的東西：原本的高度
                        t.fy = float(d["y"])
                        t.airborne = not t.floating
                        t.vy = 0.0
                        t._place()
                    if d.get("poops"):
                        t.st["poops"] = int(d["poops"])
                    for key in ("ang", "power"):                   # 大砲的角度、力度
                        if d.get(key) is not None:
                            t.st[key] = int(d[key])
            except Exception as e:
                print("玩具載入失敗：", e)
        for d in self.cfg.get("poops") or []:
            try:
                self.add_poop(d["x"], d.get("size", 1.0), save=False)
            except Exception as e:
                print("便便載入失敗：", e)
        for e in self.cfg.get("custom_foods") or []:      # 自己做的料理
            try:
                custom_food.register(e, self.custom_dir())
            except Exception as ex:
                print("自訂料理載入失敗：", ex)
        for d in self.cfg.get("foods") or []:
            try:
                if d.get("kind") in FOODS:
                    fd = self.add_food(d["kind"], d.get("x"), d.get("size", 1.0), d.get("flip", False),
                                       d.get("left", 1.0), d.get("tray", 0), save=False)
                    if d.get("y") is not None:                     # 放在平台上的食物
                        fd.fy = float(d["y"])
                        fd.airborne = True
                        fd.vy = 0.0
                        fd._place()
            except Exception as e:
                print("食物載入失敗：", e)
        # 關掉程式的這段時間也會慢慢變餓（最多少 30）
        away = max(0.0, time.time() - float(self.cfg.get("saved_at", time.time())))
        for d in self.cfg["cats"]:
            look = CatLook.from_dict(d)
            cat = self.add_cat(look, d.get("x"), save=False)
            if "hunger" in d:
                cat.hunger = max(0.0, min(100.0, float(d["hunger"]) - min(30.0, away * HUNGER_RATE * 0.5)))
            if "thirst" in d:
                cat.thirst = max(0.0, min(100.0, float(d["thirst"]) - min(30.0, away * THIRST_RATE * 0.5)))

        self.timer = QTimer()
        self.timer.timeout.connect(self.tick)
        self.timer.start(int(1000 / FPS))
        self.raise_timer = QTimer()
        self.raise_timer.timeout.connect(self.keep_on_top)
        self.raise_timer.start(4000)

        self.tray = QSystemTrayIcon(self.make_icon())
        try:
            import updater
            self.updater = updater.Updater(self)             # 線上更新：每天自動檢查一次 GitHub 有沒有新版
        except Exception as e:                               # noqa: BLE001
            print("線上更新無法啟用：", e)
            self.updater = None
        self.tray.setToolTip(f"桌面貓咪 v{VERSION}")
        self.tray.activated.connect(self.on_tray)
        self.rebuild_tray_menu()
        self.tray.show()
        self.restack()
        self.save()

    # ---- 貓咪管理
    def add_cat(self, look=None, x=None, save=True):
        self.ensure_shown()
        if look is None:
            look = random_look()
        cat = CatWindow(self, look, x)
        self.cats.append(cat)
        cat.show()
        if save:
            cat.say("喵～ 我是" + look.name, 2.5)
            self.save()
            self.rebuild_tray_menu()
            QTimer.singleShot(2600, lambda: self.greet(cat))
        return cat

    # ---- 貓咪之間的互動
    def social_options(self, cat, manual=False):
        """cat 現在可以跟誰做哪些互動：{kind: (權重, 對象)}"""
        if len(self.cats) < 2:
            return {}
        now = time.monotonic()
        feet = cat.floor_y() + GROUND_Y * cat.s
        geo = cat.screen_geo()
        awake, asleep = [], []
        for o in self.cats:
            if o is cat or o.surface != cat.surface or not same_place(o, cat):
                continue
            if abs(o.floor_y() + GROUND_Y * o.s - feet) > 4 or abs(o.center_x() - cat.center_x()) > 1400:
                continue
            if o.available():
                awake.append(o)
            elif o.state == "sleep" and o.sleep_reason == "nap" and o.soc is None and o.state_until - now > 10:
                asleep.append(o)
        near = lambda o: abs(o.center_x() - cat.center_x())
        opts = {}
        if awake:
            o = random.choice(awake) if not manual else min(awake, key=near)
            opts.update(sniff=(3, o), groom=(3, o), fight=(2.5, o))
            if not cat.surface:
                opts.update(chase=(3, o), pounce=(2, o))
        if asleep:
            # 一起睡：對方睡在地上才擠過去（睡在貓窩、平台上的，走過去只會睡在它底下的地板）；
            # 自己有地方睡的時候不會跑去地板一起睡（你從選單叫牠去的除外）
            floor = [o for o in asleep if not o.surface]
            if floor and (manual or (cat.drowsy() > 0 and not any(cat.sleep_spot_ok(t) for t in self.toys))):
                opts["cuddle"] = (3 * (1.0 if manual else cat.drowsy()), min(floor, key=near))
        return opts

    def greet(self, newcat):
        """新來的貓：附近的貓會過去聞聞牠"""
        if not self.cfg.get("social", True) or newcat not in self.cats or not newcat.available():
            return
        others = [o for o in self.cats if o is not newcat and o.available() and not o.surface
                  and not newcat.surface and same_place(o, newcat)]
        if others:
            o = min(others, key=lambda o: abs(o.center_x() - newcat.center_x()))
            o.start_social("sniff", newcat)

    def remove_cat(self, cat):
        if len(self.cats) <= 1:
            QMessageBox.information(None, "桌面貓咪", "至少要留一隻貓喔！要關掉的話請選「結束」。")
            return
        cat.soc = None
        cat.close()
        self.cats.remove(cat)
        self.save()
        self.rebuild_tray_menu()

    def edit_cat(self, cat):
        from settings_dialog import CatSettingsDialog
        dlg = CatSettingsDialog(cat.look, self.cfg)
        if dlg.exec():
            cat.apply_look(dlg.result_look())
            self.cfg["sleep_after"] = dlg.sleep_after()
            cat.say("喵♪")
            self.save()
            self.rebuild_tray_menu()
            self.tray.setIcon(self.make_icon())

    def save(self):
        self.cfg["cats"] = []
        for c in self.cats:
            d = c.look.to_dict()
            d["x"] = int(c.fx)
            d["hunger"] = round(c.hunger, 1)
            d["thirst"] = round(c.thirst, 1)
            self.cfg["cats"].append(d)
        self.cfg["foods"] = [fd.to_dict() for fd in self.foods]
        self.cfg["saved_at"] = time.time()
        self.cfg["toys"] = [t.to_dict() for t in self.toys]
        self.cfg["poops"] = [p.to_dict() for p in self.poops]
        save_config(self.cfg)

    # ---- 便便與鏟屎
    def add_poop(self, x, size=1.0, save=True):
        if len(self.poops) >= MAX_POOPS:
            return None
        pp = PoopWindow(self, x, size)
        geo = pp.screen_geo()
        pp.fx = max(geo.left(), min(geo.right() - pp.width(), pp.fx))
        pp.move(int(pp.fx), int(pp.fy))
        if pp.room is not None:                 # 在錄影室裡做出來的（貓咪在錄影室裡便便…）：小視窗透明，錄影室幫它畫
            self.set_room(pp, pp.room)
        self.poops.append(pp)
        pp.show()
        self.restack()
        if save:
            self.save_soon()
        return pp

    def robot_ate_poop(self, robot, pp):
        """掃地機器人把地上的便便吸掉了"""
        if pp not in self.poops:
            return
        self.poops.remove(pp)
        pp.scoop()
        self.dying_poops.append(pp)
        self.save_soon()
        near = [c for c in self.cats if abs(c.center_x() - robot.center_x()) < 400 and c.state in ("sit", "walk", "toy")]
        if near and random.random() < 0.5:
            c = min(near, key=lambda c: abs(c.center_x() - robot.center_x()))
            c.say(random.choice(["吸掉了！", "機器人好棒♪", "謝謝機器人～"]), 1.6)

    def litters(self):
        return [t for t in self.toys if t.kind == "litter"]

    def total_poops(self):
        return len(self.poops) + sum(t.st.get("poops", 0) for t in self.litters())

    def scoop_toys(self):
        return [t for t in self.toys if t.family == "scoop"]

    def pick_scoop(self, toy):
        """拿起貓砂鏟道具：道具不見，滑鼠指標變成這支貓砂鏟"""
        import toy_scoop
        self.ensure_shown()
        self.end_scoop()
        self.end_place()
        self.held_scoop = toy
        toy.st["held"] = True
        toy.hide()
        if getattr(toy, "front", None):
            toy.front.hide()
        cur = toy_scoop.held_cursor(toy.model, int(max(48, min(160, toy_scoop.SC_H * toy.sc * 0.8))))
        for scr in QGuiApplication.screens():
            o = ScoopOverlay(self, scr, cur, held=True)
            o.show()
            o.raise_()
            self.scoop_overlays.append(o)
        o = self.scoop_overlays[0]
        o.activateWindow()
        o.setFocus()

    def drop_scoop(self, g=None):
        """放下貓砂鏟：放在點的位置（鏟面對準那一點），然後結束鏟屎"""
        toy, self.held_scoop = self.held_scoop, None
        if toy is not None and self.has_item(toy):
            g = g if g is not None else QCursor.pos()
            toy.st.pop("held", None)
            geo = screen_for(g).availableGeometry()
            toy.fx = max(geo.left() - toy.width() * 0.3, min(geo.right() - toy.width() * 0.7, g.x() - 32 * toy.sc))
            toy.fy = max(geo.top(), min(geo.bottom() + 1 - toy.height(), g.y() - 100 * toy.sc))
            toy.airborne = False
            toy.vy = 0.0
            toy._place()
            toy.show()
            toy.update()
            self.restack()
            self.save_soon()
        self.end_scoop()

    def start_scoop(self):
        self.ensure_shown()
        sc = self.scoop_toys()
        if sc:                                           # 有貓砂鏟道具：直接拿起離指標最近的那支
            cur = QCursor.pos()
            self.pick_scoop(min(sc, key=lambda t: abs(t.center_x() - cur.x()) + abs(t.y() + t.height() / 2 - cur.y())))
            return
        if not self.total_poops():
            if self.cats:
                self.cats[0].say("沒有便便要鏟喔～ ✨", 2.0)
            return
        self.end_scoop()
        self.end_place()
        for scr in QGuiApplication.screens():
            o = ScoopOverlay(self, scr)
            o.show()
            o.raise_()
            self.scoop_overlays.append(o)
        o = self.scoop_overlays[0]
        o.activateWindow()
        o.setFocus()

    def thank(self, x):
        if self.cats:
            cat = min(self.cats, key=lambda c: abs(c.center_x() - x))
            if cat.state not in ("drag", "bite", "fall", "jump", "flip", "climb"):
                cat.say(random.choice(["謝謝鏟屎官～♥", "好乾淨♪", "鏟屎官最棒了！", "喵♪"]), 2.0)
                cat.happy_until = time.monotonic() + 2.0

    def try_scoop(self, g, keep=False):
        """在 g 鏟便便。keep：拿著貓砂鏟道具（鏟完繼續拿著，不結束）"""
        hits = [pp for pp in self.poops if pp.hit(g)]
        if not hits:
            # 貓砂盆：點一下鏟一坨，鏟空了才結束
            for box in self.litters():
                n = box.st.get("poops", 0)
                if n and box.geometry().adjusted(-10, -10, 10, 10).contains(g):
                    box.st["poops"] = n - 1
                    from toy_render import LITTER_SPOTS
                    u, _ = LITTER_SPOTS[min(n - 1, len(LITTER_SPOTS) - 1)]
                    pp = PoopWindow(self, box.gx(u), box.size * 0.4)
                    pp.fy = box.gy(37.5) - pp.height() * 0.9
                    pp.move(int(pp.fx), int(pp.fy))
                    pp.show()
                    pp.scoop()
                    self.dying_poops.append(pp)
                    for o in self.scoop_overlays:
                        o.raise_()
                        o.update()
                    if box.st["poops"] == 0:
                        if not keep:
                            self.end_scoop()
                        self.thank(box.center_x())
                    self.save_soon()
                    return True
            return False
        pp = min(hits, key=lambda q: (q.center() - g).manhattanLength())
        self.poops.remove(pp)
        pp.scoop()
        self.dying_poops.append(pp)
        if keep:
            for o in self.scoop_overlays:
                o.raise_()
                o.update()
        else:
            self.end_scoop()
        self.thank(g.x())
        self.save_soon()
        return True

    def end_scoop(self):
        if self.held_scoop is not None:                  # 還拿著貓砂鏟（被別的事打斷）：放在指標的位置
            self.drop_scoop(QCursor.pos())
            return
        for o in self.scoop_overlays:
            o.close()
        self.scoop_overlays = []

    # ---- 放東西模式（指標變成食物或玩具，點哪裡放哪裡）
    def start_place(self, what, kind, **opts):
        self.ensure_shown()
        self.end_scoop()
        self.end_place()
        self.placing = (what, kind, opts)
        cur = item_cursor(what, kind, opts.get("size", 1.0), opts.get("color"))
        for scr in QGuiApplication.screens():
            o = PlaceOverlay(self, scr, what, kind, cur)
            o.show()
            o.raise_()
            self.place_overlays.append(o)
        o = self.place_overlays[0]
        o.activateWindow()
        o.setFocus()

    def end_place(self):
        for o in self.place_overlays:
            o.close()
        self.place_overlays = []
        self.placing = None

    def finish_place(self, g):
        """在螢幕座標 g 放下東西：東西的底部中間對準點的位置，從那裡掉到地上"""
        if not self.placing:
            return None
        what, kind, opts = self.placing
        self.end_place()
        if what == "food":
            item = self.add_food(kind, save=False)
        else:
            item = self.add_toy(kind, opts.get("size", TOYS[kind].get("default_size", 1.0)), save=False,
                                color=opts.get("color"))
        self.drop_at(item, g)
        self.save()
        if what == "food":
            if item.airborne:
                item.call_when_landed = ("call", opts.get("cat"))
            else:
                self.food_placed(item, opts.get("cat"))
        for d in self.pickers():                     # 玩具箱、食堂還開著：更新數量，放回最上面
            if hasattr(d, "placed_changed"):
                d.placed_changed()
            d.raise_()
        return item

    def drop_at(self, item, g):
        st = self.studio
        self.set_room(item, st if st is not None and st.contains(g) else None)   # 點在錄影室裡：放進錄影室
        if item.room is not None:                                                 # 點在地板上：放在那一排
            d = self.floor_depth(g.y())
            item.depth = d if d is not None else 0.0
        item.fx = g.x() - item.width() / 2
        item.fy = g.y() - item.sp["ground"] * item.sc
        geo = item.screen_geo()
        item.fx = max(geo.left() - item.width() * 0.3, min(geo.right() - item.width() * 0.7, item.fx))
        if not getattr(item, "floating", False):        # 點在平台附近：就放在平台上
            near = [pl for pl in item.support_plats()
                    if pl["x1"] <= g.x() <= pl["x2"] and pl["y"] - 30 <= g.y() <= pl["y"] + 24]
            if near:
                pl = min(near, key=lambda pl: abs(pl["y"] - g.y()))
                item.fy = pl["y"] - item.sp["ground"] * item.sc - 0.5
        ground = item.ground_y()
        item.fy = min(item.fy, ground)
        item.airborne = item.fy < ground - 1 and not getattr(item, "floating", False)   # 懸空的平台就停在那裡
        item.vy = 0.0
        item._place()

    def food_placed(self, fd, cat=None):
        """食物放好了：指定的貓（或附近肚子餓的貓）過來看看"""
        if cat in self.cats:
            self.send_to_eat(cat, fd)
            return
        hungry = [c for c in self.cats if c.hunger < 85 and c.toy_claim() is None
                  and c.state not in ("drag", "bite", "fall", "jump", "flip", "climb")]
        if hungry:
            c = min(hungry, key=lambda c: c.hunger)
            c.say(random.choice(["有好吃的！", "喵？香香的～", "是我的嗎♪"]), 2.0)
            self.send_to_eat(c, fd)

    def send_to_eat(self, cat, fd):
        if cat.hunger >= 97:
            cat.say(random.choice(["好飽喔，等一下再吃～", "肚子圓滾滾了"]), 2.0)
            return f"{cat.look.name} 現在很飽，先放著喔"
        if cat.state == "toy" and not cat.heading_to_food():
            cat.end_toy()
        if cat.state == "starve":
            cat.state = "sit"
        if cat.play_with(fd, "feed", manual=True):
            return f"端給 {cat.look.name} 了！"
        if cat.state == "sit" and cat.hunger_stage() == 4:
            cat.set_state("starve")
        return f"已經放好了，{cat.look.name} 等一下會去吃"

    # ---- 玩具
    def add_toy(self, kind, size=1.0, flip=False, x=None, save=True, color=None):
        drop = x is None
        toy = ToyWindow(self, kind, x, size, flip, color)
        if drop:                                   # 從滑鼠的位置掉下來（懸空的平台就停在滑鼠那裡）
            cur = QCursor.pos()
            toy.fy = min(toy.fy, cur.y() - toy.height() * 0.5)
            toy.airborne = toy.fy < toy.ground_y() - 1 and not toy.floating
            toy.vy = 0.0
            toy._place()
        if toy.room is not None:                 # 在錄影室裡做出來的（貓咪在錄影室裡便便…）：小視窗透明，錄影室幫它畫
            self.set_room(toy, toy.room)
        self.toys.append(toy)
        toy.show_all()
        self.restack()
        if save:
            self.save()
        return toy

    # ---- 食物
    def drop_costume(self, toy, cx, geo):
        """造型衣攤回地上（cx：螢幕座標的中心）"""
        w = toy.width()
        toy.fx = max(geo.left() - w * 0.2, min(geo.right() - w * 0.8, cx - w / 2))
        toy.fy = toy.ground_y()
        toy.airborne = False
        toy.vy = 0.0
        toy._place()
        toy.show()
        if getattr(toy, "front", None):
            toy.front.show()
        toy.update()
        self.save_soon()

    def has_item(self, t):
        return t in self.toys or t in self.foods

    def add_food(self, kind, x=None, size=1.0, flip=False, left=1.0, tray=0, save=True):
        fd = FoodWindow(self, kind, x, size, flip, left, tray)
        if fd.room is not None:                 # 在錄影室裡做出來的（貓咪在錄影室裡便便…）：小視窗透明，錄影室幫它畫
            self.set_room(fd, fd.room)
        self.foods.append(fd)
        fd.show_all()
        self.restack()
        if save:
            self.save()
        return fd

    def remove_food(self, fd):
        if fd not in self.foods:
            return
        self.foods.remove(fd)
        for c in self.cats:
            if c.toy_act and c.toy_act["toy"] is fd:
                c.end_toy()
            if c.after_walk and c.after_walk[0] == "toy" and c.after_walk[1] is fd:
                c.after_walk = None
            if c.pending_toy and c.pending_toy[0] is fd:
                c.pending_toy = None
        fd.remove()
        self.save_soon()

    def items_on(self, hwnd):
        """堆在某個平台（貓跳台的一層、懸空平台）上的玩具、食物"""
        if not is_toy_hwnd(hwnd):
            return []
        return [t for t in self.toys + self.foods
                if t.rest and t.rest[0].id == hwnd[1] and t.rest[1] == hwnd[2]]

    def is_drink(self, t):
        """這是喝水的地方嗎？（喝水機、舊的水碗、一碗水）"""
        if t.is_food:
            return t.sp.get("moist", 0) >= 30
        return t.family == "fountain" or t.kind == "water"

    def drink_x(self, t):
        return t.eat_x() if t.is_food else t.gx(t.sp.get("drink_u", 23))

    def drink_options(self, cat):
        """cat 現在可以去喝的水：[(東西, 權重)]"""
        if cat.surface and not is_toy_hwnd(cat.surface):
            return []
        geo = cat.screen_geo()
        out = []
        for t in self.toys + self.foods:
            if not self.is_drink(t) or t.airborne or not same_place(t, cat) or not self.toy_free(t, cat) \
                    or (t.rest and not cat.item_plat(t, "drink" if not t.is_food else "feed")):
                continue
            if t.is_food and not t.available():
                continue
            d = abs(self.drink_x(t) - cat.center_x())
            out.append((t, (1.5 if not t.is_food else 1.0) / (1 + d / 600)))
        return out

    def food_options(self, cat):
        """cat 現在可以去吃的食物：[(食物, 權重)]"""
        if not self.foods or (cat.surface and not is_toy_hwnd(cat.surface)):
            return []
        geo = cat.screen_geo()
        out = []
        for fd in self.foods:
            if not fd.available() or not same_place(fd, cat) or not self.toy_free(fd, cat) \
                    or (fd.rest and not cat.item_plat(fd, "feed")):
                continue
            if self.is_drink(fd):                  # 水是用喝的（drink_options）
                continue
            d = abs(fd.eat_x() - cat.center_x())
            out.append((fd, (2.0 if fd.has_food_now() else 1.0) / (1 + d / 600)))
        return out

    def serve_food(self, kind, cat=None):
        """端一份食物到某隻貓（沒指定就是最餓的那隻）前面，回傳給菜單顯示的訊息"""
        if not self.cats:
            return ""
        if cat is None or cat not in self.cats:
            cat = min(self.cats, key=lambda c: c.hunger)
        d = 1 if cat.facing_right else -1
        geo = cat.screen_geo()
        sp = FOODS[kind]
        w = sp["w"] * 0.9
        cx = cat.center_x() + d * (70 * cat.s + w / 2)
        if not (geo.left() + w < cx < geo.right() - w):
            cx = cat.center_x() - d * (70 * cat.s + w / 2)
        fd = self.add_food(kind, cx - w / 2)
        fd.fx = max(geo.left(), min(geo.right() - fd.width(), fd.fx))
        fd._place()
        return self.send_to_eat(cat, fd)

    def custom_dir(self):
        return custom_food.custom_folder(config_path())

    def add_custom_food(self, entry):
        kind = custom_food.register(entry, self.custom_dir())
        if kind:
            self.cfg.setdefault("custom_foods", []).append(entry)
            self.save()
        return kind

    def delete_custom_food(self, kind):
        entry = FOODS.get(kind, {}).get("entry")
        for fd in [f for f in self.foods if f.kind == kind]:
            self.remove_food(fd)
        custom_food.unregister(kind)
        if entry:
            self.cfg["custom_foods"] = [e for e in self.cfg.get("custom_foods", []) if e.get("id") != entry["id"]]
            try:
                os.remove(os.path.join(self.custom_dir(), entry["file"]))
            except Exception:
                pass
        self.save()

    def open_food_menu(self, target=None):
        """喵喵食堂：不會點了就關掉，可以一直放，要關的時候按「關閉」"""
        self.ensure_shown()
        dlg = self.food_dlg
        if dlg is not None and dlg.isVisible():
            if target in self.cats:
                dlg.who.setCurrentIndex(self.cats.index(target) + 1)
            dlg.raise_()
            dlg.activateWindow()
            return
        dlg = FoodMenuDialog(self, target)
        dlg.on_pick = lambda kind: self.start_place("food", kind, cat=dlg.who.currentData())
        dlg.finished.connect(lambda _=0: self.picker_closed(dlg))
        self.food_dlg = dlg
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def picker_closed(self, dlg):
        if self.food_dlg is dlg:
            self.food_dlg = None
        if self.toybox_dlg is dlg:
            self.toybox_dlg = None
        if self.placing and self.placing[2].get("from") is dlg:
            self.end_place()

    def pickers(self):
        return [d for d in (self.toybox_dlg, self.food_dlg) if d is not None and d.isVisible()]

    def food_menu(self, m, cat=None):
        """「🍽️ 餵食」子選單"""
        m.addAction("📖 打開喵喵食堂菜單…", lambda: self.open_food_menu(cat))
        m.addSeparator()
        for kind in menu_kinds():
            sp = FOODS[kind]
            extra = "" if sp.get("permanent") else f"（+{sp['value']}）"
            m.addAction(QIcon(food_pixmap(kind, 32)), sp["name"] + extra, lambda k=kind: self.serve_food(k, cat))
        if self.foods:
            m.addSeparator()
            m.addAction("🧺 收掉所有食物", lambda: [self.remove_food(fd) for fd in list(self.foods)])

    def show_food_menu(self, fd, pos):
        m = QMenu()
        if fd.permanent:
            sub = f"盤子裡有 {fd.st.get('tray', 0)} 份"
        else:
            sub = f"還剩 {fd.bites_left} 口・飽足 +{fd.sp['value']}"
        menu_header(m, food_pixmap(fd.model, 36), fd.name, sub)
        m.addAction("📣 叫貓咪來吃", lambda: self.call_cat_to(fd))
        if fd.permanent:
            m.addAction("🔔 掉一份飼料", lambda: (setattr(fd, "cooldown", 0), fd.dispense()))
        sz = m.addMenu("📏 大小")
        for label, v in (("小 75%", 0.75), ("正常 100%", 1.0), ("大 125%", 1.25), ("很大 150%", 1.5), ("超大 200%", 2.0)):
            act = sz.addAction(label, lambda v=v: fd.set_size(v))
            act.setCheckable(True)
            act.setChecked(abs(fd.size - v) < 0.01)
        m.addAction("🧺 收掉", lambda: self.remove_food(fd))
        m.addSeparator()
        self.food_menu(m.addMenu("🍽️ 再端一份"))
        self.popup(m, pos)

    def remove_toy(self, toy):
        if toy not in self.toys:
            return
        self.toys.remove(toy)
        for c in self.cats:
            if c.toy_act and c.toy_act["toy"] is toy:
                c.end_toy()
            if c.after_walk and c.after_walk[0] == "toy" and c.after_walk[1] is toy:
                c.after_walk = None
            if c.pending_toy and c.pending_toy[0] is toy:
                c.pending_toy = None
        toy.remove()
        self.rebuild_platforms()
        self.save()

    def change_toy_style(self, toy, kind):
        """把放好的玩具換成同一種的另一個款式（位置、大小、方向都不變；上面的貓會跳下來）"""
        if toy not in self.toys or kind == toy.model:
            return
        for c in self.cats:
            if c.surface_toy() is toy:
                c.hop_off()
        cx, size, flip, color = toy.center_x(), toy.size, toy.flip, toy.color
        self.remove_toy(toy)
        new = self.add_toy(kind, size, flip, x=cx - TOYS[kind]["w"] * TOY_SCALE * size / 2, save=False,
                           color=color)
        self.cfg.setdefault("toy_styles", {})[family(kind)] = kind
        self.restack()
        self.save()
        return new

    def toy_by_id(self, tid):
        for t in self.toys:
            if t.id == tid:
                return t
        return None

    def cannon_line(self, toy):
        """排隊發射：同一個地方的貓咪全部停下來，到大砲後面排成一排，一隻一隻發射"""
        if not self.has_item(toy):
            return
        cats = [c for c in self.cats if same_place(c, toy) and c.state not in CatWindow.LINE_BUSY and not c.in_cannon]
        if not cats:
            return
        spot = toy.gx(0)
        cats.sort(key=lambda c: abs(c.center_x() - spot))       # 離大砲近的排前面
        toy.line = list(cats)
        joined = [c for c in cats if c.join_line(toy)]
        toy.line = joined
        if joined:
            joined[0].say("排隊發射囉！", 1.6)

    def cannon_line_stop(self, toy):
        line, toy.line = getattr(toy, "line", []), []
        for c in line:
            if c.toy_act and c.toy_act["toy"] is toy and c.toy_act["act"] == "line":
                c.end_toy()
            if c.pending_toy and c.pending_toy[0] is toy:
                c.pending_toy = None

    def toy_free(self, toy, cat):
        """還有位子讓 cat 玩這個玩具嗎？"""
        users = [c for c in self.cats if c is not cat and c.toy_claim() is toy]
        cap = len(toy.platforms()) if toy.family == "cat_tree" else toy.sp.get("cap", 1)
        return len(users) < cap

    def toy_options(self, cat):
        """cat 現在可以去玩的玩具：[(玩具, 權重)]"""
        if not self.toys or (cat.surface and not is_toy_hwnd(cat.surface)):
            return []
        now = time.monotonic()
        geo = cat.screen_geo()
        out = []
        for t in self.toys:
            if t.kind == "litter" or t.airborne or not same_place(t, cat) or not self.toy_free(t, cat):
                continue
            if t.rest and not t.sp.get("plats") and not any(cat.item_plat(t, a) for a in t.sp.get("acts", [])):
                continue                                 # 放在平台上的小東西：跳得上去、站得下才會去玩
            if self.is_drink(t) or not t.sp.get("acts"):    # 喝水機：口渴才去（drink_options）；氣球不能玩
                continue
            if t.kind in COSTUME_KIND and (t.st.get("worn") or cat.costume):   # 造型衣：被穿走了／自己已經穿著
                continue
            if cat.costume and (t.kind == "box" or t.sp.get("dens")):         # 穿著造型衣不鑽箱子、貓屋
                continue
            d = abs(t.center_x() - cat.center_x())
            if d > 2000:
                continue
            w = t.sp.get("weight", 1.0) / (1 + d / 700)
            last, when = cat.last_toy
            if last is t and now - when < 40:
                w *= 0.25
            out.append((t, w))
        return out

    def call_cat_to(self, toy):
        """叫最近的、有空的貓來玩這個玩具"""
        busy = ("drag", "bite", "fall", "jump", "flip", "flip_prep", "climb", "remind", "social")
        if not toy.is_food:
            busy += ("starve",)
        cats = sorted([c for c in self.cats if c.state not in busy and c.toy_claim() is not toy],
                      key=lambda c: abs(c.center_x() - toy.center_x()))
        if toy.is_food:                            # 食物：最餓的先來
            cats.sort(key=lambda c: c.hunger)
        if self.is_drink(toy):                     # 水：最渴的先來
            cats.sort(key=lambda c: c.thirst)
        for c in cats:
            if c.toy_act:
                c.end_toy()
            if c.state == "starve":
                c.state = "sit"
            if toy.kind == "litter":
                if c.go_litter():
                    return True
                continue
            if c.play_with(toy, "feed" if toy.is_food else None, manual=True):
                return True
        if self.cats:
            min(self.cats, key=lambda c: abs(c.center_x() - toy.center_x())).say("大家都在忙耶", 1.8)
        return False

    def raise_fronts(self):
        for t in self.toys:
            t.raise_front()

    BOTTOM_TOYS = ("castle",)          # 很大的玩具：永遠在最底層（別的玩具、貓咪都在它前面）

    def restack(self):
        """由下到上：便便 -> 充氣城堡 -> 在城堡裡的貓 -> 城堡前面那片 -> 其他玩具 -> 貓咪
        -> 玩具前面那一片（紙箱、貓窩、隧道、毯子）-> 被拎著的貓 -> 鏟屎模式"""
        for pp in self.poops:
            pp.raise_()
        bottom = [t for t in self.toys if t.kind in self.BOTTOM_TOYS and not t.dragging]
        inside = []
        for t in bottom:
            t.raise_()
            for c in self.cats:
                if c.state != "drag" and c.inside_toy() is t:
                    c.raise_()
                    inside.append(c)
            t.raise_front()
        for t in self.toys + self.foods:
            if not t.dragging and not t.rest and t not in bottom:
                t.raise_()
        for t in self.toys + self.foods:              # 放在平台上的東西要在平台前面
            if not t.dragging and t.rest:
                t.raise_()
        for c in self.cats:
            if c.state != "drag" and c not in inside:
                c.raise_()
        for t in self.toys:
            if t not in bottom:
                t.raise_front()
        for c in self.cats:
            if c.state in ("drag", "bite", "shot", "edge_down"):
                c.raise_()
        for t in self.toys:
            if t.dragging:
                t.raise_()
                t.raise_front()
        for o in self.scoop_overlays + self.place_overlays:
            o.raise_()

    def open_toybox(self):
        """玩具箱：不會點了就關掉，可以一直放，要關的時候按「關閉」"""
        self.ensure_shown()
        dlg = self.toybox_dlg
        if dlg is not None and dlg.isVisible():
            dlg.raise_()
            dlg.activateWindow()
            return
        dlg = ToyBoxDialog(self)
        dlg.on_pick = lambda kind, color: (self.start_place("food", kind, **{"from": dlg}) if TOYS[kind].get("food")
                                           else self.start_place("toy", kind, size=dlg.size_for(kind), color=color,
                                                                 **{"from": dlg}))
        dlg.finished.connect(lambda _=0: self.picker_closed(dlg))
        self.toybox_dlg = dlg
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def toy_menu(self, m):
        """「🧸 玩具箱」選單（玩具的右鍵選單裡用）"""
        m.addAction("🧸 打開玩具箱…", self.open_toybox)
        clr = m.addAction("🧺 收起所有玩具", lambda: [self.remove_toy(t) for t in list(self.toys)])
        clr.setEnabled(bool(self.toys))

    def show_toy_menu(self, toy, pos):
        m = QMenu()
        menu_header(m, toy_pixmap(toy.model, 36, color=toy.color), toy.name, f"大小 {int(round(toy.size * 100))}%")
        if toy.kind == "litter":
            n = toy.st.get("poops", 0)
            m.addAction("📣 叫貓咪來上廁所", lambda: self.call_cat_to(toy))
            a = m.addAction(QIcon(scoop_pixmap(32)), f"鏟屎（裡面有 {n} 坨）", self.start_scoop)
            a.setEnabled(n > 0)
        elif self.is_drink(toy):
            m.addAction("📣 叫貓咪來喝水", lambda: self.call_cat_to(toy))
        elif toy.sp.get("acts"):
            m.addAction("📣 叫貓咪來玩", lambda: self.call_cat_to(toy))
        if toy.kind == "cannon":
            if [c for c in getattr(toy, "line", []) if c.in_line(toy)]:
                m.addAction("⏹ 停止排隊", lambda: self.cannon_line_stop(toy))
            else:
                a = m.addAction("🎆 全部排隊發射", lambda: self.cannon_line(toy))
                a.setEnabled(any(same_place(c, toy) for c in self.cats))
            m.addAction(f"🎯 角度 {int(toy.st.get('ang', 45))}°・力度 {toy.st.get('power', 60)}%"
                        "（拖砲管調角度、滾滾輪調力度）").setEnabled(False)
        sz = m.addMenu("📏 大小")
        for label, v in (("迷你 50%", 0.5), ("小 75%", 0.75), ("正常 100%", 1.0), ("大 125%", 1.25),
                         ("很大 150%", 1.5), ("超大 200%", 2.0), ("巨大 250%", 2.5)):
            act = sz.addAction(label, lambda v=v: toy.set_size(v))
            act.setCheckable(True)
            act.setChecked(abs(toy.size - v) < 0.01)
        sz.addSeparator()
        sz.addAction("🖱️ 滾滾輪或拉右上角把手也能調整").setEnabled(False)
        others = styles(toy.family)
        if len(others) > 1:
            st = m.addMenu("🎨 換款式")
            for k in others:
                act = st.addAction(QIcon(toy_pixmap(k, 32)), TOYS[k].get("style", TOYS[k]["name"]),
                                   lambda k=k: self.change_toy_style(toy, k))
                act.setCheckable(True)
                act.setChecked(k == toy.model)
        cm = m.addMenu("🖍️ 換顏色")
        for label, col in TOY_COLORS:
            act = cm.addAction(QIcon(toy_pixmap(toy.model, 32, color=col)), label,
                               lambda col=col: toy.set_color(col))
            act.setCheckable(True)
            act.setChecked((toy.color or None) == col)
        self.toggle(m, "↔️ 左右翻轉", toy.flip, toy.set_flip)
        m.addAction("🧺 收起來", lambda: self.remove_toy(toy))
        m.addSeparator()
        m.addAction("🧸 打開玩具箱…", self.open_toybox)
        self.popup(m, pos)

    # ---- 迴圈
    def platform(self, hwnd):
        return self._plat_map.get(hwnd)

    def refresh_platforms(self):
        self.win_platforms = self.platform_provider(QGuiApplication.screens()) if self.cfg.get("climb", True) else []
        self.rebuild_platforms()

    def rebuild_platforms(self):
        """視窗上緣（每 0.2 秒更新）+ 玩具上的平台（每一格更新，玩具被拖著走時貓咪會跟著）"""
        plats = self.win_platforms + [p for t in self.toys for p in t.platforms()]
        self.group_platforms(plats)
        # 同一個視窗可能被切成好幾段，貓咪只記得視窗，所以挑離牠最近的一段
        self.platforms = plats
        m = {}
        for p in plats:
            m.setdefault(p["hwnd"], []).append(p)
        self._plat_map = {}
        for c in self.cats:
            if c.surface in m:
                segs = m[c.surface]
                self._plat_map[c.surface] = min(segs, key=lambda s: 0 if s["x1"] <= c.center_x() <= s["x2"]
                                                  else min(abs(s["x1"] - c.center_x()), abs(s["x2"] - c.center_x())))
        for h, segs in m.items():
            self._plat_map.setdefault(h, segs[0])

    PLAT_JOIN_GAP = 10      # 兩個平台（貓跳台的層、懸空小平台）一樣高、中間的縫小於這個（像素）：當成同一塊

    def group_platforms(self, plats):
        """一樣高、左右靠在一起的平台連成一塊：每個平台記下整塊的左右端（gx1, gx2）和整塊有哪些平台（group）。
        貓咪可以直接走過去、滾動的玩具也會滾過去；判斷平台夠不夠大也看整塊"""
        for p in plats:
            p["gx1"], p["gx2"], p["group"] = p["x1"], p["x2"], (p["hwnd"],)
        cand = [p for p in plats if p.get("toy") is not None and not p.get("nest") and not p.get("hole")
                and TOYS.get(p["toy"].model, {}).get("plats") and p["toy"].family in ToyWindow.SUPPORT
                and not p["toy"].dragging and not p["toy"].airborne]
        if len(cand) < 2:
            return
        parent = list(range(len(cand)))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        for i, a in enumerate(cand):
            for j in range(i + 1, len(cand)):
                b = cand[j]
                if (abs(a["y"] - b["y"]) <= 3 and a["x1"] <= b["x2"] + self.PLAT_JOIN_GAP
                        and b["x1"] <= a["x2"] + self.PLAT_JOIN_GAP and same_place(a["toy"], b["toy"])):
                    parent[find(i)] = find(j)
        groups = {}
        for i, p in enumerate(cand):
            groups.setdefault(find(i), []).append(p)
        for g in groups.values():
            if len(g) < 2:
                continue
            x1, x2 = min(p["x1"] for p in g), max(p["x2"] for p in g)
            hw = tuple(p["hwnd"] for p in g)
            for p in g:
                p["gx1"], p["gx2"], p["group"] = x1, x2, hw

    def tick(self):
        now = time.monotonic()
        if self.keys.hotkey():                    # Ctrl+Shift+L：藏起來 / 叫出來
            self.toggle_hidden()
        if self.hidden:                           # 藏起來的時候大家都暫停（不會偷偷跑走、餓肚子、提醒）
            self.keys.poll()
            self.key_times = []
            self.last_tick = now
            return
        self.idle = user_idle_seconds()
        if self.biter is not None and (self.biter not in self.cats or self.biter.state != "bite"):
            self.biter = None                     # 咬指標的貓已經不在咬了（被送走、被打斷）：不要卡住摸摸
        self.key_strikes = self.keys.poll()
        if self.key_strikes:
            self.last_key_time = now
            self.key_times += [now] * self.key_strikes
        self.key_times = [t for t in self.key_times if now - t < 1.5]
        self.typing = len(self.key_times) >= 3
        self.check_reminders(now)
        dt = min(0.1, now - self.last_tick)
        self.last_tick = now
        for t in self.toys:
            if t.kind == "plush" and t.st.get("mode"):     # 咬著、抱著娃娃的貓不見了：娃娃掉回地上
                h = t.st.get("holder")
                ok = h in self.cats and ((t.st["mode"] == "sleep" and h.state == "sleep" and h.plush_sleep
                                          and h.plush_sleep[0] is t)
                                         or (h.toy_act and h.toy_act.get("toy") is t))
                if not ok:
                    t.st.update(mode=None, holder=None, hold=None)
                    if t.fy < t.ground_y() - 1:
                        t.airborne = True
                        t.vy = 0.0
                    t.update()
        for t in self.toys:                                 # 穿著造型衣的貓不見了：衣服掉回地上
            w = t.st.get("worn")
            if w is not None and (w not in self.cats or not w.costume or w.costume["toy"] is not t):
                t.st.pop("worn", None)
                self.drop_costume(t, t.center_x() if w not in self.cats else w.center_x(), t.screen_geo())
        for c in self.cats:                                 # 衣服被收走了
            if c.costume and not self.has_item(c.costume["toy"]):
                c.costume = None
                c.update()
        rooms = [None]
        if self.studio is not None and self.studio_members():
            rooms.append(self.studio)
        for room in rooms:                                  # 桌面、錄影室各自跑（看不到另一邊的東西）
            saved = self.enter_room(room)
            try:
                for t in self.toys:
                    t.tick(dt)
            finally:
                self.leave_room(saved)
        for t in [t for t in self.toys if t.st.get("pop") is not None
                  and now - t.t0 - t.st["pop"] > 0.75]:        # 被撞破的氣球：碎片飛完就消失（永遠不會再長出來）
            self.remove_toy(t)
        for room in rooms:
            saved = self.enter_room(room)
            try:
                for fd in list(self.foods):
                    fd.tick(dt)
                for pp in self.poops:
                    pp.tick(dt)
            finally:
                self.leave_room(saved)
        for pp in list(self.dying_poops):
            if pp.tick(dt):
                self.dying_poops.remove(pp)
                pp.close()
        if now - self._plat_time > 0.2:
            self._plat_time = now
            self.refresh_platforms()
        else:
            self.rebuild_platforms()
        for room in rooms:
            saved = self.enter_room(room)
            try:
                for c in list(self.cats):
                    self._cur_depth = c.depth
                    lfx = c.fx
                    c.tick()
                    if c.room is not None:
                        self.depth_step(c, lfx, dt)
            finally:
                self.leave_room(saved)
                self._cur_depth = 0.0

    # ---------------------------------------------------------------- 錄影室（studio.py）
    ROOM_LISTS = ("cats", "toys", "foods", "poops")

    def enter_room(self, room):
        """接下來只看得到 room 裡的貓咪、玩具、食物、便便（貓咪的 tick 裡找玩具、找朋友都只找同一邊的）。
        回傳要交給 leave_room 的東西。沒開錄影室時什麼都不改"""
        if self.studio is None:
            return None
        saved = {"room": self._cur_room, "plat": (self.platforms, self.win_platforms, self._plat_map)}
        for name in self.ROOM_LISTS:
            full = getattr(self, name)
            sub = [x for x in full if getattr(x, "room", None) is room]
            saved[name] = (full, list(sub))
            setattr(self, name, sub)
        self._cur_room = room
        if room is not None:                     # 錄影室裡沒有桌面上的視窗可以爬：換成布景裡的家具（沙發、窗台、櫃子…）
            self.win_platforms = room.scene_platforms()
        self.rebuild_platforms()
        return saved

    def leave_room(self, saved):
        if saved is None:
            return
        for name in self.ROOM_LISTS:
            full, before = saved[name]
            after = getattr(self, name)
            removed = [x for x in before if x not in after]
            added = [x for x in after if x not in before]
            setattr(self, name, [x for x in full if x not in removed] + added)
        self._cur_room = saved["room"]
        self.platforms, self.win_platforms, self._plat_map = saved["plat"]

    def depth_max(self, room=None):
        st = room or self.studio
        return st.depth_max() if st is not None else 0.0

    def depth_for(self, after, cat):
        """錄影室：貓咪走去做 after 這件事，要走到哪一排（去玩玩具＝玩具那一排、找朋友＝朋友那一排，散步＝隨便一排）"""
        def obj_depth(a):
            if isinstance(a, (ToyWindow, CatWindow, PoopWindow)) and a is not cat:
                return a.depth
            if isinstance(a, tuple):
                if len(a) >= 2 and a[0] == "scene":                             # 布景的家具都靠牆：最後面那一排
                    return 0.0
                if len(a) >= 2 and a[0] == "toy" and isinstance(a[1], int):      # 跳上玩具的平台
                    t = self.toy_by_id(a[1])
                    if t is not None:
                        return t.depth
                for b in a:
                    d = obj_depth(b)
                    if d is not None:
                        return d
            return None
        d = obj_depth(after) if after else None
        if d is None:
            d = random.uniform(0, self.depth_max(cat.room)) if random.random() < 0.6 else cat.depth_target
        return max(0.0, min(self.depth_max(cat.room), d))

    def depth_step(self, c, lfx, dt):
        """錄影室裡的貓往要去的那一排移（跟左右走的進度一起到，看起來是斜著走）"""
        D = self.depth_max(c.room)
        c.depth_target = max(0.0, min(D, c.depth_target))
        old = c.depth
        t = None
        if c.toy_act:                                     # 在玩玩具：就在玩具那一排
            t = c.toy_act["toy"]
        elif is_toy_hwnd(c.surface):                       # 站在玩具的平台上
            pl = self.platform(c.surface)
            t = pl.get("toy") if pl else None
        if t is None and c.state == "jump" and getattr(c, "jump", None) and is_toy_hwnd(c.jump.get("hwnd")):
            t = self.toy_by_id(c.jump["hwnd"][1])           # 跳上玩具的平台：空中就移到玩具那一排
        on_scene = (isinstance(c.surface, tuple) and c.surface[:1] == ("scene",)) or (
            c.state == "jump" and getattr(c, "jump", None) and isinstance(c.jump.get("hwnd"), tuple)
            and c.jump["hwnd"][:1] == ("scene",))
        if on_scene:                                      # 在家具上（或正跳上去）：靠牆那一排
            c.depth_target = 0.0
            c.depth += math.copysign(min(abs(c.depth), 420 * c.s * dt), -c.depth)
        elif t is not None and getattr(t, "room", None) is c.room:
            c.depth_target = max(0.0, min(D, t.depth))
            rem = c.depth_target - c.depth
            c.depth += math.copysign(min(abs(rem), 420 * c.s * dt), rem)
        elif c.state in ("drag",):
            return
        else:
            rem = c.depth_target - c.depth
            if abs(rem) < 0.5:
                c.depth = c.depth_target
            elif c.state in ("walk", "run") and c.target_x is not None:
                dx = abs(c.fx - lfx)
                rx = abs(c.target_x - c.fx)
                v = (180 if c.state == "run" else 55) * c.s * 0.8      # 前後最快跟左右差不多（不會一下子滑很遠）
                if dx > 0.01 and rx > 4:
                    step = rem * dx / (rx + dx)
                    step = math.copysign(min(abs(step), v * dt), step)
                else:                                         # 左右已經到了：直直往前／往後走
                    step = math.copysign(min(abs(rem), v * dt), rem)
                c.depth += step
            elif c.state in ("sit", "walk", "run", "groom", "yawn", "stretch"):
                c.depth += math.copysign(min(abs(rem), 60 * dt), rem)   # 走到了還差一點：慢慢補到那一排
        c.depth = max(0.0, min(D, c.depth))
        if c.depth != old and c.surface is None and c.state not in self.AIR_LIKE:
            c.fy = c.floor_y()
            c.place(c.fx, c.fy)

    AIR_LIKE = ("drag", "bite", "fall", "jump", "flip", "flip_prep", "climb", "climb_down", "shot", "edge_down")

    def floor_depth(self, y):
        """錄影室：全螢幕座標的 y 在哪一排（在牆上＝None）"""
        st = self.studio
        if st is None:
            return None
        f = st.stage_geo(0).bottom() + 1
        if y < f:
            return None
        return min(st.depth_max(), y - f)

    def open_studio(self):
        if self.studio is None:
            import studio as studio_mod
            self.studio = studio_mod.StudioWindow(self)
        self.studio.show()
        self.studio.showNormal()
        self.studio.raise_()
        self.studio.activateWindow()
        return self.studio

    def studio_closed(self, st):
        if self.studio is st:
            self.studio = None

    def studio_members(self):
        st = self.studio
        if st is None:
            return []
        return [w for name in self.ROOM_LISTS for w in getattr(self, name) if getattr(w, "room", None) is st]

    def set_room(self, w, room):
        """把一個東西（貓咪、玩具、食物、便便）換到桌面或錄影室：在錄影室裡時本來的小視窗變透明（錄影室幫它畫）"""
        w.room = room
        op = 0.0 if room is not None else 1.0
        for win in (w, getattr(w, "front", None)):
            if win is None:
                continue
            win.setWindowOpacity(op)
            if sys.platform == "win32" and win is w:   # 透明的小視窗滑鼠直接穿過去（交給錄影室轉過來；切到別的程式時也不會擋到）
                try:
                    import ctypes
                    u = ctypes.windll.user32
                    hwnd = int(win.winId())
                    ex = u.GetWindowLongW(hwnd, -20)
                    ex = (ex | 0x20 | 0x80000) if room is not None else (ex & ~0x20)
                    u.SetWindowLongW(hwnd, -20, ex)
                except Exception:                     # noqa: BLE001
                    pass

    def _move_item(self, w, x, y):
        """玩具、食物、便便換位置（底部中間對準 x、y），之後自己掉到地上"""
        if isinstance(w, PoopWindow):
            w.fx = x - w.width() / 2
            w.fy = w.ground_y()
            w.move(int(w.fx), int(w.fy))
            return
        w.rest = None
        w.fx = x - w.width() / 2
        w.fy = min(y - w.sp["ground"] * w.sc, w.ground_y())
        geo = w.screen_geo()
        w.fx = max(geo.left() - w.width() * 0.3, min(geo.right() - w.width() * 0.7, w.fx))
        w.airborne = w.fy < w.ground_y() - 1 and not getattr(w, "floating", False)
        w.vy = 0.0
        w._place()

    def studio_put(self, cat):
        """把一隻桌面上的貓放進錄影室：從舞台上面掉下來"""
        st = self.studio
        if st is None or cat not in self.cats or cat.room is st:
            return
        self.ensure_shown()
        geo = st.stage_geo()
        self._room_change_cat(cat, st)
        cat.depth = cat.depth_target = random.uniform(0, st.depth_max())
        cat.fx = random.uniform(geo.left() + geo.width() * 0.15, geo.right() - geo.width() * 0.15) - MIRROR_X * cat.s
        cat.fy = geo.top() + 10 - GROUND_Y * cat.s * 0.3
        cat.start_fall(0, 0)
        cat.say(random.choice(["喵？這是哪裡", "要拍片了嗎？", "喵～攝影棚！"]), 1.8)

    def studio_take(self, cat):
        """讓錄影室裡的貓回到桌面：從錄影室視窗的位置掉回桌面的地上"""
        if cat not in self.cats or cat.room is None:
            return
        self._room_change_cat(cat, None)
        cat.start_fall(0, 0)

    def _room_change_cat(self, cat, room):
        if cat.state == "bite":
            cat.bite = None
            self.biter = None
        cat.surface = None
        cat.target_x = None
        cat.queue = []
        cat.set_state("sit", 1.0)                 # 正在玩的玩具、正在走去的地方都不算了
        self.set_room(cat, room)
        if cat.costume:                           # 穿著的衣服跟著走
            self.set_room(cat.costume["toy"], room)

    def studio_clear(self):
        """錄影室關掉（或按「全部回到桌面」）：裡面的東西都回到桌面，從原本的位置掉下來"""
        st = self.studio
        if st is None:
            return
        for c in [c for c in self.cats if c.room is st]:
            self.studio_take(c)
        for w in [w for w in self.toys + self.foods + self.poops if w.room is st]:
            if isinstance(w, ToyWindow) and w.st.get("worn"):
                continue
            self.set_room(w, None)
            self._move_item(w, w.center_x() if hasattr(w, "center_x") else w.fx + w.width() / 2, w.fy + w.height())
        self.restack()
        self.save_soon()

    def room_drop(self, w, g):
        """拖著的東西在 g 放開：放在錄影室裡就進錄影室，拖到錄影室外面就回桌面"""
        st = self.studio
        if st is None:
            return
        inside = st.contains(g)
        if inside:                                        # 放在地板上：就放在那一排（拖上拖下可以換前後）
            bottom = w.fy + (GROUND_Y * w.s if isinstance(w, CatWindow) else w.sp["ground"] * w.sc
                             if hasattr(w, "sp") else w.height())
            d = self.floor_depth(bottom)
            if d is not None:
                w.depth = d
                if isinstance(w, CatWindow):
                    w.depth_target = d
        if inside and w.room is not st:
            if isinstance(w, CatWindow):
                self._room_change_cat(w, st)
                w.say(random.choice(["喵？這是哪裡", "要拍片了嗎？"]), 1.6)
            else:
                self.set_room(w, st)
        elif not inside and w.room is st:
            if isinstance(w, CatWindow):
                self._room_change_cat(w, None)
            else:
                self.set_room(w, None)

    def studio_moved(self, old, new):
        """錄影室視窗被移動、改大小、換布景：裡面的東西跟著移（貼著地板）"""
        dx = new.x() - old.x()
        dfloor = new.bottom() - old.bottom()
        st = self.studio
        D = st.depth_max() if st is not None else 0.0
        for w in [w for w in self.cats + self.toys + self.foods + self.poops if getattr(w, "room", None) is st]:
            w.depth = max(0.0, min(D, getattr(w, "depth", 0.0)))
            if isinstance(w, CatWindow):
                w.depth_target = max(0.0, min(D, w.depth_target))
        for c in [c for c in self.cats if c.room is st]:
            if isinstance(c.surface, tuple) and c.surface[:1] == ("scene",):   # 站在家具上：跟著家具（tick 裡照家具的位置移）
                if old != new and c.surface[1] != st.scene:                      # 換布景了：那個家具沒了，掉下來
                    c.start_fall()
                continue
            c.fx += dx
            c.fy += dfloor
            if c.target_x is not None:
                c.target_x += dx
            lo, hi = c.x_bounds()
            c.fx = max(lo, min(hi, c.fx))
            if c.target_x is not None:
                c.target_x = max(lo, min(hi, c.target_x))
            c.place(c.fx, c.fy)
        for w in [w for w in self.toys + self.foods + self.poops if w.room is st]:
            w.fx += dx
            w.fy += dfloor
            if isinstance(w, PoopWindow):
                w.fy = w.ground_y()
                w.move(int(w.fx), int(w.fy))
                continue
            geo = w.screen_geo()
            w.fx = max(geo.left() - w.width() * 0.3, min(geo.right() - w.width() * 0.7, w.fx))
            if w.fy > w.ground_y():
                w.fy = w.ground_y()
            w._place()

    def studio_stack(self):
        """錄影室裡的東西，由下到上（跟 restack 的順序一樣）"""
        st = self.studio
        if st is None:
            return []
        cats = [c for c in self.cats if c.room is st]
        toys = [t for t in self.toys if t.room is st]
        foods = [f for f in self.foods if f.room is st]
        out = [pp for pp in self.poops + self.dying_poops if getattr(pp, "room", None) is st]
        bottom = [t for t in toys if t.kind in self.BOTTOM_TOYS and not t.dragging]
        inside = []
        for t in bottom:
            out.append(t)
            for c in cats:
                if c.state != "drag" and c.inside_toy() is t:
                    out.append(c)
                    inside.append(c)
            if t.front:
                out.append(t.front)
        out += [t for t in toys + foods if not t.dragging and not t.rest and t not in bottom]
        out += [t for t in toys + foods if not t.dragging and t.rest]
        top_states = ("drag", "bite", "shot", "edge_down")
        out += [c for c in cats if c.state != "drag" and c not in inside and c.state not in top_states]
        out += [t.front for t in toys if t not in bottom and t.front]
        out += [c for c in cats if c.state in top_states]
        for t in toys:
            if t.dragging:
                out.append(t)
                if t.front:
                    out.append(t.front)
        inf = float("inf")

        def key(w):                                  # 後面那排先畫、前面那排後畫（同一排照上面的順序）
            if isinstance(w, CatWindow):
                return inf if w.state in top_states else w.depth
            t = getattr(w, "toy", None) if not hasattr(w, "sp") else w
            if t is None:
                return getattr(w, "depth", 0.0)
            if getattr(t, "dragging", False):
                return inf
            if getattr(t, "rest", None):
                return t.rest[0].depth
            return t.depth
        return sorted(out, key=key)

    def save_soon(self):
        if not self._save_pending:
            self._save_pending = True
            QTimer.singleShot(800, self._do_save)

    def _do_save(self):
        self._save_pending = False
        self.save()

    # ---- 健康提醒
    REMIND_TOAST = {
        "move": ("起來動一動！", "已經坐了一段時間，站起來伸展一下、走一走吧。"),
        "water": ("喝水時間到！", "記得喝口水，補充水分喔。"),
    }

    def check_reminders(self, now):
        iv = self.cfg["remind_minutes"] * 60
        if self.idle > 300:
            # 離開電腦超過 5 分鐘 = 已經起來動過了；喝水等你回來再提醒
            self.next_move = now + iv
            self.next_water = max(self.next_water, now + 60)
            return
        for kind, attr in (("move", "next_move"), ("water", "next_water")):
            if not self.cfg.get("remind_" + kind, True):
                setattr(self, attr, now + iv)
                continue
            if now >= getattr(self, attr):
                ok = self.fire_reminder(kind)
                setattr(self, attr, now + (iv if ok else 5))

    def fire_reminder(self, kind):
        cats = [c for c in self.cats if c.state not in ("drag", "bite", "fall", "jump", "flip", "flip_prep", "climb", "climb_down", "shot", "edge_down", "starve")]
        free = [c for c in cats if c.toy_claim() is None]     # 正在吃飯、玩玩具的貓先不要打擾
        cats = free or cats
        if not cats:
            return False
        cur = QCursor.pos()
        cat = min(cats, key=lambda c: abs(c.center_x() - cur.x()))
        cat.begin_remind(kind)
        if self.cfg.get("remind_toast", True) and QSystemTrayIcon.supportsMessages():
            title, msg = self.REMIND_TOAST[kind]
            self.tray.showMessage(f"{cat.look.name}：{title}", msg, self.make_icon(), 8000)
        return True

    def next_text(self):
        now = time.monotonic()
        parts = []
        if self.cfg.get("remind_move", True):
            parts.append(f"動一動 {max(0, int((self.next_move - now) / 60))} 分")
        if self.cfg.get("remind_water", True):
            parts.append(f"喝水 {max(0, int((self.next_water - now) / 60))} 分")
        return ("下次：" + "、".join(parts) + "後") if parts else "提醒已關閉"

    def set_cfg(self, key, value):
        self.cfg[key] = value
        self.save()

    def set_interval(self, mins):
        self.cfg["remind_minutes"] = mins
        now = time.monotonic()
        self.next_move = now + mins * 60
        self.next_water = now + mins * 30
        self.save()

    def keep_on_top(self):
        self.restack()

    # ---- 選單（可愛風格：樣式在 cute_menu.py）
    SIZES = (("🐭 迷你 50%", 0.5), ("🐱 小 75%", 0.75), ("😺 正常 100%", 1.0), ("😸 大 125%", 1.25),
             ("🦁 很大 150%", 1.5), ("🐯 超大 200%", 2.0))

    def cat_face(self, look, px=40):
        pm = QPixmap(px, px)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        rig = build_rig(look, "sit", 0.0, eyes="happy")
        hx, hy, r = rig.head
        sc = px * 0.94 / (r * 3.1)
        p.translate(px / 2 - hx * sc, px * 0.56 - hy * sc)
        paint_cat(p, look, rig, sc, False)
        p.end()
        return pm

    def cat_menu(self, cat, menu):
        sub = BREEDS[cat.look.breed]["name"]
        if self.cfg.get("hunger", True):
            sub += "・🍗 " + cat.hunger_label()[0] + "・💧 " + cat.thirst_label()[0]
        menu_header(menu, self.cat_face(cat.look), cat.look.name, sub)
        menu.addAction("💕 過來這裡", cat.call_over)
        self.food_menu(menu.addMenu("🍽️ 餵牠吃"), cat)
        show = menu.addMenu("🎪 表演")
        for label, act in (("🧼 理毛", "groom"), ("🥱 打哈欠", "yawn"), ("🙆 伸懶腰", "stretch"),
                           ("🤸 前空翻", "front"), ("🤸 後空翻", "back"), ("💬 說說話", "talk"),
                           ("🙌 站起來舉手", "standup"), ("💩 便便", "poop")):
            show.addAction(label, lambda a=act: cat.perform(a))
        if sys.platform == "win32":
            show.addAction("🧗 去爬視窗", lambda: cat.perform("climb"))
        if len(self.cats) >= 2:
            fr = show.addMenu("🐾 找朋友玩")
            icons = {"sniff": "👃", "groom": "👅", "chase": "🏃", "fight": "🥊", "pounce": "🐾", "cuddle": "💤"}
            for kind in ("sniff", "groom", "chase", "fight", "pounce", "cuddle"):
                fr.addAction(f"{icons[kind]} {CatWindow.SOCIAL_NAMES[kind]}", lambda k=kind: cat.perform("social:" + k))
        if self.toys:
            tm = menu.addMenu("🧸 去玩玩具")
            for t in self.toys:
                tm.addAction(QIcon(toy_pixmap(t.model, 32, color=t.color)), t.name, lambda t=t: self.send_cat_to(cat, t))
        if cat.state == "sleep":
            menu.addAction("☀️ 叫醒牠", lambda: cat.wake("喵！"))
        else:
            menu.addAction("😴 讓牠睡覺", lambda: cat.sleepy("nap"))
        if cat.costume:
            menu.addAction("👕 脫掉造型衣", cat.manual_take_off)
        if cat.room is not None:
            menu.addAction("🏠 回到桌面", lambda: self.studio_take(cat))
        elif self.studio is not None:
            menu.addAction("🎬 放進錄影室", lambda: self.studio_put(cat))
        menu.addSeparator()
        menu.addAction("🎨 換造型…", lambda: self.edit_cat(cat))
        sz = menu.addMenu("📏 大小")
        for label, v in self.SIZES:
            act = sz.addAction(label, lambda v=v: cat.set_size(v))
            act.setCheckable(True)
            act.setChecked(abs(cat.look.size - v) < 0.01)
        sz.addSeparator()
        sz.addAction("🖱️ 在貓咪身上滾滾輪也能調整").setEnabled(False)
        menu.addAction("👋 送走這隻貓", lambda: self.remove_cat(cat))

    def send_cat_to(self, cat, toy):
        if cat.state == "toy":
            cat.end_toy()
        if not cat.play_with(toy, manual=True) and not cat.emote:
            cat.say("現在不行啦", 1.6)

    def popup(self, m, pos):
        cutify(m)
        m.exec(pos)

    def show_cat_menu(self, cat, pos):
        m = QMenu()
        self.cat_menu(cat, m)
        m.addSeparator()
        self.common_actions(m)
        self.popup(m, pos)

    def show_poop_menu(self, pos):
        m = QMenu()
        menu_header(m, poop_pixmap(36), "一坨便便", "香香的（？）")
        self.scoop_action(m)
        m.addSeparator()
        self.common_actions(m)
        self.popup(m, pos)

    def scoop_action(self, m):
        n = self.total_poops()
        if n:
            a = m.addAction(QIcon(scoop_pixmap(32)), f"鏟屎（{n} 坨便便）", self.start_scoop)
        else:
            a = m.addAction(QIcon(scoop_pixmap(32)), "鏟屎（現在很乾淨 ✨）")
            a.setEnabled(False)
        return a

    def toggle(self, m, label, checked, fn):
        a = QAction(label, m)
        a.setCheckable(True)
        a.setChecked(checked)
        a.toggled.connect(fn)
        m.addAction(a)
        return a

    def common_actions(self, m):
        self.scoop_action(m)
        m.addAction("🍽️ 喵喵食堂（餵食菜單）…", lambda: self.open_food_menu())
        m.addAction("🐱 新增一隻貓", lambda: self.add_cat())
        m.addAction("🧸 玩具箱…", self.open_toybox)
        m.addAction("🎬 錄影室（Win+G 錄得到）…", self.open_studio)
        if self.toys:
            m.addAction("🧺 收起所有玩具", lambda: [self.remove_toy(t) for t in list(self.toys)])
        m.addAction("👀 全部叫出來（Ctrl+Shift+L）" if self.hidden else "🙈 全部藏起來（Ctrl+Shift+L）",
                    self.toggle_hidden)
        m.addSeparator()

        pref = m.addMenu("🐾 貓咪習慣")
        self.toggle(pref, "🏠 乖乖待著（不亂跑）", not self.cfg["wander"], self.toggle_wander)
        lv = pref.addMenu("⚡ 活潑程度")
        for n, label in ((1, "🐢 安靜（偶爾動一下）"), (2, "🐱 普通"), (3, "🐈 活潑（預設）"), (4, "🚀 超活潑（停不下來）")):
            act = lv.addAction(label, lambda n=n: self.set_cfg("activity", n))
            act.setCheckable(True)
            act.setChecked(self.cfg.get("activity", 3) == n)
        pref.addSeparator()
        self.toggle(pref, "💞 貓咪之間會互動", self.cfg.get("social", True), self.toggle_social)
        self.toggle(pref, "🧸 會自己去玩玩具", self.cfg.get("toy_play", True), lambda on: self.set_cfg("toy_play", on))
        self.toggle(pref, "💩 會便便", self.cfg.get("poop", True), lambda on: self.set_cfg("poop", on))
        self.toggle(pref, "🍗 會肚子餓、口渴", self.cfg.get("hunger", True), self.toggle_hunger)
        self.toggle(pref, "⌨️ 打字時跟著一起打字", self.cfg.get("type_along", True),
                    lambda on: self.set_cfg("type_along", on))
        if sys.platform == "win32":
            self.toggle(pref, "🪟 會跳到視窗上", self.cfg.get("climb", True), self.toggle_climb)

        rm = m.addMenu("⏰ 健康提醒")
        info = rm.addAction("🕒 " + self.next_text())
        info.setEnabled(False)
        rm.addSeparator()
        for key, label in (("remind_move", "🤸 提醒起來動一動"), ("remind_water", "💧 提醒喝水"),
                           ("remind_toast", "🔔 同時顯示 Windows 通知")):
            self.toggle(rm, label, self.cfg.get(key, True), lambda on, k=key: self.set_cfg(k, on))
        ivm = rm.addMenu("⏳ 每隔多久提醒")
        for mins in (15, 30, 45, 60, 90):
            act = ivm.addAction(f"{mins} 分鐘", lambda mins=mins: self.set_interval(mins))
            act.setCheckable(True)
            act.setChecked(self.cfg["remind_minutes"] == mins)
        rm.addSeparator()
        rm.addAction("▶️ 現在試試：動一動提醒", lambda: self.fire_reminder("move"))
        rm.addAction("▶️ 現在試試：喝水提醒", lambda: self.fire_reminder("water"))

        if sys.platform == "win32":
            self.toggle(m, "🚀 開機時自動啟動", autostart_enabled(), set_autostart)
        up = getattr(self, "updater", None)
        if up is not None:                                   # 線上更新（GitHub）
            um = m.addMenu(up.menu_label())
            um.addAction("🔍 現在檢查更新" if not up.latest else "⬇️ 下載並更新到 " + up.latest["tag"],
                         lambda: up.check(manual=True))
            self.toggle(um, "🕒 每天自動檢查有沒有新版", self.cfg.get("auto_update", True),
                        lambda on: self.set_cfg("auto_update", on))
            um.addAction("📋 這一版更新了什麼", lambda: up.show_board())
            ver = um.addAction(f"目前版本：v{VERSION}")
            ver.setEnabled(False)
        m.addSeparator()
        m.addAction("🌙 結束（貓咪下班）", self.quit)

    def rebuild_tray_menu(self):
        if not hasattr(self, "tray_menu"):
            self.tray_menu = QMenu()
            cutify(self.tray_menu)
            self.tray_menu.aboutToShow.connect(self.rebuild_tray_menu)
            self.tray.setContextMenu(self.tray_menu)
        m = self.tray_menu
        m.clear()
        menu_header(m, self.make_icon().pixmap(36, 36), "桌面貓咪", f"{len(self.cats)} 隻貓・{len(self.toys)} 個玩具")
        for cat in self.cats:
            sub = m.addMenu(QIcon(self.cat_face(cat.look, 32)), cat.look.name)
            self.cat_menu(cat, sub)
        m.addSeparator()
        self.common_actions(m)
        cutify(m)

    def on_tray(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            if self.hidden:                       # 藏起來的時候點系統匣圖示 = 叫出來
                self.toggle_hidden()
                return
            for c in self.cats:
                c.call_over()

    # ---- 快速隱藏（Ctrl+Shift+L）
    def all_windows(self):
        out = list(self.cats) + list(self.poops)
        for t in self.toys + self.foods:
            out.append(t)
            if t.front:
                out.append(t.front)
        return out

    def toggle_hidden(self):
        """把貓咪、玩具、食物、便便全部藏起來；再按一次就恢復（位置、狀態都不變）"""
        if not self.hidden:
            self.end_scoop()
            self.end_place()
            for pp in self.dying_poops:
                pp.close()
            self.dying_poops = []
            for w in self.all_windows():
                w.hide()
            self.hidden = True
            if QSystemTrayIcon.supportsMessages():
                self.tray.showMessage("桌面貓咪躲起來了", "再按一次 Ctrl+Shift+L（或點系統匣的貓咪圖示）就會回來喔～",
                                      self.make_icon(), 3000)
        else:
            self.hidden = False
            for w in self.all_windows():
                w.show()
            self.last_tick = time.monotonic()
            self.restack()
            if self.cats:
                random.choice(self.cats).say(random.choice(["喵～我回來了！", "躲貓貓結束♪", "喵？"]), 1.8)

    def ensure_shown(self):
        """藏起來的時候又要新增東西：先全部叫出來"""
        if self.hidden:
            self.toggle_hidden()

    def toggle_climb(self, on):
        self.cfg["climb"] = on
        if not on:
            for c in self.cats:
                if c.surface and not is_toy_hwnd(c.surface):
                    c.hop_off()
        self.save()

    def toggle_social(self, on):
        self.cfg["social"] = on
        if not on:
            for c in self.cats:
                c.end_social()
        self.save()

    def toggle_hunger(self, on):
        self.cfg["hunger"] = on
        for c in self.cats:
            c.thirst = 100.0 if not on else c.thirst
        if not on:
            for c in self.cats:
                c.hunger = 100.0
        self.save()

    def toggle_wander(self, on):
        self.cfg["wander"] = not on
        self.save()

    def make_icon(self):
        look = self.cats[0].look if self.cats else CatLook()
        pm = QPixmap(64, 64)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        rig = build_rig(look, "sit", 0.0)
        hx, hy, r = rig.head
        sc = 60 / (r * 3.1)
        p.translate(32 - hx * sc, 36 - hy * sc)
        paint_cat(p, look, rig, sc, False)
        p.end()
        return QIcon(pm)

    def quit(self):
        self.save()
        self.tray.hide()
        self.qapp.quit()


# ---------------------------------------------------------------- 開機自動啟動（Windows）
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _launch_command():
    if getattr(sys, "frozen", False):          # 打包成 exe
        return f'"{sys.executable}"'
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.exists(pyw):
        exe = pyw
    return f'"{exe}" "{os.path.abspath(__file__)}"'


def autostart_enabled():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, APP_NAME)
            return True
    except Exception:
        return False


def set_autostart(on, quiet=False):
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, _launch_command())
            else:
                winreg.DeleteValue(k, APP_NAME)
    except Exception as e:
        if not quiet:
            QMessageBox.warning(None, "桌面貓咪", f"設定開機啟動失敗：{e}")


def main():
    if sys.platform == "win32":
        try:   # 讓工作列和系統匣顯示我們自己的圖示
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DeskCat.DesktopPet")
        except Exception:
            pass
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    qapp = QApplication(sys.argv)
    qapp.setQuitOnLastWindowClosed(False)
    qapp.setStyleSheet(MENU_QSS)
    import single_instance
    try:
        single_instance.take_over([config_path(), legacy_config_path()])   # 先把舊的貓咪關掉（新版會先存檔）
    except Exception as e:
        print("關閉舊程式失敗：", e)
    migrate_legacy_config()
    try:
        import updater
        updater.HAD_CONFIG = os.path.exists(config_path())      # 不是全新安裝：更新完要跳更新公告
    except Exception:
        pass
    app = DeskCatApp(qapp)
    qapp.aboutToQuit.connect(app.save)
    app.instance_server = single_instance.listen(app.quit)
    sys.exit(qapp.exec())


if __name__ == "__main__":
    main()
