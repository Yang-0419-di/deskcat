"""
window_tops.py — 找出桌面上「貓咪可以站上去」的視窗上緣（只支援 Windows）

回傳的每個平台：
    {"hwnd": 視窗代碼, "y": 上緣高度, "x1": 左端, "x2": 右端,
     "wl": 視窗左邊界, "wr": 視窗右邊界, "wb": 視窗下緣}
座標都已換算成 Qt 的邏輯座標（處理過 125%、150% 之類的螢幕縮放）。
被其他視窗蓋住的部分會被切掉，所以貓咪只會站在看得到的那段上緣。
"""
import os
import sys

SKIP_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
                "NotifyIconOverflowWindow", "Windows.UI.Core.CoreWindow", "XamlExplorerHostIslandWindow",
                "TopLevelWindowForOverflowXamlIsland"}
MIN_W, MIN_H = 160, 80


def _raw_windows():
    """由上到下（Z 順序）列出看得見的一般視窗，座標為實體像素"""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    dwmapi = ctypes.windll.dwmapi
    my_pid = os.getpid()
    out = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        try:
            if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                return True
            cloaked = ctypes.c_int(0)
            dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
            if cloaked.value:                      # 其他虛擬桌面或隱藏的 UWP 視窗
                return True
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == my_pid:                # 貓咪自己
                return True
            if user32.GetWindowLongW(hwnd, -20) & 0x80:   # WS_EX_TOOLWINDOW
                return True
            if user32.GetWindowTextLengthW(hwnd) == 0:
                return True
            cls = ctypes.create_unicode_buffer(128)
            user32.GetClassNameW(hwnd, cls, 128)
            if cls.value in SKIP_CLASSES:
                return True
            rect = wintypes.RECT()
            # 用 DWM 的實際外框（不含看不見的縮放邊框）
            if dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rect), ctypes.sizeof(rect)) != 0:
                user32.GetWindowRect(hwnd, ctypes.byref(rect))
            if rect.right - rect.left >= MIN_W and rect.bottom - rect.top >= MIN_H:
                out.append((int(hwnd), rect.left, rect.top, rect.right, rect.bottom))
        except Exception:
            pass
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return out


def _to_logical(x, y, screens):
    """實體像素 -> Qt 邏輯座標"""
    for scr in screens:
        g = scr.geometry()
        dpr = scr.devicePixelRatio()
        if g.left() <= x < g.left() + g.width() * dpr and g.top() <= y < g.top() + g.height() * dpr:
            return g.left() + (x - g.left()) / dpr, g.top() + (y - g.top()) / dpr
    return float(x), float(y)


def visible_tops(windows):
    """windows：由上到下的 (hwnd, l, t, r, b)。回傳每個視窗上緣沒被蓋住的線段。"""
    plats = []
    for i, (hwnd, l, t, r, b) in enumerate(windows):
        segs = [(l, r)]
        for (_, l2, t2, r2, b2) in windows[:i]:
            # 上面的視窗蓋住這條線，或蓋住線的正上方（貓會站在那裡）
            if t2 < t + 2 and b2 > t - 40:
                new = []
                for a, c in segs:
                    if r2 <= a or l2 >= c:
                        new.append((a, c))
                        continue
                    if l2 > a:
                        new.append((a, l2))
                    if r2 < c:
                        new.append((r2, c))
                segs = new
                if not segs:
                    break
        for a, c in segs:
            if c - a >= 60:
                plats.append({"hwnd": hwnd, "y": t, "x1": a, "x2": c, "wl": l, "wr": r, "wb": b})
    return plats


def get_platforms(screens):
    if sys.platform != "win32":
        return []
    try:
        raw = _raw_windows()
    except Exception:
        return []
    out = []
    for p in visible_tops(raw):
        x1, y = _to_logical(p["x1"], p["y"], screens)
        x2, _ = _to_logical(p["x2"] - 1, p["y"], screens)
        wl, _ = _to_logical(p["wl"], p["y"], screens)
        wr, _ = _to_logical(p["wr"] - 1, p["y"], screens)
        _, wb = _to_logical(p["wl"], p["wb"] - 1, screens)
        out.append({"hwnd": p["hwnd"], "y": y, "x1": x1, "x2": x2 + 1, "wl": wl, "wr": wr + 1, "wb": wb + 1})
    return out
