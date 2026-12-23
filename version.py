"""
version.py — 版本號和 GitHub 倉庫（線上更新用）

每次發新版：把 VERSION 加一（例如 1.0.0 → 1.0.1），寫好 RELEASE_NOTES.md，
打包 exe（build_exe.bat）後執行 publish.bat，就會推上 GitHub 並發佈這一版。
"""
VERSION = "1.0.0"
REPO = "Yang-0419-di/deskcat"          # github.com/這個
EXE_ASSET = "DeskCat.exe"              # 每一版附上的 exe 檔名
