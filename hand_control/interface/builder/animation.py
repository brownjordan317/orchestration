from math import cos, sin, pi, atan2
from time import monotonic

from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPainterPath
from PySide6.QtWidgets import QWidget

from ...gestures.combinations import Combinations
from ...gestures.finger_sets import FingerSets


class GestureClip(QWidget):
    """Draw the pose, movement and release with the same mirrored axes as the camera."""

    COLORS = ("#67dcf3", "#c2fa80")

    def __init__(self, recipe, large=False):
        super().__init__()
        self.recipe = recipe
        self.phase = None
        self.setFixedHeight(158 if large else 103)
        self.setMinimumWidth(172)

    @staticmethod
    def stroke(p, color, size):
        p.setPen(QPen(QColor(color), size, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))

    @classmethod
    def hand(cls, p, pose, side, close, extra="", contact=""):
        p.save()
        color = cls.COLORS[side]
        p.scale(1 if side == 0 else -1, 1)
        # Local coordinates put the thumb toward the middle of the frame.
        pinch = list(Combinations.PINCHES).index(pose) if pose in Combinations.PINCHES else -1
        tips = FingerSets.TIPS.get(pose, (8,))
        cls.stroke(p, color, 3)
        palm = QPainterPath(QPointF(-10, 33))
        palm.cubicTo(-11, 23, -23, 18, -20, -5)
        palm.lineTo(14, -9)
        palm.cubicTo(22, -2, 17, 16, 10, 33)
        p.fillPath(palm, QColor("#284944"))
        p.drawPath(palm)
        for i, (x, y, length) in enumerate(((13,-9,31), (2,-11,35), (-9,-9,31), (-19,-5,23))):
            touching = pinch == i or extra == tuple(Combinations.PINCHES)[i]
            bend = close if touching else 0
            if pinch < 0 and 8+i*4 not in tips:
                bend = 1
            tip = QPointF(x+(1.5-i)*3, y-length)
            joint = QPointF(x+(1.5-i)*1.5, y-length*.54)
            target = QPointF(12, -6) if touching else QPointF(x, 3)
            if contact == "Thumb to knuckle" and pinch == i:
                target = QPointF(11, -36)
            if contact == "Index to middle" and i < 2:
                tip = QPointF(7 + (1-i)*3, -42)
            end = tip*(1-bend) + target*bend
            mid = joint*(1-bend) + QPointF(x, y-10)*bend
            cls.stroke(p, color, 4)
            p.drawLine(QPointF(x, y), mid)
            p.drawLine(mid, end)
            if touching or (contact == "Index to middle" and i < 2):
                p.setBrush(QColor("#fff2b1"))
                p.setPen(Qt.NoPen)
                p.drawEllipse(mid if contact == "Thumb to knuckle" else end, 3.5, 3.5)
                p.setBrush(Qt.NoBrush)
        cls.stroke(p, color, 4)
        thumb = QPointF(34, -9)
        if pinch >= 0:
            destination = QPointF(13,-19) if contact == "Thumb to knuckle" else QPointF(12,-6)
            thumb = thumb*(1-close)+destination*close
        elif 4 not in tips:
            thumb = QPointF(4, 1)
        p.drawLine(QPointF(14, 19), QPointF(23, 7))
        p.drawLine(QPointF(23, 7), thumb)
        if pinch >= 0 and close > .92:
            cls.stroke(p, "#ffdf89", 1.6)
            p.drawEllipse(thumb, 6, 6)
        p.restore()

    @classmethod
    def arrow(cls, p, x, y, dx, dy):
        cls.stroke(p, "#fff1bd", 2.2)
        angle = atan2(dy, dx)
        end = QPointF(x+dx, y+dy)
        p.drawLine(QPointF(x, y), end)
        for sign in (-1, 1):
            a = angle+sign*.65
            p.drawLine(end, end-QPointF(6*cos(a), 6*sin(a)))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#122d2b"))
        p.drawRoundedRect(QRectF(self.rect()), 11, 11)
        p.setBrush(Qt.NoBrush)
        p.translate(self.width()/2, self.height()/2)
        scale = min(self.width()/224, self.height()/126)
        p.scale(scale, scale)
        t = monotonic()%3/3 if self.phase is None else self.phase
        close = min(1, t*6, (1-t)*7)
        travel = (1-cos(pi*max(0, min(1, (t-.21)/.49))))/2
        travel *= min(1, (1-t)*7)
        motion = self.recipe["Motion"]
        poses = [self.recipe["Left"], self.recipe["Right"]]
        single = poses.count("") == 1
        size = self.recipe.get("Threshold", .8)
        reach = min(1, .35+.5*size)
        if motion.startswith("Turn"):
            reach = min(1, .35+size/55)
        for i, pose in enumerate(poses):
            if not pose:
                continue
            sign = 2*i-1
            x, y = (0 if single else sign*53), 4
            if motion in ("Pull apart", "Bring together"):
                outward = motion == "Pull apart"
                x = sign*(38+36*reach*(travel if outward else 1-travel))
                self.arrow(p, sign*(5 if outward else 24), 0, sign*(19 if outward else -19), 0)
            if motion in ("Right higher", "Right lower", "Turn clockwise", "Turn counterclockwise"):
                direction = sign*(-1 if motion in ("Right higher", "Turn counterclockwise") else 1)
                y += direction*18*reach*travel
                self.arrow(p, sign*12, -direction*10, 0, direction*22)
                if motion.startswith("Turn"):
                    x *= cos(travel*.32)
            if motion.startswith("Swipe") and (single or i == 1):
                dx, dy = {"left":(-1,0), "right":(1,0), "up":(0,-1), "down":(0,1)}[motion.split()[-1]]
                x += dx*(travel-.5)*(85 if single else 35)
                y += dy*(travel-.5)*32
                self.arrow(p, (-21*dx if single else -10*dx) if dx else 53,
                           45 if dx else -dy*14, dx*(42 if single else 20), dy*28)
            if motion == "Lift":
                x += 58*(travel-.5)
                y -= 9*sin(travel*pi)
            if motion == "Move pointer" and (single or i == 1):
                x += 19*sin(2*pi*t)
                y += 6*cos(2*pi*t)
            p.save()
            p.translate(x, y)
            if motion.startswith("Turn"):
                p.rotate((1 if motion == "Turn clockwise" else -1)*travel*25*reach)
            p.scale(.88, .88)
            self.hand(p, pose, i, close, self.recipe.get("Extra","") if i == 0 else "")
            p.restore()
            p.setPen(QColor(self.COLORS[i]))
            p.setFont(QFont("Helvetica", 10, QFont.Bold))
            p.drawText(QRectF(sign*97-10, -57, 20, 18), Qt.AlignCenter, "LR"[i])
        p.end()
