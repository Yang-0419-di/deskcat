"""
publish.py — 把這一版推上 GitHub 並發佈（publish.bat 會呼叫這個檔案）

做的事：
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
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)
import version  # noqa: E402

TAG = "v" + version.VERSION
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


ALLOWED = {".py", ".bat", ".md", ".txt", ".gitignore", ".spec", ".json", ".ico"}
LIMIT_MB = 20


def check_size():
    """要推上去的東西應該只有程式碼（幾 MB）。太大、或混了別的檔案（壓縮檔、exe、虛擬環境…）就停下來列出來"""
    names = [n for n in out(["git", "-c", "core.quotepath=false", "diff", "--cached", "--name-only",
                              "--diff-filter=AM"]).splitlines() if n]
    sizes, odd = [], []
    for n in names:
        try:
            sz = os.path.getsize(os.path.join(HERE, n))
        except OSError:
            continue
        sizes.append((sz, n))
        ext = os.path.splitext(n)[1].lower() or os.path.basename(n).lower()
        if ext not in ALLOWED:
            odd.append(n)
    total = sum(sz for sz, _ in sizes) / 1048576
    if total <= LIMIT_MB and not odd:
        return
    run(["git", "reset", "-q"], check=False, capture=True)          # 先不要放進去
    lines = ["這個資料夾裡有不是程式碼的東西，先停下來（總共 %.1f MB）：" % total, ""]
    for sz, n in sorted(sizes, reverse=True)[:15]:
        lines.append("  %8.1f MB  %s" % (sz / 1048576, n))
    if odd:
        lines += ["", "不是程式碼的檔案（前 15 個）："] + ["  " + n for n in odd[:15]]
    lines += ["", "請把這些檔案／資料夾搬到別的地方（這個資料夾只放解壓縮出來的程式），",
              "或是把它們的名字加進 .gitignore，再執行一次 publish.bat。"]
    fail("\n".join(lines))


def main():
    say("桌面貓咪：發佈 " + TAG + " 到 github.com/" + version.REPO)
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

    # 2. exe
    if not os.path.exists(EXE) or os.path.getmtime(EXE) < newest_source_time():
        why = "還沒打包" if not os.path.exists(EXE) else "比程式碼舊（程式改過但還沒重新打包）"
        say("dist\\DeskCat.exe " + why + "。")
        if input("要現在打包嗎？（Y/n）").strip().lower() in ("", "y", "yes"):
            run(["cmd", "/c", "build_exe.bat"], check=False)
        if not os.path.exists(EXE) or os.path.getmtime(EXE) < newest_source_time():
            fail("dist\\DeskCat.exe 還沒準備好，請先執行 build_exe.bat 再發佈")

    # 3. 版本號
    if run(["gh", "release", "view", TAG, "--repo", version.REPO], check=False, capture=True).returncode == 0:
        fail(TAG + " 已經發佈過了。\n請把 version.py 裡的 VERSION 加一（例如 1.0.0 → 1.0.1）再發佈")
    notes = "RELEASE_NOTES.md"
    if not os.path.exists(notes):
        with open(notes, "w", encoding="utf-8") as f:
            f.write("- 更新 " + TAG + "\n")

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
    run(["git", "add", "-A"])
    check_size()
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
