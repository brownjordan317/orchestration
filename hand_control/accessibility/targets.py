from math import dist
from time import monotonic
import sys


class TargetAssist:
    """Gently approach nearby controls exposed by the host accessibility tree."""

    def __init__(self):
        self.last = 0
        self.error = ""
        self.target = None
        self.system = None

    def lookup(self,x,y):
        if sys.platform == "darwin":
            import ApplicationServices as ax
            if self.system is None:
                self.system = ax.AXUIElementCreateSystemWide()
                ax.AXUIElementSetMessagingTimeout(self.system,.025)
            error, item = ax.AXUIElementCopyElementAtPosition(self.system,x,y,None)
            if error:
                return None
            def value(key):
                return ax.AXUIElementCopyAttributeValue(item,key,None)[1]
            if value("AXRole") not in ("AXButton","AXCheckBox","AXRadioButton","AXLink","AXMenuItem","AXPopUpButton"):
                return None
            ok,pt = ax.AXValueGetValue(value("AXPosition"),ax.kAXValueCGPointType,None)
            sized,size = ax.AXValueGetValue(value("AXSize"),ax.kAXValueCGSizeType,None)
            if ok and sized:
                return pt.x+size.width/2,pt.y+size.height/2
        elif sys.platform.startswith("linux"):
            import pyatspi as at
            obj = at.Registry.getDesktop(0)
            for _ in range(12):
                child = obj.queryComponent().getAccessibleAtPoint(int(x),int(y),at.DESKTOP_COORDS)
                if not child or child==obj:
                    break
                obj = child
                if obj.getRoleName() in ("push button","check box","radio button","link","menu item"):
                    rect = obj.queryComponent().getExtents(at.DESKTOP_COORDS)
                    return rect.x+rect.width/2,rect.y+rect.height/2

    def adjust(self,position,delta,radius):
        if not radius or self.error or dist(delta,(0,0))>20:
            return delta
        x,y = (a+b for a,b in zip(position,delta))
        if monotonic()-self.last>.12:
            self.last = monotonic()
            try:
                self.target = self.lookup(x,y)
            except Exception:
                self.error = "Target assistance unavailable. Check accessibility permissions or AT-SPI."
        if self.target and dist(self.target,(x,y))<radius:
            return [round(v+(t-q)*.28) for v,t,q in zip(delta,self.target,(x,y))]
        return delta
