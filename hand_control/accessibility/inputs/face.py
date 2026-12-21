from math import hypot
from time import monotonic


class FaceInput:
    """Relative head movement, coarse eye direction and rising-edge smiles."""

    def __init__(self):
        import cv2
        self.cv = cv2
        self.models = {k:cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_"+v+".xml")
                       for k,v in (("face","frontalface_default"),("eyes","eye"),("smile","smile"))}
        self.previous = self.center = None
        self.last = 0
        self.armed = False
        self.smiles = self.relaxed = 0

    def update(self, frame, prefs):
        cv = self.cv
        now = monotonic()
        if now-self.last < .055:
            return {}, False
        self.last = now
        gray = cv.cvtColor(cv.resize(frame,(320,240)),cv.COLOR_BGR2GRAY)
        faces = self.models["face"].detectMultiScale(gray,1.15,5,minSize=(52,52))
        if not len(faces):
            self.previous = self.center = None
            self.armed = False
            self.smiles = self.relaxed = 0
            return {}, False
        x,y,w,h = map(int,max(faces,key=lambda r:r[2]*r[3]))
        current = (x+w/2,y+h/2)
        event = {}
        source = prefs["Pointer source"]
        if self.previous and source in ("Head","Head and hand"):
            dx,dy = current[0]-self.previous[0],current[1]-self.previous[1]
            if 1.6 < hypot(dx,dy) < 33:
                event["move"] = [dx*prefs["Head gain"],dy*prefs["Head gain"]]
            elif hypot(dx,dy)<=1.6:
                current = self.previous
        self.previous = current
        if source == "Eyes":
            eyes = self.models["eyes"].detectMultiScale(gray[y:y+h//2,x:x+w],1.12,5,minSize=(12,12))
            offsets = []
            for a,b,c,d in sorted(eyes,key=lambda r:-r[2])[:2]:
                eye = gray[y+b+d//4:y+b+3*d//4,x+a+c//5:x+a+4*c//5]
                _,mask = cv.threshold(eye,0,255,cv.THRESH_BINARY_INV|cv.THRESH_OTSU)
                m = cv.moments(mask)
                if m["m00"]:
                    offsets.append((m["m10"]/m["m00"]/mask.shape[1],m["m01"]/m["m00"]/mask.shape[0]))
            if len(offsets)==2:
                gaze = tuple((offsets[0][i]+offsets[1][i])/2 for i in (0,1))
                if self.center is None:
                    self.center = gaze
                delta = [gaze[0]-self.center[0], gaze[1]-self.center[1]]
                if max(map(abs,delta))>.085:
                    event["move"] = [max(-1,min(1,v*5))*prefs["Head gain"] for v in delta]
        if prefs["Smile"] != "Off":
            smiles = self.models["smile"].detectMultiScale(gray[y+h//2:y+h,x:x+w],1.7,24)
            self.smiles = self.smiles+1 if len(smiles) else 0
            self.relaxed = 0 if len(smiles) else self.relaxed+1
            if self.relaxed >= 4:
                self.armed = True
            if self.armed and self.smiles >= 3:
                self.armed = False
                event["action"] = prefs["Smile"]
        return event, True
