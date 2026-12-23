"""mood_icons.py — 對話框旁邊的小圖案：餓了（魚骨頭）、難過（眼淚臉）、生氣（💢）、餓扁（空碗＋暈暈）、口渴（水滴）"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen


def _pen(color, w):
    pen = QPen(QColor(color), w)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def paint_mood_icon(p: QPainter, kind, rect: QRectF, t=0.0):
    """在 rect 裡畫一個 20x20 單位的小圖案"""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(rect.left(), rect.top())
    k = rect.width() / 20
    p.scale(k, k)
    if kind == "hungry":                 # 魚骨頭
        p.setPen(_pen("#7f8fa6", 1.6))
        p.drawLine(QPointF(4, 10), QPointF(15, 10))
        for x in (7, 10, 13):
            p.drawLine(QPointF(x, 6.5), QPointF(x, 13.5))
        p.setBrush(QColor("#c9d3e0"))
        p.drawEllipse(QPointF(16.5, 10), 2.6, 2.4)
        p.setBrush(QColor("#7f8fa6"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(17, 9.4), 0.7, 0.7)
        p.setPen(_pen("#7f8fa6", 1.6))
        p.drawLine(QPointF(4, 10), QPointF(1.5, 7.5))
        p.drawLine(QPointF(4, 10), QPointF(1.5, 12.5))
    elif kind == "sad":                  # 難過的小臉 + 眼淚
        p.setPen(_pen("#8a6a3a", 1.2))
        p.setBrush(QColor("#ffe08a"))
        p.drawEllipse(QPointF(10, 10.5), 8, 8)
        p.setPen(_pen("#5b4140", 1.2))
        p.drawLine(QPointF(5.5, 7.5), QPointF(8, 8.6))           # 八字眉
        p.drawLine(QPointF(14.5, 7.5), QPointF(12, 8.6))
        p.setBrush(QColor("#5b4140"))
        p.drawEllipse(QPointF(7.2, 10.5), 0.9, 1.1)
        p.drawEllipse(QPointF(12.8, 10.5), 0.9, 1.1)
        p.setBrush(Qt.NoBrush)
        m = QPainterPath()
        m.moveTo(7.5, 15)
        m.quadTo(10, 13, 12.5, 15)
        p.drawPath(m)
        drop = (t * 0.8) % 1.0                                  # 眼淚往下流
        tear = QPainterPath()
        tx, ty = 6.2, 12.5 + drop * 3
        tear.moveTo(tx, ty - 2.2)
        tear.quadTo(tx + 1.8, ty + 0.5, tx, ty + 1.4)
        tear.quadTo(tx - 1.8, ty + 0.5, tx, ty - 2.2)
        p.setPen(_pen("#3d7fb3", 0.7))
        p.setBrush(QColor("#8fd0ff"))
        p.drawPath(tear)
    elif kind == "angry":                # 💢 生氣的青筋
        pulse = 1 + 0.08 * math.sin(t * 9)
        p.translate(10, 10)
        p.scale(pulse, pulse)
        p.setPen(_pen("#e0475f", 2.4))
        p.setBrush(Qt.NoBrush)
        for a in (0, 90, 180, 270):
            p.save()
            p.rotate(a)
            arc = QPainterPath()
            arc.moveTo(2, -7.5)
            arc.quadTo(2, -2, 7.5, -2)
            p.drawPath(arc)
            p.restore()
    elif kind == "thirsty":              # 一滴水，旁邊冒著熱熱的波浪（口好乾）
        bob = 0.8 * math.sin(t * 3)
        drop = QPainterPath()
        drop.moveTo(9, 2.5 + bob)
        drop.cubicTo(13, 8 + bob, 15.5, 11 + bob, 15.5, 13.5 + bob)
        drop.cubicTo(15.5, 17.5 + bob, 12.5, 19 + bob, 9, 19 + bob)
        drop.cubicTo(5.5, 19 + bob, 2.5, 17.5 + bob, 2.5, 13.5 + bob)
        drop.cubicTo(2.5, 11 + bob, 5, 8 + bob, 9, 2.5 + bob)
        p.setPen(_pen("#2f6fa8", 1.1))
        p.setBrush(QColor("#8fd0ff"))
        p.drawPath(drop)
        p.setPen(_pen("#ffffff", 1.2))
        p.drawArc(QRectF(5, 11 + bob, 5, 5), 120 * 16, 80 * 16)
        p.setPen(_pen("#f2a65a", 1.0))
        for k in range(2):
            y = 4 + k * 4.5
            w = QPainterPath()
            w.moveTo(16, y)
            w.quadTo(17.5, y - 1.2, 19, y)
            p.drawPath(w)
    elif kind == "starving":             # 空碗 + 頭暈的螺旋
        p.setPen(_pen("#2f5d8a", 1.2))
        p.setBrush(QColor("#7fb6e8"))
        bowl = QPainterPath()
        bowl.moveTo(2.5, 12)
        bowl.lineTo(17.5, 12)
        bowl.quadTo(16.5, 17, 14, 18)
        bowl.lineTo(6, 18)
        bowl.quadTo(3.5, 17, 2.5, 12)
        p.drawPath(bowl)
        p.setBrush(QColor("#2f4a6a"))
        p.drawEllipse(QPointF(10, 12), 7.5, 1.4)
        p.setPen(_pen("#9b7fd6", 1.2))
        p.setBrush(Qt.NoBrush)
        sp = QPainterPath()
        a0 = t * 4
        for i in range(30):
            a = a0 + i * 0.45
            r = 0.3 + i * 0.16
            pt = QPointF(10 + r * math.cos(a), 5.5 + r * 0.7 * math.sin(a))
            if i == 0:
                sp.moveTo(pt)
            else:
                sp.lineTo(pt)
        p.drawPath(sp)
    p.restore()
