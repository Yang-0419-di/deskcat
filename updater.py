"""
updater.py — 線上更新（從 GitHub 的 Releases 抓新版）

1. 檢查：問 GitHub「最新一版是幾號」（api.github.com/repos/<REPO>/releases/latest），比 version.VERSION 新就有更新。
2. 更新：
   - exe 版：下載這一版附的 DeskCat.exe → 把正在跑的 exe 改名成 DeskCat.old.exe（Windows 允許改名執行中的 exe）
     → 新的放到原本的位置 → 存檔、啟動新版、自己關掉。改名失敗的話，改用一個小幫手等舊的關掉再換檔。
   - Python 版（run_cat.bat）：下載這一版的原始碼，覆蓋 .py / .bat 等檔案，再重新啟動。
   - 都不會動 DeskCat_設定 資料夾，貓咪、玩具、設定全部保留。
3. 新版啟動時 cleanup() 會刪掉留下來的 DeskCat.old.exe。

網路的部分在背景執行緒做，畫面不會卡住；結果由 QTimer 回到主執行緒處理。
"""
import json
import os
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QMessageBox, QProgressDialog

import version

API = "https://api.github.com/repos/%s/releases/latest"
UA = {"User-Agent": "DeskCat-Updater", "Accept": "application/vnd.github+json"}
HAD_CONFIG = False                # main() 會設：這次啟動前就有設定檔了（不是全新安裝）
AUTO_EVERY = 20 * 3600            # 自動檢查：最多 20 小時一次
SKIP_DIRS = {"DeskCat_設定", ".git", "build", "dist", "__pycache__", ".github"}


def frozen():
    return bool(getattr(sys, "frozen", False))


def app_dir():
    if frozen():
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def parse_ver(s):
    s = (s or "").strip().lstrip("vV")
    out = []
    for part in s.split("."):
        num = "".join(ch for ch in part if ch.isdigit())
        out.append(int(num) if num else 0)
    return tuple(out + [0] * (3 - len(out)))


def newer(tag):
    return parse_ver(tag) > parse_ver(version.VERSION)


def _is_cert_error(e):
    """是不是 SSL 憑證驗證失敗（憑證過期、找不到信任的根憑證…）"""
    r = getattr(e, "reason", e)
    return isinstance(r, ssl.SSLCertVerificationError) or "CERTIFICATE_VERIFY_FAILED" in str(e)


def _windows_store_context():
    """只用 Windows 的憑證庫（跟用 python main.py 執行時一樣）。
    exe 版裡 PyInstaller 會把打包時那份 certifi 憑證檔設成預設（SSL_CERT_FILE），那份如果很舊、還有過期的舊根憑證，
    驗證就會變成 certificate has expired；這裡完全不讀那個檔案"""
    if sys.platform != "win32" or not hasattr(ssl, "enum_certificates"):
        return None
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)        # 會驗證憑證、檢查網址（跟預設一樣安全）
    n = 0
    for store in ("ROOT", "CA"):
        try:
            certs = ssl.enum_certificates(store)
        except Exception:      # noqa: BLE001
            continue
        for cert, enc, trust in certs:
            if enc != "x509_asn":
                continue
            if trust is not True and "1.3.6.1.5.5.7.3.1" not in trust:    # 只要能用來驗證網站的
                continue
            try:
                ctx.load_verify_locations(cadata=cert)
                n += 1
            except ssl.SSLError:
                pass
    return ctx if n else None


def _contexts():
    """依序試的 SSL 設定（都會驗證憑證，不會關掉驗證）：
    1. 預設  2. 只用 Windows 的憑證庫（不讀 exe 裡那份可能很舊的 certifi）  3. 程式自帶的 certifi"""
    yield None
    try:
        ctx = _windows_store_context()
        if ctx is not None:
            yield ctx
    except Exception:          # noqa: BLE001
        pass
    try:
        import certifi
        yield ssl.create_default_context(cafile=certifi.where())
    except Exception:          # noqa: BLE001  沒有 certifi：只能用系統的
        pass


def urlopen(req, timeout):
    """跟 urllib.request.urlopen 一樣，但憑證驗證失敗時換另一個憑證庫再試一次（不會關掉驗證）"""
    last = None
    for ctx in _contexts():
        try:
            return urllib.request.urlopen(req, timeout=timeout, context=ctx)
        except Exception as e:  # noqa: BLE001
            if not _is_cert_error(e):
                raise
            last = e
    raise last


def _ssl_info():
    """回報問題時用：現在用的是哪個憑證檔、OpenSSL 版本"""
    try:
        cert = os.environ.get("SSL_CERT_FILE") or ssl.get_default_verify_paths().cafile or "（Windows 憑證庫）"
        return "（%s、%s、憑證檔：%s）" % ("exe 版" if frozen() else "Python 版", ssl.OPENSSL_VERSION, cert)
    except Exception:          # noqa: BLE001
        return ""


def friendly_error(err):
    """連不上 GitHub 時給使用者看的說明"""
    if err is not None and _is_cert_error(err):
        return ("電腦說 GitHub 的網站憑證有問題（" + str(err) + "）。\n\n"
                "通常是這幾個原因：\n"
                "1. 電腦的日期、時間不對（右下角時鐘 → 調整日期和時間 → 開啟「自動設定時間」，再按「立即同步」）\n"
                "2. 防毒軟體的「HTTPS 掃描／網頁防護」攔截了連線（先暫時關掉試試，或把 DeskCat.exe 加入例外）\n"
                "3. Windows 很久沒更新（執行 Windows Update）\n"
                "也可以直接到 GitHub 的 Releases 頁面手動下載 DeskCat.exe。\n\n"
                + _ssl_info())
    return str(err) if err else "找不到任何版本"


def fetch_latest(timeout=10):
    """回傳 dict(tag, notes, exe_url, exe_size, zip_url, page)；失敗丟例外"""
    req = urllib.request.Request(API % version.REPO, headers=UA)
    with urlopen(req, timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    exe = next((a for a in data.get("assets", []) if a.get("name", "").lower() == version.EXE_ASSET.lower()), None)
    return dict(tag=data.get("tag_name", ""), notes=(data.get("body") or "").strip(),
                exe_url=exe and exe.get("browser_download_url"), exe_size=exe and exe.get("size"),
                zip_url=data.get("zipball_url"), page=data.get("html_url"))


def download(url, dest, progress, size_hint=None):
    """下載到 dest；progress(已下載, 總共) 會在背景執行緒被呼叫"""
    req = urllib.request.Request(url, headers={"User-Agent": UA["User-Agent"]})
    with urlopen(req, 30) as r, open(dest, "wb") as f:
        total = int(r.headers.get("Content-Length") or size_hint or 0)
        got = 0
        while True:
            chunk = r.read(256 * 1024)
            if not chunk:
                break
            f.write(chunk)
            got += len(chunk)
            progress(got, total)
    return got


def notes_items(text):
    import notice_board
    return notice_board.parse_notes(text)


def cleanup():
    """新版啟動時：把上次更新留下的 DeskCat.old.exe／下載到一半的檔案刪掉（還被鎖住就晚點再試）"""
    d = app_dir()
    left = []
    for name in os.listdir(d):
        low = name.lower()
        if low.endswith(".old.exe") or low.endswith(".new.exe"):
            try:
                os.remove(os.path.join(d, name))
            except Exception:
                left.append(name)
    if left:
        QTimer.singleShot(15000, cleanup)


class _Job:
    """背景執行緒做事，主執行緒用 QTimer 每 0.1 秒看一下結果"""

    def __init__(self, work, done, tick=None):
        self.result = None
        self.error = None
        self.finished = False
        self.progress = (0, 0)
        self.done, self.tick = done, tick

        def run():
            try:
                self.result = work(self)
            except Exception as e:      # noqa: BLE001
                self.error = e
            self.finished = True
        threading.Thread(target=run, daemon=True).start()
        self.timer = QTimer()
        self.timer.timeout.connect(self._poll)
        self.timer.start(100)

    def _poll(self):
        if self.tick:
            self.tick(*self.progress)
        if self.finished:
            self.timer.stop()
            self.done(self.result, self.error)


class Updater:
    def __init__(self, app):
        self.app = app
        self.latest = None          # 檢查到的新版（dict），沒有新版是 None
        self.busy = False
        self._job = None
        try:
            cleanup()
        except Exception:
            pass
        QTimer.singleShot(25000, self.auto_check)
        self.board = None
        QTimer.singleShot(2500, self.after_update)

    # ---------------------------------------------------------------- 更新完：更新公告布告欄
    def after_update(self):
        """這一版第一次開啟：如果是從舊版更新上來的，跳出更新公告"""
        cfg = self.app.cfg
        last = cfg.get("last_version")
        cfg["last_version"] = version.VERSION
        try:
            self.app.save()
        except Exception:
            pass
        if last == version.VERSION or (last is None and not HAD_CONFIG):
            return                                   # 同一版／全新安裝：不用公告
        if last and parse_ver(last) > parse_ver(version.VERSION):
            return                                   # 換回舊版：不用公告
        mine = (version.VERSION, list(getattr(version, "NOTES", []) or []))

        def show(sections):
            self.show_board(sections, from_ver=last)
        if not last:
            show([mine])
            return

        def work(job):                               # 跳過好幾版：去 GitHub 拿中間那幾版的內容
            req = urllib.request.Request(("https://api.github.com/repos/%s/releases?per_page=30") % version.REPO,
                                         headers=UA)
            with urlopen(req, 6) as r:
                return json.loads(r.read().decode("utf-8"))

        def done(rels, err):
            secs = [mine]
            if not err and isinstance(rels, list):
                for rel in rels:
                    tag = rel.get("tag_name", "")
                    if parse_ver(last) < parse_ver(tag) < parse_ver(version.VERSION) and not rel.get("draft"):
                        secs.append((tag.lstrip("vV"), notes_items(rel.get("body"))))
                secs = [secs[0]] + sorted(secs[1:], key=lambda s: parse_ver(s[0]), reverse=True)
            show(secs)
        self._board_job = _Job(work, done)

    def show_board(self, sections=None, from_ver=None):
        """打開更新公告布告欄（沒給內容就是這一版的 NOTES）"""
        import notice_board
        if sections is None:
            sections = [(version.VERSION, list(getattr(version, "NOTES", []) or []))]
        sections = [("v" + t.lstrip("vV"), items) for t, items in sections]
        look = self.app.cats[0].look if getattr(self.app, "cats", None) else None
        try:
            if self.board is not None:
                self.board.close()
        except RuntimeError:
            pass
        self.board = notice_board.NoticeBoard(sections, "v" + version.VERSION, look,
                                              ("v" + from_ver.lstrip("vV")) if from_ver else None)
        self.board.show()
        self.board.raise_()
        self.board.activateWindow()

    # ---------------------------------------------------------------- 選單文字
    def menu_label(self):
        if self.latest:
            return f"🔄 更新到 {self.latest['tag']}（有新版！）"
        return f"🔄 檢查更新（目前 v{version.VERSION}）"

    # ---------------------------------------------------------------- 檢查
    def auto_check(self):
        cfg = self.app.cfg
        if not cfg.get("auto_update", True):
            return
        if time.time() - cfg.get("update_checked", 0) < AUTO_EVERY:
            return
        self.check(manual=False)

    def check(self, manual=True):
        if self.busy:
            return
        if manual and self.latest:          # 已經知道有新版：直接問要不要更新
            self.ask(self.latest)
            return
        self.busy = True

        def done(info, err):
            self.busy = False
            self.app.cfg["update_checked"] = time.time()
            try:
                self.app.save()
            except Exception:
                pass
            if getattr(err, "code", None) == 404:            # 倉庫還沒有發佈任何一版
                if manual:
                    QMessageBox.information(None, "桌面貓咪", f"GitHub 上還沒有發佈任何版本（目前 v{version.VERSION}）。")
                return
            if err or not info or not info.get("tag"):
                if manual:
                    QMessageBox.information(None, "桌面貓咪", "沒辦法連到 GitHub 檢查更新，等一下再試試看。\n\n"
                                            + friendly_error(err))
                return
            if not newer(info["tag"]):
                self.latest = None
                if manual:
                    QMessageBox.information(None, "桌面貓咪", f"已經是最新版了（v{version.VERSION}）♪")
                return
            self.latest = info
            if manual:
                self.ask(info)
            else:
                try:
                    self.app.tray.showMessage("桌面貓咪有新版 " + info["tag"],
                                              "右鍵貓咪 →「🔄 更新到 " + info["tag"] + "」就會自動更新～",
                                              self.app.make_icon(), 10000)
                except Exception:
                    pass
        self._job = _Job(lambda job: fetch_latest(), done)

    # ---------------------------------------------------------------- 更新
    def ask(self, info):
        notes = info["notes"] or "（沒有寫更新內容）"
        if len(notes) > 900:
            notes = notes[:900] + "…"
        box = QMessageBox()
        box.setWindowTitle("桌面貓咪：有新版")
        box.setText(f"有新版 {info['tag']}（你現在是 v{version.VERSION}）\n\n這一版的內容：\n{notes}\n\n"
                    "要現在更新嗎？更新完會自動重新開啟，貓咪、玩具和設定都會保留。")
        yes = box.addButton("更新", QMessageBox.AcceptRole)
        box.addButton("之後再說", QMessageBox.RejectRole)
        box.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        box.exec()
        if box.clickedButton() is yes:
            self.install(info)

    def install(self, info):
        if frozen() and not info.get("exe_url"):
            QMessageBox.warning(None, "桌面貓咪", f"{info['tag']} 這一版沒有附 {version.EXE_ASSET}，沒辦法自動更新。")
            return
        self.busy = True
        dlg = QProgressDialog("正在下載新版…", None, 0, 100)
        dlg.setWindowTitle("桌面貓咪：更新中")
        dlg.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        dlg.setMinimumDuration(0)
        dlg.setAutoClose(False)
        dlg.setValue(0)
        dlg.show()
        d = app_dir()

        def work(job):
            def prog(got, total):
                job.progress = (got, total)
            if frozen():
                dest = os.path.join(d, "DeskCat.new.exe")
                got = download(info["exe_url"], dest, prog, info.get("exe_size"))
                with open(dest, "rb") as f:
                    head = f.read(2)
                if head != b"MZ" or (info.get("exe_size") and got != info["exe_size"]):
                    os.remove(dest)
                    raise RuntimeError("下載的檔案不完整，請再試一次")
                return dest
            tmp = os.path.join(tempfile.gettempdir(), "deskcat_update.zip")
            download(info["zip_url"], tmp, prog)
            return tmp

        def tick(got, total):
            if total:
                dlg.setValue(min(99, int(got * 100 / total)))
                dlg.setLabelText(f"正在下載新版… {got / 1048576:.1f} / {total / 1048576:.1f} MB")
            else:
                dlg.setLabelText(f"正在下載新版… {got / 1048576:.1f} MB")

        def done(path, err):
            dlg.close()
            self.busy = False
            if err:
                QMessageBox.warning(None, "桌面貓咪", f"更新失敗：{err}")
                return
            try:
                if frozen():
                    self._swap_exe(path)
                else:
                    self._swap_source(path)
            except Exception as e:      # noqa: BLE001
                QMessageBox.warning(None, "桌面貓咪", f"更新失敗：{e}")
        self._job = _Job(work, done, tick)

    def _restart(self, cmd):
        """存檔 → 啟動新版 → 自己關掉（新版啟動時也會請舊的讓位）"""
        try:
            self.app.save()
        except Exception:
            pass
        flags = 0
        if sys.platform == "win32":
            flags = 0x00000008 | 0x00000200      # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        subprocess.Popen(cmd, cwd=app_dir(), creationflags=flags, close_fds=True)
        QTimer.singleShot(300, self.app.quit)

    def _swap_exe(self, new):
        exe = os.path.abspath(sys.executable)
        old = os.path.join(os.path.dirname(exe), "DeskCat.old.exe")
        try:
            if os.path.exists(old):
                os.remove(old)
            os.replace(exe, old)                 # 執行中的 exe 可以改名
        except OSError:
            self._swap_exe_later(new, exe)       # 改名失敗：等舊的關掉再換
            return
        try:
            os.replace(new, exe)
        except OSError:
            os.replace(old, exe)                 # 換不過去：還原
            raise
        try:
            self._restart([exe])
        except Exception:
            os.replace(exe, new)                 # 新版開不起來：還原舊版
            os.replace(old, exe)
            raise

    def _swap_exe_later(self, new, exe):
        """小幫手（PowerShell）：等這隻程式關掉 → 把新版搬到原本的位置 → 開啟新版"""
        import base64
        ps = (
            "$p=%d; while (Get-Process -Id $p -ErrorAction SilentlyContinue) { Start-Sleep -Milliseconds 300 }\n"
            "for ($i=0; $i -lt 60; $i++) { try { Move-Item -LiteralPath '%s' -Destination '%s' -Force -ErrorAction Stop; break }"
            " catch { Start-Sleep -Milliseconds 500 } }\n"
            "Start-Process -FilePath '%s'\n"
        ) % (os.getpid(), new.replace("'", "''"), exe.replace("'", "''"), exe.replace("'", "''"))
        enc = base64.b64encode(ps.encode("utf-16-le")).decode("ascii")
        try:
            self.app.save()
        except Exception:
            pass
        subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-EncodedCommand", enc],
                         creationflags=0x08000000, close_fds=True)     # CREATE_NO_WINDOW
        QTimer.singleShot(300, self.app.quit)

    def _swap_source(self, zpath):
        """Python 版：把新版的原始碼解開，覆蓋程式資料夾裡的檔案（不動 DeskCat_設定）"""
        d = app_dir()
        with zipfile.ZipFile(zpath) as z:
            names = z.namelist()
            root = names[0].split("/")[0] + "/" if names else ""
            if not any(n == root + "main.py" for n in names):
                raise RuntimeError("下載的原始碼裡找不到 main.py")
            for n in names:
                if n.endswith("/") or not n.startswith(root):
                    continue
                rel = n[len(root):]
                if not rel or rel.split("/")[0] in SKIP_DIRS:
                    continue
                dest = os.path.join(d, *rel.split("/"))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                data = z.read(n)
                tmp = dest + ".tmp"
                with open(tmp, "wb") as f:
                    f.write(data)
                os.replace(tmp, dest)
        try:
            os.remove(zpath)
        except Exception:
            pass
        exe = sys.executable
        pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.exists(pyw):
            exe = pyw
        self._restart([exe, os.path.join(d, "main.py")])

