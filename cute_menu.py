"""cute_menu.py — 右鍵選單的可愛樣式：奶油色圓角、粉紅色選取、肉球勾選框"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMenu, QWidget, QLabel, QHBoxLayout, QVBoxLayout, QWidgetAction

FONTS = '"Microsoft JhengHei UI", "Microsoft JhengHei", "Segoe UI Emoji", "Noto Sans CJK TC", "PingFang TC"'

MENU_QSS = f"""
QMenu {{
    background-color: #fffaf3;
    border: 2px solid #f6b8c8;
    border-radius: 14px;
    padding: 6px 4px;
    font-family: {FONTS};
    font-size: 14px;
    color: #5b4140;
}}
QMenu::item {{
    padding: 6px 24px 6px 10px;
    margin: 1px 4px;
    border-radius: 9px;
    background: transparent;
}}
QMenu::item:checked, QMenu::item:unchecked {{
    padding-left: 32px;
}}
QMenu::item:selected {{
    background-color: #ffdbe5;
    color: #8c3d55;
}}
QMenu::item:disabled {{
    color: #b9a39b;
}}
QMenu::icon {{
    padding-left: 8px;
}}
QMenu::separator {{
    height: 0px;
    border-top: 2px dotted #f4c9d4;
    margin: 5px 14px;
}}
QMenu::indicator {{
    width: 12px;
    height: 12px;
    left: 10px;
    border-radius: 7px;
    border: 2px solid #f3a6b8;
    background: #ffffff;
}}
QMenu::indicator:checked {{
    background: #ff8fab;
    border: 2px solid #e0708f;
}}
QMenu::right-arrow {{
    width: 8px;
    height: 8px;
    right: 8px;
}}
"""


def cutify(menu: QMenu):
    """套用圓角透明背景（Windows 上才會有圓角），子選單也一起"""
    menu.setWindowFlags(menu.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
    menu.setAttribute(Qt.WA_TranslucentBackground)
    for a in menu.actions():
        if a.menu():
            cutify(a.menu())
    return menu


def menu_header(menu: QMenu, pixmap, title, subtitle=""):
    """選單最上面的名牌：圖示 + 名字"""
    box = QWidget()
    box.setStyleSheet("QWidget#hdr { background: #ffe4ec; border-radius: 11px; }")
    box.setObjectName("hdr")
    box.setAttribute(Qt.WA_StyledBackground)
    lay = QHBoxLayout(box)
    lay.setContentsMargins(10, 6, 14, 6)
    lay.setSpacing(8)
    if pixmap is not None:
        icon = QLabel()
        icon.setPixmap(pixmap)
        icon.setStyleSheet("background: transparent;")
        lay.addWidget(icon)
    col = QVBoxLayout()
    col.setSpacing(0)
    t = QLabel(title)
    t.setStyleSheet(f"background: transparent; color: #8c3d55; font-family: {FONTS}; font-size: 15px; font-weight: bold;")
    col.addWidget(t)
    if subtitle:
        s = QLabel(subtitle)
        s.setStyleSheet(f"background: transparent; color: #b07f84; font-family: {FONTS}; font-size: 12px;")
        col.addWidget(s)
    lay.addLayout(col)
    lay.addStretch(1)
    outer = QWidget()
    ol = QHBoxLayout(outer)
    ol.setContentsMargins(6, 2, 6, 4)
    ol.addWidget(box)
    act = QWidgetAction(menu)
    act.setDefaultWidget(outer)
    menu.addAction(act)
    return act
