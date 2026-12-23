"""
single_instance.py — 同一時間只跑一份貓咪程式

啟動時：
1. 新版（有這個機制的版本）：透過本機通道請舊的那份「存檔後自己關掉」。
2. 舊版（沒有這個機制）：找出還在跑的 DeskCat.exe，以及用 Python 跑 main.py 的舊貓咪，直接結束它們。
   舊版每次改設定都會立刻存檔，所以設定不會遺失；結束前也會先備份 config.json，
   萬一舊程式剛好在寫檔時被結束導致檔案壞掉，會自動還原。
3. 開始監聽，之後再有新的一份啟動時，就換這份乖乖讓位。
"""
import getpass
import json
import os
import subprocess
import sys
import time

from PySide6.QtNetwork import QLocalServer, QLocalSocket

try:
    _USER = getpass.getuser()
except Exception:
    _USER = "user"
SERVER_NAME = "DeskCat.SingleInstance." + "".join(ch for ch in _USER if ch.isalnum())


# ---------------------------------------------------------------- 新版之間：請舊的自己關掉
def ask_running_to_quit(timeout=6.0):
    """有新版的貓咪在跑的話，請它存檔後關閉。回傳 True 表示有找到並且它已經關了"""
    sock = QLocalSocket()
    sock.connectToServer(SERVER_NAME)
    if not sock.waitForConnected(500):
        return False
    sock.write(b"quit\n")
    sock.flush()
    sock.waitForBytesWritten(1000)
    sock.waitForDisconnected(int(timeout * 1000))      # 舊的存完檔、結束時通道就會斷開
    end = time.monotonic() + 2.0
    while time.monotonic() < end:                      # 確認通道真的不見了
        probe = QLocalSocket()
        probe.connectToServer(SERVER_NAME)
        if not probe.waitForConnected(200):
            return True
        probe.abort()
        time.sleep(0.2)
    return False


def listen(on_quit_request):
    """開始監聽；之後有新的一份啟動並要求讓位時，呼叫 on_quit_request()"""
    QLocalServer.removeServer(SERVER_NAME)             # 清掉上次當機留下的殘骸
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.UserAccessOption)

    def on_conn():
        conn = server.nextPendingConnection()
        if conn is None:
            return

        def on_read():
            if b"quit" in bytes(conn.readAll()):
                on_quit_request()
        conn.readyRead.connect(on_read)
        if conn.bytesAvailable():
            on_read()

    server.newConnection.connect(on_conn)
    server.listen(SERVER_NAME)
    return server


# ---------------------------------------------------------------- 舊版：找出來直接結束（只支援 Windows）
def _k32():
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    H = wintypes.HANDLE
    k32.CreateToolhelp32Snapshot.restype = H
    k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    for fn in ("Process32FirstW", "Process32NextW", "Module32FirstW", "Module32NextW"):
        getattr(k32, fn).argtypes = [H, ctypes.c_void_p]
        getattr(k32, fn).restype = wintypes.BOOL
    k32.CloseHandle.argtypes = [H]
    k32.OpenProcess.restype = H
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.TerminateProcess.argtypes = [H, wintypes.UINT]
    k32.WaitForSingleObject.argtypes = [H, wintypes.DWORD]
    return k32


def _processes():
    """[(pid, parent_pid, exe 檔名)]"""
    import ctypes
    from ctypes import wintypes

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                    ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_void_p),
                    ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                    ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                    ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]

    k32 = _k32()
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)        # TH32CS_SNAPPROCESS
    out = []
    if not snap or snap == wintypes.HANDLE(-1).value:
        return out
    try:
        e = PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(e)
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out.append((e.th32ProcessID, e.th32ParentProcessID, e.szExeFile))
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return out


def _loads_qt(pid):
    """這個程式有沒有載入 Qt / PySide6"""
    import ctypes
    from ctypes import wintypes

    class MODULEENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("th32ModuleID", wintypes.DWORD),
                    ("th32ProcessID", wintypes.DWORD), ("GlblcntUsage", wintypes.DWORD),
                    ("ProccntUsage", wintypes.DWORD), ("modBaseAddr", ctypes.c_void_p),
                    ("modBaseSize", wintypes.DWORD), ("hModule", wintypes.HMODULE),
                    ("szModule", ctypes.c_wchar * 256), ("szExePath", ctypes.c_wchar * 260)]

    k32 = _k32()
    snap = k32.CreateToolhelp32Snapshot(0x8 | 0x10, pid)   # SNAPMODULE | SNAPMODULE32
    if not snap or snap == wintypes.HANDLE(-1).value:
        return False
    try:
        m = MODULEENTRY32W()
        m.dwSize = ctypes.sizeof(m)
        ok = k32.Module32FirstW(snap, ctypes.byref(m))
        while ok:
            name = m.szModule.lower()
            if name.startswith("qt6core") or name.startswith("pyside6"):
                return True
            ok = k32.Module32NextW(snap, ctypes.byref(m))
    finally:
        k32.CloseHandle(snap)
    return False


def _has_cat_window(pid):
    """這個程式有沒有「永遠置頂的 Qt 工具視窗」（就是貓咪本身）"""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    found = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        p = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid:
            buf = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, buf, 256)
            ex = user32.GetWindowLongW(hwnd, -20)           # GWL_EXSTYLE
            if "QWindowTool" in buf.value and ex & 0x8:     # WS_EX_TOPMOST
                found.append(hwnd)
                return False
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return bool(found)


def _command_lines(pids):
    """用 PowerShell 查這些程式的完整命令列：{pid: 命令列}"""
    if not pids:
        return {}
    ids = ",".join(str(p) for p in pids)
    ps = (f"Get-CimInstance Win32_Process | Where-Object {{ @({ids}) -contains $_.ProcessId }} | "
          f"Select-Object ProcessId,CommandLine | ConvertTo-Json -Compress")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                           capture_output=True, text=True, timeout=15, stdin=subprocess.DEVNULL,
                           creationflags=0x08000000)              # CREATE_NO_WINDOW
        data = json.loads(r.stdout or "[]")
        if isinstance(data, dict):
            data = [data]
        return {int(d["ProcessId"]): d.get("CommandLine") or "" for d in data}
    except Exception:
        return {}


def _is_main_py_of_deskcat(cmd, pid):
    """命令列是不是在跑貓咪的 main.py"""
    low = cmd.lower().replace('"', " ")
    if "main.py" not in low:
        return False
    # 有完整路徑（開機自動啟動就是這樣）：確認那個資料夾真的是貓咪程式
    for part in cmd.replace('"', "\n").split("\n"):
        part = part.strip()
        if part.lower().endswith("main.py") and os.path.isabs(part):
            folder = os.path.dirname(part)
            return os.path.exists(os.path.join(folder, "cat_render.py"))
    # 只有 main.py（run_cat.bat 這樣啟動）：要有載入 Qt，而且有置頂的貓咪視窗才算
    return _loads_qt(pid) and _has_cat_window(pid)


def find_old_copies():
    """回傳還在跑的舊貓咪程式的 pid（不包含自己）"""
    if sys.platform != "win32":
        return []
    procs = _processes()
    parent = {p: pp for p, pp, _ in procs}
    mine = set()                                        # 自己和自己的上層（單檔 exe 會有一個外殼程式）
    p = os.getpid()
    while p and p not in mine:
        mine.add(p)
        p = parent.get(p)
    my_exe = os.path.basename(sys.executable).lower() if getattr(sys, "frozen", False) else ""
    targets, pythons = [], []
    for pid, _, exe in procs:
        if pid in mine:
            continue
        name = exe.lower()
        if name == "deskcat.exe" or (my_exe and name == my_exe):
            targets.append(pid)
        elif name in ("python.exe", "pythonw.exe") or (name.startswith("python3") and name.endswith(".exe")):
            pythons.append(pid)
    cmds = _command_lines(pythons)
    targets += [pid for pid in pythons if _is_main_py_of_deskcat(cmds.get(pid, ""), pid)]
    return targets


def kill(pids, wait=4.0):
    k32 = _k32()
    handles = []
    for pid in pids:
        h = k32.OpenProcess(0x0001 | 0x00100000, False, pid)   # PROCESS_TERMINATE | SYNCHRONIZE
        if h:
            k32.TerminateProcess(h, 0)
            handles.append(h)
    deadline = time.monotonic() + wait
    for h in handles:
        k32.WaitForSingleObject(h, max(0, int((deadline - time.monotonic()) * 1000)))
        k32.CloseHandle(h)


# ---------------------------------------------------------------- 整個流程
def take_over(config_paths):
    """在載入設定之前呼叫：把舊的貓咪關掉。回傳關掉的數量（說明用）"""
    closed = 0
    if ask_running_to_quit():
        closed += 1
    if sys.platform != "win32":
        return closed
    try:
        old = find_old_copies()
    except Exception:
        old = []
    if old:
        backups = {}
        for path in dict.fromkeys(config_paths):
            try:
                with open(path, "rb") as f:
                    data = f.read()
                json.loads(data.decode("utf-8"))
                backups[path] = data
            except Exception:
                pass
        kill(old)
        closed += len(old)
        for path, data in backups.items():          # 舊程式剛好在寫檔時被關掉 → 還原
            try:
                with open(path, encoding="utf-8") as f:
                    json.load(f)
            except Exception:
                with open(path, "wb") as f:
                    f.write(data)
    return closed
