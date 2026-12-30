"""
publish.py — 把這一版推上 GitHub 並發佈（publish.bat 會呼叫這個檔案）

做的事：
0. 先關掉正在跑的貓咪（請它存檔後自己關；關不掉再強制結束 DeskCat.exe）。
1. 檢查電腦上有 Git 和 GitHub CLI（gh），而且 gh 已經登入。
2. 檢查 dist\\DeskCat.exe 已經打包好、而且比程式碼新（不是的話會問要不要先打包）。
3. 檢查 version.py 的版本號還沒發佈過。
4. 把程式碼推上 GitHub（DeskCat_設定、dist 這些不會傳上去，見 .gitignore）。
5. 建立這一版的 Release：標籤 v版本號、附上 DeskCat.exe、內容用 RELEASE_NOTES.md。
之後別台電腦按「🔄 檢查更新」就會拿到這一版。
"""
import os
import shutil
import subprocess
import time
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)
import version  # noqa: E402

TAG = "v" + version.VERSION          # 會在 decide_version() 裡視情況自動往上加
URL = "https://github.com/%s.git" % version.REPO
EXE = os.path.join("dist", version.EXE_ASSET)


def say(*a):
    print(*a, flush=True)


def fail(msg):
    say("")
    say("=" * 60)
    say(msg)
    say("=" * 60)
    sys.exit(1)


def run(cmd, check=True, capture=False):
    r = subprocess.run(cmd, cwd=HERE, text=True, encoding="utf-8", errors="replace",
                       stdout=subprocess.PIPE if capture else None,
                       stderr=subprocess.PIPE if capture else None)
    if check and r.returncode != 0:
        fail("指令失敗：" + " ".join(cmd) + ("\n" + (r.stderr or "") if capture else ""))
    return r


def out(cmd):
    r = run(cmd, check=False, capture=True)
    return (r.stdout or "").strip() if r.returncode == 0 else ""


def newest_source_time():
    t = 0
    for root, dirs, files in os.walk(HERE):
        dirs[:] = [d for d in dirs if d not in ("DeskCat_設定", "build", "dist", ".git", "__pycache__")]
        for f in files:
            if f.endswith(".py"):
                t = max(t, os.path.getmtime(os.path.join(root, f)))
    return t


ALLOWED = {".py", ".bat", ".md", ".txt", ".gitignore", ".gitattributes", ".spec", ".json", ".ico"}
LIMIT_MB = 60          # 程式碼（含布偶貓、緬因貓的零件圖）正常只有十幾 MB；超過這個才是真的混了大東西


def _code(n):
    ext = os.path.splitext(n)[1].lower() or os.path.basename(n).lower()
    return ext in ALLOWED


def _remember_skip(names):
    """把跳過的檔案記在 .git/info/exclude（只在這台電腦，不會傳上去），下次就不會再看到它們"""
    path = os.path.join(HERE, ".git", "info", "exclude")
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        old = open(path, encoding="utf-8").read().splitlines() if os.path.exists(path) else []
        pats = []
        for n in names:
            top = n.split("/")[0]
            pat = "/" + top + "/" if "/" in n else "/" + n          # 整個資料夾（例如 素材/）或單一檔案
            if pat not in old and pat not in pats:
                pats.append(pat)
        if pats:
            with open(path, "a", encoding="utf-8") as f:
                f.write("\n# publish.py 自動跳過的非程式檔\n" + "\n".join(pats) + "\n")
    except OSError:
        pass


def remove_old_files():
    """version.py 的 REMOVED 列的是舊版留下來、已經不用的檔案：解壓縮覆蓋不會刪掉它們，這裡幫忙刪"""
    for n in getattr(version, "REMOVED", []) or []:
        path = os.path.join(HERE, n)
        if os.path.isfile(path):
            try:
                os.remove(path)
                say("刪掉舊版留下來的檔案：" + n)
            except OSError:
                pass


def filter_staged():
    """只把程式碼傳上 GitHub。圖片、Word 檔、素材資料夾…這些自動跳過（留在你電腦裡），不會停下來"""
    names = [n for n in out(["git", "-c", "core.quotepath=false", "diff", "--cached", "--name-only",
                              "--diff-filter=AM"]).splitlines() if n]
    odd = [n for n in names if not _code(n)]
    for i in range(0, len(odd), 50):                                 # 從這次要傳的東西裡拿掉
        run(["git", "reset", "-q", "--"] + odd[i:i + 50], check=False, capture=True)
    if odd:
        say("這些不是程式，不會傳上 GitHub（檔案還在你的資料夾裡，下次也會自動略過）：")
        for n in odd[:10]:
            say("  - " + n)
        if len(odd) > 10:
            say("  …還有 %d 個" % (len(odd) - 10))
        say("")
        _remember_skip(odd)
    total = 0
    big = []
    for n in names:
        if n in odd:
            continue
        try:
            sz = os.path.getsize(os.path.join(HERE, n))
        except OSError:
            continue
        total += sz
        big.append((sz, n))
    if total / 1048576 <= LIMIT_MB:
        return
    run(["git", "reset", "-q"], check=False, capture=True)
    lines = ["要傳上去的程式碼太大了（%.1f MB），先停下來。最大的幾個：" % (total / 1048576), ""]
    for sz, n in sorted(big, reverse=True)[:10]:
        lines.append("  %8.1f MB  %s" % (sz / 1048576, n))
    lines += ["", "這通常是資料夾裡混了別的 .py 專案或備份。請把不相干的東西搬走，再執行一次 publish.bat。"]
    fail("\n".join(lines))


def ver_tuple(s):
    out = []
    for part in (s or "").strip().lstrip("vV").split("."):
        num = "".join(ch for ch in part if ch.isdigit())
        out.append(int(num) if num else 0)
    return tuple((out + [0, 0, 0])[:3])


def published_versions():
    """GitHub 上已經發佈的版本（tuple 的清單）"""
    txt = out(["gh", "release", "list", "--repo", version.REPO, "--limit", "100",
               "--json", "tagName", "--jq", ".[].tagName"])
    return [ver_tuple(t) for t in txt.splitlines() if t.strip()]


def decide_version():
    """version.py 的版本號已經發佈過（或比 GitHub 上最新的還舊）→ 自動改成最新那版 +1，寫回 version.py"""
    global TAG
    pubs = published_versions()
    mine = ver_tuple(version.VERSION)
    if not pubs or mine > max(pubs):
        return
    top = max(pubs)
    new = "%d.%d.%d" % (top[0], top[1], top[2] + 1)
    why = "已經發佈過了" if mine in pubs else "比 GitHub 上最新的 v%d.%d.%d 舊" % top
    say("v%s %s，這次自動改成 v%s" % (version.VERSION, why, new))
    path = os.path.join(HERE, "version.py")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    import re
    text, n = re.subn(r'^VERSION\s*=\s*"[^"]*"', 'VERSION = "%s"' % new, text, count=1, flags=re.M)
    if not n:
        fail("version.py 裡找不到 VERSION = \"...\" 這一行，沒辦法自動改版本號")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    version.VERSION = new
    TAG = "v" + new


STAMP = os.path.join("dist", "DeskCat.version")     # 記錄 dist\DeskCat.exe 是用哪個版本號打包的


def built_version():
    try:
        with open(STAMP, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return None


def build_exe():
    """打包 dist\\DeskCat.exe（跟 build_exe.bat 一樣的做法，只是不用按任意鍵）"""
    say("打包 " + TAG + " 的 DeskCat.exe（大約 1～3 分鐘）…")
    py = sys.executable
    run([py, "-m", "pip", "install", "-q", "-r", "requirements.txt", "pyinstaller"], check=False)
    run([py, "-m", "pip", "install", "-q", "--upgrade", "certifi"], check=False)   # exe 裡包的憑證檔一定要是最新的（舊的有過期的根憑證，會連不上 GitHub）
    subprocess.run(["taskkill", "/f", "/im", version.EXE_ASSET], capture_output=True)    # dist 裡的貓咪在跑會鎖住檔案
    if os.path.exists(EXE):
        try:
            os.remove(EXE)
        except OSError:
            fail("dist\\DeskCat.exe 被鎖住，沒辦法重新打包。\n請把桌面上的貓咪關掉（右下角圖示 → 結束），"
                 "確認沒有用檔案總管開著它，再執行一次 publish.bat")
    r = run([py, "-m", "PyInstaller", "--noconfirm", "--noconsole", "--onefile", "--hidden-import", "certifi", "--name", "DeskCat", "main.py"],
            check=False)
    if r.returncode != 0 or not os.path.exists(EXE):
        fail("打包失敗，請看上面的訊息（或先執行 build_exe.bat 看看）")
    with open(STAMP, "w", encoding="utf-8") as f:
        f.write(version.VERSION)
    say("打包完成。")


def close_running_cats():
    """發佈前先把正在跑的貓咪關掉（打包會換掉 dist\\DeskCat.exe，跑著會鎖住檔案）：
    先請它存檔後自己關（新版都有這個機制，位置、狀態都會存好）；關不掉的（舊版、卡住的）再強制結束 DeskCat.exe"""
    say("先關掉正在跑的貓咪…")
    closed = False
    try:
        from PySide6.QtCore import QCoreApplication
        _app = QCoreApplication.instance() or QCoreApplication([])        # noqa: F841  本機通道要有 Qt 程式物件
        import single_instance
        closed = single_instance.ask_running_to_quit(timeout=8.0)
    except Exception as e:                                                # noqa: BLE001
        say("  （沒辦法請貓咪自己關：%s）" % e)
    r = subprocess.run(["taskkill", "/f", "/im", version.EXE_ASSET], capture_output=True)
    if r.returncode == 0:
        closed = True
    if closed:
        time.sleep(1.5)                                                   # 等它真的結束、放開檔案
        say("  已經關掉了。發佈完要再自己打開貓咪。")
    else:
        say("  沒有正在跑的貓咪。")


def main():
    say("桌面貓咪：發佈到 github.com/" + version.REPO)
    say("")
    if sys.platform == "win32":
        close_running_cats()
        say("")
    # 1. 工具
    if not shutil.which("git"):
        fail("找不到 Git。請先安裝：\n  在命令提示字元輸入  winget install --id Git.Git -e\n"
             "  或到 https://git-scm.com/download/win 下載\n裝好後關掉這個視窗，重新執行 publish.bat")
    if not shutil.which("gh"):
        fail("找不到 GitHub CLI（gh）。請先安裝：\n  在命令提示字元輸入  winget install --id GitHub.cli -e\n"
             "  或到 https://cli.github.com 下載\n裝好後關掉這個視窗，重新執行 publish.bat")
    if run(["gh", "auth", "status"], check=False, capture=True).returncode != 0:
        say("第一次使用：要登入 GitHub。接下來照畫面選：")
        say("  GitHub.com → HTTPS → Y → Login with a web browser，然後在瀏覽器輸入畫面上的代碼")
        say("")
        run(["gh", "auth", "login", "--hostname", "github.com", "--git-protocol", "https", "--web"])
    run(["gh", "auth", "setup-git"], check=False, capture=True)

    # 2. 版本號：GitHub 上已經有這一版（或更新的）就自動往上加一
    decide_version()
    say("這次要發佈的版本：" + TAG)

    # 3. 打包 exe（exe 裡面的版本號一定要跟要發佈的一樣，所以程式或版本號有變就重新打包）
    if not os.path.exists(EXE) or os.path.getmtime(EXE) < newest_source_time() or built_version() != version.VERSION:
        build_exe()
    notes = "RELEASE_NOTES.md"                                        # 這一版的說明：從 version.py 的 NOTES 產生
    with open(notes, "w", encoding="utf-8") as f:
        f.write("".join("- " + n + "\n" for n in (getattr(version, "NOTES", None) or ["更新 " + TAG])))

    # 4. 推程式碼
    if not os.path.isdir(".git"):
        say("第一次在這個資料夾發佈：設定 Git…")
        run(["git", "init", "-q"])
        run(["git", "remote", "add", "origin", URL])
    else:
        run(["git", "remote", "set-url", "origin", URL], check=False, capture=True)
    if not out(["git", "config", "user.name"]):
        login = out(["gh", "api", "user", "--jq", ".login"]) or "deskcat"
        run(["git", "config", "user.name", login])
        run(["git", "config", "user.email", login + "@users.noreply.github.com"])
    run(["git", "symbolic-ref", "HEAD", "refs/heads/main"])          # 一律用 main 這條分支
    run(["git", "fetch", "-q", "origin"], check=False, capture=True)
    has_remote = run(["git", "rev-parse", "--verify", "-q", "origin/main"], check=False, capture=True).returncode == 0
    if has_remote:
        # 接在 GitHub 上最新的那一版後面（換了資料夾、重新解壓縮、上次推失敗都沒關係）
        run(["git", "reset", "-q", "origin/main"])
    else:
        run(["git", "rm", "-r", "-q", "--cached", "--ignore-unmatch", "."], check=False, capture=True)
    remove_old_files()
    run(["git", "add", "-A"])
    filter_staged()
    if run(["git", "diff", "--cached", "--quiet"], check=False).returncode != 0:
        run(["git", "commit", "-q", "-m", TAG])
    say("推上 GitHub…")
    run(["git", "push", "-u", "origin", "main"])

    # 5. 發佈
    say("建立 Release " + TAG + "（上傳 DeskCat.exe）…")
    run(["gh", "release", "create", TAG, EXE, "--repo", version.REPO, "--target", "main",
         "--title", "桌面貓咪 " + TAG, "--notes-file", notes])
    say("")
    say("完成！" + TAG + " 已經發佈：https://github.com/" + version.REPO + "/releases/tag/" + TAG)
    say("別台電腦右鍵貓咪 →「🔄 檢查更新」就會更新到這一版。")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:      # noqa: BLE001
        fail("發佈失敗：%s" % e)
